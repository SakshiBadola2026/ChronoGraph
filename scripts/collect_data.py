"""Beginner-friendly script to collect real Apache Kafka engineering data.

What this script downloads (all real public data, no mock data):
1. Apache Kafka dev@ mailing list emails (design discussions & KIP votes)
2. GitHub apache/kafka Pull Requests and their review comments
3. Apache Jira KAFKA tickets and their comment threads

Everything is saved as JSON files inside the `data/` folder.

How to run:
    python scripts/collect_data.py
"""

import json
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

# Folder where all downloaded JSON files will be stored: ChronoGraph/data/
DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Months between 2022 and 2024 to scan on the Apache Kafka mailing list
MONTHS_TO_CHECK = [
    "2022-04",
    "2022-07",
    "2022-08",
    "2022-10",
    "2023-02",
    "2023-05",
    "2023-08",
    "2023-11",
    "2024-02",
    "2024-06",
]

# Keywords used to pick major engineering debates instead of random emails
TOPIC_KEYWORDS = [
    "kraft",
    "zookeeper",
    "kip-500",
    "kip-833",
    "kip-405",
    "kip-848",
    "tiered storage",
    "rebalance",
    "migration",
]


def fetch_json(url, extra_headers=None, timeout=35):
    """Download a JSON URL and retry up to 3 times if the server is slow."""
    # Tell the server who we are and that we want JSON back
    headers = {
        "User-Agent": "ChronoGraph-DataCollector/1.0",
        "Accept": "application/json",
    }
    if extra_headers:
        headers.update(extra_headers)

    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw_text = response.read().decode("utf-8", errors="replace")
                return json.loads(raw_text)
        except urllib.error.HTTPError as error:
            # Rate limits and server errors may clear on retry; other client
            # errors need an actionable message instead of repeated requests.
            if error.code != 429 and error.code < 500:
                raise RuntimeError(f"Request failed for {url}: HTTP {error.code} {error.reason}") from error
            if attempt == 2:
                raise RuntimeError(f"Could not fetch {url}: HTTP {error.code} {error.reason}") from error
            retry_after = error.headers.get("Retry-After")
            try:
                delay = min(float(retry_after), 30) if retry_after else 2 ** attempt
            except ValueError:
                delay = 2 ** attempt
            time.sleep(delay)
        except Exception as error:
            # Use a short exponential delay for network or malformed-response errors.
            if attempt == 2:
                raise RuntimeError(f"Could not fetch {url}: {error}") from error
            time.sleep(2 ** attempt)


def save_json(file_path, data):
    """Write a Python list or dict cleanly to a .json file."""
    file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def shorten_text(text, max_length=3000):
    """Cut very long descriptions/comments so files stay easy to process."""
    clean = (text or "").strip()
    if len(clean) > max_length:
        return clean[:max_length].rstrip() + "\n...[truncated]"
    return clean


def clean_author_name(raw_from):
    """Extract just the person's name from 'David Jacot <email@domain>'."""
    if not raw_from:
        return "Unknown"
    if "<" in raw_from:
        name = raw_from.split("<")[0].strip().strip('"').strip("'")
        if name:
            return name
    return raw_from.strip()


def clean_email_body(body):
    """Remove quoted reply lines (>>) so each email keeps only new text."""
    kept_lines = []
    for line in (body or "").splitlines():
        # Skip deeply nested email quotes
        if line.lstrip().startswith(">>"):
            continue
        # Stop at standard email reply footer ('On Mon, Jul 6 wrote:')
        if line.strip().startswith("On ") and line.strip().endswith("wrote:"):
            break
        kept_lines.append(line)
    return shorten_text("\n".join(kept_lines), max_length=3500)


def find_links(text):
    """Find ticket IDs (KAFKA-12345) and proposal IDs (KIP-123) mentioned in text."""
    jira_ids = re.findall(r"\bKAFKA-\d+\b", text or "", flags=re.IGNORECASE)
    kip_ids = re.findall(r"\bKIP-\d+\b", text or "", flags=re.IGNORECASE)
    # Deduplicate and normalize to uppercase
    return sorted(set(j.upper() for j in jira_ids)), sorted(set(k.upper() for k in kip_ids))


