"""Source links, section boundaries and text encoding; reuses the fixtures of test_build."""
from html.parser import HTMLParser
import io
import json
import os
import subprocess
import sys
from unittest import mock

import build as builder
from tests.test_build import BuildTestCase, REPO


class ParsedHTML(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.links = []
        self.text = []
        self.anchor = None
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.anchor = [dict(attrs).get("href"), ""]
            self.links.append(self.anchor)

    def handle_data(self, data):
        self.text.append(data)
        if self.anchor is not None:
            self.anchor[1] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.anchor = None


class SourceTestCase(BuildTestCase):
    def build_source_pages(self, dot):
        self.set_input([dot], [{"id": "example", "title": "Example", "dots": [dot["id"]]}])
        self.run_build()
        return (
            self.subout / "dots" / f"{dot['id']}.html",
            self.subout / "stories" / "example.html",
            self.subout / "all-dots.html",
        )

    def manifest_dot(self):
        return json.loads((self.subout / "dots.json").read_text(encoding="utf-8"))["dots"][0]


class TestM05(SourceTestCase):
    def test_m05_cosense_projects_and_reserved_characters_in_all_views(self):
        expected = {
            "Social Hack Day #57": "https://scrapbox.io/nishio/Social%20Hack%20Day%20%2357",
            "/tkgshn/UC Berkeley#session?day=1":
                "https://scrapbox.io/tkgshn/UC%20Berkeley%23session%3Fday%3D1",
            "/nishio/Plurality Tokyo": "https://scrapbox.io/nishio/Plurality%20Tokyo",
            "日本語/ページ & 100%":
                "https://scrapbox.io/nishio/%E6%97%A5%E6%9C%AC%E8%AA%9E%2F"
                "%E3%83%9A%E3%83%BC%E3%82%B8%20%26%20100%25",
        }
        pages = self.build_source_pages({"id": "safe", "cosense_refs": list(expected)})
        for path in pages:
            with self.subTest(view=path.name):
                parsed = ParsedHTML(path.read_text(encoding="utf-8"))
                links = {label: href for href, label in parsed.links}
                for ref, url in expected.items():
                    self.assertEqual(links[f"[{ref}]"], url)
        self.assertEqual(self.manifest_dot()["cosense_refs"], list(expected))

    def test_m05_malformed_project_references_do_not_replace_previous_build(self):
        for ref in ("", "/nishio", "/nishio/", "//other/page", "/bad.project/page", ".", ".."):
            with self.subTest(ref=ref):
                before = self.old_build()
                self.set_input([{"id": "safe", "cosense_refs": [ref]}])
                with self.assertRaisesRegex(ValueError, "Cosense"):
                    self.run_build()
                self.assertEqual(self.snapshot(), before)


class TestM06(SourceTestCase):
    def test_m06_bibliographies_are_full_escaped_text_in_all_views(self):
        refs = [
            "WSOM2005 poster: Spherical SOM with arbitrary number of neurons and measure of suitability.",
            "情報処理 Vol.64 No.9 (2023) 「主観か客観か」(ChatGPT特集)",
            "Book / Chapter <draft> & 'notes'",
        ]
        for path in self.build_source_pages({"id": "safe", "refs": refs}):
            with self.subTest(view=path.name):
                text = path.read_text(encoding="utf-8")
                parsed = ParsedHTML(text)
                for ref in refs:
                    self.assertNotIn(ref, [href for href, _ in parsed.links])
                    self.assertIn(ref, "".join(parsed.text))
                self.assertIn("&lt;draft&gt; &amp; &#x27;notes&#x27;", text)
                self.assertNotIn("<draft>", text)
        self.assertEqual(self.manifest_dot()["refs"], refs)

    def test_m06_repository_bibliographies_remain_visible_without_relative_links(self):
        with mock.patch.object(builder, "HERE", str(REPO)):
            dots, _ = builder.load()
            self.run_build()
        bibliography = [
            (d, ref) for d in dots.values() for ref in d.get("refs", [])
            if not ref.startswith(("http://", "https://"))
        ]
        self.assertTrue(bibliography)
        for dot, ref in bibliography:
            with self.subTest(dot=dot["id"], ref=ref):
                parsed = ParsedHTML((self.subout / "dots" / f"{dot['id']}.html").read_text(encoding="utf-8"))
                self.assertNotIn(ref, [href for href, _ in parsed.links])
                self.assertIn(ref, "".join(parsed.text))


class TestL01(SourceTestCase):
    def test_l01_non_http_sources_are_text_in_all_views_and_remain_in_json(self):
        refs = [
            "javascript:alert(document.domain)", "JaVaScRiPt:alert(1)",
            "data:text/html,<script>alert(1)</script>", "vbscript:msgbox(1)",
            "ftp://example.org/file", "file:///etc/passwd", "mailto:reader@example.org",
            "//example.org/path", "relative/path", "https:///missing-host",
            "https://", "https://[broken", "http://example.org:bad/path",
        ]
        for path in self.build_source_pages({"id": "safe", "refs": refs}):
            with self.subTest(view=path.name):
                text = path.read_text(encoding="utf-8")
                parsed = ParsedHTML(text)
                hrefs = [href for href, _ in parsed.links]
                for ref in refs:
                    self.assertNotIn(ref, hrefs)
                    self.assertIn(ref, "".join(parsed.text))
                self.assertNotIn("<script>", text)
        self.assertEqual(self.manifest_dot()["refs"], refs)

    def test_l01_http_links_keep_existing_targets_and_view_specific_labels(self):
        refs = ["https://example.org/path?a=1&b=2#part", "http://example.net/other"]
        for path in self.build_source_pages({"id": "safe", "refs": refs}):
            with self.subTest(view=path.name):
                parsed = ParsedHTML(path.read_text(encoding="utf-8"))
                links = {href: label for href, label in parsed.links}
                for ref in refs:
                    self.assertIn(ref, links)
                    expected_label = ref if path.parent.name == "dots" else builder._short(ref)
                    self.assertEqual(links[ref], expected_label)


class TestL02(BuildTestCase):
    def set_sections(self, sections):
        self.set_input(
            [{"id": did, "event": did} for did in ("a", "b", "c", "d")],
            [{"id": "example", "title": "Example", "dots": ["a", "b", "c", "d"],
              "sections": sections}],
        )

    def check_invalid_sections(self, sections, *message_parts, exception=ValueError):
        before = self.old_build()
        self.set_sections(sections)
        with self.assertRaises(exception) as raised:
            self.run_build()
        for part in ("story-0.json", *message_parts):
            self.assertIn(part, str(raised.exception))
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sorted(p.name for p in self.root.iterdir()),
                         ["build", "dots.json", "story-0.json"])

    def test_l02_unknown_section_endpoints_report_input_location(self):
        for boundary in ("from", "to"):
            with self.subTest(boundary=boundary):
                sec = {"title": "Heading", "from": "a", "to": "c"}
                sec[boundary] = "typo"
                self.check_invalid_sections([sec], "sections[0]", "typo")

    def test_l02_reversed_section_ranges_are_errors(self):
        self.check_invalid_sections(
            [{"title": "Heading", "from": "c", "to": "a"}], "sections[0]", "c", "a"
        )

    def test_l02_overlapping_or_duplicate_sections_are_errors(self):
        for title, start, end in (("Second", "b", "d"), ("First", "a", "c"), ("Second", "c", "d")):
            with self.subTest(title=title, start=start, end=end):
                self.check_invalid_sections([
                    {"title": "First", "from": "a", "to": "c"},
                    {"title": title, "from": start, "to": end},
                ], "sections[1]", "sections[0]")

    def test_l02_missing_section_fields_keep_keyerror_and_report_location(self):
        for key in ("from", "to", "title"):
            with self.subTest(key=key):
                sec = {"title": "Heading", "from": "a", "to": "c"}
                del sec[key]
                self.check_invalid_sections([sec], "sections[0]", key, exception=KeyError)

    def test_l02_invalid_first_build_creates_no_output(self):
        self.set_sections([{"title": "Heading", "from": "typo", "to": "c"}])
        with self.assertRaises(ValueError):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_l02_direct_story_render_does_not_silently_drop_invalid_section(self):
        story = {"id": "example", "title": "Example", "dots": ["a"],
                 "sections": [{"title": "Heading", "from": "typo", "to": "a"}]}
        with self.assertRaises(ValueError):
            builder._render_story(story, {"a": {"id": "a"}}, {})

    def test_l02_optional_sections_gaps_and_adjacent_ranges_still_render(self):
        cases = [
            ([], []),
            ([{"title": "Middle", "from": "b", "to": "c"}], ["Middle"]),
            ([{"title": "First", "from": "a", "to": "b"},
              {"title": "Second", "from": "c", "to": "d"}], ["First", "Second"]),
        ]
        for sections, headings in cases:
            with self.subTest(sections=sections):
                self.set_sections(sections)
                self.run_build()
                text = (self.subout / "stories" / "example.html").read_text(encoding="utf-8")
                for heading in headings:
                    self.assertEqual(text.count(f"<h2>{heading}</h2>"), 1)
                for did in ("a", "b", "c", "d"):
                    self.assertIn(f"id='{did}'", text)
        self.set_input([{"id": "a"}], [{"id": "example", "title": "Example", "dots": ["a"]}])
        self.run_build()


