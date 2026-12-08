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
from html.parser import HTMLParser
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
REFUSED_PICTURE = "a picture must be a file in the pictures folder"


def python_sees_a_picture(text):
    """True when this Python's html.parser reads an <img> from outside the pictures folder in text. Later Python 3.13
    releases read <!--> and --!> the way a browser does, so the picture such a shape hides is in plain sight and the
    page is refused; earlier ones read it as a comment and the rebuilt copy drops it. Either way it never reaches Edge."""
    seen = []

    class Tags(HTMLParser):
        def handle_starttag(self, tag, attrs):
            if tag == "img" and not (dict(attrs).get("src") or "").startswith("pictures/"):
                seen.append(tag)
        handle_startendtag = handle_starttag
    parser = Tags()
    parser.feed(text)
    parser.close()
    return bool(seen)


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


def figure(number, src=PICTURE.replace(" ", "%20"), crop="10 10 70 80"):
    prefix = f"V{int(number.split('.')[0]):02d}"
    return (f'<figure><img src="pictures/{src}" alt="a blue frame" data-crop="{crop}"><figcaption><b>Figure {number}.</b> '
            f"The frame to look at. ({prefix} 0:12)</figcaption></figure>")


END = ('<div class="end"><h3 id="ch{nn}-end">Chapter conclusion</h3><p>The lesson, wrapped up.</p><h4>Check yourself</h4>'
       '<ol><li>What is the lesson?</li><li>Where is it used?</li></ol></div>')
LEFT_OUT = '<p class="leftout"><b>Left out:</b> nothing.</p>'


def chapter_body(nn, paragraphs=3):
    """A chapter in the parts PLAYLIST.md section 5 names (revision 3), with one section and one figure."""
    return (f'<h2 id="ch{nn}">Video {nn}: Less &lt; more</h2><p class="credit">Channel: Chan. Link: '
            f"<code>https://youtu.be/abcDEF12345</code>. Length: 3:00. Posted: 2026-01-01.</p>"
            '<div class="learn"><h3>What you will learn</h3><ul><li>One thing.</li><li>Another.</li></ul></div>'
            f'<h3 id="ch{nn}-s1">The lesson</h3><h4>1. The lesson.</h4>'
            + "".join(f"<p>Point {k} of video {nn}, with its time.</p>" for k in range(paragraphs))
            + f'<blockquote>"The exact words." <span class="who">Speaker not named, (V{nn} 0:12)</span></blockquote>'
            + f"<p>Figure {int(nn)}.1 shows it.</p>" + figure(f"{int(nn)}.1") + END.format(nn=nn) + LEFT_OUT)


def bare_chapter(nn, middle):
    """A chapter of the least revision 3 asks: its heading, one section holding middle, its conclusion, Left out."""
    return f'<h2 id="ch{nn}">Video {int(nn)}</h2><h3 id="ch{nn}-s1">The part</h3>{middle}' + END.format(nn=nn) + LEFT_OUT


def places(pdf):
    """{id: (page, depth)} for every named destination (chapter_pages; Edge writes one only for an id a link names)."""
    found = re.findall(rb"/(" + mb.IN_PAGE.encode() + rb")\s*\[\s*\d+\s+0\s+R\s*/XYZ", pdf.read_bytes())
    return mb.chapter_pages(pdf, [k.decode() for k in found])[0]


CONTENT = 9.2 * 72  # the book's content height in points: the 11 in page less two 0.9 in margins (BOOK_STYLE)
# text after a figure in paragraphs of several lines, so each move the dead-space pass makes brings up a good share
AFTER = "".join(f"<p>Point {k} after the figure. " + "Words of the point, said plainly and at length. " * 8 + "</p>"
                for k in range(6))


def drawn_widths(pdf):
    """The width in inches of every picture the PDF draws: Edge draws in device units under one outer scale."""
    widths = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf.read_bytes(), re.S):
        try:
            s = zlib.decompress(m.group(1))
        except zlib.error:
            continue
        outer = re.match(rb"\s*([-\d.]+) 0 0 [-\d.]+ [-\d.]+ [-\d.]+ cm", s)
        scale = float(outer.group(1)) if outer else 1
        widths += [float(a) * scale / 72 for a in
                   re.findall(rb"([-\d.]+) 0 0 [-\d.]+ [-\d.]+ [-\d.]+ cm(?:(?!\nQ\n).)*?/X\d+ Do", s, re.S)]
    return widths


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


def unpacked(data):
    out = []
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", data, re.S):
        try:
            out.append(zlib.decompress(m.group(1)))
        except zlib.error:
            out.append(m.group(1))
    return out


def page_texts(pdf):
    """Each page's drawn text, in page order, as pdf_text reads it through each font's map."""
    data = pdf.read_bytes()
    objs = {int(n): b for n, b in re.findall(rb"(\d+) 0 obj\s*(.*?)endobj", data, re.S)}

    def leaves(n):
        if b"/Type /Pages" not in objs[n]:
            return [n]
        kids = re.search(rb"/Kids\s*\[(.*?)\]", objs[n], re.S).group(1)
        return [leaf for k in re.findall(rb"(\d+)\s+0\s+R", kids) for leaf in leaves(int(k))]
    root = int(re.findall(rb"/Root (\d+) 0 R", data)[-1])
    out = []
    for p in leaves(int(re.search(rb"/Pages (\d+) 0 R", objs[root]).group(1))):
        refs = re.search(rb"/Contents\s*(\[[^\]]*\]|\d+ 0 R)", objs[p]).group(1)
        drawn = b"".join(objs[int(r)] + b"endobj" for r in re.findall(rb"(\d+)\s+0\s+R", refs))
        out.append(pdf_text(data, drawn))
    return out


def pdf_text(data, drawn=None):
    """The text a PDF draws (or only the objects in drawn, such as one page's content), decoded once through each
    font's ToUnicode map (Edge writes Identity-H fonts)."""
    streams = unpacked(data)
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
    hexes = [h for s in (streams if drawn is None else unpacked(drawn)) if b"BT" in s
             for h in re.findall(rb"<([0-9A-Fa-f]+)>\s*Tj", s)]
    return ["".join(cmap.get(int(h[i:i + 4], 16), "") for h in hexes for i in range(0, len(h), 4)) for cmap in maps]


