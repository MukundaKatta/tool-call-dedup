"""Unit tests for tool_call_dedup.

Uses only the Python standard-library ``unittest`` framework so the suite
runs with::

    python3 -m unittest discover -s tests
"""

import os
import sys
import unittest

# The library uses a ``src/`` layout. When the package has not been installed
# (e.g. running ``python3 -m unittest discover -s tests`` straight from a
# checkout) ``tool_call_dedup`` is not importable, so put ``src/`` on the path.
_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if os.path.isdir(_SRC) and _SRC not in sys.path:
    sys.path.insert(0, _SRC)

from tool_call_dedup import CallDedup, CallRecord, DuplicateCall  # noqa: E402


# ---------------------------------------------------------------------------
# is_duplicate
# ---------------------------------------------------------------------------

class IsDuplicateTests(unittest.TestCase):
    def test_first_call_not_duplicate(self):
        d = CallDedup()
        self.assertFalse(d.is_duplicate("search", {"query": "cats"}))

    def test_second_same_call_is_duplicate(self):
        d = CallDedup()
        d.record("search", {"query": "cats"})
        self.assertTrue(d.is_duplicate("search", {"query": "cats"}))

    def test_different_input_not_duplicate(self):
        d = CallDedup()
        d.record("search", {"query": "cats"})
        self.assertFalse(d.is_duplicate("search", {"query": "dogs"}))

    def test_different_tool_not_duplicate(self):
        d = CallDedup()
        d.record("search", {"query": "cats"})
        self.assertFalse(d.is_duplicate("read_file", {"query": "cats"}))

    def test_input_key_order_insensitive(self):
        d = CallDedup()
        d.record("tool", {"b": 2, "a": 1})
        self.assertTrue(d.is_duplicate("tool", {"a": 1, "b": 2}))

    def test_string_input(self):
        d = CallDedup()
        d.record("tool", "hello")
        self.assertTrue(d.is_duplicate("tool", "hello"))
        self.assertFalse(d.is_duplicate("tool", "world"))

    def test_none_input(self):
        d = CallDedup()
        d.record("tool", None)
        self.assertTrue(d.is_duplicate("tool", None))

    def test_empty_dict_input(self):
        d = CallDedup()
        d.record("tool", {})
        self.assertTrue(d.is_duplicate("tool", {}))

    def test_nested_input(self):
        d = CallDedup()
        nested = {"filters": {"tags": ["a", "b"], "limit": 5}, "q": "x"}
        d.record("search", nested)
        # Same data, different key ordering at every level → still a duplicate.
        reordered = {"q": "x", "filters": {"limit": 5, "tags": ["a", "b"]}}
        self.assertTrue(d.is_duplicate("search", reordered))

    def test_non_json_serializable_input(self):
        # Objects that json cannot serialize fall back to str() and must not raise.
        d = CallDedup()
        obj = object()
        d.record("tool", obj)
        self.assertTrue(d.is_duplicate("tool", obj))

    def test_is_duplicate_does_not_record(self):
        d = CallDedup()
        d.is_duplicate("search", {"q": "x"})
        self.assertEqual(len(d), 0)


# ---------------------------------------------------------------------------
# record
# ---------------------------------------------------------------------------

class RecordTests(unittest.TestCase):
    def test_record_returns_call_record(self):
        d = CallDedup()
        r = d.record("search", {"q": "cats"})
        self.assertIsInstance(r, CallRecord)
        self.assertEqual(r.tool_name, "search")
        self.assertEqual(r.count, 1)

    def test_record_increments_count(self):
        d = CallDedup()
        d.record("search", {"q": "cats"})
        r = d.record("search", {"q": "cats"})
        self.assertEqual(r.count, 2)

    def test_record_different_tools(self):
        d = CallDedup()
        d.record("search", {"q": "cats"})
        d.record("read", {"q": "cats"})
        self.assertEqual(len(d), 2)

    def test_record_stores_input_repr(self):
        d = CallDedup()
        r = d.record("search", {"q": "cats"})
        self.assertIn("cats", r.input_repr)


# ---------------------------------------------------------------------------
# check_and_record
# ---------------------------------------------------------------------------

