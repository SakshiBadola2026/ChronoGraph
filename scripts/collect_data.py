"""Beginner-friendly script to collect clean 2023-2025 Python 3.13 & 3.14 engineering data.

What this script downloads (all real public data, no mock data):
1. Python Core Discourse forum (discuss.python.org) threads on PEP 703 & PEP 744
2. GitHub python/cpython Pull Requests and review comments
3. GitHub python/cpython Issues (free-threading, GIL, JIT, C-API compatibility)

All records are strictly filtered to 2023-2025 and checked for on-topic relevance,
with GitHub PR/Issue markdown templates cleaned so cards stay readable.

How to run:
    python scripts/collect_data.py
"""

import html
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

RELEVANCE_TERMS = (
    "pep 703",
    "pep-703",
    "pep 744",
    "pep-744",
    "pep 779",
    "pep-779",
    "pep 684",
    "pep-684",
    "pep 734",
    "pep-734",
    "free-thread",
    "free thread",
    "nogil",
    "no-gil",
    "py_gil_disabled",
    "--disable-gil",
    "global interpreter lock",
    "copy-and-patch",
    "jit",
    "subinterpreter",
)


def fetch_json(url, extra_headers=None, timeout=35):
    """Download a JSON URL and retry up to 3 times if the server is slow."""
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
        except Exception as error:
            if attempt == 2:
                raise RuntimeError(f"Could not fetch {url}: {error}")
            time.sleep(2)


def save_json(file_path, data):
    """Write a Python list or dict cleanly to a .json file."""
    file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def shorten_text(text, max_length=2400):
    """Trim very long descriptions or comments so files stay fast to load."""
    clean = (text or "").strip()
    if len(clean) > max_length:
        return clean[:max_length].rstrip() + "\n...[truncated]"
    return clean


