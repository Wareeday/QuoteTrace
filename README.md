# QuoteTrace

Find quotes attributed to the wrong document. QuoteTrace searches the supplied passages and lists every source that contains the excerpt.
Check quotes in any language against passages in the same language. QuoteTrace matches text literally and does not translate it.

[Add one example from GitHub](CONTRIBUTING.md). No Python installation needed.

![Changing the cited source from Shipping to Returns corrects the citation](demo.gif)

## Try it

[Download the standalone checker](https://github.com/Wareeday/QuoteTrace/releases/latest/download/index.html) and open it in your browser. No setup required.

## Source and command line

[Download the project](https://github.com/Wareeday/QuoteTrace/archive/refs/heads/main.zip), unzip it and open **index.html** in a modern browser. Change Shipping to Returns, then try your own passages and export a JSONL record. The page runs offline.

For batch checks with Python 3.10+, run these commands in the extracted folder.

    python -m pip install .
    quotetrace cases/refunds.jsonl

You can also run the script directly with Python.

    python quotetrace.py cases/refunds.jsonl

The second example cites shipping for “30 days”. The checker finds that phrase in returns.

    {"line": 2, "status": "wrong_source", "matches": ["returns"]}

The demo deliberately exits with code 1. To check your own results, save one JSON object per line in results.jsonl and run `python quotetrace.py results.jsonl`. Use `-` to read stdin.

    {"quote":"30 days","cite":"shipping","sources":{"returns":"Returns accepted within 30 days.","shipping":"Delivery in 5 days."}}

Export the direct quote, cited passage ID and all retrieved passages from your app. Keep source IDs unique within each row. Use synthetic text in public issues.

Add `--summary` to print status counts to stderr while keeping JSON Lines on
stdout. Invalid rows have no status and are excluded from the counts.

### JSON Lines input

Each nonblank line must be a JSON object. All three fields are required.
The examples below change one part of the record above. The CLI prefixes
each error with the physical line number, such as `line 1:`.

| Field | Type and rule | Invalid example | Error on stderr |
| --- | --- | --- | --- |
| Entire record | Object | `[]` | `expected an object` |
| `quote` | String with some non-whitespace text | `"quote":"  "` | `expected nonempty quote` |
| `cite` | Nonblank source ID string | `"cite":42` | `expected nonempty cite` |
| `sources` | Object | `"sources":[]` | `sources must map source IDs to text` |
| Source ID | Nonblank string | `"sources":{" ":"text"}` | `sources must map source IDs to text` |
| Passage | String, possibly empty | `"sources":{"a":null}` | `sources must map source IDs to text` |
| Keys in any object | Unique within that object | `"sources":{"a":"x","a":"y"}` | `duplicate key 'a'` |

An empty `sources` object is valid. A nonblank `cite` absent from `sources`
produces `unknown_source`. Invalid records produce no stdout row, and the
checker continues with the next line.

### Results

| Status | Meaning |
| --- | --- |
| matched | The cited passage contains the quote |
| wrong_source | Only other passages contain it |
| missing | No passage contains it |
| unknown_source | The cited ID is absent, regardless of other matches |

Exit codes for CI are 0 for all matched, 1 for citation failures, and 2 for invalid or empty input. Output lists every matching passage ID.

Matching is case-sensitive after Unicode NFC normalization and whitespace folding by default, so exact quote checking stays the default. Pass `--ignore-case` (for example `python quotetrace.py --ignore-case results.jsonl`) to casefold both the quote and the passage before matching; without the flag a differently-cased quote still reports `missing`. A word character at either end requires a word boundary. Numbers separated by a dot or comma are treated as a unit. Duplicate JSON keys are rejected. Punctuation, and scripts without spaces can yield misleading matches or misses. This checks literal excerpts only. A quote can appear in a passage that contradicts the surrounding claim.

[Add a test case](CONTRIBUTING.md) · [MIT license](LICENSE)

## Use in a retrieval pipeline

Use the same source IDs in your citations and passages.

```python
from quotetrace import check

result = check({
    "quote": "30 days",
    "cite": "shipping",
    "sources": {"shipping": "Delivery in 5 days.", "returns": "Returns within 30 days."},
})
assert result == {"status": "wrong_source", "matches": ["returns"]}
```

For LangChain documents use `{str(i): doc.page_content for i, doc in enumerate(docs)}`.
For LlamaIndex source nodes use `{str(i): node.get_content() for i, node in enumerate(response.source_nodes)}`. Both examples use zero-based IDs.

## Use in GitHub Actions

Save this invented, passing row as `quotes.jsonl` in the repository root.
Replace it with your own export when the check is ready.

```jsonl
{"quote":"within 14 days","cite":"returns","sources":{"returns":"Return the sample item within 14 days."}}
```

Save this workflow as `.github/workflows/quotes.yml`:

```yaml
name: Check quotes
on: [pull_request]
permissions:
  contents: read
jobs:
  quotes:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v5
      - uses: actions/setup-python@v6
        with:
          python-version: '3.12'
      - name: Check citations
        run: python quotetrace.py quotes.jsonl > quote-report.jsonl
      - name: Save citation report
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: quote-report
          path: quote-report.jsonl
```

Run this workflow in a checkout that includes `quotetrace.py`. The check
fails on exit 1 (citation failures) or exit 2 (invalid or empty input).
The upload step still runs after a failed check, so you can download the
JSONL report from the workflow run. Malformed-input diagnostics are in
the check step's log.

## Join in

[Report a problem](https://github.com/Wareeday/QuoteTrace/issues/new/choose) with invented data or [pick a first issue](https://github.com/Wareeday/QuoteTrace/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22). See [the task list](START_HERE.md). GitHub runs the tests on your PR.
