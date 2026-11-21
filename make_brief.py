"""make_brief.py: turn a brief's working HTML page into the file a reader gets, a PDF or a Word document.

Usage: <venv python> make_brief.py <page.html> --pdf | --docx

The file is written beside the page with the page's name and the new extension (`<topic>.html` gives `<topic>.pdf`),
so the page is named for the topic. It replaces an earlier file of that name only once the new one is complete.
Exit 0 prints the file's path; anything else prints one line saying why and exits 1.

Assumptions (named here so nobody has to dig):
- The page is written by the agent from a stranger's text (a title, a description, a transcript), so both outputs
  check it first (check_page). It must carry, before any element other than html, head, title and meta, the line
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">
  It is refused if it holds a script, a stylesheet link, a frame, an embedded object, media, a form, SVG or MathML,
  a base address or a meta refresh; an address in any attribute other than <img src> and <a href>; or CSS naming
  url(, @import, image-set or a backslash escape, or a style block holding <. An attribute given twice is refused
  (Python keeps the last value, a browser the first). Every <img> must name a file in the `pictures` folder beside
  the page as `pictures/<file>`: no scheme, no drive, no UNC path, no `..`.
- Edge never sees the agent's page. Python's parser and Edge's read some markup differently (comments, CDATA,
  charsets, repeated attributes), so a page the checks pass could still make Edge fetch, a UNC path among it, which
  sends the Windows login hash. The PDF is printed from a copy rebuilt from the parse the checks read (rebuild):
  the script's own doctype, charset line, policy line and <title> (the first heading's text), then only ALLOWED_TAGS
  with only ALLOWED_ATTRS, every picture as pictures/<its file's name>, a link's address only when it is http or
  https, all text escaped, the style block's text as checked; comments, declarations, processing instructions and
  every other tag are dropped (their text is kept). The Word file is written from the same parse.
- PDF: Microsoft Edge, found through the App Paths registry key (per user, then the machine), never a fixed path.
  It runs headless with a fresh temporary profile (so it runs while the user's own Edge is open, and nothing of
  theirs is read), --no-pdf-header-footer (otherwise every page carries the date and the page's local path), a
  proxy at a closed loopback port for every address, loopback included (so neither the page nor Edge's own calls to
  Microsoft reach a network; a UNC path is opened by Windows, not Edge, which is why the copy above matters), and
  one time limit of EDGE_SECONDS for the launch and the print together. msedge.exe returns before its browser has
  printed, so the script waits for the browser to end (it holds the profile's lockfile while it runs), then checks
  the file exists and is not empty. On a timeout it ends the Edge processes started on its profile. The profile is
  removed afterwards; when it cannot be, a warning names it. Edge can be absent (users in the European Economic Area
  can remove it, so can managed machines): the script says so in one line and that Word is available.
- Word: python-docx (it brings lxml) from requirements.txt. A closed set of tags is written: h1 to h6, p, ul, ol,
  li, table, tr, td, th, figure, img, figcaption, strong, b, em, i, a, br. Text in any other allowed tag is kept as
  plain text (a warning names the tag once; plain containers such as div and span need none). A link is written as
  its text with its address after it in brackets, never as a link Word would follow; a link that is not http or
  https keeps only its text. Characters XML cannot hold are removed. A paragraph whose own or inherited dir is rtl is
  marked right to left (w:bidi on the paragraph, w:rtl on its runs). Pictures are scaled down to the text width,
  never up; a picture Word cannot read is refused with its name.
- Known limits of the Word file: numbered lists are numbered as text ("1. "), because Word's own numbering runs on
  across separate lists; a picture inside a table is left out with a warning; a table inside a table is flattened
  into its cell; a paragraph inside a list item starts a plain paragraph; CSS styling is not carried over.
"""
import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote

POLICY = "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"
EDGE_KEY = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe"
EDGE_SECONDS = 120
EDGE_POLL = 0.05
EDGE_FLAGS = ("--headless", "--disable-gpu", "--no-first-run", "--disable-extensions", "--no-pdf-header-footer",
              "--proxy-server=http://127.0.0.1:9", "--proxy-bypass-list=<-loopback>")
# ends the Edge processes whose command line holds this run's profile (a fresh random folder, so never the user's)
END_EDGE = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -and "
            "$_.CommandLine.Contains($env:MAKE_BRIEF_PROFILE) } | ForEach-Object { Stop-Process -Id $_.ProcessId "
            "-Force -ErrorAction SilentlyContinue }")
REFUSED_TAGS = {"script", "link", "iframe", "frame", "frameset", "object", "embed", "applet", "portal", "base",
                "video", "audio", "source", "track", "picture", "input", "form", "svg", "math"}