def strip_html(raw_html):
    """Convert Discourse HTML post bodies into readable plain text."""
    text = re.sub(r"<aside\b[^>]*>.*?</aside>", " ", raw_html or "", flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</(p|li|blockquote|h\d|div|pre)>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    cleaned = "\n".join(line for line in lines if line)
    return shorten_text(cleaned, max_length=2400)


def clean_markdown_body(raw_text):
    """Remove HTML comments, template checkboxes, and boilerplate headings from GitHub posts."""
    text = re.sub(r"<!--.*?-->", " ", raw_text or "", flags=re.DOTALL)
    cleaned_lines = []
    skip_headings = {
        "# bug report",
        "# feature or enhancement",
        "### bug description:",
        "### proposal:",
        "* issue:",
    }
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.lower() in skip_headings:
            continue
        if re.match(r"^[-*]\s*\[[ xX]\]", s):
            continue
        if s.startswith("<!--"):
            continue
        cleaned_lines.append(re.sub(r"\s+", " ", s))
    return shorten_text("\n".join(cleaned_lines), max_length=2200)


def is_in_2023_2025(timestamp_str):
    """Keep only records dated between 2023 and 2025 inclusive."""
    if not timestamp_str or len(timestamp_str) < 4:
        return False
    return timestamp_str[:4] in {"2023", "2024", "2025"}


def is_on_topic(title, body):
    """Verify the record genuinely discusses GIL, free-threading, JIT, or subinterpreters."""
    combined = f"{title} {body}".lower()
    if any(noise in combined for noise in ("source_date_epoch", "sslcertverificationerror", "eof occurred in violation")):
        return False
    return any(term in combined for term in RELEVANCE_TERMS)


def find_links(text):
    """Find PEP references (PEP-703) and GitHub issue/PR refs (issue_12345)."""
    pep_nums = re.findall(r"\bPEP[\s_-]*0*(\d+)\b", text or "", flags=re.IGNORECASE)
    issue_nums = re.findall(r"(?:\bgh-|#)(\d{5,6})\b", text or "", flags=re.IGNORECASE)
    unique_peps = sorted({f"PEP-{int(num)}" for num in pep_nums})
    unique_refs = sorted({f"issue_{num}" for num in issue_nums})
    return unique_peps, unique_refs


# ---------------------------------------------------------------------------
# STEP 1: Collect Python Forum Discussions (discuss.python.org)
# ---------------------------------------------------------------------------
def collect_forum_discussions(max_posts=70, posts_per_topic=4):
    """Fetch 2023-2025 threads & key replies from discuss.python.org."""
    search_queries = [
        "PEP 703 free-threading",
        "PEP 744 JIT compiler",
        "PEP 779 free-threaded",
        "free-threaded GIL 3.13 3.14",
        "subinterpreters PEP 684 PEP 734",
    ]

    found_topics = {}
    for query in search_queries:
        url = "https://discuss.python.org/search.json?q=" + urllib.parse.quote(query)
        try:
            data = fetch_json(url)
        except Exception as error:
            print(f"  Skipping forum search '{query}': {error}")
            continue
        for topic in data.get("topics", []):
            tid = topic.get("id")
            created_at = topic.get("created_at") or ""
            if tid and tid not in found_topics and is_in_2023_2025(created_at):
                found_topics[tid] = topic
        time.sleep(0.35)

    topics_list = list(found_topics.values())
    topics_list.sort(key=lambda t: t.get("posts_count", 0), reverse=True)

    results = []
    seen_ids = set()

    for topic in topics_list[:26]:
        if len(results) >= max_posts:
            break
        tid = topic["id"]
        slug = topic.get("slug") or "topic"
        title = (topic.get("title") or f"Topic {tid}").strip()

        try:
            detail = fetch_json(f"https://discuss.python.org/t/{tid}.json")
        except Exception as error:
            print(f"  Skipping topic {tid}: {error}")
            continue
        time.sleep(0.35)

        posts = detail.get("post_stream", {}).get("posts", [])
        picked = 0
        for post in posts:
            if picked >= posts_per_topic or len(results) >= max_posts:
                break
            ts = post.get("created_at") or topic.get("created_at") or ""
            if not is_in_2023_2025(ts):
                continue
            post_num = post.get("post_number") or 1
            msg_id = f"forum_{tid}_p{post_num}"
            if msg_id in seen_ids:
                continue

            body_clean = strip_html(post.get("cooked") or "")
            if len(body_clean) < 50 or not is_on_topic(title, body_clean):
                continue

            seen_ids.add(msg_id)
            picked += 1
            author = (post.get("name") or post.get("username") or "Unknown").strip()
            subject = title if post_num == 1 else f"Re: {title}"
            peps, refs = find_links(title + "\n" + body_clean)

            results.append({
                "msg_id": msg_id,
                "source_platform": "python_discourse",
                "channel": "discuss.python.org",
                "thread_id": title,
                "author": author,
                "timestamp": ts,
                "subject": subject,
                "text": body_clean,
                "linked_peps": peps,
                "linked_refs": refs,
                "url": f"https://discuss.python.org/t/{slug}/{tid}/{post_num}",
            })

    results.sort(key=lambda item: item["timestamp"])
    return results


# ---------------------------------------------------------------------------
# STEP 2: Collect GitHub Pull Requests & Review Comments (python/cpython)
# ---------------------------------------------------------------------------
def get_github_headers():
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_github_comments(repo, item_number, gh_headers, core_left):
    """Fetch up to 8 human comments on a GitHub PR or Issue."""
    if core_left <= 4:
        return [], core_left

    url = f"https://api.github.com/repos/{repo}/issues/{item_number}/comments?per_page=8"
    comments_out = []
    try:
        raw_comments = fetch_json(url, extra_headers=gh_headers)
        core_left -= 1
        for c in raw_comments:
            c_author = (c.get("user") or {}).get("login") or ""
            if any(bot in c_author.lower() for bot in ("bot", "bedevere", "miss-islington", "github-actions")):
                continue
            c_body = clean_markdown_body(c.get("body"))
            if c_body:
                comments_out.append({
                    "author": c_author,
                    "timestamp": c.get("created_at"),
                    "body": c_body[:1000],
                })
    except Exception as error:
        print(f"  Could not load comments for #{item_number}: {error}")

    return comments_out, core_left


def collect_github_prs(max_prs=60, max_comment_fetches=12):
    """Fetch 2023-2025 python/cpython PRs for free-threading, PEP 703, and JIT."""
    gh_headers = get_github_headers()
    rate_info = fetch_json("https://api.github.com/rate_limit", extra_headers=gh_headers)
    core_left = rate_info["resources"]["core"]["remaining"]
    print(f"  GitHub API calls remaining this hour: {core_left}")

    search_queries = [
        'repo:python/cpython is:pr created:2023-06-01..2025-12-31 ("PEP 703" OR "Py_GIL_DISABLED" OR "free-threading" OR "free-threaded")',
        'repo:python/cpython is:pr created:2023-06-01..2025-12-31 ("PEP 744" OR "copy-and-patch" OR "JIT compiler" OR "experimental JIT")',
        'repo:python/cpython is:pr created:2023-06-01..2025-12-31 ("PEP 684" OR "PEP 734" OR "subinterpreters" OR "--disable-gil")',
    ]

    found_prs = {}
    for query in search_queries:
        url = (
            "https://api.github.com/search/issues?q="
            + urllib.parse.quote(query)
            + "&sort=comments&order=desc&per_page=25"
        )
        data = fetch_json(url, extra_headers=gh_headers)
        for item in data.get("items", []):
            title = item.get("title") or ""
            body = clean_markdown_body(item.get("body"))
            if is_in_2023_2025(item.get("created_at")) and is_on_topic(title, body):
                found_prs[item["number"]] = item

    pr_list = sorted(found_prs.values(), key=lambda p: p.get("comments", 0), reverse=True)[:max_prs]

    prs_out = []
    enriched_count = 0

    for item in pr_list:
        pr_num = item["number"]
        title = item.get("title") or ""
        description = clean_markdown_body(item.get("body"))
        review_comments = []
        status = item.get("state") or "open"
        merged_at = item.get("closed_at")

        if enriched_count < max_comment_fetches and core_left > 6 and item.get("comments", 0) > 0:
            enriched_count += 1
            try:
                pr_detail = fetch_json(
                    f"https://api.github.com/repos/python/cpython/pulls/{pr_num}",
                    extra_headers=gh_headers,
                )
                core_left -= 1
                if pr_detail.get("merged_at"):
                    status = "merged"
                    merged_at = pr_detail["merged_at"]
            except Exception:
                pass
            review_comments, core_left = fetch_github_comments(
                "python/cpython", pr_num, gh_headers, core_left
            )

        all_text = title + "\n" + description + "\n" + "\n".join(c["body"] for c in review_comments)
        peps, refs = find_links(all_text)

        prs_out.append({
            "pr_id": f"pr_{pr_num}",
            "pr_number": pr_num,
            "repo": "python/cpython",
            "author": (item.get("user") or {}).get("login") or "Unknown",
            "timestamp": item.get("created_at"),
            "merged_at": merged_at,
            "status": status,
            "title": title,
            "description": description,
            "linked_peps": peps,
            "linked_refs": refs,
            "review_comments": review_comments,
            "url": item.get("html_url"),
        })

    prs_out.sort(key=lambda item: item.get("timestamp") or "")
    return prs_out, core_left


# ---------------------------------------------------------------------------
# STEP 3: Collect GitHub Issues (python/cpython feature & bug tracker)
# ---------------------------------------------------------------------------
def collect_github_issues(core_left, max_issues=55, max_comment_fetches=10):
    """Fetch 2023-2025 python/cpython Issues tracking free-threading, GIL, and JIT."""
    gh_headers = get_github_headers()

    search_queries = [
        'repo:python/cpython is:issue created:2023-06-01..2025-12-31 ("PEP 703" OR "Py_GIL_DISABLED" OR "free-threaded" OR "free-threading")',
        'repo:python/cpython is:issue created:2023-06-01..2025-12-31 ("PEP 744" OR "copy-and-patch" OR "experimental JIT")',
        'repo:python/cpython is:issue created:2023-06-01..2025-12-31 ("--disable-gil" OR "thread-safe" OR "PEP 684" OR "PEP 734")',
    ]

    found_issues = {}
    for query in search_queries:
        url = (
            "https://api.github.com/search/issues?q="
            + urllib.parse.quote(query)
            + "&sort=comments&order=desc&per_page=25"
        )
        data = fetch_json(url, extra_headers=gh_headers)
        for item in data.get("items", []):
            title = item.get("title") or ""
            body = clean_markdown_body(item.get("body"))
            if is_in_2023_2025(item.get("created_at")) and is_on_topic(title, body):
                found_issues[item["number"]] = item

    issue_list = sorted(found_issues.values(), key=lambda p: p.get("comments", 0), reverse=True)[:max_issues]

    issues_out = []
    enriched_count = 0

    for item in issue_list:
        num = item["number"]
        title = item.get("title") or ""
        description = clean_markdown_body(item.get("body"))
        comments = []

        if enriched_count < max_comment_fetches and core_left > 4 and item.get("comments", 0) > 0:
            enriched_count += 1
            comments, core_left = fetch_github_comments(
                "python/cpython", num, gh_headers, core_left
            )

        all_text = title + "\n" + description + "\n" + "\n".join(c["body"] for c in comments)
        peps, refs = find_links(all_text)
        labels = [lbl.get("name") for lbl in (item.get("labels") or []) if lbl.get("name")]

        issues_out.append({
            "issue_id": f"issue_{num}",
            "issue_number": num,
            "repo": "python/cpython",
            "title": title,
            "author": (item.get("user") or {}).get("login") or "Unknown",
            "status": item.get("state") or "open",
            "labels": labels,
            "created_at": item.get("created_at"),
            "closed_at": item.get("closed_at"),
            "linked_peps": peps,
            "linked_refs": refs,
            "description": description,
            "comments": comments,
            "url": item.get("html_url"),
        })

    issues_out.sort(key=lambda item: item.get("created_at") or "")
    return issues_out


# ---------------------------------------------------------------------------
# MAIN: Run all 3 steps and save JSON files into data/
# ---------------------------------------------------------------------------
def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("1/3 Collecting Python Core Discourse discussions (2023-2025)...")
    discussions = collect_forum_discussions(max_posts=70, posts_per_topic=4)
    save_json(DATA_DIR / "dev_discussions.json", discussions)
    print(f"Saved {len(discussions)} discussions to data/dev_discussions.json")

    print("2/3 Collecting python/cpython GitHub PRs and comments...")
    prs, core_left = collect_github_prs(max_prs=60, max_comment_fetches=12)
    save_json(DATA_DIR / "github_prs.json", prs)
    pr_comments_total = sum(len(p["review_comments"]) for p in prs)
    print(f"Saved {len(prs)} PRs ({pr_comments_total} review comments) to data/github_prs.json")

    print("3/3 Collecting python/cpython GitHub Issues and comments...")
    issues = collect_github_issues(core_left, max_issues=55, max_comment_fetches=10)
    save_json(DATA_DIR / "github_issues.json", issues)
    issue_comments_total = sum(len(i["comments"]) for i in issues)
    print(f"Saved {len(issues)} issues ({issue_comments_total} comments) to data/github_issues.json")

    # Find shared PEPs across forum discussions, PRs, and Issues
    disc_peps = {p for d in discussions for p in d["linked_peps"]}
    pr_peps = {p for pr in prs for p in pr["linked_peps"]}
    issue_peps = {p for iss in issues for p in iss["linked_peps"]}
    shared_peps = sorted((disc_peps & pr_peps) | (pr_peps & issue_peps) | (disc_peps & issue_peps))

    manifest = {
        "project": "Python 3.13 & 3.14 Free-Threading & JIT Evolution (2023-2025)",
        "collected_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": {
            "dev_discussions": "https://discuss.python.org (Python Core PEPs & Ideas)",
            "github_prs": "https://api.github.com/repos/python/cpython (PRs)",
            "github_issues": "https://api.github.com/repos/python/cpython (Issues)",
        },
        "counts": {
            "dev_discussions": len(discussions),
            "github_prs": len(prs),
            "github_pr_comments": pr_comments_total,
            "github_issues": len(issues),
            "github_issue_comments": issue_comments_total,
            "total_records": len(discussions) + len(prs) + len(issues),
            "shared_pep_overlap_count": len(shared_peps),
        },
        "sample_shared_peps": shared_peps[:15],
        "example_forensic_questions": [
            "Why did Python decide to make the GIL optional in PEP 703 (free-threaded Python 3.13/3.14)?",
            "Who drove PEP 703 free-threading and PEP 744 JIT compiler changes in CPython?",
            "What concerns were raised about free-threaded Python, C extensions, and thread race conditions?",
        ],
    }
    save_json(DATA_DIR / "manifest.json", manifest)
    print("Done! Summary:", json.dumps(manifest["counts"], indent=2))


if __name__ == "__main__":
    main()
