"""Tests for make_brief.py. Plain unittest; python-docx comes from requirements.txt. Nothing reaches the network:
the only address a test page names is a listener on 127.0.0.1, and a UNC or file: picture is checked by reading the
rebuilt copy, never by printing it, so no test opens SMB to any host.

Run everything: <venv python> tests\\test_make_brief.py

Each test writes a page and its pictures folder into a fresh temporary folder whose name holds a space and Cyrillic.
The tests that run Microsoft Edge are skipped, with the reason, on a machine without it.
"""
import contextlib
import hashlib
import http.server
import io
import os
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


def page_html(body, head="", style="<style>body { font-family: sans-serif; font-size: 14px }</style>"):
    return (f'<!doctype html>\n<html lang="sr"><head><meta charset="utf-8">\n{POLICY_LINE}\n<title>Not body text</title>\n'
            f"{style}{head}</head>\n<body>\n{body}\n</body></html>\n")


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


# the existing fixture pages, each rebuilt byte for byte as make_brief.py at 3f795ee rebuilt it (GOLDEN, below)
GOLDEN_PAGES = {
    "full body": page_html(FULL_BODY),
    **{f"shape: {why}": shape("http://127.0.0.1:9") for why, shape in PASSING_SHAPES.items()},
    **{f"hidden {src}": page_html(f'<p>x</p><!--> <img src="{src}"> --><![CDATA[ x><img src="{src}"> ]]>')
       for src in ("file://unc.invalid/share/U.jpg", r"\\unc.invalid\share\F.jpg")},
    "escaping": page_html(f'<h1>Less &lt; more</h1><p>&lt;img src="file://unc.invalid/share/x.png"&gt;</p>'
                          f'<img src="pictures/{PICTURE.replace(" ", "%20")}" alt=\'a "quote" &gt; here\'>'),
    "links": page_html('<p><a href="javascript:alert(1)">JS words</a> and <a href="file://unc.invalid/s/x">'
                       'file words</a> and <a href="HTTPS://e.example/a">web words</a></p>'),
    "direction": page_html(f'<div dir="rtl"><h2>{ARABIC}</h2><p>{ARABIC} 2</p><p dir="ltr">left</p></div><p>after</p>'),
    "dropped attributes": page_html('<p onclick="x()" class="a b" title="t" data-x="1">kept</p>'),
}
GOLDEN = {  # SHA-256 of rebuild()'s output for each page above, taken with make_brief.py at 3f795ee
    "full body": "5635027cc60e15704342cf93ed0b3e568066a472c1d3fa85a0d03457b554738d",
    "shape: text before the policy line": "60a88d54c6178dbe007c1b2b8dd9b00ef51556e6403bb0f2b0d123239e922028",
    "shape: a comment opened with <!-->": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "shape: a comment closed with --!>": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "shape: CDATA": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "shape: an ISO-2022-JP charset": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "hidden file://unc.invalid/share/U.jpg": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "hidden \\\\unc.invalid\\share\\F.jpg": "7355040d4b9bd169a82631d4d274c5102205c8334435948ac76c50ecb87b2847",
    "escaping": "ca4cabb7464859fa285d26511a6bfbf990583f68f4df168b576e92ca3ff128f5",
    "links": "3a84ec26442eafcf6187bbab3de09319cadc899ba4df71566c13b8cd1bf46c56",
    "direction": "2c17a5032c9993443688c9c559715e31e5a9381a83cdf0d503ac0a622bbcf72d",
    "dropped attributes": "b21a8ae35584fa9c82fe811add6484aa8ed397737bafe9616a8dabd31fdbdead",
}


def figure(number, size="medium", src=PICTURE.replace(" ", "%20"), extra=""):
    return (f'<figure class="{size}"{extra}><img src="pictures/{src}" alt="a blue frame"><figcaption><b>Figure {number}.</b> '
            f"The frame to look at. (00:12)</figcaption></figure>")


def chapter_body(nn, paragraphs=3):
    """A chapter in the parts PLAYLIST.md section 5 names, with one figure."""
    return (f'<h2 id="ch{nn}">Video {nn}: Less &lt; more</h2><p class="credit">Channel: Chan. Link: '
            f"<code>https://youtu.be/abcDEF12345</code>. Length: 3:00. Posted: 2026-01-01.</p>"
            '<div class="learn"><h3>What you will learn</h3><ul><li>One thing.</li><li>Another.</li></ul></div>'
            "<h3>1. The lesson.</h3>" + "".join(f"<p>Point {k} of video {nn}, with its time.</p>" for k in range(paragraphs))
            + '<blockquote>"The exact words." <span class="who">Speaker not named, 0:12</span></blockquote>'
            + f"<p>Figure {int(nn)}.1 shows it.</p>" + figure(f"{int(nn)}.1")
            + '<div class="short"><h3>In short</h3><p>The lesson.</p><ol><li>What is the lesson?</li></ol></div>'
            + '<p class="leftout"><b>Left out:</b> nothing.</p>')


def places(pdf):
    """{id: (page, depth)} for every named destination, depth in points from the top of the page's content area: Edge
    writes /XYZ 0 y 0 with y 792 less that depth (measured on Edge 158), and writes one only for an id a link names."""
    found = dict(re.findall(rb"/(" + mb.IN_PAGE.encode() + rb")\s*\[\s*\d+\s+0\s+R\s*/XYZ\s+[-\d.]+\s+([-\d.]+)",
                            pdf.read_bytes()))
    pages, _ = mb.chapter_pages(pdf, [k.decode() for k in found])
    return {k.decode(): (pages[k.decode()], 792 - float(y)) for k, y in found.items()}