URL_ATTRS = {"src", "srcset", "href", "poster", "background", "data", "action", "formaction", "ping", "longdesc",
             "cite", "manifest", "lowsrc", "dynsrc", "xlink:href"}
CSS_FETCH = re.compile(r"url\(|@import|image-set|\\", re.I)
BEFORE_POLICY = {"html", "head", "title", "meta"}  # the only tags allowed ahead of the policy line
PICTURE_RE = re.compile(r"pictures/([^/\\:]+)")
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
# the tags the rebuilt copy may hold; any other tag is dropped and its text kept
ALLOWED_TAGS = HEADINGS | {
    "html", "body", "p", "ul", "ol", "li", "dl", "dt", "dd", "table", "caption", "thead", "tbody", "tfoot", "tr",
    "td", "th", "figure", "img", "figcaption", "strong", "b", "em", "i", "u", "a", "br", "hr", "div", "section",
    "article", "header", "footer", "main", "nav", "aside", "span", "blockquote", "pre", "code", "sup", "sub",
    "small", "mark", "abbr", "time", "q", "cite"}
# the attributes it may hold, each kept only when its value fits (None: any text); img src and a href apart
ALLOWED_ATTRS = {"dir": re.compile(r"(?i)rtl|ltr|auto"), "lang": re.compile(r"[A-Za-z0-9-]{1,35}"),
                 "class": re.compile(r"[\w -]{0,200}"), "colspan": re.compile(r"\d{1,3}"),
                 "rowspan": re.compile(r"\d{1,3}"), "alt": None, "style": None}
WEB_LINK = re.compile(r"(?i)https?://")
QUIET_TAGS = {"html", "body", "div", "section", "article", "header", "footer", "main", "span", "thead", "tbody",
              "tfoot", "hr", "nav", "aside", "figure", "tr"}  # their text is written, no warning
BLOCKS = HEADINGS | {"p", "li", "figcaption"}
INLINE = {"strong", "b", "em", "i", "a", "br", "span", "code", "sup", "sub", "small", "u", "mark", "abbr", "time",
          "q", "cite"}  # every other tag starts and ends a paragraph
VOID = {"br", "img", "meta", "hr"}
# what XML 1.0 cannot hold: C0 controls other than tab, newline and carriage return, lone surrogates, U+FFFE, U+FFFF
NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f" + chr(0xD800) + "-" + chr(0xDFFF) + chr(0xFFFE) + chr(0xFFFF) + "]")
QUARTER_INCH = 228600  # EMU


class BriefError(Exception):
    pass


def picture_path(src, folder):
    """The file an <img src> names, or BriefError: only pictures/<file> inside the page's own pictures folder."""
    m = PICTURE_RE.fullmatch(src or "")
    name = unquote(m.group(1)) if m else ""
    pictures = (folder / "pictures").resolve()
    ok = name not in ("", ".", "..") and not re.search(r"[/\\:\x00-\x1f]", name)
    path = (pictures / name).resolve() if ok else None
    if not path or path.parent != pictures or not path.is_file():
        raise BriefError(f"a picture must be a file in the pictures folder beside the page, named pictures/<file>: {src!r}")
    return path


