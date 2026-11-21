"""Tests for make_brief.py. Plain unittest; python-docx comes from requirements.txt. Nothing reaches the network:
the only address a test page names is a listener on 127.0.0.1, and a UNC or file: picture is checked by reading the
rebuilt copy, never by printing it, so no test opens SMB to any host.

Run everything: <venv python> tests\\test_make_brief.py

Each test writes a page and its pictures folder into a fresh temporary folder whose name holds a space and Cyrillic.
The tests that run Microsoft Edge are skipped, with the reason, on a machine without it.
"""
import contextlib
import http.server
import io
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path
from unittest import mock

from docx import Document
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import make_brief as mb  # noqa: E402

POLICY_LINE = f'<meta http-equiv="Content-Security-Policy" content="{mb.POLICY}">'
PICTURE = "V1 00h00m12s500.jpg"
CYRILLIC, ARABIC = "Брифинг о видеу", "مرحبا بالعالم"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def page_html(body, head=""):
    return (f'<!doctype html>\n<html lang="sr"><head><meta charset="utf-8">\n{POLICY_LINE}\n<title>Not body text</title>\n'
            f"<style>body {{ font-family: sans-serif; font-size: 14px }}</style>{head}</head>\n<body>\n{body}\n</body></html>\n")


FULL_BODY = f"""<h1>{CYRILLIC}</h1>
<p>Обычный текст with <strong>bold</strong> and <em>italic</em> words.\x01\x0b</p>
<h2>Sources</h2>
<ul><li>V1: <a href="https://www.youtube.com/watch?v=abcDEF12345">The title</a>, Chan</li><li>Second</li></ul>
<ol><li>First step</li><li>Second step</li></ol>
<table><tr><th>Time</th><th>Claim</th></tr><tr><td>00:12</td><td>Что сказано</td></tr></table>
<figure><img src="pictures/{PICTURE.replace(' ', '%20')}" alt=""><figcaption>V1 00:12</figcaption></figure>
<p dir="rtl">{ARABIC}</p>
<div>Loose text<br>after a break</div>
<blockquote>Quoted line</blockquote>
<h3>Still unknown</h3><p>Nothing.</p>"""