class CheckAndRecordTests(unittest.TestCase):
    def test_check_and_record_first_is_true(self):
        d = CallDedup()
        self.assertIs(d.check_and_record("tool", {"q": "test"}), True)

    def test_check_and_record_second_is_false(self):
        d = CallDedup()
        d.check_and_record("tool", {"q": "test"})
        self.assertIs(d.check_and_record("tool", {"q": "test"}), False)

    def test_check_and_record_records_first_call(self):
        d = CallDedup()
        d.check_and_record("tool", {"q": "test"})
        self.assertEqual(d.count("tool", {"q": "test"}), 1)

    def test_check_and_record_raise_mode(self):
        d = CallDedup(raise_on_duplicate=True)
        d.check_and_record("tool", {"q": "test"})
        with self.assertRaises(DuplicateCall) as ctx:
            d.check_and_record("tool", {"q": "test"})
        self.assertEqual(ctx.exception.tool_name, "tool")
        self.assertEqual(ctx.exception.call_count, 2)

    def test_check_and_record_raise_mode_first_call_ok(self):
        d = CallDedup(raise_on_duplicate=True)
        # First call must not raise.
        self.assertIs(d.check_and_record("tool", {"q": "test"}), True)

    def test_duplicate_call_exception_attrs(self):
        d = CallDedup(raise_on_duplicate=True)
        d.check_and_record("search", {"q": "cats"})
        with self.assertRaises(DuplicateCall) as ctx:
            d.check_and_record("search", {"q": "cats"})
        e = ctx.exception
        self.assertEqual(e.tool_name, "search")
        self.assertEqual(e.call_count, 2)
        self.assertIn("cats", e.input_repr)

    def test_duplicate_call_is_exception(self):
        self.assertTrue(issubclass(DuplicateCall, Exception))


# ---------------------------------------------------------------------------
# count
# ---------------------------------------------------------------------------

class CountTests(unittest.TestCase):
    def test_count_zero_unseen(self):
        d = CallDedup()
        self.assertEqual(d.count("tool", {"q": "test"}), 0)

    def test_count_after_record(self):
        d = CallDedup()
        d.record("tool", {"q": "test"})
        self.assertEqual(d.count("tool", {"q": "test"}), 1)

    def test_count_multiple(self):
        d = CallDedup()
        for _ in range(3):
            d.record("tool", {"q": "x"})
        self.assertEqual(d.count("tool", {"q": "x"}), 3)


# ---------------------------------------------------------------------------
# track_per_tool=False
# ---------------------------------------------------------------------------

class CrossToolTests(unittest.TestCase):
    def test_cross_tool_dedup(self):
        d = CallDedup(track_per_tool=False)
        d.record("search", {"q": "cats"})
        # Same input, different tool → counts as a duplicate.
        self.assertTrue(d.is_duplicate("read_file", {"q": "cats"}))

    def test_cross_tool_different_input_not_dup(self):
        d = CallDedup(track_per_tool=False)
        d.record("search", {"q": "cats"})
        self.assertFalse(d.is_duplicate("read_file", {"q": "dogs"}))

    def test_default_is_per_tool(self):
        d = CallDedup()
        d.record("search", {"q": "cats"})
        self.assertFalse(d.is_duplicate("read_file", {"q": "cats"}))


# ---------------------------------------------------------------------------
# Inspection
# ---------------------------------------------------------------------------