# ---------------------------------------------------------------------------
# STEP 1: Collect Apache Dev Mailing List Discussions (human debates)
# ---------------------------------------------------------------------------
def is_human_discussion(email):
    """Return True for real engineering threads, False for bot/Jenkins alerts."""
    subject = email.get("subject") or ""
    sender = (email.get("from") or "").lower()
    body = email.get("body") or ""

    # Filter out automated bot notifications
    skip_prefixes = ("[jira]", "[GitHub]", "[PR]", "Build failed", "Build fixed", "Jenkins")
    if subject.startswith(skip_prefixes):
        return False
    if "jenkins" in sender or "noreply" in sender or "subscribe" in subject.lower():
        return False

    # Keep [DISCUSS] / [VOTE] emails or anything matching our topic keywords
    combined = (subject + " " + body).lower()
    if "[discuss]" in subject.lower() or "[vote]" in subject.lower():
        return True
    for keyword in TOPIC_KEYWORDS:
        if keyword in combined:
            return True
    return False


def collect_dev_discussions(max_emails=100):
    """Fetch full discussion emails from dev@kafka.apache.org."""
    matching_emails = []
    seen_ids = set()

    # Step 1a: Scan each month's summary list and keep only matching human emails
    for month in MONTHS_TO_CHECK:
        url = f"https://lists.apache.org/api/stats.lua?list=dev&domain=kafka.apache.org&d={month}"
        print(f"  Checking mailing list month {month}...")
        try:
            month_data = fetch_json(url, timeout=45)
        except Exception as error:
            print(f"  Skipping {month}: {error}")
            continue

        for email in month_data.get("emails", []):
            email_id = email.get("id")
            if email_id and email_id not in seen_ids and is_human_discussion(email):
                seen_ids.add(email_id)
                matching_emails.append(email)

    # Step 1b: Download the full text of each selected email (stats.lua truncates bodies)
    results = []
    for email in matching_emails[:max_emails]:
        email_id = email["id"]
        try:
            full_email = fetch_json(f"https://lists.apache.org/api/email.lua?id={email_id}")
        except Exception:
            full_email = email

        # Convert Unix timestamp (seconds) into standard UTC ISO format
        epoch = full_email.get("epoch") or email.get("epoch") or 0
        timestamp = datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        subject = (full_email.get("subject") or email.get("subject") or "").strip()
        body_clean = clean_email_body(full_email.get("body") or email.get("body") or "")
        if not body_clean:
            continue

        jira_ids, kip_ids = find_links(subject + "\n" + body_clean)
        # Strip 'Re:' / 'Fwd:' so replies share the same thread_id
        thread_title = re.sub(r"^(Re|Fwd):\s*", "", subject, flags=re.IGNORECASE).strip()
        permalinks = full_email.get("permalinks") or [email_id]

        results.append({
            "msg_id": f"devmail_{email_id[:16]}",
            "source_platform": "apache_dev_list",
            "channel": "dev@kafka.apache.org",
            "thread_id": thread_title,
            "author": clean_author_name(full_email.get("from_raw") or full_email.get("from")),
            "timestamp": timestamp,
            "subject": subject,
            "text": body_clean,
            "linked_jira": jira_ids,
            "linked_kips": kip_ids,
            "url": f"https://lists.apache.org/thread/{permalinks[0]}",
        })

    # Sort oldest -> newest
    results.sort(key=lambda item: item["timestamp"])
    return results