class MakeBriefTest(unittest.TestCase):
    def setUp(self):
        # resolved: on a Mac the temp folder is reached through a link (/var -> /private/var) and the tool names the real path
        self.dir = Path(tempfile.mkdtemp(prefix="make-brief-test ")).resolve() / "Тест брифа"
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

    def test_on_linux_edge_is_looked_for_on_the_path_and_the_windows_registry_is_never_read(self):
        # winreg exists only on Windows: on Linux the import ended every Edge lookup with ModuleNotFoundError
        found = {"microsoft-edge-stable": None, "microsoft-edge": "/usr/bin/microsoft-edge"}
        with (mock.patch.object(mb.sys, "platform", "linux"), mock.patch.dict(sys.modules, {"winreg": None}),
              mock.patch.object(mb.shutil, "which", side_effect=found.get)):
            self.assertEqual(mb.find_edge(), Path("/usr/bin/microsoft-edge"))
            found["microsoft-edge"] = None
            self.assertIsNone(mb.find_edge())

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
                text = shape("http://127.0.0.1:9")
                if python_sees_a_picture(text):
                    self.refused(self.raw(text), REFUSED_PICTURE)
                else:
                    self.assert_copy_names_only_pictures(self.raw(text))

    def test_a_unc_or_file_picture_hidden_in_such_markup_never_reaches_the_copy(self):
        # read from the rebuilt copy only: no test opens a UNC path, so nothing tries SMB to any host
        for src in ("file://unc.invalid/share/U.jpg", r"\\unc.invalid\share\F.jpg", "file:///C:/Windows/x.jpg"):
            for body in (f'<!--> <img src="{src}"> -->', f'<![CDATA[ x><img src="{src}"> ]]>',
                         f'<!-- --!> <img src="{src}"> -->'):
                with self.subTest(src=src, body=body):
                    if python_sees_a_picture(body):
                        self.refused(self.page(f"<p>x</p>{body}"), REFUSED_PICTURE)
                    else:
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

    def test_a_frame_with_a_comment_and_no_jfif_header_goes_into_the_word_file(self):
        # ffmpeg writes some frames as SOI, then a comment ("Lavc..."), with no JFIF header; python-docx refuses those
        plain = (self.dir / "pictures" / PICTURE).read_bytes()
        self.assertEqual(plain[2:4], b"\xff\xe0")  # Pillow's JFIF header, cut out below
        frame = b"\xff\xd8\xff\xfe\x00\x0fLavc63.1.101\x00" + plain[4 + int.from_bytes(plain[4:6], "big"):]
        (self.dir / "pictures" / "V1 00h01m01s000.jpg").write_bytes(frame)
        from docx.image.exceptions import UnrecognizedImageError
        with self.assertRaises(UnrecognizedImageError):  # the fixture really is a frame python-docx refuses
            Document().add_picture(str(self.dir / "pictures" / "V1 00h01m01s000.jpg"))
        page = self.page('<p>x</p><img src="pictures/V1%2000h01m01s000.jpg">')
        code, out, err = run_main(page, "--docx")
        self.assertEqual((code, err), (0, ""))
        doc = Document(page.with_suffix(".docx"))
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual((self.dir / "pictures" / "V1 00h01m01s000.jpg").read_bytes(), frame)  # the frame is left as it was
        same = self.page(f'<p>x</p><img src="pictures/{PICTURE.replace(" ", "%20")}">', name="the same with JFIF.html")
        self.assertEqual(run_main(same, "--docx")[0], 0)
        twin = Document(same.with_suffix(".docx"))
        self.assertEqual(len(doc.paragraphs), len(twin.paragraphs))  # no stray empty paragraph
        self.assertEqual((doc.inline_shapes[0].width, doc.inline_shapes[0].height),
                         (twin.inline_shapes[0].width, twin.inline_shapes[0].height))  # read as the same picture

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
                    text = shape(listener.url)
                    code, out, err = run_main(self.raw(text), "--pdf")
                    if python_sees_a_picture(text):
                        self.assertEqual(code, 1, err)
                        self.assertIn(REFUSED_PICTURE, err)
                    else:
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
                if python_sees_a_picture(text):  # a hidden picture, in plain sight to this Python
                    with self.assertRaisesRegex(mb.BriefError, REFUSED_PICTURE):
                        mb.check_page(self.raw(text))
                    continue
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

    def book(self, chapters, cover="", front="<p>Introduction.</p>", back="", handoffs=None, mark=mb.BOOK_MARK,
             title="The course &amp; its book"):
        """A playlist folder's book page in revision 3's parts, with no style block (the tool sets the look), and its
        chapters folder, in the test folder (which holds pictures). handoffs: the chapters to give one, else every one."""
        (self.dir / "chapters").mkdir(exist_ok=True)
        for name, body in chapters.items():
            (self.dir / "chapters" / name).write_text(body, encoding="utf-8")
        given = [f"ch{n[:-5]}" for n in chapters] if handoffs is None else handoffs
        notes = "".join(f'<p data-after="{i}">From video {i[2:]}, <b>on</b> to the next.</p>' for i in given)
        return self.book_page(
            f'<div class="cover"><p class="series">The series</p><h1>{title}</h1><p>A book made from videos.</p>{cover}'
            '<p class="facts">Chan, three videos, made today</p></div><nav id="contents"><h2>Contents</h2></nav>'
            f'<h2>What this book teaches</h2>{front}{mark}<div id="handoffs">{notes}</div><h2 id="conclusion">Conclusion</h2>'
            '<h3 id="conclusion-s1">The key points</h3><p>Last words.</p><h2 id="glossary">Glossary</h2>'
            f"<ul><li><b>Frame:</b> one picture.</li></ul><h2>Sources</h2><p>Every video.</p>{back}")

    def book_page(self, body, lang="en"):
        return self.raw(page_html(body, style="").replace('<html lang="sr">', f'<html lang="{lang}">'), "book.html")

    def cover(self, crop="0 0 100 100"):
        return f'<figure><img src="pictures/{PICTURE.replace(" ", "%20")}" alt="a blue frame" data-crop="{crop}"></figure>'

    def made(self, book, look="white"):
        """main with --book, as a user runs it, with every print's copy kept: (code, out, err, copies)."""
        with mock.patch.object(mb, "make_pdf", wraps=mb.make_pdf) as printer:
            code, out, err = run_main(book, "--book", look)
        return code, out, err, [c.args[1] for c in printer.call_args_list]

    def refuses(self, book, line, start="error: "):
        before = sorted(p.name for p in self.dir.iterdir())
        with mock.patch.object(mb, "find_edge", return_value=Path("edge.exe")):  # each refusal comes before a print
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual((code, out), (1, ""), err)
        self.assertTrue(err.startswith(start), err)
        self.assertIn(line, err)
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before, "a refused book leaves no file")

    def test_a_chapter_reaches_the_book_as_its_own_page_would_be_rebuilt(self):
        body = chapter_body("01").replace(END.format(nn="01"), '<p dir="rtl">' + ARABIC + '</p><p><a href="#ch01">back</a> '
                                          '<b>&amp;</b></p>' + END.format(nn="01"))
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
            "an id given twice": ({"01.html": chapter_body("01").replace("<h4>1.", '<h3 id="ch01-s1">Again</h3><h4>1.')},
                                  "error: chapters\\01.html: the id 'ch01-s1' is given twice"),
            "a line break in an id": ({"01.html": chapter_body("01") + '<p id="x&#10;error: chapters\\02.html: forged">a</p>',
                                       "02.html": chapter_body("02")},
                                      "error: chapters\\01.html: a chapter may not carry id=\"x\\nerror: chapters"),
            "a line break in a tag name": ({"01.html": chapter_body("01"),
                                            "02.html": '<h2 id="ch02">B</h2><p error: chapters\\01.html: forged style="x">y</p>'},
                                           "error: chapters\\02.html: a chapter carries no style"),
            "a file not named by position": ({"01.html": chapter_body("01"), "intro.html": "<p>x</p>"},
                                             "error: chapters\\intro.html is not named by its position"),
            "numbers of two widths": ({"01.html": chapter_body("01"), "100.html": chapter_body("100")},
                                      "error: the chapter files' numbers differ in width"),
        }
        for why, (chapters, line) in cases.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book(chapters, handoffs=[f"ch{n[:-5]}" for n in chapters if mb.CHAPTER_NAME.fullmatch(n)])
                self.refuses(book, "", start=line)
        shutil.rmtree(self.dir / "chapters")
        for mark in (mb.BOOK_MARK * 2, ""):
            self.refuses(self.book({"01.html": chapter_body("01")}, mark=mark), "must hold <!-- chapters --> once")
        shutil.rmtree(self.dir / "chapters")
        (self.dir / "chapters").mkdir()
        self.refuses(self.book_page("<p>x</p>" + mb.BOOK_MARK), "holds no chapter")

    def test_each_refusal_of_a_chapters_parts_fails_with_one_line_naming_its_file(self):
        ok, pic = chapter_body("01"), PICTURE.replace(" ", "%20")
        img = f'<img src="pictures/{pic}" alt="x" data-crop="0 0 100 100">'
        fig = figure("1.1")
        end = END.format(nn="01")
        cases = {  # chapter 01's text: what its one line says
            "a class the book does not name": (ok + '<p class="note">x</p>', "a chapter may not give <p> the class 'note'"),
            "a class on another element": (ok + '<div class="credit">x</div>', "a chapter may not give <div> the class 'credit'"),
            "two classes": (ok.replace('class="learn"', 'class="learn words"'), "<div> the class 'learn words'"),
            "a class in another case": (ok.replace('class="credit"', 'class="Credit"'), "<p> the class 'Credit'"),
            "an empty class": (ok + '<span class="">x</span>', "<span> the class ''"),
            "a class on the heading": (ok.replace('<h2 id="ch01">', '<h2 id="ch01" class="x">'), "<h2> the class 'x'"),
            "a class on a figure": (ok.replace("<figure>", '<figure class="wide">'), "<figure> the class 'wide'; the classes"),
            "revision 2's size on a figure": (ok.replace("<figure>", '<figure class="medium">'),
                                              "<figure> the class 'medium': short, small, medium and full are revision 2's names"),
            "revision 2's In short": (ok.replace('<div class="end">', '<div class="short">'),
                                      "<div> the class 'short': short, small, medium and full are revision 2's names"),
            "an id outside the chapter's own": (ok + '<p id="intro">x</p>', 'a chapter may not carry id="intro"; its ids are its own'),
            "a section number with a leading zero": (ok.replace('id="ch01-s1"', 'id="ch01-s01"'), 'a chapter may not carry id="ch01-s01"'),
            "a section id on a paragraph": (ok.replace("<p>Point 0", '<p id="ch01-s2">Point 0'), "the id 'ch01-s2' belongs on an <h3>"),
            "an h3 that is no part": (ok.replace("<h4>1.", "<h3>Loose</h3><h4>1."), "an <h3> in a chapter is a label in the learn"),
            "a section inside a div": (ok.replace('<h3 id="ch01-s1">The lesson</h3>', '<div><h3 id="ch01-s1">The lesson</h3></div>'),
                                       "a section's <h3> stands outside every <div>"),
            "sections out of order": (ok.replace('id="ch01-s1"', 'id="ch01-s2"'), "count from ch01-s1 in order: ch01-s1 comes next"),
            "a second section numbered as the first": (ok.replace("<p>Figure", '<h3 id="ch01-s3">More</h3><p>Figure'),
                                                       "ch01-s2 comes next, not 'ch01-s3'"),
            "the conclusion's h3 outside its div": (ok.replace('<div class="end"><h3 id="ch01-end">Chapter conclusion</h3>',
                                                               '<h3 id="ch01-end">Chapter conclusion</h3><div class="end">'),
                                                    "an <h3> in a chapter is a label"),
            "an h4 before the first section": (ok.replace('<h3 id="ch01-s1">The lesson</h3>', "<h4>0. Early.</h4>"
                                                          '<h3 id="ch01-s1">The lesson</h3>'), "a point's <h4> comes after"),
            "an h1": (ok + "<h1>x</h1>", "a chapter's headings are its one <h2>, its <h3> and its <h4>; it may not use <h1>"),
            "an h5": (ok + "<h5>x</h5>", "it may not use <h5>"),
            "an h6": (ok + "<h6>x</h6>", "it may not use <h6>"),
            "no section": (ok.replace('<h3 id="ch01-s1">The lesson</h3><h4>1. The lesson.</h4>', ""),
                           'a chapter has at least one section, <h3 id="ch01-s1">'),
            "no conclusion": (ok.replace(end, ""), 'a chapter has exactly one conclusion, <div class="end">, and this one has 0'),
            "two conclusions": (ok.replace(end, end + '<div class="end"><p>Again.</p></div>'), "and this one has 2"),
            "the conclusion before the last section": (ok.replace(end, end + '<h3 id="ch01-s2">Late</h3>'),
                                                       "stands at the chapter's top level after its last section"),
            "the conclusion inside a div": (ok.replace(end, f"<div>{end}</div>"), "stands at the chapter's top level"),
            "one question": (ok.replace("<li>Where is it used?</li>", ""), "an <ol> of exactly two <li>"),
            "three questions": (ok.replace("<li>Where is it used?</li>", "<li>Where?</li><li>When?</li>"), "exactly two <li>"),
            "no paragraph in the conclusion": (ok.replace("<p>The lesson, wrapped up.</p>", ""), "at least one <p>"),
            "a figure in the conclusion": (ok.replace("<p>The lesson, wrapped up.</p>", "<p>Wrapped.</p>" + figure("1.2")),
                                           "and no figure or quote"),
            "a quote in the conclusion": (ok.replace("<p>The lesson, wrapped up.</p>", "<p>Wrapped.</p><blockquote>x</blockquote>"),
                                          "and no figure or quote"),
            "a second h4 inside a paragraph of the conclusion": (ok.replace("<p>The lesson, wrapped up.</p>",
                                                                            "<p>The lesson, wrapped up.<h4>Again</h4></p>"),
                                                                 "then one <h4> and an <ol> of exactly two <li>"),
            "a second h4 inside a question": (ok.replace("<li>Where is it used?</li>", "<li><h4>Again</h4>Where?</li>"),
                                              "then one <h4> and an <ol> of exactly two <li>"),
            "a title": (ok + "<title>Lost words</title>", "a chapter carries no <title>; its title is its <h2>"),
            **{f"a {tag} element": (ok.replace("<p>Point 0", f'<{tag} dir="rtl"></{tag}><p>Point 0'),
                                    f"a chapter is a fragment and carries no <{tag}>") for tag in ("html", "head", "body")},
            "I after a hyphen in a lowercase word": (ok.replace("<p>Point 0 of video 01", "<p>Use a sub-I key at 0"),
                                                     'never says "I" outside a quote'),
            "a lowercase word ending in 250 capitals before I": (ok.replace("<p>Point 0 of video 01", "<p>b" + "B" * 250 + " I tried 0"),
                                                                 'never says "I" outside a quote'),
            "elements nested 1500 deep": (ok.replace("<p>Point 0 of video 01, with its time.</p>",
                                                     "<p>" + "<span>" * 1500 + "x" + "</span>" * 1500 + "</p>"),
                                          "its elements nest deeper than the tool can read; nest them less"),
            "words outside every element": (ok.replace('<h3 id="ch01-s1">The lesson</h3>', '<h3 id="ch01-s1">The lesson</h3>Loose words.'),
                                            "a chapter's words stand inside its elements, such as a <p>; this one has words "
                                            "outside every element"),
            "the conclusion's heading second": (ok.replace('<div class="end"><h3 id="ch01-end">Chapter conclusion</h3><p>',
                                                           '<div class="end"><p>x</p><h3 id="ch01-end">Chapter conclusion</h3><p>'),
                                                'holds <h3 id="ch01-end">'),
            "text after the conclusion": (ok.replace(LEFT_OUT, "<p>More.</p>" + LEFT_OUT),
                                          'a chapter ends with its Left out line, <p class="leftout">, after its conclusion'),
            "no Left out line": (ok.replace(LEFT_OUT, ""), "a chapter ends with its Left out line"),
            "text in a figure": (ok.replace(fig, fig.replace("<img", "Look: <img")), "holds text outside them"),
            "a paragraph in a figure": (ok.replace(fig, fig.replace("<img", "<p>x</p><img")), "and this one holds <p> there"),
            "the caption first": (ok.replace(fig, f"<figure><figcaption><b>Figure 1.1.</b></figcaption>{img}</figure>"),
                                  "and this one holds <figcaption> there"),
            "no caption": (ok.replace(fig, f"<figure>{img}</figure>"), "and this one ends without them"),
            "two pictures": (ok.replace(fig, fig.replace("<figcaption>", img + "<figcaption>")), "this one holds <img> there"),
            "a figure in a figure": (ok.replace(fig, f"<figure><figure>{img}"), "may not hold another figure"),
            "a picture outside a figure": (ok + img, "an <img> in a chapter is a figure's first element"),
            "a picture in a caption": (ok.replace("</figcaption>", img + "</figcaption>"), "an <img> in a chapter is a figure's"),
            "a caption outside a figure": (ok + "<figcaption>x</figcaption>", "a <figcaption> in a chapter is a figure's second"),
            "a caption with no bold": (ok.replace("<b>Figure 1.1.</b>", "Figure 1.1."),
                                       "figure 1.1's caption must hold its number, 1.1, in its first <b> or <strong>"),
            "another chapter's number": (ok.replace("Figure 1.1.", "Figure 2.1."), "figure 1.1's caption"),
            "1.10 for 1.1": (ok.replace("Figure 1.1.", "Figure 1.10."), "figure 1.1's caption"),
            "a leading zero": (ok.replace("Figure 1.1.", "Figure 01.1."), "figure 1.1's caption"),
            "a second figure numbered as the first": (ok.replace(fig, fig * 2), "figure 1.2's caption"),
            "a picture with no crop": (ok.replace(' data-crop="10 10 70 80"', ""),
                                       "a picture's data-crop is four whole numbers from 0 to 100, one space apart: its left, top, "
                                       "right and bottom edges, left below right and top below bottom; this one gives none"),
            "a pair of one figure": (ok.replace(fig, f'<div class="pair">{fig}</div>'), '<div class="pair"> holds exactly two figures'),
            "a pair holding a paragraph": (ok.replace(fig, f'<div class="pair">{fig}<p>x</p>{figure("1.2")}</div>'),
                                           '<div class="pair"> holds exactly two figures'),
            "a pair holding text": (ok.replace(fig, f'<div class="pair">{fig} and {figure("1.2")}</div>'), "holds exactly two figures"),
            "a pair in a pair": (ok.replace(fig, f'<div class="pair"><div class="pair">{fig}{figure("1.2")}</div></div>'),
                                 "and is never inside another"),
            "a time with a leading zero": (ok.replace("<p>Point 0 of video 01", "<p>Point (V01 00:17) of video 01"),
                                           "the time '(V01 00:17) of' is not in the one form, (V01 4:12) or (V01 1:04:12)"),
            "a time with no bracket": (ok.replace("<p>Point 0 of video 01", "<p>Point V01 0:17 of video 01"), "is not in the one form"),
            "a time ending in a full stop": (ok.replace("<p>Point 0 of video 01", "<p>Point (V01 0:17. of video 01"), "is not in the one form"),
            "brackets inside the time's link": (ok.replace("<p>Point 0 of video 01", '<p>Point <a href="https://youtu.be/x">(V01 0:17)</a> of'),
                                                "is not in the one form"),
            "a credit line's time with a leading zero": (ok.replace("Speaker not named, (V01 0:12)",
                                                                    'Speaker not named, <a href="https://youtu.be/x">(V01 00:17)</a>'),
                                                         "the time '(V01 00:17)"),
            "a caption's time with a leading zero": (ok.replace("(V01 0:12)</figcaption>", "(V01 00:12)</figcaption>"),
                                                     "is not in the one form"),
            "I in its own words": (ok.replace("<p>Point 0 of video 01", "<p>Here and then I tried point 0 of video 01"),
                                   "its own words say 'Here and then I tried point 0 of vi'; a chapter speaks to the person as "
                                   "\"you\" and never says \"I\" outside a quote"),
            "I'm in its own words": (ok.replace("<p>Point 0 of video 01", "<p>here I’m on point 0"), "never says \"I\" outside a quote"),
            "I first in a list item": (ok.replace("<li>One thing.</li>", "<li>I learned one thing.</li>"), "its own words say 'I learned"),
            "I in the conclusion": (ok.replace("<p>The lesson, wrapped up.</p>", "<p>The lesson, as I see it.</p>"), "as I see it"),
        }
        for crop in ("", "0 0 100", "0 0 100 100 5", "0  0 100 100", "0,0,100,100", "-1 0 100 100", "0 0 101 100",
                     "50 0 50 100", "60 0 40 100", "0 80 100 20", "0 0 100 1e2", "０ 0 100 100", "٠ 0 100 100",
                     "0 0 100 100 ", " 0 0 100 100", "0\t0 100 100", "0 0 99.5 100"):
            cases[f"the crop {crop!r}"] = (ok.replace('data-crop="10 10 70 80"', f'data-crop="{crop}"'), f"this one gives {crop!r}")
        for why, (text, line) in cases.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                self.refuses(self.book({"01.html": text}), line, start="error: chapters\\01.html: ")
        for why, (cover, line) in {"no crop": (self.cover().replace(' data-crop="0 0 100 100"', ""), "gives none"),
                                   "a bad crop": (self.cover("0 0 100 0"), "this one gives '0 0 100 0'")}.items():
            with self.subTest(f"a picture on the book page with {why}"):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                self.refuses(self.book({"01.html": ok}, cover=cover), line)

    def test_each_refusal_of_the_book_page_fails_with_one_line(self):
        page = self.book({"01.html": chapter_body("01")}).read_text(encoding="utf-8")
        cover = '<div class="cover"><p class="series">The series</p><h1>The course &amp; its book</h1><p>A book made from videos.</p>'
        hands = '<div id="handoffs"><p data-after="ch01">From video 01, <b>on</b> to the next.</p></div>'
        conclusion = '<h2 id="conclusion">Conclusion</h2><h3 id="conclusion-s1">The key points</h3><p>Last words.</p>'
        cases = {  # (text in the page, what replaces it, then any second replacement): the line
            "no cover": ((cover, "<div>"), "the book page has no cover: its body opens with <div class=\"cover\">"),
            "text before the cover": (('<div class="cover">', '<p>First.</p><div class="cover">'), "the book page has no cover"),
            "the cover without its series line": (('<p class="series">The series</p>', ""), "the cover, <div class=\"cover\">, holds only"),
            "the cover with another paragraph": (("<p>A book made from videos.</p>", "<p>A book.</p><p>Two.</p>"), "holds only, in order"),
            "the cover with loose text": (("<p>A book made from videos.</p>", "<p>A book.</p> loose"), "holds only, in order"),
            "the cover's facts first": (('<p class="series">The series</p>', '<p class="facts">x</p><p class="series">The series</p>'),
                                        "holds only, in order"),
            "a caption on the cover picture": (('<p class="facts">', self.cover().replace("></figure>", "><figcaption>x</figcaption>"
                                                                                          "</figure>") + '<p class="facts">'),
                                               "holds only, in order"),
            "a class on the cover figure": (('<p class="facts">', self.cover().replace("<figure>", '<figure class="cover">')
                                             + '<p class="facts">'), "on the book page only the cover's parts take a class"),
            "a second h1": (("<h2>What this book teaches</h2>", "<h1>Again</h1><h2>What this book teaches</h2>"),
                            "the <h1>, the picture and the classes cover, series and facts are the cover's alone, and <h1>"),
            "a figure outside the cover": (("<p>Introduction.</p>", "<p>Introduction.</p>" + self.cover()), "and <figure> stands outside"),
            "a picture in a hand-off": (("<b>on</b>", self.cover()[8:-9]), "the <h1>, the picture and the classes"),
            "a series line outside the cover": (("<p>Introduction.</p>", '<p class="series">x</p>'), "and <p> stands outside it"),
            "a class but the cover's": (("<p>Introduction.</p>", '<p class="credit">x</p>'), "<p> gives 'credit'"),
            "cover on a paragraph": (("<p>Introduction.</p>", '<p class="cover">x</p>'), "<p> gives 'cover'"),
            "no contents": (('<nav id="contents"><h2>Contents</h2></nav>', ""), "the book page has no contents before the chapters"),
            "a typed contents line": (("<h2>Contents</h2></nav>", "<h2>Contents</h2><p>Chapter 1</p></nav>"),
                                      'the contents is <nav id="contents"> holding its <h2> and nothing else'),
            "a typed contents link": (("<h2>Contents</h2></nav>", '<h2>Contents</h2><a href="#ch01">1</a></nav>'), "and nothing else"),
            "typed contents text": (("<h2>Contents</h2></nav>", "<h2>Contents</h2>4</nav>"), "and nothing else"),
            "the contents on a div": (('<nav id="contents"><h2>Contents</h2></nav>', '<div id="contents"><h2>Contents</h2></div>'),
                                      "holding its <h2> and nothing else"),
            "a second page before the chapters": (("<p>Introduction.</p>", "<h2>More</h2>"), "one <h2> besides the contents'"),
            "no hand-offs": ((hands, ""), 'the book page has no hand-offs after the chapters line: <div id="handoffs">'),
            "the hand-offs before the chapters": ((hands, "", mb.BOOK_MARK, hands + mb.BOOK_MARK), "has no hand-offs"),
            "a hand-off for a chapter not in the book": (('data-after="ch01">', 'data-after="ch01">x</p><p data-after="ch07">'),
                                                         "the hand-off after 'ch07' names a chapter that is not in the book"),
            "a hand-off given twice": (('data-after="ch01">', 'data-after="ch01">x</p><p data-after="ch01">'),
                                       "the hand-off after ch01 is given twice"),
            "a chapter with no hand-off": (('<p data-after="ch01">From video 01, <b>on</b> to the next.</p>', ""),
                                           'chapter ch01 has no hand-off, <p data-after="ch01">'),
            "a hand-off with no chapter named": (('<p data-after="ch01">', "<p>"), 'hold only <p data-after="chNN"> elements'),
            "a list among the hand-offs": (("</p></div><h2 id", "</p><ul><li>x</li></ul></div><h2 id"), "hold only <p data-after"),
            "text among the hand-offs": (("</p></div><h2 id", "</p>loose</div><h2 id"), "hold only <p data-after"),
            "a list in a hand-off": (("<b>on</b>", "<ul><li>on</li></ul>"), "a hand-off holds text, bold, italic, <code> and links only"),
            "no Conclusion": (('<h2 id="conclusion">Conclusion</h2>', "<h2>Conclusion</h2>"),
                              'the book page has no Conclusion after the chapters line: <h2 id="conclusion">'),
            "the Conclusion with no section": (('<h3 id="conclusion-s1">The key points</h3>', ""),
                                               'the Conclusion has at least one section, <h3 id="conclusion-s1">'),
            "the Conclusion's sections out of order": (('id="conclusion-s1"', 'id="conclusion-s2"'),
                                                       'this one should be id="conclusion-s1"'),
            "an h3 with no id in the Conclusion": (("<p>Last words.</p>", "<p>Last words.</p><h3>More</h3>"),
                                                   'this one should be id="conclusion-s2"'),
            "no Glossary": (('<h2 id="glossary">Glossary</h2>', "<h2>Glossary</h2>"),
                            'the book page has no Glossary after the chapters line: <h2 id="glossary">'),
            "the Glossary before the Conclusion": ((conclusion, "", "<h2>Sources</h2>", conclusion + "<h2>Sources</h2>"),
                                                   "the Glossary comes after the Conclusion"),
            "a style attribute": (("<p>Introduction.</p>", '<p style="color: red">x</p>'),
                                  "the book page carries no style, and it gives <p> one"),
            "a style block": (("</title>", "</title><style>p {}</style>"), "the book page carries no style, and it gives <style> one"),
            "an id that begins ch": (("<p>Introduction.</p>", '<p id="chapters">x</p>'),
                                     "the book page gives <p> the id 'chapters'; an id that begins ch is a chapter's"),
            "the tool's own id": (("<p>Introduction.</p>", '<p id="mb-m1">x</p>'), "one that begins mb- is the tool's own"),
            "a chapter's id after the chapters": ((hands, hands + '<p id="ch01-end">x</p>'), "the id 'ch01-end'"),
        }
        for why, (swaps, line) in cases.items():
            with self.subTest(why):
                text = page
                for old, new in zip(swaps[::2], swaps[1::2]):
                    self.assertIn(old, text, why)
                    text = text.replace(old, new, 1)
                self.refuses(self.raw(text, "book.html"), line)

    def test_a_control_character_in_a_tag_name_reaches_its_refusal_escaped(self):
        tag = "p\x1b[2j"  # html.parser keeps the escape in the name and lowers the J
        plain = {"before the policy line": f"<!doctype html><html><{tag}>x</p>{POLICY_LINE}",
                 "a style that fetches": page_html(f'<{tag} style="background: url(a)">x</p>')}
        book = {"an id that begins ch": f'<{tag} id="chx">x</p>', "a style": f'<{tag} style="x">x</p>',
                "a class": f'<{tag} class="x">x</p>'}
        for why, text in [*plain.items(), *book.items()]:
            with self.subTest(why), self.assertRaises(mb.BriefError) as cm:
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                if why in plain:
                    mb.check_page(self.raw(text))
                else:
                    mb.check_page(self.book({"01.html": chapter_body("01")}, front=text), mb.book_chapters(self.dir))
            self.assertIn("<p\\x1b[2j>", str(cm.exception))
            self.assertNotIn("\x1b", str(cm.exception))

    def test_a_cuts_folder_that_cannot_be_removed_is_named_on_stderr_and_the_book_stands(self):
        book, prints = self.fake_book(), []
        printer, reader = self.fake_print(prints)
        with printer, reader:
            expected = run_main(book, "--book", "white")
        book, prints = self.fake_book(), []
        printer, reader = self.fake_print(prints)
        with printer, reader, mock.patch.object(mb.shutil, "rmtree") as rmtree:
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual((code, out), expected[:2])
        self.assertEqual(rmtree.call_count, 1)
        cuts = rmtree.call_args.args[0]
        self.assertEqual(err, f"warning: could not remove the pictures' cuts folder {cuts}; delete it by hand\n")

    def test_a_chapter_or_book_page_in_the_parts_the_book_names_passes_with_or_without_its_optional_parts(self):
        ok = chapter_body("01")
        fig = figure("1.1")
        words = '<div class="words"><h3>Words to know</h3><ul><li><b>Frame:</b> one picture.</li></ul></div>'
        passing = {
            "no figure": ok.replace("<p>Figure 1.1 shows it.</p>" + fig, ""),
            "Words to know": ok.replace("</ul></div><h3 id", "</ul></div>" + words + "<h3 id"),
            "no Words to know or What you will learn": ok.replace(ok[ok.index('<div class="learn">'):ok.index('<h3 id="ch01-s1">')], ""),
            "a table and a list": ok.replace("<p>Figure", "<table><tr><th>Time</th></tr><tr><td>(V01 0:12)</td></tr></table>"
                                             "<ul><li>x</li></ul><p>Figure"),
            "a quote with no speaker line": ok.replace("<p>Figure", "<blockquote>\"Words.\"</blockquote><p>Figure"),
            "dir and lang": ok.replace('<h2 id="ch01">', '<h2 id="ch01" dir="rtl" lang="ar">').replace(
                "<p>Figure", '<div dir="rtl" lang="ar"><p>x</p></div><p>Figure'),
            "one section": ok,
            "several sections and points": ok.replace("<p>Figure", '<h3 id="ch01-s2">Next</h3><h4>2. More.</h4><p>x</p>'
                                                      '<h3 id="ch01-s3">Last</h3><h4>3. Last.</h4><p>Figure'),
            "a Limits line": ok + '<p class="leftout"><b>Limits:</b> the audio was not heard.</p>',
            "a pair of two figures": ok.replace(fig, f'<div class="pair">{fig}{figure("1.2", crop="50 0 100 50")}</div>'),
            "every crop edge": ok.replace('data-crop="10 10 70 80"', 'data-crop="0 0 100 100"'),
            "a crop with leading zeros": ok.replace('data-crop="10 10 70 80"', 'data-crop="000 05 099 100"'),
            "strong in place of b": ok.replace("<b>Figure 1.1.</b>", "<strong>Figure 1.1.</strong>"),
            "the number in another script": ok.replace("<b>Figure 1.1.</b>", "<b>الشكل ١٫١</b>"),
            "the number after a word ending in a full stop": ok.replace("<b>Figure 1.1.</b>", "<b>Abb. 1.1:</b>"),
            "full-width digits and full stop": ok.replace("<b>Figure 1.1.</b>", "<b>図１．１</b>"),
            "the time's forms": ok.replace("<p>Point 0 of video 01, with its time.</p>",
                                           '<p>(V01 0:45), (V01 4:12), (V01 12:05) and (V01 1:04:12); a stretch (V01 3:55 to 4:04), '
                                           "(V01 0:12, 0:20); another video's (V02 03:00), one with none (00:17), "
                                           "<code>V01 00:17</code></p>"),
            "the time's forms, linked": ok.replace("(V01 0:12)", '(<a href="https://youtu.be/x?t=12">V01 0:12</a>)').replace(
                "<p>Point 0 of video 01, with its time.</p>", '<p>linked (<a href="https://youtu.be/x?t=12">V01 0:12</a>); a '
                'stretch (<a href="https://youtu.be/x?t=235">V01 3:55 to 4:04</a>), (<a href="https://youtu.be/x?t=12">V01 0:12</a>, '
                '<a href="https://youtu.be/x?t=20">0:20</a>); another video\'s (V02 03:00), one with none (00:17), '
                "<code>V01 00:17</code></p>"),
            "a quote's own words with any time": ok.replace('"The exact words."', '"At V01 00:17 I said so."'),
            "Type I errors": ok.replace("<p>Point 0 of video", "<p>A Type I error, and In VS Code I always, at point 0 of video"),
            "Type-I, hyphenated": ok.replace("<p>Point 0 of video", "<p>Avoid a Type-I error. Point 0 of video"),
            "I think in brackets after a capital": ok.replace("<p>Point 0 of video", "<p>Then Go (I think) to point 0 of video"),
            "a capital word 250 spaces before I": ok.replace("<p>Point 0 of video", "<p>Type" + " " * 250 + "I errors at point 0 of video"),
            "So I looked, a miss the brief accepts": ok.replace("<p>Point 0 of video", "<p>So I looked. Point 0 of video"),
            "I/O": ok.replace("<p>Point 0 of video", "<p>Disk I/O at point 0 of video"),
            "quoted words": ok.replace("<p>Point 0 of video", '<p>It says "I agree" and “I’m in”, point 0 of video'),
            "I in code and a q": ok.replace("<p>Point 0 of video", "<p><code>I = 1</code> and <q>I am</q> at point 0 of video"),
            "I in the title and credit line": ok.replace("Video 01: Less &lt; more", "What I Tried").replace("Channel: Chan.", "Channel: I. Chan."),
            "a word ending in I": ok.replace("<p>Point 0 of video", "<p>Hawaii and naïve, point 0 of video"),
        }
        for why, text in passing.items():
            with self.subTest(why):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book({"01.html": text, "02.html": chapter_body("02")})
                mb.check_page(book, mb.book_chapters(self.dir))
        shutil.rmtree(self.dir / "chapters", ignore_errors=True)
        mb.check_page(self.book({"01.html": ok}, cover=self.cover()), mb.book_chapters(self.dir))
        bare = self.book({"01.html": ok}, front="")  # no page of its own before the chapters
        self.raw(bare.read_text(encoding="utf-8").replace("<h2>What this book teaches</h2>", "", 1), "book.html")
        self.assertIsNone(mb.check_page(bare, mb.book_chapters(self.dir)).parts.teaches)
        foreign = self.book({"01.html": ok.replace("<p>Point 0", "<p>I sistemi a point 0")}).read_text(encoding="utf-8")
        for lang, refused in (("it", False), ("en-GB", True), ("EN", True), ("", False), (None, True)):
            with self.subTest(lang=lang):  # the "I" check is skipped only when the page's language is given and not English
                html = "<html>" if lang is None else f'<html lang="{lang}">'
                book = self.raw(foreign.replace('<html lang="en">', html), "book.html")
                if refused:
                    with self.assertRaises(mb.BriefError):
                        mb.check_page(book, mb.book_chapters(self.dir))
                else:
                    mb.check_page(book, mb.book_chapters(self.dir))

    def test_the_book_look_draws_no_box_border_shading_or_outline_behind_any_text(self):
        for look, css in mb.BOOK_LOOKS.items():
            with self.subTest(look):
                page, soft = re.search(r"html, body \{ background: (#\w+)", css).group(1), "#555555" if look == "white" else "#b8b8b8"
                found = re.findall(r"([\w-]*(?:border|background|shadow|outline)[\w-]*)\s*:\s*([^;}]+?)\s*[;}]", css)
                self.assertEqual(sorted(found), sorted([("background", page), ("background", page),
                                                        ("border-collapse", "collapse"), ("border-top", f"1px solid {soft}")]))
                self.assertRegex(css, r"@page \{[^{}]*background: " + page)
                self.assertRegex(css, r"th, td \{[^{}]*border-top")
                self.assertNotRegex(css, r"font-size:\s*(?:[0-9]|10)px", "no type of 10px or lower")
                self.assertNotRegex(css, r"(?<![-\w])(?:left|right|top|bottom)\s*:", "logical properties only")

    def test_each_chapters_word_count_leaves_out_its_conclusion_left_out_captions_and_alt_text(self):
        pic = PICTURE.replace(" ", "%20")
        book = self.book({
            "01.html": f'<h2 id="ch01">One two</h2><p class="credit">three  four</p><h3 id="ch01-s1">five</h3><figure>'
                       f'<img src="pictures/{pic}" alt="alt words never counted" data-crop="0 0 100 100"><figcaption><b>Figure '
                       f'1.1.</b> caption words not counted</figcaption></figure></figcaption><p>six <b>seven</b></p>'
                       '<div class="end"><h3 id="ch01-end">Chapter conclusion</h3><p>three more words</p><h4>Check '
                       'yourself</h4><ol><li>never counted</li><li>nor this</li></ol></div><p class="leftout"><b>Left out:</b> '
                       "nothing at all.</p>",  # a stray </figcaption> does not stop the count
            "02.html": '<h2 id="ch02" dir="rtl" lang="ar">مرحبا بالعالم</h2><h3 id="ch02-s1">قسم</h3>'
                       '<div class="end"><h3 id="ch02-end">خلاصة</h3><p>كلمة</p><h4>س</h4><ol><li>أ</li><li>ب</li></ol></div>'
                       '<p class="leftout">لا شيء</p>'})
        self.assertEqual(mb.check_page(book, mb.book_chapters(self.dir)).words, {"ch01": (7, 5), "ch02": (3, 2)})

    def test_the_book_commands_word_count_leaves_out_the_who_is_speaking_paragraph(self):
        self.edge_or_skip()
        speaker = "<p>" + "These are the screens of one named person, said at length. " * 20 + "</p>"
        plain, spoken = chapter_body("01"), chapter_body("02").replace('<div class="learn">', speaker + '<div class="learn">')
        self.assertIn(speaker, spoken)
        code, out, err, _ = self.made(self.book({"01.html": plain, "02.html": spoken}))
        self.assertEqual(code, 0, err)
        counts = re.findall(r"(ch0\d) (\d+) \(conclusion (\d+)\)", out.split("words: ")[1])
        self.assertEqual([c[0] for c in counts], ["ch01", "ch02"])
        self.assertEqual(counts[0][1:], counts[1][1:], "alike but for the long who-is-speaking paragraph, they count the same")

    def test_every_chapter_opens_a_page_and_the_cover_has_page_one_alone_with_no_number(self):
        self.edge_or_skip()
        counts = (1, 9, 2, 14, 0)  # short chapters among long ones: none runs on after another
        book = self.book({f"{n:02d}.html": chapter_body(f"{n:02d}", k) for n, k in enumerate(counts, 1)}, cover=self.cover())
        code, out, err, copies = self.made(book)
        self.assertEqual(code, 0, err)
        pdf = book.with_suffix(".pdf")
        at, texts = places(pdf), page_texts(pdf)
        ids = [i for i in re.findall(r' id="([\w-]+)"', copies[-1]) if i in at]  # in book order
        self.assertFalse(any(t.startswith("1") for t in texts[0]), "the cover's page holds no number")
        self.assertIn("THE SERIES", "".join(texts[0]).upper())
        for n, text in enumerate(texts[1:], 2):  # Edge draws a page's number first
            self.assertTrue(any(t.startswith(str(n)) for t in text), f"page {n} carries its number: {[t[:9] for t in text]}")
        cover = ("mb-title", "mb-what", "mb-cover", "mb-facts")
        self.assertEqual({at[i][0] for i in cover}, {1})
        self.assertGreater(min(page for i, (page, _) in at.items() if i not in cover), 1, "nothing but the cover is on page 1")
        for n in range(1, len(counts) + 1):
            label = f"mb-ch{n:02d}"
            page, depth = at[label]
            self.assertAlmostEqual(depth, mb.LABEL_TOP, delta=1, msg=f"chapter {n}'s label opens its page")
            self.assertTrue(all(at[i][0] < page for i in ids[:ids.index(label)]), f"nothing before chapter {n} shares its page")

    def test_with_a_long_title_and_a_tall_cover_crop_the_title_keeps_to_three_lines_and_the_facts_land_below_the_picture(self):
        self.edge_or_skip()
        self.fonts_or_skip("segoeui.ttf", "segoeuib.ttf")
        title = ("A very long playlist title about extending agents with tools, servers and plugins, read whole " * 2).strip()
        book = self.book({"01.html": chapter_body("01")}, cover=self.cover("40 0 60 100"), title=title)
        code, out, err, copies = self.made(book)
        self.assertEqual(code, 0, err)
        size = float(re.search(r'<h1 id="mb-title" style="font-size: ([\d.]+)pt">', copies[-1]).group(1))
        self.assertLess(size, 60, "a long title is set smaller")
        at = places(book.with_suffix(".pdf"))
        lines = (at["mb-what"][1] - at["mb-title"][1] - 18) / (size * 1.02)
        self.assertLessEqual(lines, 3.2, f"the title takes {lines:.2f} lines")
        self.assertEqual({at[i][0] for i in ("mb-title", "mb-what", "mb-cover", "mb-facts")}, {1})
        self.assertGreater(at["mb-facts"][1], at["mb-cover"][1], "the facts line lands below the picture")

    def title_size(self, title):
        """The cover title's size as the tool sets it (assemble), for a book with no picture."""
        shutil.rmtree(self.dir / "chapters", ignore_errors=True)
        check = mb.check_page(self.book({"01.html": bare_chapter("01", "<p>x</p>")}, title=title), mb.book_chapters(self.dir))
        events, _ = mb.assemble(check, mb.book_model(check), None)
        return next(e[2]["style"] for e in events if e[0] == "start" and e[1] == "h1")

    def test_a_title_of_wide_characters_counts_each_twice_toward_its_size(self):
        latin = self.title_size("a" * 80)
        self.assertEqual(latin, "font-size: 23.8pt")
        for wide in ("漢" * 40, "Ａ" * 40, "漢字" * 10 + "a" * 40):
            with self.subTest(wide):
                self.assertEqual(self.title_size(wide), latin, "a wide character prints about twice as wide")

    def test_a_title_too_long_for_three_lines_at_the_floor_prints_at_the_floor_and_the_book_still_builds(self):
        title = ("A very long playlist title about extending agents with tools, servers and plugins, read whole " * 3)[:260]
        self.assertEqual(self.title_size(title), f"font-size: {mb.TITLE_FLOOR:.1f}pt", "never under the floor")
        self.edge_or_skip()
        book = self.book({"01.html": chapter_body("01")}, cover=self.cover(), title=title)
        code, out, err, copies = self.made(book)
        self.assertEqual(code, 0, err)
        self.assertIn(f'<h1 id="mb-title" style="font-size: {mb.TITLE_FLOOR:.1f}pt">', copies[-1])
        at = places(book.with_suffix(".pdf"))
        self.assertEqual({at[i][0] for i in ("mb-title", "mb-what", "mb-cover", "mb-facts")}, {1})

    def test_a_hand_off_keeps_its_own_direction_and_language(self):
        book = self.book({"01.html": bare_chapter("01", "<p>x</p>")})
        self.raw(book.read_text(encoding="utf-8").replace('<p data-after="ch01">', '<p data-after="ch01" dir="rtl" lang="ar">'),
                 "book.html")
        check = mb.check_page(book, mb.book_chapters(self.dir))
        events, _ = mb.assemble(check, mb.book_model(check), None)
        copy = mb.rebuild(mb.SimpleNamespace(events=events, styles=[], heading=check.heading))
        self.assertIn('<p class="handoff" dir="rtl" lang="ar">From video 01', copy)

    def test_an_80_kb_paragraph_is_checked_in_well_under_two_seconds(self):
        # each run the I check, the time check and the tree once read back to the paragraph's start (review 2)
        run = "Type I and (V01 0:12) <a>(</a> </i>"
        paragraph = "<p>" + "<b>" * 300 + run * (80_000 // len(run)) + "</b>" * 300 + "</p>"
        book = self.book({"01.html": bare_chapter("01", paragraph)})
        start = time.perf_counter()
        check = mb.check_page(book, mb.book_chapters(self.dir))
        self.assertLess(time.perf_counter() - start, 1.0)
        self.assertGreater(check.words["ch01"][0], 10_000, "the paragraph was read whole")

    def test_the_contents_has_its_own_page_and_names_the_pages_each_heading_lands_on_in_both_looks(self):
        self.edge_or_skip()
        more = '<h3 id="ch{nn}-s2">The second part</h3><h4>2. More.</h4>' + "<p>A further point, said plainly and at length.</p>" * 30
        chapters = {f"{n:02d}.html": chapter_body(f"{n:02d}", 40).replace(END.format(nn=f"{n:02d}"),
                                                                           more.format(nn=f"{n:02d}") + END.format(nn=f"{n:02d}"))
                    for n in (1, 2, 3)}
        book = self.book(chapters)
        heads = [f"ch{n:02d}{s}" for n in (1, 2, 3) for s in ("", "-s1", "-s2", "-end")] + ["conclusion", "conclusion-s1", "glossary"]
        words = mb.check_page(book, mb.book_chapters(self.dir)).words
        for look in ("white", "black"):
            with self.subTest(look):
                code, out, err, copies = self.made(book, look)
                self.assertEqual(code, 0, err)
                pdf, final = book.with_suffix(".pdf"), copies[-1]
                at = places(pdf)
                self.assertIn(mb.BOOK_LOOKS[look], final)
                written = {i: p for p, i in re.findall(r'<p class="(?:ch|sec)"><span class="page">([\d-]+)</span><a href="#([\w-]+)">',
                                                        final)}
                self.assertEqual(list(written), heads, "the contents lists these headings, in book order")
                for i in heads:
                    self.assertEqual(int(written[i].split("-")[0]), at[i][0], f"{i}'s line names the page it starts on")
                for a, b in (("ch01", "ch02"), ("ch02", "ch03"), ("ch03", "conclusion"), ("conclusion", "glossary")):
                    self.assertEqual(int(written[a].split("-")[-1]), at[b][0] - 1, f"{a} runs to the page before {b}")
                self.assertEqual(written["glossary"], str(at["glossary"][0]), "the Glossary's line carries its first page only")
                for n in (1, 2, 3):
                    self.assertEqual(written[f"ch0{n}-end"].split("-")[-1], written[f"ch0{n}"].split("-")[-1])
                self.assertIn('<span class="n">Chapter 2</span> Video 02: Less &lt; more</a>', final)
                self.assertEqual(at["ch01"][0], 4, "the cover, the contents, What this book teaches, then chapter 1")
                data = pdf.read_bytes()
                self.assertEqual(len(re.findall(rb"/Subtype /Link[^>]*?/Dest /(?:ch|conclusion|glossary)", data)), len(heads))
                self.assertNotIn(b"file:", data)
                self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "book.pdf", "chapters", "pictures"])
                count = int(re.match(rf"{re.escape(str(pdf))}\n(\d+) pages; ", out).group(1))
                foot = "".join(re.findall(r"; gap at the foot of pages? [\d, ]+", out))  # each long chapter's figure, past the bound
                self.assertEqual(out, f"{pdf}\n{count} pages; " + ", ".join(f"ch0{n} {written[f'ch0{n}']}" for n in (1, 2, 3))
                                 + f", conclusion {written['conclusion']}{foot}\nwords: "
                                 + ", ".join(f"{i} {w} (conclusion {c})" for i, (w, c) in words.items()) + "\n")
                self.assertRegex(final, r"<h4>Check yourself</h4><ol><li>What is the lesson\?</li><li>Where is it used\?</li></ol>"
                                        r'</div><p class="handoff">From video 01, <b>on</b> to the next\.</p><p class="leftout">',
                                 "the hand-off lands after the questions and before Left out")
                self.assertNotIn("data-after", final)
                self.assertNotIn('id="handoffs"', final)

    def test_a_sections_span_ends_the_page_before_when_its_next_section_opens_a_page_and_a_figure_that_cannot_move_is_named(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        lines = "".join(f"<p>Line {k}.</p>" for k in range(14))
        chapter = (f'<h2 id="ch01">Spans</h2><h3 id="ch01-s1">The part</h3>{lines}<h3 id="ch01-s2">The second part</h3>'
                   + figure("1.1", crop="0 0 100 100") + END.format(nn="01") + LEFT_OUT)
        book = self.book({"01.html": chapter})
        code, out, err, copies = self.made(book)
        self.assertEqual(code, 0, err)
        at = places(book.with_suffix(".pdf"))
        s2 = at["ch01-s2"]
        self.assertEqual(s2[1], 0, "the fixture's second section opens a page, carried by its figure")
        self.assertEqual(re.search(r'<span class="page">([\d-]+)</span><a href="#ch01-s1">', copies[-1]).group(1), str(s2[0] - 1),
                         "the first section's span ends the page before")
        self.assertEqual(at["mb-f1"][0], s2[0])
        self.assertIn(f"; gap at the foot of page {s2[0] - 1}\n", out, "the figure could not move past the conclusion")
        self.assertEqual(len(copies), 2, "a figure that cannot move costs no print")

    def test_a_cut_picture_prints_at_its_width_with_its_caption_under_it(self):
        self.edge_or_skip()
        chapter = chapter_body("01").replace(figure("1.1"), figure("1.1", crop="25 0 75 75") + figure("1.2", crop="0 0 30 20")
                                             + f'<div class="pair">{figure("1.3", crop="0 0 40 50")}{figure("1.4", crop="60 50 100 100")}</div>')
        book = self.book({"01.html": chapter})
        pictures = {p.name: p.read_bytes() for p in (self.dir / "pictures").iterdir()}
        code, out, err, copies = self.made(book)
        self.assertEqual(code, 0, err)
        pdf = book.with_suffix(".pdf")
        with Image.open(self.dir / "pictures" / PICTURE) as im:
            w, h = im.size
        cuts = [(w // 2, h * 3 // 4), (w * 3 // 10, h // 5), (w * 2 // 5, h // 2), (w * 2 // 5, h // 2)]
        # B3: the crop's share of the frame width times 10 in, at most 5.3 in wide and 3.4 in tall, 2.5 in in a pair
        want = [min(5.0, 5.3, 3.4 * cuts[0][0] / cuts[0][1]), min(3.0, 5.3, 3.4 * cuts[1][0] / cuts[1][1]), 2.5, 2.5]
        widths = [float(x) for x in re.findall(r'style="width: ([\d.]+)in" id="mb-f\d"', copies[-1])]
        for got, asked in zip(widths, want, strict=True):
            self.assertAlmostEqual(got, asked, delta=0.01)
        drawn = sorted(drawn_widths(pdf))
        for got, asked in zip(drawn, sorted(want), strict=True):
            self.assertAlmostEqual(got, asked, delta=0.02, msg="each picture prints at its width")
        sizes = sorted((int(a), int(b)) for a, b in re.findall(rb"/Subtype\s*/Image[^>]*?/Width\s+(\d+)[^>]*?/Height\s+(\d+)",
                                                                 pdf.read_bytes()))
        self.assertEqual(len(sizes), 4, "each picture is its own cut")
        for (a, b), (c, d) in zip(sizes, sorted(cuts)):
            self.assertLessEqual(abs(a - c) + abs(b - d), 2, "each picture is its cut")
        at = places(pdf)
        for k in (1, 2, 3, 4):
            self.assertEqual(at[f"mb-c{k}"][0], at[f"mb-f{k}"][0], f"caption {k} is on its picture's page")
            self.assertGreater(at[f"mb-c{k}"][1], at[f"mb-f{k}"][1], f"caption {k} is under its picture")
        self.assertEqual(at["mb-c3"][1], at["mb-c4"][1], "a pair's captions stand side by side")
        self.assertEqual({p.name: p.read_bytes() for p in (self.dir / "pictures").iterdir()}, pictures)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "book.pdf", "chapters", "pictures"])
        self.assertTrue(all(re.fullmatch(r"\.make-brief-cuts-[\w-]+/[0-4]\.jpg", s)
                            for s in re.findall(r'<img src="([^"]+)"', copies[-1])), "a cut is named by figure order")

    def pass_book(self, after_figure, before=14):
        """A one-chapter book whose figure misses the foot of chapter 1's first page, followed by after_figure."""
        lines = "".join(f"<p>Line {k}.</p>" for k in range(before))
        chapter = (f'<h2 id="ch01">Figures</h2><h3 id="ch01-s1">The part</h3>{lines}<p>Figure 1.1 shows it.</p>'
                   + figure("1.1", crop="0 0 100 100") + after_figure + END.format(nn="01") + LEFT_OUT)
        return self.book({"01.html": chapter})

    def test_a_figure_that_does_not_fit_moves_down_and_the_text_comes_up(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        code, out, err, copies = self.made(self.pass_book(AFTER))
        self.assertEqual(code, 0, err)
        first, last = copies[0], copies[-1]
        self.assertLess(first.index('id="mb-f1"'), first.index("Point 0 after"), "the first print keeps the order written")
        self.assertGreater(last.index('id="mb-f1"'), last.index("Point 0 after"), "the text after the figure came up")
        at = places(self.dir / "book.pdf")
        mark, picture = at["mb-m1"], at["mb-f1"]
        self.assertTrue(picture[0] == mark[0] or CONTENT - mark[1] <= mb.GAP_PT, "no gap over 0.75 in is left above it")
        self.assertNotIn("gap at the foot", out)
        self.assertLessEqual(len(copies), 1 + 3 + 1, "the pass keeps to its bound, then the last print")

    def test_a_figure_under_a_heading_moves_with_the_heading_never_left_at_a_pages_foot(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        self.pass_book(AFTER)
        chapter = (self.dir / "chapters" / "01.html").read_text(encoding="utf-8").replace(
            "<p>Figure 1.1 shows it.</p><figure>", '<p>Figure 1.1 shows it.</p><h3 id="ch01-s2">Under a heading</h3><figure>')
        (self.dir / "chapters" / "01.html").write_text(chapter, encoding="utf-8")
        code, out, err, copies = self.made(self.dir / "book.html")
        self.assertEqual(code, 0, err)
        self.assertLess(copies[0].index('id="mb-m1"'), copies[0].index('id="ch01-s2"'), "the mark stands above the heading")
        at = places(self.dir / "book.pdf")
        self.assertLess(at["ch01-s2"][1], CONTENT - 72, "the heading is not left at the foot of its page")
        mark, picture = at["mb-m1"], at["mb-f1"]
        self.assertTrue(picture[0] == mark[0] or CONTENT - mark[1] <= mb.GAP_PT)

    def test_a_move_that_does_not_shrink_the_gap_is_undone(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        quote = "<blockquote>" + "A long quote that is kept whole on one page. " * 60 + "</blockquote><p>After the quote.</p>"
        code, out, err, copies = self.made(self.pass_book(quote))
        self.assertEqual(code, 0, err)
        self.assertEqual(len(copies), 3, "the first print, the move that was undone, the last print")
        self.assertGreater(copies[1].index('id="mb-f1"'), copies[1].index("<blockquote"), "the move was tried")
        self.assertLess(copies[2].index('id="mb-f1"'), copies[2].index("<blockquote"), "and undone")
        at = places(self.dir / "book.pdf")
        self.assertIn(f"; gap at the foot of page {at['mb-m1'][0]}\n", out)

    def fake_book(self, after_figure=""):
        chapter = (f'<h2 id="ch01">Figures</h2><h3 id="ch01-s1">The part</h3><p>Figure 1.1 shows it.</p>{figure("1.1")}'
                   f'{after_figure}{END.format(nn="01")}{LEFT_OUT}')
        book = self.book({"01.html": chapter})
        book.with_suffix(".pdf").write_bytes(b"earlier")
        return book

    def fake_print(self, prints, fault=lambda n, at: None):
        """Mocks Edge and the reading of its PDF: each print lands the book well (chapter 1 on pages 4 and 5, its
        figure opening page 5 over a gap that each move shrinks by a point) unless fault changes print n's places."""
        def printed(page, text, out, seconds):
            self.assertEqual(seconds, mb.BOOK_SECONDS)
            out.write_bytes(b"%PDF-")
            prints.append(text)

        def read(pdf, ids):
            n = len(prints)
            at = {i: (1, 100.0) for i in ids}
            at.update({"mb-ch01": (4, 39.0), "ch01": (4, 70.0), "ch01-s1": (4, 120.0), "mb-m1": (4, 300.0 + n),
                       "mb-f1": (5, 0.0), "mb-c1": (5, 230.0), "ch01-end": (5, 400.0),
                       "conclusion": (6, 0.0), "conclusion-s1": (6, 40.0), "glossary": (7, 0.0)})
            fault(n, at)
            return {i: at[i] for i in ids}, 7
        return (mock.patch.multiple(mb, make_pdf=mock.Mock(side_effect=printed), find_edge=mock.Mock(return_value=Path("edge.exe"))),
                mock.patch.object(mb, "chapter_pages", side_effect=read))

    def test_each_fault_on_the_last_print_writes_no_book(self):
        faults = {
            "a heading off its line": (lambda at: at.update({"ch01-s1": (5, 20.0)}), "on the last print ch01-s1 spans pages 5, not 4-5"),
            "a span that no longer holds": (lambda at: at.update({"glossary": (8, 0.0)}), "conclusion spans pages 6-7, not 6"),
            "a label below the top of its page": (lambda at: at.update({"mb-ch01": (4, 80.0)}),
                                                  "ch01's label, Chapter 1, is not the first thing on page 4"),
            "a label under the part before it": (lambda at: at.update({"mb-facts": (4, 10.0)}), "is not the first thing on page 4"),
            "a caption on the next page": (lambda at: at.update({"mb-c1": (6, 5.0)}),
                                           "a caption in chapters\\01.html is not under its picture on page 5"),
            "a caption above its picture": (lambda at: at.update({"mb-f1": (5, 40.0), "mb-c1": (5, 20.0)}), "is not under its picture"),
        }
        for why, (fault, line) in faults.items():
            with self.subTest(why):
                book, prints = self.fake_book(), []
                printer, reader = self.fake_print(prints, lambda n, at, f=fault: f(at) if n == 2 else None)
                with printer, reader:
                    code, out, err = run_main(book, "--book", "white")
                self.assertEqual((code, out), (1, ""), err)
                self.assertIn(line, err)
                self.assertTrue(err.startswith("error: on the last print ") and err.endswith(", so no book was written\n"), err)
                self.assertEqual(len(prints), 2, "the figure cannot move, so one print and the last")
                self.assertEqual(book.with_suffix(".pdf").read_bytes(), b"earlier")
                self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["book.html", "book.pdf", "chapters", "pictures"])

    def test_the_pass_stops_at_its_print_bound_and_at_its_time_limit(self):
        after = "".join(f"<p>Point {k}.</p>" for k in range(20))
        book, prints = self.fake_book(after), []
        printer, reader = self.fake_print(prints)
        with printer, reader:
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(prints), 1 + 3 + 1, "one figure: 4 prints in the pass, then the last")
        self.assertIn("; gap at the foot of page 4\n", out)
        self.assertEqual(book.with_suffix(".pdf").read_bytes(), b"%PDF-")
        book, prints = self.fake_book(after), []
        printer, reader = self.fake_print(prints)
        with printer, reader, mock.patch.object(mb, "PASS_SECONDS", 0):
            code, out, err = run_main(book, "--book", "white")
        self.assertEqual(code, 0, err)
        self.assertEqual(len(prints), 2, "out of time after the first print: no move, then the last print")

    def test_cuts_never_touch_the_pictures_folder_and_none_is_left_after_a_good_a_refused_or_a_timed_out_run(self):
        self.edge_or_skip()
        (self.dir / "pictures" / "not a picture.jpg").write_bytes(b"GIF89a not a frame")
        Image.new("RGB", (40, 30), (1, 2, 3)).save(self.dir / "pictures" / "V01 small.png")
        before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.dir / "pictures").iterdir()}

        def same():
            self.assertEqual({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.dir / "pictures").iterdir()}, before)
            self.assertEqual([p.name for p in self.dir.iterdir() if p.name.startswith(".make-brief-cuts-")], [])
        good = chapter_body("01").replace(figure("1.1"), figure("1.1") + figure("1.2", src="V01%20small.png", crop="0 0 50 50"))
        book = self.book({"01.html": good}, cover=self.cover())
        code, out, err, _ = self.made(book)
        self.assertEqual(code, 0, err)
        same()
        (self.dir / "chapters" / "01.html").write_text(good.replace("V01%20small.png", "not%20a%20picture.jpg"), encoding="utf-8")
        code, out, err, _ = self.made(book)
        self.assertEqual((code, err), (1, "error: chapters\\01.html: the picture 'not a picture.jpg' cannot be read as a JPEG or PNG\n"))
        same()
        (self.dir / "chapters" / "01.html").write_text(good, encoding="utf-8")
        with mock.patch.object(mb, "BOOK_SECONDS", 0.2):
            code, out, err, _ = self.made(book)
        self.assertEqual(code, 1, err)
        self.assertIn("0.2", err)
        same()

    def test_a_picture_that_is_not_a_jpeg_or_png_or_is_too_large_is_refused_naming_its_chapter(self):
        Image.new("RGB", (40, 30), (1, 2, 3)).save(self.dir / "pictures" / "frame.gif")
        Image.new("RGB", (40, 30), (1, 2, 3)).save(self.dir / "pictures" / "frame.bmp")
        (self.dir / "pictures" / "text.png").write_bytes(b"plain words, no picture")
        for name in ("frame.gif", "frame.bmp", "text.png"):
            with self.subTest(name):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book({"01.html": chapter_body("01").replace(PICTURE.replace(" ", "%20"), name)})
                self.refuses(book, f"error: chapters\\01.html: the picture '{name}' cannot be read as a JPEG or PNG")
        with Image.open(self.dir / "pictures" / PICTURE) as im:
            w, h = im.size
        for limit, why in ((w * h - 1, "a warning"), (w * h // 3, "an error")):  # Pillow warns past its limit, errs past twice
            with self.subTest(why), mock.patch.object(Image, "MAX_IMAGE_PIXELS", limit):
                shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                book = self.book({"01.html": chapter_body("01").replace(figure("1.1"), "")}, cover=self.cover())
                self.refuses(book, f"error: the book page: the picture '{PICTURE}' is too large for the tool to open safely")
        side = int(mb.PICTURE_PIXELS ** 0.5) + 1  # one pixel each way past the book's own bound, far under Pillow's
        Image.new("1", (side, side)).save(self.dir / "pictures" / "huge.png")
        with self.subTest("past the book's own bound"):
            shutil.rmtree(self.dir / "chapters", ignore_errors=True)
            book = self.book({"01.html": chapter_body("01").replace(PICTURE.replace(" ", "%20"), "huge.png")})
            self.refuses(book, "error: chapters\\01.html: the picture 'huge.png' is too large for the tool to open safely")
        with self.subTest("a cut that cannot be saved"), mock.patch.object(Image.Image, "save", side_effect=OSError("disk full")):
            shutil.rmtree(self.dir / "chapters", ignore_errors=True)
            self.refuses(self.book({"01.html": chapter_body("01")}), f"error: chapters\\01.html: the cut of the picture '{PICTURE}' "
                                                                     "could not be saved in the cuts folder beside the book page")
        with self.subTest("cuts past the cap"), mock.patch.object(mb, "CUTS_BYTES", 1000):
            shutil.rmtree(self.dir / "chapters", ignore_errors=True)
            book = self.book({"01.html": chapter_body("01")}, cover=self.cover())
            self.refuses(book, "error: the book page: the book's pictures, cut to their crops, come to more than 0 MB, the most "
                               "the tool writes for one book; use fewer or smaller pictures")

    def test_a_long_words_to_know_list_leaves_no_page_under_half_full(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        terms = "".join(f"<li><b>Term {k}:</b> what it means, in plain words.</li>" for k in range(1, 61))
        second = chapter_body("02").replace("</ul></div><h3 id", f'</ul></div><div class="words"><h3>Words to know</h3>'
                                            f"<ul>{terms}</ul></div><h3 id", 1)
        book = self.book({"01.html": chapter_body("01"), "02.html": second})
        code, out, err, _ = self.made(book)
        self.assertEqual(code, 0, err)
        pdf = book.with_suffix(".pdf")
        at, texts = places(pdf), page_texts(pdf)
        counts = [max(t.count("in plain words") for t in texts[p - 1]) for p in range(at["ch02"][0], at["ch02-s1"][0] + 1)]
        self.assertEqual(sum(counts), 60, counts)
        self.assertGreater(len(counts), 1, "the list runs across pages")
        # a list that runs on from a page fills it to its foot, so only one that started a page late leaves one under half full
        self.assertTrue(all(counts), f"the list starts under its chapter's heading and runs page to page: {counts}")

    def test_chapter_pages_walks_a_nested_page_tree_and_reads_each_place_and_its_depth(self):
        page = "<</Type /Page\n/MediaBox [0 0 612 792]\n/Parent {} 0 R>>"
        objects = {1: "<</Type /Catalog\n/Pages 2 0 R\n/Dests 9 0 R>>",
                   2: "<</Type /Pages\n/Count 4\n/Kids [3 0 R 8 0 R]>>",
                   3: "<</Type /Pages\n/Count 3\n/Kids [4 0 R 5 0 R]\n/Parent 2 0 R>>",
                   4: page.format(3), 5: "<</Type /Pages\n/Count 2\n/Kids [6 0 R 7 0 R]\n/Parent 3 0 R>>",
                   6: page.format(5), 7: page.format(5), 8: page.format(2),
                   9: "<</ch01 [7 0 R /XYZ 6 779.25 0]\n/ch02 [8 0 R /XYZ 6 792 0]\n/intro [4 0 R /XYZ 6 700 0]>>"}
        pdf = self.dir / "tree.pdf"
        pdf.write_bytes(fake_pdf(objects, 1))
        self.assertEqual(mb.chapter_pages(pdf, ["ch01", "ch02"]), ({"ch01": (3, 12.75), "ch02": (4, 0.0)}, 4))
        with self.assertRaises(mb.BriefError) as cm:
            mb.chapter_pages(pdf, ["ch01", "ch03"])
        self.assertEqual("the printed book has no place for #ch03", str(cm.exception))
        for kids in ("[4 0 R 2 0 R]", "[4 0 R 5 0 R 5 0 R]"):  # back to the root; one node listed twice
            pdf.write_bytes(fake_pdf({**objects, 3: f"<</Type /Pages\n/Count 3\n/Kids {kids}\n/Parent 2 0 R>>"}, 1))
            with self.subTest(kids):
                with self.assertRaises(mb.BriefError) as cm:
                    mb.chapter_pages(pdf, ["ch01"])
                self.assertIn("could not be read", str(cm.exception))
        pdf.write_bytes(b"%PDF-1.7\nnot a pdf this reader knows")
        with self.assertRaises(mb.BriefError):
            mb.chapter_pages(pdf, ["ch01"])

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

    def test_a_book_whose_chapter_titles_end_at_the_right_edge_prints_its_contents_in_both_looks(self):
        self.edge_or_skip()
        self.fonts_or_skip("segoeui.ttf")  # in another font this book prints with or without the fixed-width rule
        # on Edge 158 revision 2's contents failed for titles that put its page number at the edge; the spread in steps of
        # 3 still meets such a band if another Edge or font build moves it
        for look, lengths in (("white", range(41, 66, 3)), ("black", (53,))):
            for length in lengths:
                with self.subTest(look=look, length=length):
                    shutil.rmtree(self.dir / "chapters", ignore_errors=True)
                    book = self.book({f"{n:02d}.html": bare_chapter(f"{n:02d}", "<p>One paragraph.</p>").replace(
                        f">Video {n}</h2>", f">{'i' * length}</h2>") for n in range(1, 25)})
                    code, out, err, _ = self.made(book, look)
                    self.assertEqual(code, 0, err)

    def test_a_table_keeps_its_short_words_whole_beside_a_long_unbroken_cell(self):
        self.edge_or_skip()
        self.fonts_or_skip("segoeui.ttf")  # a row's height is measured in the book's own table font
        def table(heads, row):
            rows = [heads[:-1] + ["x" * 120]] + [row] * 3
            return ("<table><tr>" + "".join(f"<th>{h}</th>" for h in heads) + "</tr>"
                    + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")
        # beside it the same table with one letter in each short cell, which cannot break: the columns squeeze to the same
        # least width in both, so the two are one height only if no short word broke (a broken word adds a line to its row)
        words = table(["Time", "Clock", "Exposure", "Shot", "Lens", "Note"], ["Time", "00:12", "Exposure", "f/2.8", "Lens", "Wide"])
        letters = table(["W"] * 6, ["W"] * 6)
        book = self.book({"01.html": f'<h2 id="ch01">Tables</h2><h3 id="ch01-s1">Words</h3>{words}<h3 id="ch01-s2">Letters</h3>'
                                     f'{letters}<h3 id="ch01-s3">After</h3>' + END.format(nn="01") + LEFT_OUT})
        for look in ("white", "black"):
            with self.subTest(look):
                code, out, err, _ = self.made(book, look)
                self.assertEqual(code, 0, err)
                at = places(book.with_suffix(".pdf"))
                (p1, d1), (p2, d2), (p3, d3) = (at[f"ch01-s{k}"] for k in (1, 2, 3))
                self.assertEqual({p1, p2, p3}, {p1}, "the fixture's tables sit on one page")
                self.assertAlmostEqual(d2 - d1, d3 - d2, delta=1.5, msg="every short word stays whole: no row grew")

    def test_a_chapter_whose_cited_times_are_some_linked_and_some_plain_is_refused_and_all_of_one_kind_prints(self):
        self.edge_or_skip()
        link = lambda time, seconds: f'(<a href="https://youtu.be/abcDEF12345?t={seconds}">V01 {time}</a>)'  # noqa: E731
        # every cited time linked, the approved stretch form among them; the Length and a clock on screen are no cited time
        linked = chapter_body("01").replace("(V01 0:12)", link("0:12", 12)).replace(
            "<p>Point 0 of video 01, with its time.</p>", f"<p>A stretch {link('3:55 to 4:04', 235)}; the clock on screen reads "
                                                          "4:12.</p>")
        mixed = linked.replace(link("0:12", 12) + "</figcaption>", "(V01 0:12)</figcaption>")
        self.refuses(self.book({"01.html": mixed}), "error: chapters\\01.html: the time '(V01 0:12)' is plain where the chapter's "
                                                    "other times are links: on YouTube every time is a link, and a video from "
                                                    "another site has none")
        plain = chapter_body("01").replace("<p>Point 0 of video 01, with its time.</p>", "<p>A stretch (V01 3:55 to 4:04).</p>")
        for why, text in (("every time linked", linked), ("every time plain", plain)):
            with self.subTest(why):
                code, out, err, _ = self.made(self.book({"01.html": text}))
                self.assertEqual(code, 0, err)

    def test_a_bare_time_in_a_limits_line_is_refused_and_the_form_it_advises_or_a_clock_in_a_paragraph_prints(self):
        self.edge_or_skip()
        chapter = lambda time: bare_chapter("01", "<p>The clock on screen reads 4:12.</p>") + (  # noqa: E731
            f'<p class="leftout"><b>Limits:</b> the audio drops out at {time}; video 02 shows it at (V02 0:57).</p>')
        for bare, advised, seconds in (("2:29", "V01 2:29", 149), ("0:00 to 0:20", "V01 0:00 to 0:20", 0),
                                       ("00:17", "V01 0:17", 17), ("120:00", "V01 2:00:00", 7200)):
            with self.subTest(bare):
                self.refuses(self.book({"01.html": chapter(bare)}),
                             f"error: chapters\\01.html: the time {bare!r} in a Left out or Limits line has no prefix; write "
                             f"it with the chapter's own, as ({advised}), or, when it is not a time in the video, write it "
                             "without the colon")
                linked = f'(<a href="https://youtu.be/abcDEF12345?t={seconds}">{advised}</a>)'
                code, out, err, _ = self.made(self.book({"01.html": chapter(linked)}))
                self.assertEqual(code, 0, err)

    def test_the_two_questions_stay_on_one_page_wherever_a_chapter_ends(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")
        # each chapter one line longer than the last, so a chapter's end falls at every place near its page's foot
        book = self.book({f"{n:02d}.html": bare_chapter(f"{n:02d}", "".join(f"<p>Line {k}.</p>" for k in range(n + 5)))
                          for n in range(1, 25)})
        code, out, err, _ = self.made(book)
        self.assertEqual(code, 0, err)
        counts = [tuple(max((t.count(q) for t in page), default=0) for q in ("What is the lesson?", "Where is it used?"))
                  for page in page_texts(book.with_suffix(".pdf"))]
        self.assertEqual(sum(a for a, _ in counts), 24, "every chapter's first question is drawn")
        self.assertEqual([p for p, (a, b) in enumerate(counts, 1) if a != b], [], "no page holds one question without the other")

    def test_a_table_row_never_splits_and_a_table_that_fits_a_page_stays_whole(self):
        self.edge_or_skip()
        self.fonts_or_skip("georgia.ttf", "segoeui.ttf")

        def table(n, rows):
            return ("<table><tr><th>Step</th><th>What happens</th></tr>"
                    + "".join(f"<tr><td>{r}</td><td>start{n}x{r}. " + "Words of the step, said plainly. " * 5 + f"stop{n}x{r}.</td></tr>"
                              for r in range(rows)) + "</table>")
        # a table of four rows of three lines, two lines lower on each chapter's page than the last, then one taller than a page
        chapters = {f"{n:02d}.html": bare_chapter(f"{n:02d}", "".join(f"<p>Line {k}.</p>" for k in range(2 * n)) + table(n, 4))
                    for n in range(1, 14)}
        chapters["14.html"] = bare_chapter("14", table(14, 40))
        book = self.book(chapters)
        code, out, err, _ = self.made(book)
        self.assertEqual(code, 0, err)
        pages = {}  # (chapter, row): the page each end of the row's long cell is drawn on
        for p, page in enumerate(page_texts(book.with_suffix(".pdf")), 1):
            for kind, n, r in re.findall(r"(start|stop)(\d+)x(\d+)\.", "".join(page)):
                pages.setdefault((int(n), int(r)), {})[kind] = p
        self.assertEqual(len(pages), 13 * 4 + 40, "every row is drawn")
        self.assertEqual([k for k, v in pages.items() if v.get("start") != v.get("stop")], [], "no row splits across pages")
        self.assertEqual([n for n in range(1, 14) if len({pages[n, r]["start"] for r in range(4)}) > 1], [],
                         "a table that fits on a page stays whole")
        self.assertGreater(len({pages[14, r]["start"] for r in range(40)}), 1, "a table taller than a page prints across pages")


if __name__ == "__main__":
    unittest.main(verbosity=2)
