import contextlib
import io
import json
import unittest
from pathlib import Path

from quotetrace import check, normalize, process, unique_object


class TestQuotes(unittest.TestCase):
    def test_examples(self):
        files = sorted(Path(__file__).with_name("cases").glob("*.jsonl"))
        self.assertTrue(files)
        for path in files:
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertTrue(lines, f"{path.name} needs at least one example")
            for number, line in enumerate(lines, 1):
                with self.subTest(file=path.name, line=number):
                    record = json.loads(line, object_pairs_hook=unique_object)
                    self.assertIsInstance(record, dict, "Use one JSON object per line")
                    self.assertIn("expected", record, 'Add an "expected" status')
                    self.assertEqual(check(record)["status"], record["expected"])

    def test_other_passages(self):
        result = check(
            {
                "quote": "abc",
                "cite": "a",
                "sources": {"a": "xyz", "b": "abc", "c": "abc"},
            }
        )
        self.assertEqual(result, {"status": "wrong_source", "matches": ["b", "c"]})

    def test_cite_with_surrounding_spaces(self):
        result = check(
            {
                "quote": "hello world",
                "cite": " s1 ",
                "sources": {"s1": "say hello world now"},
            }
        )
        self.assertEqual(result, {"status": "matched", "matches": ["s1"]})

    def test_empty_quote(self):
        with self.assertRaises(ValueError):
            check({"quote": " ", "cite": "a", "sources": {"a": "xyz"}})

    def test_duplicate_source_id(self):
        with self.assertRaisesRegex(ValueError, "duplicate key"):
            json.loads(
                '{"sources":{"x":"first","x":"second"}}',
                object_pairs_hook=unique_object,
            )

    def test_invalid_source_id(self):
        with self.assertRaises(ValueError):
            check({"quote": "text", "cite": "x", "sources": {1: "text"}})

    def test_normalize_combining_accent_matches_precomposed(self):
        # "cafe" + combining acute (U+0301) in the quote must match the
        # precomposed e-acute (U+00E9) in the source after NFC normalization.
        combining = "cafe\u0301"
        precomposed_source = "The caf\u00e9 opens at nine."
        self.assertEqual(normalize(combining), "caf\u00e9")
        self.assertEqual(
            check(
                {
                    "quote": combining,
                    "cite": "a",
                    "sources": {"a": precomposed_source},
                }
            ),
            {"status": "matched", "matches": ["a"]},
        )
        # A changed accent still does not match: e-grave (U+00E8) in the
        # quote against e-acute in the source, and no accent at all.
        self.assertEqual(
            check(
                {
                    "quote": "caf\u00e8",
                    "cite": "a",
                    "sources": {"a": precomposed_source},
                }
            ),
            {"status": "missing", "matches": []},
        )
        self.assertEqual(
            check(
                {
                    "quote": "cafe",
                    "cite": "a",
                    "sources": {"a": precomposed_source},
                }
            ),
            {"status": "missing", "matches": []},
        )

    def test_normalize_nonbreaking_space_matches_space(self):
        self.assertEqual(normalize("first\u00a0second"), "first second")
        self.assertEqual(
            check(
                {
                    "quote": "first\u00a0second",
                    "cite": "a",
                    "sources": {"a": "The first second wins."},
                }
            ),
            {"status": "matched", "matches": ["a"]},
        )

    def test_normalize_quote_split_across_line_break(self):
        self.assertEqual(
            check(
                {
                    "quote": "split across a line break",
                    "cite": "a",
                    "sources": {"a": "A quote split across\na line break here."},
                }
            ),
            {"status": "matched", "matches": ["a"]},
        )

    def test_ignore_case_is_opt_in(self):
        record = {
            "quote": "the train leaves at eight",
            "cite": "a",
            "sources": {"a": "The Train Leaves At Eight."},
        }
        # Default behaviour is unchanged: exact, case-sensitive matching.
        self.assertEqual(check(record), {"status": "missing", "matches": []})
        self.assertEqual(
            check(record, ignore_case=True),
            {"status": "matched", "matches": ["a"]},
        )
        # Word boundaries still apply after casefolding.
        self.assertEqual(
            check(
                {
                    "quote": "PAID",
                    "cite": "a",
                    "sources": {"a": "unpaid and paid"},
                },
                ignore_case=True,
            ),
            {"status": "matched", "matches": ["a"]},
        )

    def test_ignore_case_through_process(self):
        line = json.dumps(
            {
                "quote": "hello world",
                "cite": "a",
                "sources": {"a": "Say HELLO WORLD now."},
            }
        )
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = process(io.StringIO(line + "\n"), ignore_case=True)
        self.assertEqual(code, 0)
        self.assertEqual(
            json.loads(out.getvalue()), {"line": 1, "status": "matched", "matches": ["a"]}
        )

    def test_literal_regex_characters(self):
        self.assertEqual(
            check({"quote": "C++", "cite": "a", "sources": {"a": "Written in C++."}}),
            {"status": "matched", "matches": ["a"]},
        )
        self.assertEqual(
            check({"quote": "a.b", "cite": "a", "sources": {"a": "See a.b."}}),
            {"status": "matched", "matches": ["a"]},
        )
        self.assertEqual(
            check({"quote": "a.b", "cite": "a", "sources": {"a": "See axb."}}),
            {"status": "missing", "matches": []},
        )
