"""Offline regressions for the archived tag-story generator."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from tests.test_build import REPO


SCRIPT = REPO / "archive" / "prototype-2026-02" / "scripts" / "build_tag_stories.py"
spec = importlib.util.spec_from_file_location("archive_tag_stories", SCRIPT)
tag_stories = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tag_stories)


class TestL03(unittest.TestCase):
    def test_l03_year_range_does_not_become_month_twenty(self):
        self.assertEqual(tag_stories.get_sort_key({"id": "range", "when": "2024-2025"}),
                         (2025, 0, 0, "range"))

    def test_l03_date_ranges_use_a_complete_latest_endpoint(self):
        cases = {
            "2024-11-22/2025-01-31": (2025, 1, 31),
            "2025-01-31/2025-05-02": (2025, 5, 2),
            "2024-11/2025-01": (2025, 1, 0),
        }
        for when, expected in cases.items():
            with self.subTest(when=when):
                self.assertEqual(tag_stories.get_sort_key({"id": "range", "when": when}),
                                 (*expected, "range"))

    def test_l03_repository_tag_stories_put_may_and_march_before_january_end(self):
        with tempfile.TemporaryDirectory(prefix="connecting-dots-archive-test-") as tmp:
            with mock.patch.object(tag_stories, "STORIES_DIR", Path(tmp)):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(tag_stories.main(), 0)
            for sid in ("plurality-all-ja", "nishio-involved-all-ja"):
                story = json.loads((Path(tmp) / f"{sid}.json").read_text(encoding="utf-8"))
                ids = [block["dot"] for block in story["blocks"] if block["type"] == "dot"]
                with self.subTest(story=sid):
                    original = json.loads((tag_stories.ROOT / "data" / "stories" / f"{sid}.json").read_text(encoding="utf-8"))
                    original_ids = [b["dot"] for b in original["blocks"] if b["type"] == "dot"]
                    self.assertCountEqual(ids, original_ids)
                    if sid == "plurality-all-ja":
                        self.assertLess(ids.index("plurality-jp-book-release-2025-05-02"),
                                        ids.index("plurality-jp-shin-tokyo-2050-project-start-2024-11-22"))
                        self.assertLess(ids.index("plurality-jp-dd2030-oss-release-2025-03-16"),
                                        ids.index("plurality-jp-shin-tokyo-2050-project-start-2024-11-22"))

    def test_l03_partial_dates_and_id_tiebreaks_stay_compatible(self):
        cases = {
            "2025": (2025, 0, 0), "2025-05": (2025, 5, 0),
            "2025-05-02": (2025, 5, 2), "2024/11/22": (2024, 11, 22),
            "2024–2025": (2025, 0, 0), "": (0, 0, 0), "unknown": (0, 0, 0),
        }
        for when, expected in cases.items():
            with self.subTest(when=when):
                self.assertEqual(tag_stories.get_sort_key({"id": "same", "when": when}),
                                 (*expected, "same"))
        ordered = sorted([{"id": "a", "when": "2025"}, {"id": "b", "when": "2025"}],
                         key=tag_stories.get_sort_key, reverse=True)
        self.assertEqual([d["id"] for d in ordered], ["b", "a"])

    def test_l03_invalid_months_and_days_are_reported(self):
        for when in ("2025-13", "2025-00", "2025-02-29", "2024-11-31", "2025-01-00"):
            with self.subTest(when=when):
                with self.assertRaises(ValueError) as raised:
                    tag_stories.get_sort_key({"id": "bad-date", "when": when})
                self.assertIn("bad-date", str(raised.exception))
                self.assertIn(when, str(raised.exception))
