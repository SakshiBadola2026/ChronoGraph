"""Check the shape and internal consistency of a saved ChronoGraph snapshot."""

import argparse
import json
import sys
from pathlib import Path


FILES = {
    "dev_discussions": ("dev_discussions.json", "msg_id", ("author", "timestamp", "subject", "text", "url")),
    "github_prs": ("github_prs.json", "pr_id", ("pr_number", "author", "timestamp", "title", "url")),
    "github_issues": ("github_issues.json", "issue_id", ("issue_number", "author", "created_at", "title", "url")),
}


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"{path.name}: {error}") from error


def validate_snapshot(data_dir):
    errors = []
    records_by_source = {}

    for source, (filename, id_field, required_fields) in FILES.items():
        path = data_dir / filename
        try:
            records = load_json(path)
        except ValueError as error:
            errors.append(str(error))
            continue

        if not isinstance(records, list):
            errors.append(f"{filename}: expected a JSON array")
            continue

        seen_ids = set()
        for index, record in enumerate(records):
            location = f"{filename}[{index}]"
            if not isinstance(record, dict):
                errors.append(f"{location}: expected an object")
                continue
            missing = [field for field in required_fields if not record.get(field)]
            if missing:
                errors.append(f"{location}: missing required fields: {', '.join(missing)}")
            record_id = record.get(id_field)
            if not record_id:
                errors.append(f"{location}: missing identifier '{id_field}'")
            elif record_id in seen_ids:
                errors.append(f"{location}: duplicate {id_field} '{record_id}'")
            else:
                seen_ids.add(record_id)

        records_by_source[source] = records

    manifest_path = data_dir / "manifest.json"
    try:
        manifest = load_json(manifest_path)
    except ValueError as error:
        errors.append(str(error))
        manifest = None

    if manifest is not None:
        if not isinstance(manifest, dict):
            errors.append("manifest.json: expected a JSON object")
        else:
            counts = manifest.get("counts")
            if not isinstance(counts, dict):
                errors.append("manifest.json: missing counts object")
            else:
                for source, records in records_by_source.items():
                    expected = counts.get(source)
                    if expected != len(records):
                        errors.append(
                            f"manifest.json: counts.{source} is {expected!r}, but {len(records)} records were loaded"
                        )
                if all(source in records_by_source for source in FILES):
                    expected_total = sum(len(records_by_source[source]) for source in FILES)
                    if counts.get("total_records") != expected_total:
                        errors.append(
                            f"manifest.json: counts.total_records is {counts.get('total_records')!r}, "
                            f"but {expected_total} records were loaded"
                        )

    return errors, {source: len(records) for source, records in records_by_source.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data",
        help="directory containing the JSON snapshot (default: repository data/)",
    )
    args = parser.parse_args()

    errors, counts = validate_snapshot(args.data_dir)
    for source, count in counts.items():
        print(f"{source}: {count} records")
    if errors:
        print(f"Validation found {len(errors)} issue(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print("Snapshot is valid.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