class TestL04(BuildTestCase):
    def check_ascii_build(self, setup=""):
        with mock.patch.object(builder, "HERE", str(REPO)):
            self.run_build()
        before = self.snapshot()
        # ASCII-only command source/arguments let Python start with UTF-8 mode disabled.
        program = r'''
import codecs
from functools import partial
import json
import locale
import os
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import build as b
assert sys.flags.utf8_mode == 0
assert codecs.lookup(locale.getpreferredencoding(False)).name == "ascii"
assert codecs.lookup(sys.stdout.encoding).name == "ascii"
b.OUT = sys.argv[2]
b.SUBOUT = os.path.join(b.OUT, b.SUB)
'''
        program += setup + "\nb.build()\n"
        env = dict(os.environ, PYTHONUTF8="0", LC_ALL="C", PYTHONCOERCECLOCALE="0",
                   PYTHONIOENCODING="ascii:strict", PYTHONDONTWRITEBYTECODE="1")
        result = subprocess.run(
            [sys.executable, "-B", "-X", "utf8=0", "-c", program, str(REPO), str(self.out)],
            env=env, cwd=self.root, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("ascii", errors="backslashreplace"))
        self.assertIn(b"built -> ", result.stdout)
        self.assertTrue(before)
        self.assertEqual(self.snapshot(), before)
        return result.stdout.decode("ascii")

    def test_l04_ascii_locale_reads_and_builds_repository_utf8(self):
        self.check_ascii_build()

    def test_l04_ascii_locale_writes_utf8_with_preloaded_inputs(self):
        self.check_ascii_build(r'''
root = Path(sys.argv[1])
dots = json.loads((root / "dots.json").read_text(encoding="utf-8"))["dots"]
stories = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("story-*.json"))]
b.load = lambda: ({d["id"]: d for d in dots}, stories)
''')

    def test_l04_ascii_stdout_keeps_success_after_all_artifacts_are_written(self):
        log = self.check_ascii_build('b.open = partial(open, encoding="utf-8")\n')
        self.assertIn(r"\u5b64\u5150=", log)

    def test_l04_ascii_stdout_escapes_japanese_output_path_without_reconfiguration(self):
        buffer = io.BytesIO()
        stream = io.TextIOWrapper(buffer, encoding="ascii", errors="strict", write_through=True)
        self.addCleanup(stream.close)
        target = self.out / "日本語"
        with mock.patch.multiple(builder, HERE=str(REPO), OUT=str(target), SUBOUT=str(target / builder.SUB)):
            with mock.patch.object(sys, "stdout", stream):
                builder.build()
                self.assertIs(sys.stdout, stream)
                self.assertEqual(stream.encoding, "ascii")
                self.assertEqual(stream.errors, "strict")
        log = buffer.getvalue().decode("ascii")
        self.assertIn(r"\u65e5\u672c\u8a9e", log)
        self.assertIn(r"\u5b64\u5150=", log)
        self.assertTrue(self.snapshot(target))

    def test_l04_unicode_stdout_keeps_existing_japanese_summary(self):
        with mock.patch.object(builder, "HERE", str(REPO)):
            log = self.run_build()
        self.assertRegex(log, r"孤児=\d+, 複数Story共有=\d+")