CONTENT = 9.2 * 72  # the book's content height in points: the 11 in page less two 0.9 in margins (BOOK_STYLE)


def fake_pdf(objects, root):
    """A PDF of numbered dictionary objects with one classic xref table, as Edge writes them."""
    out, offsets = bytearray(b"%PDF-1.4\n"), {}
    for num, body in objects.items():
        offsets[num] = len(out)
        out += f"{num} 0 obj\n{body}\nendobj\n".encode()
    start, size = len(out), max(objects) + 1
    out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offsets[n]:010d} 00000 n \n".encode() if n in offsets else b"0000000000 65535 f \n"
                    for n in range(1, size))
    out += f"trailer\n<</Size {size}\n/Root {root} 0 R>>\nstartxref\n{start}\n%%EOF".encode()
    return bytes(out)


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
        copy = self.assert_copy_names_only_pictures(self.page(FULL_BODY + '<p onclick="x()" id="1a">kept</p>'))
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

    def fonts_or_skip(self, *files):  # a page test measured in the book's own fonts means nothing in another font
        fonts = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
                 Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"]
        for file in files:
            if not any((d / file).is_file() for d in fonts):
                self.skipTest(f"{file} is not installed: this test is measured in the book's own fonts")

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

    # ---------- piece 3: in-page links and the book ----------

    def test_a_brief_made_today_is_rebuilt_byte_for_byte_as_before(self):
        self.assertEqual(GOLDEN.keys(), GOLDEN_PAGES.keys())
        for name, text in GOLDEN_PAGES.items():
            with self.subTest(name):
                copy = mb.rebuild(mb.check_page(self.raw(text)))
                self.assertEqual(hashlib.sha256(copy.encode()).hexdigest(), GOLDEN[name])

    def test_an_id_or_in_page_link_outside_the_pattern_is_dropped_and_one_inside_is_kept(self):
        longest, too_long = "a" + "b" * 63, "a" + "b" * 64
        page = self.page(f'<h2 id="ch01">A</h2><p id="1a">x</p><p id="a b">y</p><p id="{too_long}">z</p>'
                         f'<p id="{longest}">w</p><p id="a-_9">v</p><p><a href="#ch01">in</a> <a href="#1a">n1</a> '
                         f'<a href="#a b">n2</a> <a href="#">n3</a> <a href="ch01">n4</a> <a href="#ch01 ">n5</a> '
                         f'<a href="#{too_long}">n6</a> <a href="javascript:x#ch01">n7</a> <a href="#aé">n8</a></p>'
                         f'<p id="aé">u</p>')
        copy = mb.rebuild(mb.check_page(page))
        for kept in ('<h2 id="ch01">A</h2>', f'<p id="{longest}">w</p>', '<p id="a-_9">v</p>', '<a href="#ch01">in</a>'):
            self.assertIn(kept, copy)
        for dropped in ("<p>x</p>", "<p>y</p>", "<p>z</p>", "<p>u</p>", *(f"<a>n{k}</a>" for k in range(1, 9))):
            self.assertIn(dropped, copy)
        self.assertNotIn("javascript", copy)
        self.check_refuses(self.page('<p id="x">a</p><p id="x">b</p>', name="twice.html"), "the id 'x' is given twice")
        code, out, err = run_main(page, "--docx")
        self.assertEqual(code, 0, err)
        texts = [p.text for p in Document(str(page.with_suffix(".docx"))).paragraphs if p.text]
        self.assertIn("in n1 n2 n3 n4 n5 n6 n7 n8", texts, "Word keeps only the text of an in-page link")

    def book(self, chapters, links=None, mark=mb.BOOK_MARK, front="<p>Summary.</p>", back=""):
        """A playlist folder's book page, with no style block (the tool sets the look), and its chapters folder, in
        the test folder (which holds pictures)."""
        (self.dir / "chapters").mkdir(exist_ok=True)
        for name, body in chapters.items():
            (self.dir / "chapters" / name).write_text(body, encoding="utf-8")
        links = [f"ch{n[:-5]}" for n in chapters] if links is None else links
        contents = "".join(f'<li><a href="#{i}">Video {i[2:]}</a></li>' for i in links)
        return self.book_page(f'<h1>The course &amp; its book</h1>{front}<nav id="contents"><h2>Contents</h2>'
                              f'<ol>{contents}</ol></nav><p>Introduction.</p>{mark}<h2>Closing</h2><p>Last words.</p>{back}')

    def book_page(self, body):
        return self.raw(page_html(body, style=""), "book.html")

    def test_a_chapter_reaches_the_book_as_its_own_page_would_be_rebuilt(self):
        body = chapter_body("01") + '<p dir="rtl">' + ARABIC + '</p><p><a href="#ch01">back</a> <b>&amp;</b></p>'
        book = self.book({"01.html": body, "02.html": chapter_body("02")})
        before = (self.dir / "chapters" / "01.html").read_bytes()
        joined = mb.rebuild(mb.check_page(book, mb.book_chapters(self.dir)))
        alone = mb.rebuild(mb.check_page(self.page(body)))
        segment = alone.split("<body>\n", 1)[1].rsplit("\n</body>", 1)[0]
        self.assertIn("<p>Introduction.</p>" + segment + chapter_body("02")[:16], joined)
        self.assertEqual((self.dir / "chapters" / "01.html").read_bytes(), before)
        self.assertEqual(joined.count("<h2 id=\"ch"), 2)

    def test_a_refused_thing_in_a_chapter_fails_with_one_line_naming_its_file(self):
        cases = {
            "a picture from outside": ({"01.html": chapter_body("01"), "02.html": '<h2 id="ch02">B</h2><img src="//host/x.jpg">'},
                                       "error: chapters\\02.html: a picture must be a file in the pictures folder"),
            "a script": ({"01.html": "<h2 id=\"ch01\">A</h2><script>x()</script>"}, "error: chapters\\01.html: the page holds <script>"),
            "an unclosed comment": ({"01.html": chapter_body("01") + "<!-- swallows", "02.html": chapter_body("02")},
                                    "error: chapters\\01.html ends in unfinished markup"),
            "a style block": ({"01.html": chapter_body("01") + "<style>@page { @bottom-center { content: '99' } }</style>"},
                              "error: chapters\\01.html: a chapter carries no style, and it gives <style> one"),
            "a style attribute": ({"01.html": chapter_body("01"), "02.html": '<h2 id="ch02">B</h2><p style="position:fixed">x</p>'},
                                  "error: chapters\\02.html: a chapter carries no style, and it gives <p> one"),
            "another chapter's id": ({"01.html": chapter_body("01") + '<p id="ch03">x</p>', "02.html": chapter_body("02"),
                                      "03.html": chapter_body("03")},
                                     'error: chapters\\01.html: a chapter may not carry id="ch03"'),
            "the contents' id": ({"01.html": chapter_body("01") + '<nav id="contents"><a href="#ch01">x</a></nav>'},
                                 'error: chapters\\01.html: a chapter may not carry id="contents"'),
            "an h3 first": ({"01.html": '<h3 id="ch01">A</h3><p>x</p>'},
                            "error: chapters\\01.html: its first element must be <h2 id=\"ch01\">, not <h3 id='ch01'>"),
            "another number on its heading": ({"01.html": '<h2 id="ch02">A</h2>'},
                                              "error: chapters\\01.html: its first element must be <h2 id=\"ch01\">, not <h2 id='ch02'>"),
            "a line break in the first heading's id": ({"01.html": '<h2 id="x&#10;error: chapters\\02.html: forged">A</h2>'},
                                                       "error: chapters\\01.html: its first element must be <h2 id=\"ch01\">, not <h2 id='x\\n"),
            "no element": ({"01.html": "<!-- a comment -->\n"}, 'error: chapters\\01.html holds no element; it must open with <h2 id="ch01">'),
            "text before the heading": ({"01.html": "Stray words " + chapter_body("01")},
                                        'error: chapters\\01.html: text comes before its first element, <h2 id="ch01">'),
            "a second h2": ({"01.html": chapter_body("01") + '<h2 id="chapter-notes">Notes</h2>'},
                            "error: chapters\\01.html: a chapter has one <h2>, its first element"),
            "an id given twice": ({"01.html": chapter_body("01") + '<p id="x">a</p><p id="x">b</p>'},
                                  "error: chapters\\01.html: the id 'x' is given twice"),
            "a line break in an id given twice": ({"01.html": chapter_body("01") + '<p id="x&#10;error: chapters\\02.html: forged">a</p>'
                                                   '<p id="x&#10;error: chapters\\02.html: forged">b</p>', "02.html": chapter_body("02")},
                                                  "error: chapters\\01.html: the id 'x\\nerror: chapters\\\\02.html: forged' is given twice"),
            "a line break in a tag name": ({"01.html": chapter_body("01"),
                                            "02.html": '<h2 id="ch02">B</h2><p error: chapters\\01.html: forged style="x">y</p>'},
                                           "error: chapters\\02.html: a chapter carries no style"),
            "a file not named by position": ({"01.html": chapter_body("01"), "intro.html": "<p>x</p>"},
                                             "error: chapters\\intro.html is not named by its position"),
            "numbers of two widths": ({"01.html": chapter_body("01"), "100.html": chapter_body("100")},
                                      "error: the chapter files' numbers differ in width"),
        }
        for why, (chapters, line) in cases.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book(chapters, links=["ch01"])
                code, out, err = run_main(book, "--book", "white")
                self.assertEqual((code, out), (1, ""), err)
                self.assertTrue(err.startswith(line), err)
                self.assertEqual(err.count("\n"), 1)
                self.assertEqual(len(err.splitlines()), 1, err)  # U+2028, U+0085, a form feed break a line too
                self.assertFalse(book.with_suffix(".pdf").exists())
        shutil.rmtree(self.dir / "chapters")
        two = {"01.html": chapter_body("01"), "02.html": chapter_body("02")}
        for mark in ('<p id="ch02">x</p>' + mb.BOOK_MARK, mb.BOOK_MARK + '<p id="ch02">x</p>'):  # before and after the chapters
            with self.subTest(mark):
                code, out, err = run_main(self.book(two, mark=mark), "--book", "white")
                self.assertEqual((code, out), (1, ""), err)
                self.assertEqual(err, "error: the book page gives <p> the id 'ch02'; an id of the form chNN is a chapter's alone\n")
            shutil.rmtree(self.dir / "chapters")
        for mark, line in ((mb.BOOK_MARK * 2, "must hold <!-- chapters --> once"), ("", "must hold <!-- chapters --> once")):
            book = self.book({"01.html": chapter_body("01")}, mark=mark)
            self.assertIn(line, run_main(book, "--book", "black")[2])
        book = self.book({"01.html": chapter_body("01"), "02.html": chapter_body("02")}, links=["ch01"])
        self.assertIn('error: the contents (the element with id="contents") has no link to #ch02',
                      run_main(book, "--book", "white")[2])
        shutil.rmtree(self.dir / "chapters")
        (self.dir / "chapters").mkdir()
        self.assertIn("holds no chapter", run_main(book, "--book", "white")[2])

    def test_a_part_the_book_does_not_name_or_a_figure_out_of_shape_fails_with_one_line_naming_its_file(self):
        ok, pic = chapter_body("01"), PICTURE.replace(" ", "%20")
        img = f'<img src="pictures/{pic}" alt="x">'
        fig = figure("1.1")
        cases = {  # chapter 01's text: the start of the one line it is refused with
            "a class the book does not name": (ok + '<p class="note">x</p>', "a chapter may not give <p> the class 'note'"),
            "a class on another element": (ok + '<div class="credit">x</div>', "a chapter may not give <div> the class 'credit'"),
            "two classes": (ok.replace('class="learn"', 'class="learn words"'), "<div> the class 'learn words'"),
            "a class in another case": (ok.replace('class="credit"', 'class="Credit"'), "<p> the class 'Credit'"),
            "an empty class": (ok + '<span class="">x</span>', "<span> the class ''"),
            "a class on the heading": (ok.replace('<h2 id="ch01">', '<h2 id="ch01" class="x">'), "<h2> the class 'x'"),
            "a figure with no size": (ok.replace(fig, fig.replace(' class="medium"', "")),
                                      "a <figure> in a chapter needs its size"),
            "a size the book does not name": (ok.replace('class="medium"', 'class="large"'), "<figure> the class 'large'"),
            "text in a figure": (ok.replace(fig, fig.replace("<img", "Look: <img")), "holds text outside them"),
            "a paragraph in a figure": (ok.replace(fig, fig.replace("<img", "<p>x</p><img")), "and this one holds <p> there"),
            "the caption first": (ok.replace(fig, f'<figure class="small"><figcaption><b>Figure 1.1.</b></figcaption>{img}</figure>'),
                                  "and this one holds <figcaption> there"),
            "no caption": (ok.replace(fig, f'<figure class="small">{img}</figure>'), "and this one ends without them"),
            "two pictures": (ok.replace(fig, fig.replace("<figcaption>", img + "<figcaption>")), "this one holds <img> there"),
            "a figure in a figure": (ok.replace(fig, f'<figure class="small"><figure class="small">{img}'), "may not hold another figure"),
            "a picture outside a figure": (ok + img, "an <img> in a chapter is a figure's first element"),
            "a picture in a caption": (ok.replace("</figcaption>", img + "</figcaption>"), "an <img> in a chapter is a figure's"),
            "a caption outside a figure": (ok + "<figcaption>x</figcaption>", "a <figcaption> in a chapter is a figure's second"),
            "a caption in a caption": (ok.replace("</figcaption>", "<figcaption>x</figcaption></figcaption>"),
                                       "a <figcaption> in a chapter is a figure's second"),
            "a caption with no bold": (ok.replace("<b>Figure 1.1.</b>", "Figure 1.1."),
                                       "figure 1.1's caption must hold its number, 1.1, in its first <b> or <strong>"),
            "another chapter's number": (ok.replace("Figure 1.1.", "Figure 2.1."), "figure 1.1's caption"),
            "1.10 for 1.1": (ok.replace("Figure 1.1.", "Figure 1.10."), "figure 1.1's caption"),
            "a leading zero": (ok.replace("Figure 1.1.", "Figure 01.1."), "figure 1.1's caption"),
            "a number of 5000 digits": (ok.replace("Figure 1.1.", "Figure " + "1" * 5000 + ".1."), "figure 1.1's caption"),
            "the number outside the bold": (ok.replace("<b>Figure 1.1.</b>", "<b>Figure</b> 1.1."), "figure 1.1's caption"),
            "a second figure numbered as the first": (ok.replace(fig, fig * 2), "figure 1.2's caption"),
            "an h1": (ok + "<h1>x</h1>", "a chapter's headings are its one <h2> and its <h3>; it may not use <h1>"),
            "an h4": (ok + "<h4>x</h4>", "it may not use <h4>"),
            "an h5": (ok + "<h5>x</h5>", "it may not use <h5>"),
            "an h6": (ok + "<h6>x</h6>", "it may not use <h6>"),
            "a long class, its echo cut": (ok + f'<p class="{"a" * 300}">x</p>',
                                           f"<p> the class '{'a' * 40}' (cut at 40 characters); the classes are"),
            "a right-to-left override in a tag name": (f"<b{chr(0x202E)}>x</b>" + ok,
                                                       'its first element must be <h2 id="ch01">, not <b\\u202e>'),
            "a figure left open": (ok + figure("1.2")[:-len("</figure>")], "error: chapters\\01.html ends inside a <figure>"),
            "no Left out line": (ok.replace('<p class="leftout">', "<p>"),
                                 'error: chapters\\01.html has no Left out line, <p class="leftout">'),
        }
        for why, (text, line) in cases.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                code, out, err = run_main(self.book({"01.html": text}), "--book", "white")
                self.assertEqual((code, out), (1, ""), err)
                self.assertTrue(err.startswith("error: chapters\\01.html"), err)
                self.assertIn(line, err)
                self.assertEqual(len(err.splitlines()), 1, err)
        cover = f'<figure class="cover">{img}<figcaption>A frame from video 1.</figcaption></figure>'
        book_cases = {
            "a style block": (None, "the book page carries no style, and it gives <style> one"),
            "a style attribute": ('<p style="color: red">x</p>', "the book page carries no style, and it gives <p> one"),
            "a class but cover": ('<p class="credit">x</p>', 'only the cover <figure> takes a class, class="cover"; <p>'),
            "cover on a paragraph": ('<p class="cover">x</p>', "<p> gives 'cover'"),
            "two covers": (cover * 2, "the book page has one cover figure at most"),
            "a figure without cover": (cover.replace(' class="cover"', ""), 'is the cover: give it class="cover"'),
            "a picture outside the cover": (img, 'on the book page a picture goes in the cover <figure class="cover">'),
        }
        for why, (front, line) in book_cases.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book({"01.html": ok}, front=front or "")
                if front is None:
                    book.write_text(book.read_text(encoding="utf-8").replace("</title>", "</title><style>p {}</style>"),
                                    encoding="utf-8")
                code, out, err = run_main(book, "--book", "white")
                self.assertEqual((code, out), (1, ""), err)
                self.assertTrue(err.startswith("error: ") and line in err and len(err.splitlines()) == 1, err)

    def test_a_chapter_or_book_page_in_the_parts_the_book_names_passes_with_or_without_its_optional_parts(self):
        ok, pic = chapter_body("01"), PICTURE.replace(" ", "%20")
        fig = figure("1.1")
        words = '<div class="words"><h3>Words to know</h3><ul><li><b>Frame</b>: one picture.</li></ul></div>'
        passing = {
            "no figure": ok.replace("<p>Figure 1.1 shows it.</p>" + fig, ""),
            "Words to know": ok.replace("</ul></div><h3>1.", "</ul></div>" + words + "<h3>1."),
            "a table and a list": ok + "<table><tr><th>Time</th></tr><tr><td>0:12</td></tr></table><ul><li>x</li></ul>",
            "a quote with no speaker line": ok + "<blockquote>\"Words.\"</blockquote>",
            "dir and lang": ok.replace('<h2 id="ch01">', '<h2 id="ch01" dir="rtl" lang="ar">') + '<div dir="rtl" lang="ar"><p>x</p></div>',
            "every size, numbered in order": ok.replace(fig, figure("1.1", "small") + figure("1.2", "medium") + figure("1.3", "full")),
            "strong in place of b": ok.replace("<b>Figure 1.1.</b>", "<strong>Figure 1.1.</strong>"),
            "the number in another script": ok.replace("<b>Figure 1.1.</b>", "<b>الشكل ١٫١</b>"),
            "the number after a word ending in a full stop": ok.replace("<b>Figure 1.1.</b>", "<b>Abb. 1.1:</b>"),
            "full-width digits and full stop": ok.replace("<b>Figure 1.1.</b>", "<b>図１．１</b>"),
            "a Limits line": ok + '<p class="leftout"><b>Limits:</b> the audio was not heard.</p>',
        }
        for why, text in passing.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book({"01.html": text, "02.html": chapter_body("02")})
                mb.check_page(book, mb.book_chapters(self.dir))
        cover = f'<figure class="cover"><img src="pictures/{pic}" alt="x"><figcaption>From video 1.</figcaption></figure>'
        mb.check_page(self.book({"01.html": ok}, front=cover), mb.book_chapters(self.dir))

    def test_the_book_look_draws_no_box_border_shading_or_outline_behind_any_text(self):
        for look, css in mb.BOOK_LOOKS.items():
            with self.subTest(look):
                page, soft = re.search(r"html, body \{ background: (#\w+)", css).group(1), "#555555" if look == "white" else "#b8b8b8"
                found = re.findall(r"([\w-]*(?:border|background|shadow|outline)[\w-]*)\s*:\s*([^;}]+?)\s*[;}]", css)
                self.assertEqual(sorted(found), sorted([("background", page), ("background", page),
                                                        ("border-collapse", "collapse"), ("border-top", f"1px solid {soft}")]))
                self.assertRegex(css, r"@page \{[^{}]*background: " + page)
                self.assertRegex(css, r"th, td \{[^{}]*border-top")

    def test_each_chapters_word_count_leaves_out_captions_and_alt_text(self):
        pic = PICTURE.replace(" ", "%20")
        book = self.book({
            "01.html": f'<h2 id="ch01">One two</h2><p class="credit">three  four</p><figure class="small">'
                       f'<img src="pictures/{pic}" alt="alt words never counted"><figcaption><b>Figure 1.1.</b> caption '
                       f'words not counted</figcaption></figure></figcaption><p class="leftout"><b>Left out:</b> nothing.'
                       f'</p>',  # a stray </figcaption> does not stop the count
            "02.html": '<h2 id="ch02" dir="rtl" lang="ar">مرحبا بالعالم</h2><p class="leftout">لا شيء</p>'})
        self.assertEqual(mb.check_page(book, mb.book_chapters(self.dir)).words, {"ch01": 7, "ch02": 4})

    def test_a_chapter_starts_a_new_page_only_when_less_than_a_third_of_the_page_is_left(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        counts = (2, 9, 4, 12, 1, 7, 15, 3, 10, 6, 13, 5)
        chapters = {f"{n:02d}.html": chapter_body(f"{n:02d}", k).replace('<p class="leftout">', f'<p class="leftout" id="end{n:02d}">')
                    for n, k in enumerate(counts, 1)}
        book = self.book(chapters, back="<p>" + "".join(f'<a href="#end{n:02d}">end</a> ' for n in range(1, len(counts))) + "</p>")
        code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        at, moved, ran_on = places(book.with_suffix(".pdf")), 0, 0
        for n in range(2, len(counts) + 1):
            (end_page, end), (page, top) = at[f"end{n - 1:02d}"], at[f"ch{n:02d}"]
            if page == end_page:
                ran_on += 1
                self.assertGreaterEqual(CONTENT - top, CONTENT / 3, f"ch{n:02d} ran on with less than a third below it")
            else:
                moved += 1  # the gap, the heading and the Left out line take about 70 points beyond the third
                self.assertEqual((page, top), (end_page + 1, 0), f"ch{n:02d} moved, so it opens the next page")
                self.assertLess(CONTENT - end, CONTENT / 3 + 90, f"ch{n:02d} moved with more than a third left")
        self.assertTrue(moved and ran_on, f"both cases are tested: {moved} moved, {ran_on} ran on")

    def test_the_cover_has_page_one_and_what_the_book_teaches_shares_page_two_with_the_contents(self):
        self.edge_or_skip()
        pic = PICTURE.replace(" ", "%20")
        front = (f'<p id="promise">After this book you will be able to read a frame.</p><figure class="cover"><img '
                 f'src="pictures/{pic}" alt="a blue frame"><figcaption>A frame from video 1.</figcaption></figure>'
                 '<p>For someone new to frames. 3 videos, 9:00 in all.</p><h2 id="teaches">What this book teaches</h2>'
                 + "<p>" + "A line of what the book teaches. " * 45 + "</p>")
        book = self.book({f"0{n}.html": chapter_body(f"0{n}") for n in (1, 2, 3)}, front=front,
                         back='<p><a href="#promise">p</a> <a href="#teaches">t</a> <a href="#contents">c</a></p>')
        code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        at = places(book.with_suffix(".pdf"))
        self.assertEqual(at["promise"][0], 1)
        self.assertEqual((at["teaches"][0], at["contents"][0]), (2, 2), "the cover has page 1; the front shares page 2")
        self.assertGreater(at["contents"][1], CONTENT * 0.4, "the fixture's front fills about half a page")
        self.assertLessEqual(at["ch01"][0], 3)

    def test_a_figure_lands_on_the_page_of_the_paragraph_before_it(self):
        self.edge_or_skip()  # medium and full only: a small figure floats, which no break rule holds (module notes)
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        points = "".join("<p>Filler words of the point.</p>" * (k % 5) + f'<p id="p{k}">Figure 1.{k} shows it.</p>'
                         + figure(f"1.{k}", ("full", "medium")[k % 2], extra=f' id="f{k}"') for k in range(1, 13))
        book = self.book({"01.html": f'<h2 id="ch01">Figures</h2>{points}<p class="leftout"><b>Left out:</b> nothing.</p>'},
                         back="<p>" + "".join(f'<a href="#p{k}">p</a> <a href="#f{k}">f</a> ' for k in range(1, 13)) + "</p>")
        code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        at = places(book.with_suffix(".pdf"))
        for k in range(1, 13):
            self.assertEqual(at[f"p{k}"][0], at[f"f{k}"][0], f"figure 1.{k}")
        self.assertTrue(any(at[f"p{k}"][1] < 1 for k in range(1, 13)), "some figure took its paragraph to a new page")

    def test_a_long_words_to_know_list_leaves_no_page_under_half_full(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        terms = "".join(f'<li id="w{k}"><b>Term {k}</b>: what it means, in plain words.</li>' for k in range(1, 61))
        second = chapter_body("02").replace("</ul></div><h3>1.", f'</ul></div><div class="words"><h3>Words to know</h3>'
                                            f"<ul>{terms}</ul></div><h3>1.", 1)
        book = self.book({"01.html": chapter_body("01"), "02.html": second},
                         back="<p>" + "".join(f'<a href="#w{k}">w</a> ' for k in range(1, 61)) + "</p>")
        code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        at, lowest = places(book.with_suffix(".pdf")), {}
        self.assertEqual(at["w1"][0], at["ch02"][0], "the list starts under its chapter's heading, not on a page of its own")
        for k in range(1, 61):
            page, depth = at[f"w{k}"]
            lowest[page] = max(lowest.get(page, 0), depth)
        self.assertGreater(len(lowest), 1, "the list runs across pages")
        for page in sorted(lowest)[:-1]:
            self.assertGreater(lowest[page], CONTENT / 2, f"page {page} is less than half full")

    def test_chapter_pages_walks_a_nested_page_tree_and_reads_the_named_destinations(self):
        page = "<</Type /Page\n/MediaBox [0 0 612 792]\n/Parent {} 0 R>>"
        objects = {1: "<</Type /Catalog\n/Pages 2 0 R\n/Dests 9 0 R>>",
                   2: "<</Type /Pages\n/Count 4\n/Kids [3 0 R 8 0 R]>>",
                   3: "<</Type /Pages\n/Count 3\n/Kids [4 0 R 5 0 R]\n/Parent 2 0 R>>",
                   4: page.format(3), 5: "<</Type /Pages\n/Count 2\n/Kids [6 0 R 7 0 R]\n/Parent 3 0 R>>",
                   6: page.format(5), 7: page.format(5), 8: page.format(2),
                   9: "<</ch01 [7 0 R /XYZ 6 779.25 0]\n/ch02 [8 0 R /XYZ 6 779.25 0]\n/intro [4 0 R /XYZ 6 700 0]>>"}
        pdf = self.dir / "tree.pdf"
        pdf.write_bytes(fake_pdf(objects, 1))
        self.assertEqual(mb.chapter_pages(pdf, ["ch01", "ch02"]), ({"ch01": 3, "ch02": 4}, 4))
        with self.assertRaises(mb.BriefError) as cm:
            mb.chapter_pages(pdf, ["ch01", "ch03"])
        self.assertIn('no place for #ch03: its chapter\'s first heading must carry id="ch03"', str(cm.exception))
        for kids in ("[4 0 R 2 0 R]", "[4 0 R 5 0 R 5 0 R]"):  # back to the root; one node listed twice
            pdf.write_bytes(fake_pdf({**objects, 3: f"<</Type /Pages\n/Count 3\n/Kids {kids}\n/Parent 2 0 R>>"}, 1))
            with self.subTest(kids):
                with self.assertRaises(mb.BriefError) as cm:
                    mb.chapter_pages(pdf, ["ch01"])
                self.assertIn("could not be read", str(cm.exception))
        pdf.write_bytes(b"%PDF-1.7\nnot a pdf this reader knows")
        with self.assertRaises(mb.BriefError):
            mb.chapter_pages(pdf, ["ch01"])

    def test_a_book_whose_second_print_moves_a_chapter_fails_and_writes_no_book(self):
        book = self.book({"01.html": chapter_body("01"), "02.html": chapter_body("02")})
        book.with_suffix(".pdf").write_bytes(b"earlier")

        def fake_print(page, text, out, seconds):
            self.assertEqual(seconds, mb.BOOK_SECONDS)
            out.write_bytes(b"%PDF-")
        landed = [({"ch01": 3, "ch02": 5}, 6), ({"ch01": 3, "ch02": 6}, 7)]
        with mock.patch.object(mb, "make_pdf", side_effect=fake_print), \
                mock.patch.object(mb, "chapter_pages", side_effect=landed):
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 1)
        self.assertEqual(err, "error: on the second print ch02 moved from page 5 to page 6, so no book was written\n")
        self.assertEqual(book.with_suffix(".pdf").read_bytes(), b"earlier")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "book.pdf", "chapters", "pictures"])

    def test_a_book_in_each_look_lands_every_chapter_on_the_page_its_contents_name(self):
        self.edge_or_skip()
        book = self.book({f"{n:02d}.html": chapter_body(f"{n:02d}", paragraphs=70) for n in (1, 2, 3)})
        ids = ["ch01", "ch02", "ch03"]
        for look in ("white", "black"):
            with self.subTest(look), mock.patch.object(mb, "make_pdf", wraps=mb.make_pdf) as printer:
                code, out, err = run_main(book, "--book", look)
                self.assertEqual(code, 0, err)
                pdf = book.with_suffix(".pdf")
                pages, count = mb.chapter_pages(pdf, ids)
                words = mb.check_page(book, mb.book_chapters(self.dir)).words
                self.assertEqual(out, f"{pdf}\n{count} pages; chapters start on "
                                 + ", ".join(f"page {pages[i]} ({i})" for i in ids) + "\n"
                                 + "words: " + ", ".join(f"{i} {words[i]}" for i in ids) + "\n")
                self.assertGreater(count, 8, "a page tree this long nests, so the walk is tested")
                self.assertEqual(sorted(pages.values()), list(pages.values()))
                self.assertEqual(printer.call_count, 2)
                final = printer.call_args_list[1].args[1]
                self.assertIn(mb.BOOK_LOOKS[look], final)
                for i in ids:  # the contents number equals the page the PDF puts the chapter on
                    self.assertRegex(final, rf'<a href="#{i}">[^<]*</a><span class="page">{pages[i]}</span>')
                data = pdf.read_bytes()
                self.assertEqual(len(re.findall(rb"/Subtype /Link[^>]*?/Dest /ch0\d", data)), 3, "each line links")
                self.assertNotIn(b"file:", data)
                self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "book.pdf", "chapters", "pictures"])

    def test_a_book_page_is_made_only_by_book_and_a_book_has_no_word_form(self):
        book = self.book({"01.html": chapter_body("01")})
        for flag in ("--pdf", "--docx"):
            with self.subTest(flag):
                code, out, err = run_main(book, flag)
                self.assertEqual((code, out), (1, ""))
                self.assertEqual(err, "error: this page holds <!-- chapters -->, so it is a playlist's book: make it with "
                                      "--book white or --book black\n")
        with mock.patch.object(mb, "find_edge", return_value=None):
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual((code, out), (1, ""))
        self.assertEqual(err, "error: Microsoft Edge was not found on this machine, so no book can be made here; "
                              "a book has no Word form\n")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "chapters", "pictures"])

    def test_with_short_chapters_the_cover_has_page_one_and_the_rest_runs_on(self):
        self.edge_or_skip()
        for n in (1, 2, 3):
            (self.dir / "chapters").mkdir(exist_ok=True)
            (self.dir / "chapters" / f"0{n}.html").write_text(f'<h2 id="ch0{n}">Video {n}</h2><p>One paragraph.</p>'
                                                              '<p class="leftout"><b>Left out:</b> nothing.</p>',
                                                              encoding="utf-8")
        contents = "".join(f'<li><a href="#ch0{n}">Video {n}</a></li>' for n in (1, 2, 3))
        book = self.book_page(f'<h1>Book</h1><p>Summary. <a href="#contents">Contents</a>, <a href="#intro">Introduction</a></p>'
                              f'<nav id="contents"><h2>Contents</h2><ol>{contents}</ol></nav><h2 id="intro">Introduction</h2>'
                              f"<p>Words.</p>{mb.BOOK_MARK}<h2>Closing</h2><p>Last words.</p>")
        ids = ["contents", "intro", "ch01", "ch02", "ch03"]
        for look in ("white", "black"):
            with self.subTest(look):
                code, out, err = run_main(book, "--book", look)
                self.assertEqual(code, 0, err)
                pages, count = mb.chapter_pages(book.with_suffix(".pdf"), ids)
                self.assertEqual(pages["contents"], 2, "the cover, before the first <h2>, has page 1 to itself")
                self.assertEqual(pages["intro"], 2, "the contents forces no page after it")
                self.assertEqual(pages["ch01"], 2, "a chapter runs on")
                self.assertEqual(count, max(pages.values()), "nothing forced a page after the last chapter")

    def test_a_book_whose_contents_titles_end_at_the_right_edge_prints_in_both_looks(self):
        self.edge_or_skip()
        self.fonts_or_skip("segoeui.ttf")  # in another font this book prints with or without the fixed-width rule
        (self.dir / "chapters").mkdir()
        for n in range(1, 25):
            (self.dir / "chapters" / f"{n:02d}.html").write_text(f'<h2 id="ch{n:02d}">Video {n}</h2><p>One paragraph.</p>'
                                                                 '<p class="leftout"><b>Left out:</b> nothing.</p>',
                                                                 encoding="utf-8")
        # on Edge 158 titles of 131 to 134 fail without the fixed width ("000" wraps, "2" does not): the white spread
        # in steps of 3 still meets that band of 4 if another Edge or font build moves it within the spread
        for look, lengths in (("white", range(121, 146, 3)), ("black", (133,))):
            for length in lengths:
                with self.subTest(look=look, length=length):
                    contents = "".join(f'<li><a href="#ch{n:02d}">{"i" * length}</a></li>' for n in range(1, 25))
                    book = self.book_page(f'<h1>Book</h1><nav id="contents"><ol>{contents}</ol></nav>{mb.BOOK_MARK}'
                                          "<h2>Closing</h2>")
                    code, out, err = run_main(book, "--book", look)
                    self.assertEqual(code, 0, err)

    def test_a_table_keeps_its_short_words_whole_beside_a_long_unbroken_cell(self):
        self.edge_or_skip()
        self.fonts_or_skip("segoeui.ttf")  # a row's height is measured in the book's own table font
        heads = ["Time", "Clock", "Exposure", "Shot", "Lens", "Note"]
        rows = [heads[:-1] + ["x" * 120]] + [["Time", "00:12", "Exposure", "f/2.8", "Lens", "Wide"]] * 3
        table = ('<table><tr id="rh">' + "".join(f"<th>{h}</th>" for h in heads) + "</tr>"
                 + "".join(f'<tr id="r{k}">' + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for k, row in enumerate(rows))
                 + '</table><p id="after">After the table.</p>')
        book = self.book({"01.html": f'<h2 id="ch01">Tables</h2>{table}<p class="leftout"><b>Left out:</b> nothing.</p>'},
                         back="<p>" + " ".join(f'<a href="#{i}">r</a>' for i in ("rh", "r0", "r1", "r2", "r3", "after")) + "</p>")
        for look in ("white", "black"):
            with self.subTest(look):
                code, out, err = run_main(book, "--book", look)
                self.assertEqual(code, 0, err)
                at = places(book.with_suffix(".pdf"))
                for top, below in (("rh", "r0"), ("r1", "r2"), ("r2", "r3"), ("r3", "after")):
                    self.assertEqual(at[top][0], at[below][0], "the fixture's table sits on one page")
                    # one line of 13px text with its padding is about 21 points; a word broken in two is about 36
                    self.assertLess(at[below][1] - at[top][1], 28, f"row {top} is one line tall: no word broke")


if __name__ == "__main__":
    unittest.main(verbosity=2)
