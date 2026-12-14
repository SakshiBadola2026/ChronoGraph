# ChronoGraph

ChronoGraph collects public Apache Kafka engineering history from three sources:

- The `dev@kafka.apache.org` mailing list
- Pull requests in `apache/kafka`
- Apache Jira issues in the `KAFKA` project

The collector writes normalized JSON files to `data/` and a summary manifest with record counts and cross-source links.

## Requirements

- Python 3.10 or newer
- Internet access to the Apache mailing list, GitHub, and Apache Jira APIs

The collector uses only Python's standard library. GitHub access works without a token at the unauthenticated API limit. Setting `GITHUB_TOKEN` raises the available GitHub API limit; keep the token in your environment and never commit it.

## Collect data

From the repository root:

```powershell
python scripts/collect_data.py
```

The script writes `dev_discussions.json`, `github_prs.json`, `jira_tickets.json`, and `manifest.json` under `data/`. Collection can take time because it calls several public APIs. Some individual records may be skipped when a source is temporarily unavailable or a linked issue no longer exists.

## Validate the saved data

Validation is offline and does not modify files:

```powershell
python scripts/validate_data.py
```

Pass a different data directory with `--data-dir` if needed:

```powershell
python scripts/validate_data.py --data-dir .\data
```

The validator checks that each file parses, required fields exist, record identifiers are unique, and manifest counts match the data files.

## Data and source notes

The JSON files contain public project discussions and issue metadata. They retain links and timestamps back to their source records. Descriptions and comments are length-limited by the collector; mailing-list quoted replies and automated messages are filtered. The checked-in snapshot is a point-in-time sample and is not refreshed by running validation.