class PageCheck(HTMLParser):
    """The rules every page meets before either file is made, and the parse both files are made from (module notes).
    events holds ("start", tag, attributes kept), ("end", tag) and ("data", text) for the allowed tags only."""

    def __init__(self, folder):
        super().__init__(convert_charrefs=True)
        self.folder, self.policy, self.in_style, self.in_title = folder, False, False, False
        self.events, self.styles, self.heading, self.in_heading = [], [], None, False

    def handle_starttag(self, tag, attrs):
        names = [k for k, _ in attrs]
        if len(set(names)) != len(names):
            raise BriefError(f"<{tag}> gives an attribute twice; give each attribute once")
        a = {k: (v or "") for k, v in attrs}
        equiv = a.get("http-equiv", "").lower()
        if tag == "meta" and equiv == "content-security-policy" and " ".join(a.get("content", "").split()) == POLICY:
            self.policy = True
            return
        if not self.policy and tag not in BEFORE_POLICY:
            raise BriefError(f"the page must carry the content policy line before any other element; <{tag}> comes first")
        if tag in REFUSED_TAGS or (tag == "meta" and equiv == "refresh"):
            raise BriefError(f"the page holds <{tag}>, which could make the printer fetch from the network")
        for name in a:
            if name in URL_ATTRS and (tag, name) not in (("img", "src"), ("a", "href")):
                raise BriefError(f"the page gives <{tag}> an address in {name}=; only <img src> and <a href> may")
        if CSS_FETCH.search(a.get("style", "")):
            raise BriefError(f"a style on <{tag}> names url(, @import, image-set or a backslash escape")
        self.in_style, self.in_title = tag == "style", tag == "title"
        if tag in HEADINGS and self.heading is None:
            self.heading, self.in_heading = [], True
        if tag not in ALLOWED_TAGS:
            return
        kept = {k: v for k, v in a.items()
                if k in ALLOWED_ATTRS and (ALLOWED_ATTRS[k] is None or ALLOWED_ATTRS[k].fullmatch(v))}
        if tag == "img":
            kept = {"src": "pictures/" + quote(picture_path(a.get("src"), self.folder).name), **kept}
        if tag == "a" and WEB_LINK.match(a.get("href", "")):
            kept["href"] = a["href"]
        self.events.append(("start", tag, kept))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ALLOWED_TAGS and tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        self.in_style = self.in_title = False
        if tag in HEADINGS:
            self.in_heading = False
        if tag in ALLOWED_TAGS:
            self.events.append(("end", tag))

    def handle_data(self, data):
        if self.in_style:
            if CSS_FETCH.search(data) or "<" in data:
                raise BriefError("the page's style names url(, @import, image-set, a backslash escape or <")
            self.styles.append(data)
        elif not self.in_title:
            self.events.append(("data", data))
            if self.in_heading:
                self.heading.append(data)


def check_page(page):
    check = PageCheck(page.parent)
    check.feed(page.read_text(encoding="utf-8"))
    check.close()
    if not check.policy:
        raise BriefError(f'the page has no content policy line; it must carry <meta http-equiv="Content-Security-Policy" '
                         f'content="{POLICY}">')
    return check


def rebuild(check):
    """The page Edge prints: only what the check read and allowed, under the script's own head (module notes)."""
    body = []
    for kind, value, *attrs in check.events:  # value: the text of a data event, else the tag
        if kind == "data":
            body.append(html.escape(value, quote=False))
        elif kind == "end":
            body.append("" if value in VOID else f"</{value}>")
        else:
            body.append(f"<{value}" + "".join(f' {k}="{html.escape(v)}"' for k, v in attrs[0].items()) + ">")
    title = html.escape(" ".join("".join(check.heading or []).split()), quote=False)
    return (f'<!doctype html>\n<meta charset="utf-8">\n<meta http-equiv="Content-Security-Policy" content="{POLICY}">\n'
            f"<title>{title}</title>\n<style>{''.join(check.styles)}</style>\n{''.join(body)}\n")


# ---------- PDF ----------

def find_edge():
    import winreg
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive, EDGE_KEY) as key:
                path = Path(str(winreg.QueryValueEx(key, "")[0]).strip('"'))
        except OSError:
            continue
        if path.is_file():
            return path
    return None


def edge_holds(profile):
    """True while an Edge browser runs on this profile: it keeps `lockfile` open with no sharing and drops it at exit."""
    try:
        os.close(os.open(profile / "lockfile", os.O_RDWR))
    except FileNotFoundError:
        return False
    except PermissionError:
        return True
    return False


def wait_for_edge(profile, deadline):
    """msedge.exe often returns before the browser it starts has printed anything (measured: 0.03 s, the PDF at
    0.5 s, the browser gone at 0.65 s), and sometimes only once it has ended. The browser takes the profile's lock
    first and writes `Local State` after it, so it has ended when that file exists and the lock is not held."""
    while time.monotonic() < deadline:
        if (profile / "Local State").exists() and not edge_holds(profile):
            return
        time.sleep(EDGE_POLL)
    raise BriefError("timed out")


def end_edge(profile):
    """Ends the Edge processes started on this profile, after a timeout (the launcher has long exited by then)."""
    try:
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", END_EDGE], capture_output=True,
                       timeout=30, env={**os.environ, "MAKE_BRIEF_PROFILE": str(profile)})
    except (OSError, subprocess.TimeoutExpired):
        print(f"warning: could not end the Edge processes running on {profile}", file=sys.stderr)


def remove_profile(profile):
    for _ in range(20):  # Edge can hold a file for a moment after its lock is gone
        shutil.rmtree(profile, ignore_errors=True)
        if not profile.exists():
            return
        time.sleep(EDGE_POLL)
    print(f"warning: could not remove Edge's temporary profile {profile}; delete it by hand", file=sys.stderr)