class InspectionTests(unittest.TestCase):
    def test_seen_calls(self):
        d = CallDedup()
        d.record("search", {"q": "a"})
        d.record("read", {"f": "b"})
        self.assertEqual(len(d.seen_calls()), 2)

    def test_seen_calls_filter(self):
        d = CallDedup()
        d.record("search", {"q": "a"})
        d.record("read", {"f": "b"})
        self.assertEqual(len(d.seen_calls("search")), 1)

    def test_seen_calls_returns_records(self):
        d = CallDedup()
        d.record("search", {"q": "a"})
        records = d.seen_calls()
        self.assertTrue(all(isinstance(r, CallRecord) for r in records))

    def test_unique_call_count(self):
        d = CallDedup()
        d.record("tool", {"q": "a"})
        d.record("tool", {"q": "b"})
        d.record("tool", {"q": "a"})  # dup
        self.assertEqual(d.unique_call_count(), 2)

    def test_total_call_count(self):
        d = CallDedup()
        d.record("tool", {"q": "a"})
        d.record("tool", {"q": "b"})
        d.record("tool", {"q": "a"})  # dup
        self.assertEqual(d.total_call_count(), 3)

    def test_duplicate_count(self):
        d = CallDedup()
        d.record("tool", {"q": "a"})
        d.record("tool", {"q": "a"})  # dup
        d.record("tool", {"q": "a"})  # dup
        self.assertEqual(d.duplicate_count(), 2)

    def test_duplicate_count_zero_when_no_dups(self):
        d = CallDedup()
        d.record("tool", {"q": "a"})
        d.record("tool", {"q": "b"})
        self.assertEqual(d.duplicate_count(), 0)

    def test_counts_filtered_by_tool(self):
        d = CallDedup()
        d.record("search", {"q": "a"})
        d.record("search", {"q": "a"})  # dup
        d.record("read", {"f": "x"})
        self.assertEqual(d.total_call_count("search"), 2)
        self.assertEqual(d.unique_call_count("search"), 1)
        self.assertEqual(d.duplicate_count("search"), 1)
        self.assertEqual(d.total_call_count("read"), 1)

    def test_summary(self):
        d = CallDedup()
        d.record("search", {"q": "a"})
        d.record("search", {"q": "a"})
        d.record("read", {"f": "x"})
        s = d.summary()
        self.assertEqual(s["unique_calls"], 2)
        self.assertEqual(s["total_calls"], 3)
        self.assertEqual(s["duplicate_calls"], 1)
        self.assertIn("search", s["tools_seen"])
        self.assertIn("read", s["tools_seen"])

    def test_summary_empty(self):
        d = CallDedup()
        s = d.summary()
        self.assertEqual(s["unique_calls"], 0)
        self.assertEqual(s["total_calls"], 0)
        self.assertEqual(s["duplicate_calls"], 0)
        self.assertEqual(s["tools_seen"], [])


# ---------------------------------------------------------------------------
# reset
# ---------------------------------------------------------------------------

class ResetTests(unittest.TestCase):
    def test_reset_all(self):
        d = CallDedup()
        d.record("tool", {"q": "x"})
        d.reset()
        self.assertEqual(len(d), 0)

    def test_reset_by_tool(self):
        d = CallDedup()
        d.record("search", {"q": "x"})
        d.record("read", {"f": "y"})
        d.reset("search")
        self.assertEqual(len(d), 1)
        self.assertFalse(d.is_duplicate("search", {"q": "x"}))
        self.assertTrue(d.is_duplicate("read", {"f": "y"}))

    def test_reset_unknown_tool_noop(self):
        d = CallDedup()
        d.record("search", {"q": "x"})
        d.reset("does_not_exist")
        self.assertEqual(len(d), 1)


# ---------------------------------------------------------------------------
# __contains__ / __len__
# ---------------------------------------------------------------------------

class DunderTests(unittest.TestCase):
    def test_contains_syntax(self):
        d = CallDedup()
        d.record("search", {"q": "cats"})
        self.assertIn(("search", {"q": "cats"}), d)
        self.assertNotIn(("search", {"q": "dogs"}), d)

    def test_contains_non_tuple_is_false(self):
        d = CallDedup()
        d.record("search", {"q": "cats"})
        self.assertNotIn("search", d)
        self.assertNotIn(("only-one-element",), d)

    def test_len(self):
        d = CallDedup()
        self.assertEqual(len(d), 0)
        d.record("a", {})
        d.record("b", {})
        self.assertEqual(len(d), 2)


# ---------------------------------------------------------------------------
# End-to-end agent-loop scenario
# ---------------------------------------------------------------------------

class IntegrationTests(unittest.TestCase):
    def test_typical_loop_skips_duplicates(self):
        d = CallDedup()
        planned_calls = [
            ("search", {"query": "weather"}),
            ("search", {"query": "weather"}),  # repeat
            ("search", {"query": "news"}),
            ("read_file", {"path": "/tmp/a"}),
            ("read_file", {"path": "/tmp/a"}),  # repeat
        ]
        executed = [
            (name, inp)
            for name, inp in planned_calls
            if d.check_and_record(name, inp)
        ]
        self.assertEqual(len(executed), 3)
        self.assertEqual(d.unique_call_count(), 3)
        self.assertEqual(d.total_call_count(), 5)
        self.assertEqual(d.duplicate_count(), 2)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
