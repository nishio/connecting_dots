"""Offline build regressions. All inputs and generated files live in a temporary directory."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

import build as builder


REPO = Path(__file__).resolve().parents[1]


class BuildTestCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="connecting-dots-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / "build"
        self.subout = self.out / builder.SUB
        patch = mock.patch.multiple(
            builder, HERE=str(self.root), OUT=str(self.out), SUBOUT=str(self.subout)
        )
        patch.start()
        self.addCleanup(patch.stop)

    def set_input(self, dots, stories=()):
        (self.root / "dots.json").write_text(
            json.dumps({"dots": dots}), encoding="utf-8"
        )
        for path in self.root.glob("story-*.json"):
            path.unlink()
        for i, story in enumerate(stories):
            (self.root / f"story-{i}.json").write_text(
                json.dumps(story), encoding="utf-8"
            )

    def run_build(self):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            builder.build()
        return log.getvalue()

    def snapshot(self, root=None):
        root = self.out if root is None else root
        return {
            path.relative_to(root).as_posix(): path.read_bytes()
            for path in root.rglob("*") if path.is_file()
        }

    def old_build(self):
        self.set_input(
            [{"id": "safe", "event": "OLD"}],
            [{"id": "example", "title": "Example", "dots": ["safe"]}],
        )
        self.run_build()
        return self.snapshot()


class TestM01(BuildTestCase):
    def check_unsafe_ids(self, kind):
        victim = self.root / "victim.html"
        unsafe_ids = (
            "../../../victim", str(victim.with_suffix("")), "../victim",
            "bad/name", "bad\\name", "", ".", "..", "bad name", "bad%2Fname",
            "bad?name", "bad#name", "bad\nname", "日本語", None, 1, [], {},
        )
        for unsafe_id in unsafe_ids:
            with self.subTest(id=unsafe_id):
                before = self.old_build()
                victim.write_text("ORIGINAL", encoding="utf-8")
                dot = {"id": "safe", "event": "NEW"}
                story = {"id": "example", "title": "Example", "dots": []}
                if kind == "Dot":
                    dot["id"] = unsafe_id
                else:
                    story["id"] = unsafe_id
                self.set_input([dot], [story])
                with self.assertRaisesRegex(ValueError, "id"):
                    self.run_build()
                self.assertEqual(victim.read_text(encoding="utf-8"), "ORIGINAL")
                self.assertEqual(self.snapshot(), before)

    def test_m01_rejects_unsafe_dot_ids_before_writing(self):
        self.check_unsafe_ids("Dot")

    def test_m01_rejects_unsafe_story_ids_before_writing(self):
        self.check_unsafe_ids("Story")

    def test_m01_accepts_safe_ids_without_restricting_date_precision(self):
        ids = ["2003", "2014-09", "2003-2006-research", "a_B-2"]
        self.set_input(
            [{"id": did, "event": did} for did in ids],
            [{"id": "Story_1", "title": "Example", "dots": ids}],
        )
        self.run_build()
        for did in ids:
            self.assertTrue((self.subout / "dots" / f"{did}.html").is_file())
        self.assertTrue((self.subout / "stories" / "Story_1.html").is_file())


class TestM02(BuildTestCase):
    def test_m02_rejects_duplicate_dot_ids_with_both_locations(self):
        before = self.old_build()
        self.set_input([
            {"id": "safe", "event": "FIRST"},
            {"id": "safe", "event": "SECOND"},
        ])
        with self.assertRaises(ValueError) as raised:
            self.run_build()
        message = str(raised.exception)
        for part in ("Dot", "safe", "dots.json:dots[0]", "dots.json:dots[1]"):
            self.assertIn(part, message)
        self.assertEqual(self.snapshot(), before)

    def test_m02_rejects_duplicate_story_ids_with_both_locations(self):
        before = self.old_build()
        self.set_input(
            [{"id": "safe", "event": "NEW"}],
            [{"id": "example", "title": title, "dots": ["safe"]}
             for title in ("FIRST", "SECOND")],
        )
        with self.assertRaises(ValueError) as raised:
            self.run_build()
        message = str(raised.exception)
        for part in ("Story", "example", "story-0.json", "story-1.json"):
            self.assertIn(part, message)
        self.assertEqual(self.snapshot(), before)

    def test_m02_rejects_case_colliding_dot_output_paths(self):
        self.set_input([{"id": "Same"}, {"id": "same"}])
        with self.assertRaisesRegex(ValueError, "id"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_m02_rejects_case_colliding_story_output_paths(self):
        self.set_input([], [
            {"id": sid, "title": sid, "dots": []} for sid in ("Same", "same")
        ])
        with self.assertRaisesRegex(ValueError, "id"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_m02_allows_same_id_in_dot_and_story_namespaces(self):
        self.set_input(
            [{"id": "same", "event": "Dot"}],
            [{"id": "same", "title": "Story", "dots": ["same"]}],
        )
        self.run_build()
        self.assertTrue((self.subout / "dots" / "same.html").is_file())
        self.assertTrue((self.subout / "stories" / "same.html").is_file())


class TestM03(BuildTestCase):
    def test_m03_render_failure_keeps_all_previous_artifacts(self):
        before = self.old_build()
        self.set_input(
            [{"id": "safe", "event": "NEW"}],
            [{"id": "example", "title": "Example", "dots": ["safe"],
              "sections": [{}]}],
        )
        with self.assertRaises(KeyError):
            self.run_build()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["build", "dots.json", "story-0.json"])

    def test_m03_failed_first_build_publishes_nothing(self):
        self.set_input(
            [{"id": "safe", "event": "NEW"}],
            [{"id": "example", "title": "Example", "dots": ["safe"],
              "sections": [{}]}],
        )
        with self.assertRaises(KeyError):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_m03_late_write_failure_keeps_llms_and_previous_artifacts(self):
        before = self.old_build()
        self.set_input([{"id": "safe", "event": "NEW"}])
        real_open = open

        def fail_llms(path, mode="r", *args, **kwargs):
            if Path(path).name == "llms.txt" and "w" in mode:
                raise OSError("injected llms write failure")
            return real_open(path, mode, *args, **kwargs)

        with mock.patch("builtins.open", side_effect=fail_llms):
            with self.assertRaisesRegex(OSError, "injected llms write failure"):
                self.run_build()
        self.assertEqual(self.snapshot(), before)

    def test_m03_close_failure_keeps_all_previous_artifacts(self):
        before = self.old_build()
        self.set_input([{"id": "safe", "event": "NEW"}])
        real_open = open

        class FailOnClose:
            def __init__(self, stream):
                self.stream = stream

            def write(self, text):
                return self.stream.write(text)

            def __enter__(self):
                return self.stream.__enter__()

            def __exit__(self, *args):
                self.stream.__exit__(*args)
                raise OSError("injected close failure")

        def fail_llms_close(path, mode="r", *args, **kwargs):
            stream = real_open(path, mode, *args, **kwargs)
            if Path(path).name == "llms.txt" and "w" in mode:
                return FailOnClose(stream)
            return stream

        with mock.patch("builtins.open", side_effect=fail_llms_close):
            with self.assertRaisesRegex(OSError, "injected close failure"):
                self.run_build()
        self.assertEqual(self.snapshot(), before)

    def test_m03_publish_failure_restores_previous_build(self):
        before = self.old_build()
        self.set_input([{"id": "safe", "event": "NEW"}])
        real_replace = builder.os.replace
        failed = False

        def fail_once(source, destination):
            nonlocal failed
            if Path(destination) == self.out and not failed:
                failed = True
                raise OSError("injected publish failure")
            return real_replace(source, destination)

        with mock.patch.object(builder.os, "replace", side_effect=fail_once):
            with self.assertRaisesRegex(OSError, "injected publish failure"):
                self.run_build()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["build", "dots.json"])

    def test_m03_backup_move_failure_keeps_previous_build(self):
        before = self.old_build()
        self.set_input([{"id": "safe", "event": "NEW"}])
        real_replace = builder.os.replace

        def fail_backup(source, destination):
            if Path(source) == self.out:
                raise OSError("injected backup move failure")
            return real_replace(source, destination)

        with mock.patch.object(builder.os, "replace", side_effect=fail_backup):
            with self.assertRaisesRegex(OSError, "injected backup move failure"):
                self.run_build()
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["build", "dots.json"])

    def test_m03_initial_publish_failure_cleans_staging(self):
        self.set_input([{"id": "safe", "event": "NEW"}])
        with mock.patch.object(builder.os, "replace", side_effect=OSError("publish failed")):
            with self.assertRaisesRegex(OSError, "publish failed"):
                self.run_build()
        self.assertFalse(self.out.exists())
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["dots.json"])

    def test_m03_restore_failure_keeps_previous_build_for_recovery(self):
        before = self.old_build()
        self.set_input([{"id": "safe", "event": "NEW"}])
        real_replace = builder.os.replace

        def fail_publish_and_restore(source, destination):
            if Path(destination) == self.out:
                raise OSError("injected publish/restore failure")
            return real_replace(source, destination)

        with mock.patch.object(builder.os, "replace", side_effect=fail_publish_and_restore):
            with self.assertRaisesRegex(RuntimeError, "previous build kept at") as raised:
                self.run_build()
        self.assertIn("injected publish/restore failure", str(raised.exception))
        recovery = Path(str(raised.exception).rsplit("kept at ", 1)[1])
        self.assertTrue(recovery.is_dir())
        self.assertEqual(self.snapshot(recovery), before)
        self.assertFalse(self.out.exists())


class TestM04(BuildTestCase):
    def test_m04_deleted_dot_and_story_html_are_removed(self):
        self.old_build()
        self.set_input([])
        self.run_build()
        self.assertFalse((self.subout / "dots" / "safe.html").exists())
        self.assertFalse((self.subout / "stories" / "example.html").exists())
        manifest = json.loads((self.subout / "dots.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["count"], 0)
        self.assertEqual(manifest["stories"], [])

    def test_m04_renamed_dot_and_story_html_replace_old_paths(self):
        self.old_build()
        self.set_input(
            [{"id": "renamed", "event": "NEW"}],
            [{"id": "renamed-story", "title": "New Story", "dots": ["renamed"]}],
        )
        self.run_build()
        self.assertEqual(
            {p.name for p in (self.subout / "dots").iterdir()}, {"renamed.html"}
        )
        self.assertEqual(
            {p.name for p in (self.subout / "stories").iterdir()}, {"renamed-story.html"}
        )

    def test_m04_rebuild_preserves_unrelated_build_root_files(self):
        self.old_build()
        unrelated = self.out / "other-project" / "notes.txt"
        unrelated.parent.mkdir()
        unrelated.write_bytes(b"KEEP")
        (self.out / "manual.txt").write_bytes(b"KEEP ROOT")
        shared_llms = self.root / "deployed-site" / "llms.txt"
        shared_llms.parent.mkdir()
        shared_llms.write_bytes(b"OTHER PROJECTS")
        self.set_input([])
        self.run_build()
        self.assertEqual(unrelated.read_bytes(), b"KEEP")
        self.assertEqual((self.out / "manual.txt").read_bytes(), b"KEEP ROOT")
        self.assertEqual(shared_llms.read_bytes(), b"OTHER PROJECTS")

    def test_m04_rebuild_does_not_follow_old_generated_symlinks(self):
        self.old_build()
        victim = self.root / "victim.html"
        victim.write_bytes(b"ORIGINAL")
        dot_html = self.subout / "dots" / "safe.html"
        dot_html.unlink()
        dot_html.symlink_to(victim)
        self.set_input([{"id": "safe", "event": "NEW"}])
        self.run_build()
        self.assertEqual(victim.read_bytes(), b"ORIGINAL")
        self.assertFalse(dot_html.is_symlink())
        self.assertIn("NEW", dot_html.read_text(encoding="utf-8"))


class TestNormalBuild(BuildTestCase):
    def test_repository_data_builds_repeatably_with_all_expected_artifacts(self):
        with mock.patch.object(builder, "HERE", str(REPO)):
            log = self.run_build()
            first = self.snapshot()
            self.run_build()
        self.assertEqual(self.snapshot(), first)
        self.assertIn(f"built -> {self.out}", log)
        # 期待値は元データから数える。Dot や Story を足してもテストを直さなくてよい。
        dots = json.loads((REPO / "dots.json").read_text(encoding="utf-8"))["dots"]
        stories = [json.loads(p.read_text(encoding="utf-8")) for p in REPO.glob("story-*.json")]
        pages = len(dots) + len(stories)
        # all-dots, index, en, dots.json, sitemap.xml, llms.txt
        self.assertEqual(len(first), pages + 6)
        manifest = json.loads((self.subout / "dots.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["count"], len(dots))
        self.assertEqual({d["id"] for d in manifest["dots"]}, {d["id"] for d in dots})
        self.assertEqual({s["id"] for s in manifest["stories"]}, {s["id"] for s in stories})
        sitemap = ET.parse(self.subout / "sitemap.xml")
        urls = sitemap.findall("{*}url/{*}loc")
        # all-dots, index, en, dots.json
        self.assertEqual(len(urls), pages + 4)
        for loc in urls:
            relative = loc.text.removeprefix(builder.BASE_URL + "/")
            self.assertTrue((self.subout / (relative or "index.html")).is_file(), loc.text)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["build"])


if __name__ == "__main__":
    unittest.main()