# ---------------------------------------------------------------------------
# STEP 2: Collect GitHub Pull Requests & Review Comments
# ---------------------------------------------------------------------------
def collect_github_prs(max_prs=85, max_comment_fetches=15):
    """Fetch 2022-2024 apache/kafka PRs and their human discussion comments."""
    gh_headers = {"Accept": "application/vnd.github+json"}
    # Optional: set GITHUB_TOKEN in your terminal for 5,000 requests/hr instead of 60/hr
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        gh_headers["Authorization"] = f"Bearer {token}"

    # Check how many GitHub API calls remain this hour so we don't hit HTTP 403
    rate_info = fetch_json("https://api.github.com/rate_limit", extra_headers=gh_headers)
    core_left = rate_info["resources"]["core"]["remaining"]
    print(f"  GitHub API calls remaining this hour: {core_left}")

    search_queries = [
        "repo:apache/kafka is:pr created:2022-01-01..2024-12-31 KRaft OR KIP-833 OR KIP-500",
        "repo:apache/kafka is:pr created:2022-01-01..2024-12-31 ZooKeeper migration",
        "repo:apache/kafka is:pr created:2022-01-01..2024-12-31 KIP-848 OR KIP-405",
    ]

    # Step 2a: Search GitHub PRs and deduplicate by PR number
    found_prs = {}
    for query in search_queries:
        url = (
            "https://api.github.com/search/issues?q="
            + urllib.parse.quote(query)
            + "&sort=comments&order=desc&per_page=30"
        )
        data = fetch_json(url, extra_headers=gh_headers)
        for item in data.get("items", []):
            found_prs[item["number"]] = item

    # Sort by comment count so we fetch comments for the richest PR debates first
    pr_list = sorted(found_prs.values(), key=lambda p: p.get("comments", 0), reverse=True)
    pr_list = pr_list[:max_prs]

    prs_out = []
    enriched_count = 0

    # Step 2b: Pull PR details and human comments while rate limit allows
    for item in pr_list:
        pr_num = item["number"]
        title = item.get("title") or ""
        description = shorten_text(item.get("body"), max_length=3000)
        review_comments = []
        status = item.get("state") or "open"
        merged_at = item.get("closed_at")

        if enriched_count < max_comment_fetches and core_left > 4 and item.get("comments", 0) > 0:
            enriched_count += 1
            try:
                pr_detail = fetch_json(
                    f"https://api.github.com/repos/apache/kafka/pulls/{pr_num}",
                    extra_headers=gh_headers,
                )
                core_left -= 1
                if pr_detail.get("merged_at"):
                    status = "merged"
                    merged_at = pr_detail["merged_at"]

                comments_url = f"https://api.github.com/repos/apache/kafka/issues/{pr_num}/comments?per_page=15"
                raw_comments = fetch_json(comments_url, extra_headers=gh_headers)
                core_left -= 1

                for c in raw_comments:
                    c_author = (c.get("user") or {}).get("login") or ""
                    # Skip automated CI / bot comments
                    if "bot" in c_author.lower() or "jenkins" in c_author.lower():
                        continue
                    c_body = shorten_text(c.get("body"), max_length=1500)
                    if c_body:
                        review_comments.append({
                            "author": c_author,
                            "timestamp": c.get("created_at"),
                            "body": c_body,
                        })
            except Exception as error:
                print(f"  Could not load comments for PR #{pr_num}: {error}")

        all_text = title + "\n" + description + "\n" + "\n".join(c["body"] for c in review_comments)
        jira_ids, kip_ids = find_links(all_text)

        prs_out.append({
            "pr_id": f"pr_{pr_num}",
            "pr_number": pr_num,
            "repo": "apache/kafka",
            "author": (item.get("user") or {}).get("login") or "Unknown",
            "timestamp": item.get("created_at"),
            "merged_at": merged_at,
            "status": status,
            "title": title,
            "description": description,
            "linked_jira": jira_ids,
            "linked_kips": kip_ids,
            "review_comments": review_comments,
            "url": item.get("html_url"),
        })

    prs_out.sort(key=lambda item: item.get("timestamp") or "")
    return prs_out


# ---------------------------------------------------------------------------
# STEP 3: Collect Apache Jira Tickets & Comments
# ---------------------------------------------------------------------------
def parse_jira_ticket(raw_issue):
    """Extract key fields and up to 12 comments from one raw Jira issue."""
    fields = raw_issue.get("fields", {})
    key = raw_issue["key"]
    title = fields.get("summary") or ""
    description = shorten_text(fields.get("description"), max_length=3500)

    comments = []
    raw_comments = (fields.get("comment") or {}).get("comments", [])
    for c in raw_comments[:12]:
        comments.append({
            "author": (c.get("author") or {}).get("displayName") or "Unknown",
            "timestamp": c.get("created"),
            "body": shorten_text(c.get("body"), max_length=1500),
        })

    _, kip_ids = find_links(title + "\n" + description)
    return {
        "ticket_id": key,
        "project": "KAFKA",
        "issue_type": (fields.get("issuetype") or {}).get("name") or "Task",
        "title": title,
        "reporter": (fields.get("reporter") or {}).get("displayName") or "Unknown",
        "assignee": (fields.get("assignee") or {}).get("displayName"),
        "status": (fields.get("status") or {}).get("name") or "Unknown",
        "priority": (fields.get("priority") or {}).get("name") or "Unknown",
        "created_at": fields.get("created"),
        "resolved_at": fields.get("resolutiondate"),
        "labels": fields.get("labels") or [],
        "linked_kips": kip_ids,
        "description": description,
        "comments": comments,
        "url": f"https://issues.apache.org/jira/browse/{key}",
    }