def make_pdf(page, check, out):
    edge = find_edge()
    if not edge:
        raise BriefError("Microsoft Edge was not found on this machine, so no PDF can be made here; "
                         "a Word file can: run again with --docx")
    part = out.with_name(f".{out.stem}-printing.pdf")
    part.unlink(missing_ok=True)
    copy, profile = None, Path(tempfile.mkdtemp(prefix="make-brief-edge-"))
    deadline = time.monotonic() + EDGE_SECONDS  # one limit for the launch and the print together
    try:
        # a fresh name no one can plant or collide with, beside the page so pictures/ resolves
        fd, name = tempfile.mkstemp(prefix=".make-brief-", suffix=".html", dir=page.parent)
        copy = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(rebuild(check))
        subprocess.run([str(edge), *EDGE_FLAGS, f"--user-data-dir={profile}", f"--print-to-pdf={part}",
                        copy.as_uri()], capture_output=True, timeout=EDGE_SECONDS)
        wait_for_edge(profile, deadline)
    except (subprocess.TimeoutExpired, BriefError):
        end_edge(profile)
        part.unlink(missing_ok=True)
        raise BriefError(f"Edge did not finish printing within {EDGE_SECONDS} s") from None
    finally:
        if copy:
            copy.unlink(missing_ok=True)
        remove_profile(profile)
    if not part.is_file() or part.stat().st_size == 0:
        part.unlink(missing_ok=True)
        raise BriefError("Edge ended without writing the PDF")
    os.replace(part, out)


# ---------- Word ----------

def mark_rtl(par):
    from docx.oxml import OxmlElement
    par.paragraph_format.element.get_or_add_pPr().append(OxmlElement("w:bidi"))


def add_run(par, text, bold, italic, rtl):
    from docx.oxml import OxmlElement
    r = par.add_run(text)
    r.bold, r.italic = bold or None, italic or None
    if rtl:
        r._r.get_or_add_rPr().append(OxmlElement("w:rtl"))


