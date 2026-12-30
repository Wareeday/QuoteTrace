"""Check direct quotes against the passages they cite."""

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import TextIO


def normalize(text: str, *, ignore_case: bool = False) -> str:
    normalized = " ".join(unicodedata.normalize("NFC", text).split())
    return normalized.casefold() if ignore_case else normalized


def quote_pattern(quote: str) -> re.Pattern[str]:
    # Don't accept "5 days" inside "15 days", or "paid" inside "unpaid".
    left = r"(?<!\w)" if re.match(r"\w", quote[0]) else ""
    right = r"(?!\w)" if re.match(r"\w", quote[-1]) else ""
    if quote[0].isdecimal():
        left += r"(?<!\d[.,])"
    if quote[-1].isdecimal():
        right += r"(?![.,]\d)"
    return re.compile(left + re.escape(quote) + right)


def check(record: dict, *, ignore_case: bool = False) -> dict:
    """Return citation status and all matching source IDs in input order."""
    if not isinstance(record, dict):
        raise TypeError("expected an object")
    passages = record.get("sources")
    if not isinstance(passages, dict) or not all(
        isinstance(key, str) and key.strip() and isinstance(value, str)
        for key, value in passages.items()
    ):
        raise ValueError("sources must map source IDs to text")
    for key in ("quote", "cite"):
        if not isinstance(record.get(key), str) or not record[key].strip():
            raise ValueError(f"expected nonempty {key}")
    pattern = quote_pattern(normalize(record["quote"], ignore_case=ignore_case))
    cited = record["cite"].strip()
    matches = [
        key
        for key, text in passages.items()
        if pattern.search(normalize(text, ignore_case=ignore_case))
    ]
    if cited not in passages:
        status = "unknown_source"
    elif cited in matches:
        status = "matched"
    elif matches:
        status = "wrong_source"
    else:
        status = "missing"
    return {"status": status, "matches": matches}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def process(stream: TextIO, *, ignore_case: bool = False, summary: bool = False) -> int:
    counts = dict.fromkeys(("matched", "wrong_source", "missing", "unknown_source"), 0)
    code = 0
    has_records = False
    for line, raw in enumerate(stream, 1):
        if not raw.strip():
            continue
        has_records = True
        try:
            record = json.loads(raw, object_pairs_hook=unique_object)
            result = check(record, ignore_case=ignore_case)
        except (ValueError, TypeError) as error:
            print(f"line {line}: {error}", file=sys.stderr)
            code = 2
            continue
        print(json.dumps({"line": line, **result}))
        counts[result["status"]] += 1
        if result["status"] != "matched":
            code = max(code, 1)
    if summary:
        print(" ".join(f"{key}={value}" for key, value in counts.items()), file=sys.stderr)
    if not has_records:
        print("expected at least one record", file=sys.stderr)
        return 2
    return code


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 JSON Lines file or - for stdin")
    parser.add_argument(
        "--ignore-case",
        action="store_true",
        help=(
            "match case-insensitively by casefolding quotes and passages "
            "(default: exact, case-sensitive)"
        ),
    )
    parser.add_argument(
        "--summary", action="store_true", help="print status counts to stderr"
    )
    args = parser.parse_args()
    try:
        if args.input == "-":
            sys.stdin.reconfigure(encoding="utf-8-sig")
            return process(sys.stdin, ignore_case=args.ignore_case, summary=args.summary)
        with Path(args.input).open(encoding="utf-8-sig") as stream:
            return process(stream, ignore_case=args.ignore_case, summary=args.summary)
    except (OSError, UnicodeError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