def run_main(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = mb.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Listener:
    """An HTTP listener on 127.0.0.1 that records every request path; the only address a test page may name."""

    def __enter__(self):
        hits = self.hits = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                hits.append(self.path)
                self.send_response(404)
                self.end_headers()

            def log_message(self, *args):
                pass
        self.server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


# markup Python's parser reads one way and a browser another (code review P1); each smuggles in an image
PASSING_SHAPES = {
    "text before the policy line": lambda r: f"<!doctype html><html>x{POLICY_LINE}<body><!--> <img src=\"{r}/D.png\"> -->",
    "a comment opened with <!-->": lambda r: page_html(f'<p>x</p><!--> <img src="{r}/G.png"> -->'),
    "a comment closed with --!>": lambda r: page_html(f'<p>x</p><!-- --!> <img src="{r}/H.png"> -->'),
    "CDATA": lambda r: page_html(f'<p>x</p><![CDATA[ x><img src="{r}/I.png"> ]]>'),
    "an ISO-2022-JP charset": lambda r: page_html(f'<p x="\x1b$B"\x1b(B y="><img src={r}/Q.png>">x</p>').replace(
        '<meta charset="utf-8">', '<meta charset="iso-2022-jp">'),
}


def bidi(par):
    return par._p.pPr is not None and par._p.pPr.find(f"{W}bidi") is not None


def pdf_text(data):
    """The text a PDF draws, decoded once through each font's ToUnicode map (Edge writes Identity-H fonts)."""
    streams = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            streams.append(zlib.decompress(m.group(1)))
        except zlib.error:
            streams.append(m.group(1))
    maps = []
    for s in (s for s in streams if b"begincmap" in s):
        cmap = {}
        for block in re.findall(rb"beginbfchar(.*?)endbfchar", s, re.S):
            for src, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                cmap[int(src, 16)] = bytes.fromhex(dst.decode()).decode("utf-16-be")
        for block in re.findall(rb"beginbfrange(.*?)endbfrange", s, re.S):
            for lo, hi, dst in re.findall(rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", block):
                base = bytes.fromhex(dst.decode()).decode("utf-16-be")
                for k in range(int(lo, 16), int(hi, 16) + 1):
                    cmap[k] = base[:-1] + chr(ord(base[-1]) + k - int(lo, 16))
        maps.append(cmap)
    hexes = [h for s in streams if b"BT" in s for h in re.findall(rb"<([0-9A-Fa-f]+)>\s*Tj", s)]
    return ["".join(cmap.get(int(h[i:i + 4], 16), "") for h in hexes for i in range(0, len(h), 4)) for cmap in maps]


class MakeBriefTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix="make-brief-test ")) / "Тест брифа"
        (self.dir / "pictures").mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.dir.parent, True)
        Image.new("RGB", (2400, 1350), (30, 120, 200)).save(self.dir / "pictures" / PICTURE, quality=80)

    def page(self, body, head="", name="бриф о видеу.html"):
        p = self.dir / name
        p.write_text(page_html(body, head), encoding="utf-8")
        return p

    def refused(self, page, text):
        before = set(self.dir.iterdir())
        for flag in ("--docx", "--pdf"):
            code, out, err = run_main(page, flag)
            self.assertEqual(code, 1, (flag, err))
            self.assertTrue(err.startswith("error: "), err)
            self.assertIn(text, err)
            self.assertEqual(out, "")
        self.assertEqual(set(self.dir.iterdir()), before, "a refused page leaves no file")

    def check_refuses(self, page, text):
        with self.assertRaises(mb.BriefError) as cm:
            mb.check_page(page)
        self.assertIn(text, str(cm.exception))

    def test_a_page_with_every_supported_element_reopens_in_word_with_the_same_headings_text_and_pictures(self):
        page = self.page(FULL_BODY)
        code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 0, err)
        docx = page.with_suffix(".docx")
        self.assertEqual(out.strip(), str(docx))
        doc = Document(str(docx))
        pars = [(p.style.name, p.text) for p in doc.paragraphs if p.text]
        self.assertEqual([x for x in pars if x[0].startswith("Heading")],
                         [("Heading 1", CYRILLIC), ("Heading 2", "Sources"), ("Heading 3", "Still unknown")])
        self.assertIn(("Normal", "Обычный текст with bold and italic words."), pars, "control characters are removed")
        self.assertIn(("List Bullet", "V1: The title (https://www.youtube.com/watch?v=abcDEF12345), Chan"), pars)
        self.assertIn(("List Bullet", "Second"), pars)
        self.assertIn(("Normal", "1. First step"), pars)
        self.assertIn(("Normal", "2. Second step"), pars)
        self.assertIn(("Caption", "V1 00:12"), pars)
        self.assertIn(("Normal", "Loose text\nafter a break"), pars)
        self.assertIn(("Normal", "Quoted line"), pars)
        self.assertIn("<blockquote>", err)
        self.assertFalse(any("Not body text" in t or "font-family" in t for _, t in pars))
        runs = {r.text: r for p in doc.paragraphs for r in p.runs}
        self.assertTrue(runs["bold"].bold)
        self.assertTrue(runs["italic"].italic)
        table = doc.tables[0]
        self.assertEqual([[c.text for c in row.cells] for row in table.rows], [["Time", "Claim"], ["00:12", "Что сказано"]])
        self.assertTrue(table.rows[0].cells[0].paragraphs[0].runs[0].bold)
        media = [p.blob for p in doc.part.package.parts if str(p.partname).startswith("/word/media/")]
        self.assertEqual(media, [(self.dir / "pictures" / PICTURE).read_bytes()])
        shape, section = doc.inline_shapes[0], doc.sections[0]
        self.assertEqual(shape.width, section.page_width - section.left_margin - section.right_margin)
        self.assertAlmostEqual(shape.height / shape.width, 1350 / 2400, places=3)
        rtl = next(p for p in doc.paragraphs if p.text == ARABIC)
        self.assertTrue(bidi(rtl), "the paragraph reads right to left")
        self.assertTrue(all(r._r.rPr.find(f"{W}rtl") is not None for r in rtl.runs))
        self.assertFalse(bidi(next(p for p in doc.paragraphs if p.text == "Second")))
        with zipfile.ZipFile(docx) as z:
            for name in z.namelist():
                self.assertNotIn(b'TargetMode="External"', z.read(name), f"{name}: Word would reach out when opened")

    def test_an_inherited_direction_marks_every_paragraph_beneath_it(self):
        page = self.page(f'<div dir="rtl"><h2>{ARABIC}</h2><p>{ARABIC} 2</p><p dir="ltr">left</p></div><p>after</p>')
        code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 0, err)
        marked = {p.text: bidi(p) for p in Document(str(page.with_suffix(".docx"))).paragraphs if p.text}
        self.assertEqual(marked, {ARABIC: True, f"{ARABIC} 2": True, "left": False, "after": False})

    def test_a_picture_from_anywhere_but_the_pictures_folder_is_refused(self):
        (self.dir / "outside.jpg").write_bytes((self.dir / "pictures" / PICTURE).read_bytes())
        (self.dir / "pictures" / "sub").mkdir()
        for src in ("https://evil.example/x.jpg", "http://127.0.0.1:9/x.jpg", "../outside.jpg", "outside.jpg",
                    "pictures/../outside.jpg", "pictures/%2e%2e", "pictures/%2E%2E%2Foutside.jpg",
                    r"\\host\share\x.jpg", "//host/share/x.jpg", "file:///C:/Windows/x.jpg", "C:/x.jpg",
                    r"pictures\..\outside.jpg", "pictures/missing.jpg", "pictures/sub", "pictures/", ""):
            with self.subTest(src=src):
                self.check_refuses(self.page(f'<p>x</p><img src="{src}">'), "pictures folder")
        self.check_refuses(self.page(f'<img src="pictures/{PICTURE}" srcset="https://evil.example/x.jpg 2x">'), "srcset")
        self.refused(self.page(r'<img src="\\host\share\x.jpg">'), "pictures folder")

    def test_a_page_without_the_content_policy_or_with_a_way_to_fetch_is_refused(self):
        no_policy = self.dir / "no policy.html"
        no_policy.write_text(page_html("<p>x</p>").replace(POLICY_LINE, ""), encoding="utf-8")
        self.refused(no_policy, "content policy")
        weaker = self.dir / "weaker.html"
        weaker.write_text(page_html("<p>x</p>").replace("default-src 'none'", "default-src *"), encoding="utf-8")
        self.check_refuses(weaker, "content policy")
        late = self.dir / "late.html"
        late.write_text(page_html("<p>x</p>").replace(POLICY_LINE, "<style>p{}</style>" + POLICY_LINE), encoding="utf-8")
        self.check_refuses(late, "before any other element")
        for body, why in (("<script>1</script>", "<script>"),
                          ('<link rel="stylesheet" href="https://e.example/a.css">', "<link>"),
                          ('<link rel="dns-prefetch" href="//e.example">', "<link>"),
                          ('<iframe src="x"></iframe>', "<iframe>"),
                          ('<video poster="pictures/x.jpg"></video>', "<video>"),
                          ('<svg><image href="x"/></svg>', "<svg>"),
                          ('<base href="https://e.example/">', "<base>"),
                          ('<input type="image" src="x">', "<input>"),
                          ('<div background="//host/x.jpg">x</div>', "background="),
                          ('<p style="background:url(//host/x.jpg)">x</p>', "url("),
                          ('<p style="background:image-set(&quot;//host/x.jpg&quot; 1x)">x</p>', "image-set"),
                          ("<style>@import 'https://e.example/a.css';</style>", "@import"),
                          (r"<style>p{background:u\72l(//host/x)}</style>", "backslash"),
                          ("<style>p{} </p><img src=//host/x></style>", "or <")):
            with self.subTest(body=body):
                self.check_refuses(self.page(f"<p>x</p>{body}"), why)
        self.check_refuses(self.page("<p>x</p>", head='<meta http-equiv="refresh" content="0; url=https://e.example/">'),
                           "<meta>")

    def test_an_earlier_file_is_replaced_only_by_a_complete_one(self):
        page = self.page("<p>x</p>")
        docx = page.with_suffix(".docx")
        docx.write_bytes(b"earlier")
        with mock.patch.object(mb, "DocxWriter", side_effect=RuntimeError("broken mid-way")):
            code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 1)
        self.assertIn("error: unexpected RuntimeError: broken mid-way", err)
        self.assertEqual(docx.read_bytes(), b"earlier")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), sorted(["pictures", page.name, docx.name]))

    def test_without_edge_the_pdf_step_says_so_and_offers_word(self):
        page = self.page("<p>x</p>")
        with mock.patch.object(mb, "find_edge", return_value=None):
            code, out, err = run_main(page, "--pdf")
        self.assertEqual(code, 1)
        self.assertIn("error: Microsoft Edge was not found on this machine, so no PDF can be made here; a Word file "
                      "can: run again with --docx", err)
        self.assertFalse(page.with_suffix(".pdf").exists())

    def test_edge_prints_the_page_to_a_pdf_holding_the_cyrillic_text_and_no_local_path(self):
        if mb.find_edge() is None:
            self.skipTest("Microsoft Edge is not installed on this machine, so the PDF cannot be made here")
        page = self.page(FULL_BODY)
        code, out, err = run_main(page, "--pdf")
        self.assertEqual(code, 0, err)
        pdf = page.with_suffix(".pdf")
        data = pdf.read_bytes()
        self.assertTrue(data.startswith(b"%PDF-"))
        texts = pdf_text(data)
        self.assertTrue(any(CYRILLIC in t for t in texts), "the Cyrillic heading is in the PDF's text")
        self.assertTrue(any("Что сказано" in t for t in texts))
        for t in texts:
            self.assertNotIn("file:", t, "no header or footer with the page's local path")
            self.assertNotIn("Тест", t)
        self.assertNotIn(b"file:", data)
        self.assertNotIn(b"Not body text", data, "Edge printed the rebuilt copy, titled by its first heading")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), sorted(["pictures", page.name, pdf.name]),
                         "nothing but the PDF is left beside the page")

    def raw(self, text, name="shape.html"):
        p = self.dir / name
        p.write_text(text, encoding="utf-8")
        return p

    def assert_copy_names_only_pictures(self, page):
        copy = mb.rebuild(mb.check_page(page))
        self.assertTrue(copy.startswith(f'<!doctype html>\n<meta charset="utf-8">\n{POLICY_LINE}\n'), copy[:200])
        for gone in ("127.0.0.1", "unc.invalid", "file:", "\\\\", "<!", "]]>", "iso-2022", "\x1b(B y="):
            self.assertNotIn(gone, copy.split("\n", 3)[3])
        self.assertEqual(copy.count("<img"), copy.count('<img src="pictures/'), copy)
        return copy

    def test_a_repeated_attribute_is_refused_so_the_policy_and_pictures_read_are_the_ones_edge_reads(self):
        doubles = {
            "a second content": f'<meta http-equiv="Content-Security-Policy" content="default-src *" content="{mb.POLICY}">',
            "a second http-equiv": f'<meta http-equiv="x-nothing" http-equiv="Content-Security-Policy" content="{mb.POLICY}">',
        }
        for why, line in doubles.items():
            with self.subTest(why):
                self.refused(self.raw(page_html("<p>x</p>").replace(POLICY_LINE, line), "double.html"), "twice")
        self.refused(self.page(f'<img src="http://127.0.0.1:9/A.png" src="pictures/{PICTURE}">'), "twice")

    def test_markup_the_two_parsers_read_differently_never_reaches_the_copy_edge_prints(self):
        for why, shape in PASSING_SHAPES.items():
            with self.subTest(why):
                self.assert_copy_names_only_pictures(self.raw(shape("http://127.0.0.1:9")))

    def test_a_unc_or_file_picture_hidden_in_such_markup_never_reaches_the_copy(self):
        # read from the rebuilt copy only: no test opens a UNC path, so nothing tries SMB to any host
        for src in ("file://unc.invalid/share/U.jpg", r"\\unc.invalid\share\F.jpg", "file:///C:/Windows/x.jpg"):
            for body in (f'<!--> <img src="{src}"> -->', f'<![CDATA[ x><img src="{src}"> ]]>',
                         f'<!-- --!> <img src="{src}"> -->'):
                with self.subTest(src=src, body=body):
                    self.assert_copy_names_only_pictures(self.page(f"<p>x</p>{body}"))

    def test_the_copy_keeps_the_brief_under_the_scripts_own_head_with_the_first_heading_as_its_title(self):
        copy = self.assert_copy_names_only_pictures(self.page(FULL_BODY + '<p onclick="x()" id="a">kept</p>'))
        self.assertIn(f"<title>{CYRILLIC}</title>", copy)
        self.assertIn("<style>body { font-family: sans-serif; font-size: 14px }</style>", copy)
        self.assertIn(f'<img src="pictures/{PICTURE.replace(" ", "%20")}" alt="">', copy)
        self.assertIn('<a href="https://www.youtube.com/watch?v=abcDEF12345">The title</a>', copy)
        self.assertIn(f'<p dir="rtl">{ARABIC}</p>', copy)
        self.assertIn("<p>kept</p>", copy, "attributes outside the allowed set are dropped")
        self.assertNotIn("Not body text", copy)
        self.assertNotIn("<head", copy)

    def test_the_copy_escapes_text_attributes_and_title_so_markup_in_the_page_text_stays_text(self):
        # without the escaping, the text below would become a live <img> on a UNC path in the copy (review P11)
        page = self.page(f'<h1>Less &lt; more</h1><p>&lt;img src="file://unc.invalid/share/x.png"&gt;</p>'
                         f'<img src="pictures/{PICTURE.replace(" ", "%20")}" alt=\'a "quote" &gt; here\'>')
        copy = mb.rebuild(mb.check_page(page))
        self.assertIn("<title>Less &lt; more</title>", copy)
        self.assertIn("<h1>Less &lt; more</h1>", copy)
        self.assertIn('<p>&lt;img src="file://unc.invalid/share/x.png"&gt;</p>', copy)
        self.assertIn('alt="a &quot;quote&quot; &gt; here"', copy)
        self.assertEqual(copy.count("<img"), 1, copy)

    def test_the_policy_line_must_be_exact_not_merely_contain_the_policy(self):
        page = self.raw(page_html("<p>x</p>").replace(f'content="{mb.POLICY}"', f'content="img-src *; {mb.POLICY}"'))
        self.check_refuses(page, "content policy")

    def test_a_link_that_is_not_http_or_https_keeps_its_text_and_loses_its_address(self):
        page = self.page('<p><a href="javascript:alert(1)">JS words</a> and <a href="file://unc.invalid/s/x">'
                         'file words</a> and <a href="HTTPS://e.example/a">web words</a></p>')
        code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 0, err)
        texts = [p.text for p in Document(str(page.with_suffix(".docx"))).paragraphs if p.text]
        self.assertIn("JS words and file words and web words (HTTPS://e.example/a)", texts)
        copy = mb.rebuild(mb.check_page(page))
        self.assertIn("<a>JS words</a>", copy)
        self.assertIn("<a>file words</a>", copy)
        self.assertNotIn("javascript", copy)

    def test_a_picture_word_cannot_read_gives_one_line_naming_it(self):
        (self.dir / "pictures" / "broken.jpg").write_bytes(b"not a picture at all")
        page = self.page('<p>x</p><img src="pictures/broken.jpg">')
        code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 1)
        self.assertEqual(err, "error: Word cannot read the picture broken.jpg; replace it with a JPEG or PNG\n")
        self.assertFalse(page.with_suffix(".docx").exists())

    def edge_or_skip(self):
        if mb.find_edge() is None:
            self.skipTest("Microsoft Edge is not installed on this machine, so the PDF cannot be made here")

    def test_edge_printing_each_shape_reaches_no_address_and_its_proxy_holds_when_a_copy_would_fetch(self):
        self.edge_or_skip()
        with Listener() as listener:
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"{listener.url}/control", timeout=5)
            except urllib.error.HTTPError:
                pass
            self.assertEqual(listener.hits, ["/control"], "the listener records a request")
            for why, shape in PASSING_SHAPES.items():
                with self.subTest(why):
                    code, out, err = run_main(self.raw(shape(listener.url)), "--pdf")
                    self.assertEqual(code, 0, err)
            # the second wall alone: a copy that would fetch, printed with no policy, still reaches nothing
            hostile = f'<!doctype html><img src="{listener.url}/proxy.png"><p>x</p>'
            with mock.patch.object(mb, "rebuild", return_value=hostile):
                code, out, err = run_main(self.page("<p>x</p>"), "--pdf")
            self.assertEqual(code, 0, err)
            self.assertEqual(listener.hits, ["/control"], "Edge reached the listener")

    def test_a_timed_out_print_ends_edge_and_leaves_no_profile_or_part_file(self):
        self.edge_or_skip()
        temp = Path(tempfile.gettempdir())
        before = set(temp.glob("make-brief-edge-*"))
        page = self.page(FULL_BODY)
        with mock.patch.object(mb, "EDGE_SECONDS", 0.2), mock.patch.object(mb, "end_edge", wraps=mb.end_edge) as ended:
            code, out, err = run_main(page, "--pdf")
        self.assertEqual(code, 1)
        self.assertEqual(ended.call_count, 1)
        self.assertTrue(ended.call_args.args[0].name.startswith("make-brief-edge-"))
        self.assertIn("error: Edge did not finish printing within 0.2 s", err)
        self.assertNotIn("warning", err, "the profile was removed, so no Edge still holds it")
        self.assertEqual(set(temp.glob("make-brief-edge-*")), before)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), sorted(["pictures", page.name]))

    def test_ending_edge_ends_the_browser_on_its_own_profile_and_no_other(self):
        self.edge_or_skip()
        browsers = {}
        for name in ("mine", "other"):  # a debugging port keeps a headless browser running until it is ended
            profile = Path(tempfile.mkdtemp(prefix="make-brief-test-edge-"))
            browsers[name] = profile, subprocess.Popen(
                [str(mb.find_edge()), *mb.EDGE_FLAGS, f"--user-data-dir={profile}", "--remote-debugging-port=0",
                 "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.addCleanup(shutil.rmtree, profile, True)
            self.addCleanup(mb.end_edge, profile)

        def held_within(profile, want, seconds=15):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline and mb.edge_holds(profile) != want:
                time.sleep(0.05)
            return mb.edge_holds(profile) == want
        self.assertTrue(all(held_within(p, True) for p, _ in browsers.values()), "both browsers started")
        mb.end_edge(browsers["mine"][0])
        self.assertTrue(held_within(browsers["mine"][0], False), "the browser on this profile ended")
        self.assertTrue(mb.edge_holds(browsers["other"][0]), "a browser on another profile runs on")
        mb.end_edge(browsers["other"][0])
        self.assertTrue(held_within(browsers["other"][0], False))
        for _, proc in browsers.values():
            proc.wait(timeout=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