class DocxWriter:
    """Writes the closed set of tags from the checked parse into a python-docx Document (module notes)."""

    def __init__(self, doc, folder):
        self.doc, self.folder = doc, folder
        self.stack = []  # (tag, True for rtl, False for ltr, None when the tag sets no direction)
        self.par, self.at_start = None, True  # the paragraph text goes into, made when text arrives
        self.lists = []  # [tag, items so far] for each open ul or ol
        self.table, self.table_depth = None, 0  # rows of cells; each cell a list of (text, bold, italic, rtl)
        self.bold = self.italic = 0
        self.href, self.warned = None, set()
        section = doc.sections[0]
        self.max_width = section.page_width - section.left_margin - section.right_margin

    def run(self, events):
        for kind, value, *attrs in events:
            if kind == "start":
                self.handle_starttag(value, attrs[0])
            elif kind == "end":
                self.handle_endtag(value)
            else:
                self.handle_data(value)

    def rtl(self):
        return next((r for _, r in reversed(self.stack) if r is not None), False)

    def new_par(self, style=None):
        self.par, self.at_start = self.doc.add_paragraph(style=style), True
        if self.rtl():
            mark_rtl(self.par)
        return self.par

    def end_par(self):
        if self.par is not None and self.par.runs:
            last = self.par.runs[-1]
            last.text = last.text.rstrip(" ")
        self.par = None

    def handle_starttag(self, tag, a):
        if tag not in INLINE:
            self.end_par()
        if tag not in VOID:
            d = a.get("dir", "").lower()
            self.stack.append((tag, True if d == "rtl" else False if d == "ltr" else None))
        if tag in ("strong", "b"):
            self.bold += 1
        elif tag in ("em", "i"):
            self.italic += 1
        elif tag == "a":
            self.href = a.get("href", "")
        elif tag == "br":
            self.text("\n")
        elif tag == "img":
            self.picture(a.get("src"))
        elif tag == "table":
            self.table_depth += 1
            if self.table_depth == 1:
                self.table = []
        elif tag in ("tr", "td", "th") and self.table_depth:
            if self.table_depth == 1 and tag == "tr":
                self.table.append([])
            elif self.table_depth == 1 and self.table:
                self.table[-1].append([])
        elif tag in ("ul", "ol"):
            self.lists.append([tag, 0])
        elif tag in BLOCKS and not self.table_depth:
            self.start_block(tag)
        elif tag not in BLOCKS and tag not in QUIET_TAGS and tag not in self.warned:
            self.warned.add(tag)
            print(f"warning: <{tag}> is not one of the tags a Word brief holds; its text is kept as plain text",
                  file=sys.stderr)

    def start_block(self, tag):
        if tag[0] == "h":
            self.par, self.at_start = self.doc.add_heading("", int(tag[1])), True
            if self.rtl():
                mark_rtl(self.par)
        elif tag == "li":
            kind = self.lists[-1] if self.lists else ["ul", 0]
            depth = max(1, min(len(self.lists), 3))
            if kind[0] == "ol":
                kind[1] += 1
                self.new_par().paragraph_format.left_indent = QUARTER_INCH * depth
                self.text(f"{kind[1]}. ")
            else:
                self.new_par("List Bullet" if depth == 1 else f"List Bullet {depth}")
        else:
            self.new_par("Caption" if tag == "figcaption" else None)

    def handle_endtag(self, tag):
        if not any(t == tag for t, _ in self.stack):
            return
        while self.stack:
            t, _ = self.stack.pop()
            self.close_tag(t)
            if t == tag:
                break

    def close_tag(self, tag):
        if tag not in INLINE:
            self.end_par()
        if tag in ("strong", "b"):
            self.bold -= 1
        elif tag in ("em", "i"):
            self.italic -= 1
        elif tag == "a":
            href, self.href = self.href, None
            if href:  # the check kept it only when it is http or https
                self.text(f" ({href})")
        elif tag in ("ul", "ol"):
            self.lists.pop()
        elif tag == "table":
            self.table_depth -= 1
            if not self.table_depth:
                self.write_table()

    def handle_data(self, data):
        self.text(re.sub(r"\s+", " ", data))

    def text(self, text):
        text = NOT_XML.sub("", text)
        if self.table_depth:
            if self.table and self.table[-1]:
                head = any(t == "th" for t, _ in self.stack)
                self.table[-1][-1].append((text, bool(self.bold) or head, bool(self.italic), self.rtl()))
            return
        if self.par is None:
            if not text.strip():
                return
            self.new_par()
        if self.at_start:
            text = text.lstrip(" ")
            if not text:
                return
            self.at_start = False
        add_run(self.par, text, bool(self.bold), bool(self.italic), self.rtl())

    def picture(self, src):
        path = picture_path(src, self.folder)  # checked by check_page too; checked again where it is opened
        if self.table_depth:
            print(f"warning: a picture inside a table is left out of the Word file: {src}", file=sys.stderr)
            return
        from docx.image.exceptions import InvalidImageStreamError, UnexpectedEndOfFileError, UnrecognizedImageError
        try:
            self.doc.add_picture(str(path))
        except (InvalidImageStreamError, UnexpectedEndOfFileError, UnrecognizedImageError, OSError):
            raise BriefError(f"Word cannot read the picture {path.name}; replace it with a JPEG or PNG") from None
        shape = self.doc.inline_shapes[-1]
        if shape.width > self.max_width:
            shape.height, shape.width = int(shape.height * self.max_width / shape.width), self.max_width

    def write_table(self):
        rows, self.table = [r for r in self.table if r], None
        if not rows:
            return
        grid = self.doc.add_table(rows=len(rows), cols=max(len(r) for r in rows))
        grid.style = "Table Grid"
        for i, row in enumerate(rows):
            for j, runs in enumerate(row):
                par, start = grid.cell(i, j).paragraphs[0], True
                if runs and runs[0][3]:
                    mark_rtl(par)
                for text, bold, italic, rtl in runs:
                    text = text.lstrip(" ") if start else text
                    if text:
                        start = False
                        add_run(par, text, bold, italic, rtl)


def make_docx(page, check, out):
    from docx import Document
    doc = Document()
    DocxWriter(doc, page.parent).run(check.events)
    part = out.with_name(f".{out.stem}-writing.docx")
    try:
        doc.save(str(part))
        os.replace(part, out)
    finally:
        part.unlink(missing_ok=True)


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Make the PDF or Word file of a brief from its working HTML page.")
    ap.add_argument("page", help="the brief's HTML page; the file is written beside it under the same name")
    kind = ap.add_mutually_exclusive_group(required=True)
    kind.add_argument("--pdf", action="store_true", help="print the page to PDF with Microsoft Edge")
    kind.add_argument("--docx", action="store_true", help="write the page as a Word document")
    args = ap.parse_args(argv)
    page = Path(args.page).resolve()
    out = page.with_suffix(".pdf" if args.pdf else ".docx")
    try:
        if page.suffix.lower() not in (".html", ".htm") or not page.is_file():
            raise BriefError(f"not an HTML page: {args.page}")
        check = check_page(page)
        if args.pdf:
            make_pdf(page, check, out)
        else:
            make_docx(page, check, out)
    except BriefError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001 - last resort: one clear line, non-zero exit
        print(f"error: unexpected {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