def collect_jira_tickets(linked_jira_ids, max_tickets=140):
    """Fetch Jira tickets linked to our PRs/emails, plus 2022-2024 KRaft tickets."""
    fields = "key,summary,description,comment,reporter,assignee,status,priority,issuetype,created,resolutiondate,labels"
    tickets_by_id = {}

    # Step 3a: Fetch exact tickets referenced in the PRs and mailing list
    for key in linked_jira_ids[:80]:
        ticket_num = key.split("-")[-1]
        if not (key.startswith("KAFKA-") and ticket_num.isdigit() and len(ticket_num) >= 4):
            continue
        try:
            raw_issue = fetch_json(f"https://issues.apache.org/jira/rest/api/2/issue/{key}?fields={fields}")
            tickets_by_id[key] = parse_jira_ticket(raw_issue)
        except Exception:
            # Skip typos or deleted ticket keys cleanly
            continue

    # Step 3b: Paginate Jira search for more 2022-2024 KRaft / ZooKeeper / KIP tickets
    jql = (
        'project = KAFKA AND (text ~ "KRaft" OR text ~ "ZooKeeper" '
        'OR text ~ "KIP-500" OR text ~ "KIP-833" OR text ~ "KIP-405" OR text ~ "KIP-848") '
        'AND created >= "2022-01-01" AND created <= "2024-12-31" ORDER BY updated DESC'
    )
    start_at = 0
    while len(tickets_by_id) < max_tickets:
        params = urllib.parse.urlencode({
            "jql": jql,
            "startAt": start_at,
            "maxResults": min(40, max_tickets - len(tickets_by_id)),
            "fields": fields,
        })
        search_data = fetch_json(f"https://issues.apache.org/jira/rest/api/2/search?{params}")
        issues = search_data.get("issues", [])
        if not issues:
            break

        for raw_issue in issues:
            parsed = parse_jira_ticket(raw_issue)
            tickets_by_id.setdefault(parsed["ticket_id"], parsed)

        start_at += len(issues)
        if start_at >= search_data.get("total", 0):
            break

    tickets = list(tickets_by_id.values())
    tickets.sort(key=lambda item: item.get("created_at") or "")
    return tickets


# ---------------------------------------------------------------------------
# MAIN: Run all 3 steps and save JSON files into data/
# ---------------------------------------------------------------------------
def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("1/3 Collecting Apache Kafka dev@ discussions...")
    discussions = collect_dev_discussions(max_emails=100)
    save_json(DATA_DIR / "dev_discussions.json", discussions)
    print(f"Saved {len(discussions)} discussions to data/dev_discussions.json")

    print("2/3 Collecting Apache Kafka GitHub PRs and comments...")
    prs = collect_github_prs(max_prs=85, max_comment_fetches=15)
    save_json(DATA_DIR / "github_prs.json", prs)
    pr_comments_total = sum(len(p["review_comments"]) for p in prs)
    print(f"Saved {len(prs)} PRs ({pr_comments_total} review comments) to data/github_prs.json")

    # Gather all KAFKA-* ticket IDs mentioned in discussions and PRs
    linked_jira_ids = set()
    for d in discussions:
        linked_jira_ids.update(d["linked_jira"])
    for p in prs:
        linked_jira_ids.update(p["linked_jira"])

    print(f"3/3 Collecting Apache Jira tickets ({len(linked_jira_ids)} linked keys found)...")
    jira = collect_jira_tickets(sorted(linked_jira_ids), max_tickets=140)
    save_json(DATA_DIR / "jira_tickets.json", jira)
    jira_comments_total = sum(len(t["comments"]) for t in jira)
    print(f"Saved {len(jira)} Jira tickets ({jira_comments_total} comments) to data/jira_tickets.json")

    # Save a quick summary showing counts and cross-source overlaps
    jira_id_set = {t["ticket_id"] for t in jira}
    pr_jira_set = {jid for p in prs for jid in p["linked_jira"]}
    overlap = sorted(jira_id_set & pr_jira_set)

    manifest = {
        "project": "Apache Kafka (2022-2024)",
        "collected_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "counts": {
            "dev_discussions": len(discussions),
            "github_prs": len(prs),
            "github_pr_comments": pr_comments_total,
            "jira_tickets": len(jira),
            "jira_comments": jira_comments_total,
            "total_records": len(discussions) + len(prs) + len(jira),
            "direct_jira_pr_overlap_count": len(overlap),
        },
        "sample_overlap_jira_ids": overlap[:15],
    }
    save_json(DATA_DIR / "manifest.json", manifest)
    print("Done! Summary:", json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    main()
