"""Section-boundary guard for Assessment Center runs.

The harness guarded part boundaries inside a section (`advance_next_part`) but never
guarded the boundary between sections. A single unanswered section could therefore be
left behind and submitted blank. These tests pin the fail-closed behaviour:

* a section with unanswered questions is never crossed silently,
* a crossing that cannot be verified by the navigation state is reported, not assumed,
* only a verified section-index change returns success.
"""
import contextlib
import io
import os
import unittest
from unittest.mock import patch

import auto


class FakeTab:
    """Scriptable stand-in for driver.Tab limited to the JS the guard executes."""

    def __init__(self, advance_result=1, index_sequence=("0|Section 1|1", "1|Section 2|0")):
        self.advance_result = advance_result
        self.index_sequence = list(index_sequence)
        self.index_calls = 0
        self.allow_flag_set = False

    def js(self, expr, **kwargs):
        if expr == auto.SECTION_INDEX_JS:
            idx = min(self.index_calls, len(self.index_sequence) - 1)
            self.index_calls += 1
            return self.index_sequence[idx]
        if expr == auto.ADVANCE_NEXT_SECTION_JS:
            return self.advance_result
        if "__edAllowIncompleteSection" in expr:
            self.allow_flag_set = True
            return True
        return None


class SectionBoundaryGuardTests(unittest.TestCase):
    def run_guard(self, tab, env=None):
        stderr = io.StringIO()
        with patch.dict(os.environ, env or {}, clear=False), contextlib.redirect_stderr(stderr):
            ok = auto.advance_next_section(tab)
        return ok, stderr.getvalue()

    def test_incomplete_section_is_blocked(self):
        tab = FakeTab(advance_result=-1)
        ok, err = self.run_guard(tab)
        self.assertFalse(ok)
        self.assertIn("refusing to cross", err)

    def test_verified_transition_returns_true(self):
        tab = FakeTab(advance_result=1, index_sequence=("0|Section 1|1", "1|Section 2|0"))
        ok, err = self.run_guard(tab)
        self.assertTrue(ok)
        self.assertEqual(err, "")

    def test_unverified_transition_fails_closed(self):
        tab = FakeTab(advance_result=1, index_sequence=("0|Section 1|1", "0|Section 1|1"))
        ok, err = self.run_guard(tab)
        self.assertFalse(ok)
        self.assertIn("could not be verified", err)

    def test_no_next_section_is_a_no_op(self):
        tab = FakeTab(advance_result=0)
        ok, err = self.run_guard(tab)
        self.assertFalse(ok)
        self.assertEqual(err, "")

    def test_override_sets_window_flag_before_advancing(self):
        tab = FakeTab(advance_result=1)
        ok, _ = self.run_guard(tab, {"ED_ALLOW_INCOMPLETE_SECTION": "1"})
        self.assertTrue(tab.allow_flag_set)
        self.assertTrue(ok)


class SectionBoundaryWiringTests(unittest.TestCase):
    def test_guard_js_requires_assessment_test_area(self):
        self.assertIn("TestArea", auto.ADVANCE_NEXT_SECTION_JS)
        self.assertIn("isTestEnv", auto.ADVANCE_NEXT_SECTION_JS)

    def test_guard_js_reads_units_list_not_lessons_list(self):
        self.assertIn("_unitsList", auto.ADVANCE_NEXT_SECTION_JS)
        self.assertNotIn("_lessonsList", auto.ADVANCE_NEXT_SECTION_JS)


if __name__ == "__main__":
    unittest.main()
