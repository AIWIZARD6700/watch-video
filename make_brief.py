"""make_brief.py: turn a brief's working HTML page into the file a reader gets, a PDF or a Word document.

Usage: <venv python> make_brief.py <page.html> --pdf | --docx | --book white|black

The file is written beside the page with the page's name and the new extension (`<topic>.html` gives `<topic>.pdf`),
so the page is named for the topic. It replaces an earlier file of that name only once the new one is complete.
Exit 0 prints the file's path (a book adds one line: its page count and the page each chapter starts on); anything
else prints one line saying why and exits 1.

Assumptions (named here so nobody has to dig):
- The page is written by the agent from a stranger's text (a title, a description, a transcript), so both outputs
  check it first (check_page). It must carry, before any element other than html, head, title and meta, the line
  <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">
  It is refused if it holds a script, a stylesheet link, a frame, an embedded object, media, a form, SVG or MathML,
  a base address or a meta refresh; an address in any attribute other than <img src> and <a href>; or CSS naming
  url(, @import, image-set or a backslash escape, or a style block holding <. An attribute given twice is refused
  (Python keeps the last value, a browser the first), and so is an id given twice on one page. Every <img> must name a file in the `pictures` folder beside
  the page as `pictures/<file>`: no scheme, no drive, no UNC path, no `..`.
- Edge never sees the agent's page. Python's parser and Edge's read some markup differently (comments, CDATA,
  charsets, repeated attributes), so a page the checks pass could still make Edge fetch, a UNC path among it, which
  sends the Windows login hash. The PDF is printed from a copy rebuilt from the parse the checks read (rebuild):
  the script's own doctype, charset line, policy line and <title> (the first heading's text), then only ALLOWED_TAGS
  with only ALLOWED_ATTRS, every picture as pictures/<its file's name>, a link's address only when it is http or
  https, all text escaped, the style block's text as checked; comments, declarations, processing instructions and
  every other tag are dropped (their text is kept). The Word file is written from the same parse. An id is kept
  only when it matches IN_PAGE, and a link's address may also be # and such an id (an in-page link); Word keeps only
  the text of an in-page link.
- A playlist's book (--book white|black): the page is the seat's own parts, in the playlist folder, holding
  BOOK_MARK once where the chapters go. The chapter files, chapters\\NN.html beside it, are joined in there in name
  order and read by the same check and parse as the rest (check_page), so a chapter is checked as any page is, and a
  refusal, or a chapter that ends in unfinished markup, names the chapter file. A chapter is a stranger's text, so it
  must also open with <h2 id="chNN"> (NN from its name), with no text before it and no other <h2> after it, carry no
  style block or style attribute (one chapter's style would restyle every page), and carry no id="contents" and no
  other chapter's id; the seat's own part may carry no id of the form chNN. Chapter names of different widths
  are refused, so name order is number order. A page holding BOOK_MARK is refused under --pdf and --docx, and a book
  has no Word form. The book is printed in the look's
  colours (BOOK_LOOKS: the page number alone in the bottom margin, each chapter's first heading on a new page, the
  contents element id="contents" on its own page, each contents page number in a fixed width, so the placeholder
  and the real number lay out alike) twice: the first print with three-digit placeholders, then each
  chapter's page is read from the PDF (chapter_pages: the classic xref table, the page tree walked in order however
  deep it nests, a node met twice refused, the catalog's /Dests, where Edge writes each in-page link's target with its page object; measured on
  Edge 158), then the second print carries those pages after each contents link. Each chapter id must be linked
  from the contents. If the second print lands any chapter on another page, no book is written. BOOK_SECONDS is
  the limit for each print: a book of 12 chapters, 75 pages and 61 pictures of 1280x720 (23 MB) printed twice in
  4.0 s on the owner's machine, so 300 s leaves room for a playlist at its cap of 200 videos.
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
from types import SimpleNamespace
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
IN_PAGE = r"[A-Za-z][A-Za-z0-9_-]{0,63}"  # an id, and what an in-page link may name after its #
ALLOWED_ATTRS = {"dir": re.compile(r"(?i)rtl|ltr|auto"), "lang": re.compile(r"[A-Za-z0-9-]{1,35}"),
                 "class": re.compile(r"[\w -]{0,200}"), "colspan": re.compile(r"\d{1,3}"),
                 "rowspan": re.compile(r"\d{1,3}"), "alt": None, "style": None, "id": re.compile(IN_PAGE)}
WEB_LINK = re.compile(r"(?i)https?://")
IN_PAGE_LINK = re.compile("#" + IN_PAGE)
QUIET_TAGS = {"html", "body", "div", "section", "article", "header", "footer", "main", "span", "thead", "tbody",
              "tfoot", "hr", "nav", "aside", "figure", "tr"}  # their text is written, no warning
BLOCKS = HEADINGS | {"p", "li", "figcaption"}
INLINE = {"strong", "b", "em", "i", "a", "br", "span", "code", "sup", "sub", "small", "u", "mark", "abbr", "time",
          "q", "cite"}  # every other tag starts and ends a paragraph
VOID = {"br", "img", "meta", "hr"}
# what XML 1.0 cannot hold: C0 controls other than tab, newline and carriage return, lone surrogates, U+FFFE, U+FFFF
NOT_XML = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f" + chr(0xD800) + "-" + chr(0xDFFF) + chr(0xFFFE) + chr(0xFFFF) + "]")
QUARTER_INCH = 228600  # EMU
# ---------- a playlist's book (module notes) ----------
BOOK_MARK = "<!-- chapters -->"  # where the book page takes the chapter files
CHAPTER_NAME = re.compile(r"\d{2,3}\.html")  # chapters\NN.html, whose first heading carries id="chNN"
BOOK_SECONDS = 300  # per print; measured 2 s a print for 12 chapters and 61 pictures (module notes)
BOOK_STYLE = """
@page { size: Letter; margin: 0.75in 0.8in; background: %(page)s;
  @bottom-center { content: counter(page); font-family: "Segoe UI", Arial, sans-serif; font-size: 11px; color: %(soft)s } }
html, body { background: %(page)s; color: %(text)s; print-color-adjust: exact; -webkit-print-color-adjust: exact }
body { margin: 0; font-family: "Segoe UI", Arial, sans-serif; font-size: 14px; line-height: 1.5 }
h1, h2, h3 { line-height: 1.2 } h2[id^="ch"] { break-before: page } #contents { break-before: page; break-after: page }
#contents .page { float: right; width: 3.5em; text-align: right; color: %(soft)s } a { color: %(link)s }
img { max-width: 100%%; height: auto } figure { margin: 12px 0; break-inside: avoid }
figcaption, small { font-size: 12px; color: %(soft)s } code { font-family: Consolas, monospace; font-size: 13px }
table { border-collapse: collapse } th, td { border-top: 1px solid %(soft)s; padding: 4px 8px; text-align: left }
"""
BOOK_LOOKS = {  # each colour at least 4.5 to 1 against its page (BRIEF.md, Colours)
    "white": BOOK_STYLE % {"page": "#ffffff", "text": "#1a1a1a", "soft": "#555555", "link": "#1a4fa0"},
    "black": BOOK_STYLE % {"page": "#000000", "text": "#f2f2f2", "soft": "#b8b8b8", "link": "#8ab4ff"},
}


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
        self.ids, self.chapter, self.first_pending = set(), None, False  # chapter: the id of the chapter being read
        self.book = False  # a book page: its own elements may not take a chapter's id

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
        if self.chapter:
            self.chapter_rules(tag, a)
        elif self.book and re.fullmatch(r"ch\d+", a.get("id", "")):
            raise BriefError(f"the book page gives <{tag}> the id {a['id']!r}; an id of the form chNN is a chapter's alone")
        if a.get("id"):
            if a["id"] in self.ids:  # !r: an id holding a line break would forge a second error line
                raise BriefError(f"the id {a['id']!r} is given twice; give each id once")
            self.ids.add(a["id"])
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
        if tag == "a" and (WEB_LINK.match(a.get("href", "")) or IN_PAGE_LINK.fullmatch(a.get("href", ""))):
            kept["href"] = a["href"]
        self.events.append(("start", tag, kept))

    def chapter_rules(self, tag, a):
        """A chapter is a stranger's text joined into the book: it opens on its own heading, its only <h2> (each <h2>
        starts a page), carries no style (one chapter's style would restyle every page) and names no other chapter or
        the contents by id."""
        own, given = self.chapter, a.get("id", "")
        if self.first_pending:
            if tag != "h2" or given != own:
                raise BriefError(f'its first element must be <h2 id="{own}">, not <{tag}' + (f" id={given!r}>" if given else ">"))
            self.first_pending = False
        elif tag == "h2":
            raise BriefError("a chapter has one <h2>, its first element; give a later heading <h3>")
        if tag == "style" or "style" in a:
            raise BriefError(f"a chapter carries no style, and it gives <{tag}> one")
        if given == "contents" or (re.fullmatch(r"ch\d+", given) and given != own):
            raise BriefError(f'a chapter may not carry id="{given}"; of the chapter ids it carries only its own, {own}')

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
        if self.chapter and self.first_pending and data.strip():
            raise BriefError(f'text comes before its first element, <h2 id="{self.chapter}">')
        if self.in_style:
            if CSS_FETCH.search(data) or "<" in data:
                raise BriefError("the page's style names url(, @import, image-set, a backslash escape or <")
            self.styles.append(data)
        elif not self.in_title:
            self.events.append(("data", data))
            if self.in_heading:
                self.heading.append(data)


def check_page(page, chapters=()):
    """With chapters (a book), each chapter file is read where the page holds BOOK_MARK, by this same check and
    parse, so the book is checked as one page and a refusal names the chapter file it came from."""
    check, text = PageCheck(page.parent), page.read_text(encoding="utf-8")
    check.book = bool(chapters)
    if chapters and text.count(BOOK_MARK) != 1:
        raise BriefError(f"the book page must hold {BOOK_MARK} once, where the chapters go")
    head, _, tail = text.partition(BOOK_MARK) if chapters else (text, "", "")

    def ends_clean(where):  # html.parser holds an unfinished construct in rawdata or cdata_elem until more text comes
        if check.rawdata or check.cdata_elem or check.in_style or check.in_title:
            raise BriefError(f"{where} ends in unfinished markup (a tag, comment, character reference or style block)")
    check.feed(head)
    if chapters:
        ends_clean(f"the book page's text before {BOOK_MARK}")
    for chapter in chapters:
        name = f"chapters\\{chapter.name}"
        check.chapter, check.first_pending = f"ch{chapter.stem}", True
        try:
            check.feed(chapter.read_text(encoding="utf-8"))
        except BriefError as e:
            raise BriefError(f"{name}: {e}") from None
        except UnicodeDecodeError:
            raise BriefError(f"{name} is not UTF-8 text") from None
        ends_clean(name)
        if check.first_pending:
            raise BriefError(f'{name} holds no element; it must open with <h2 id="{check.chapter}">')
    check.chapter = None
    check.feed(tail)
    check.close()
    if not check.policy:
        raise BriefError(f'the page has no content policy line; it must carry <meta http-equiv="Content-Security-Policy" '
                         f'content="{POLICY}">')
    return check


def rebuild(check, style=""):
    """The page Edge prints: only what the check read and allowed, under the script's own head (module notes).
    style: the script's own CSS, after the page's (a book's look)."""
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
            f"<title>{title}</title>\n<style>{''.join(check.styles)}{style}</style>\n{''.join(body)}\n")


def number_contents(events, pages):
    """The events with each link to a chapter inside the element with id="contents" (the seat's alone: an id is given
    once, and a chapter may not carry this one) followed by the chapter's page as <span class="page">, once per
    chapter; and the set of chapters numbered."""
    out, seen, box, link = [], set(), None, None  # box: [tag, depth] while inside the contents element
    for event in events:
        out.append(event)
        kind, tag = event[0], event[1]
        if kind == "start":
            if box and tag == box[0]:
                box[1] += 1
            elif not box and event[2].get("id") == "contents":
                box = [tag, 1]
            if tag == "a":
                link = event[2].get("href", "")[1:]
        elif kind == "end" and box:
            if tag == "a" and link in pages and link not in seen:
                seen.add(link)
                out += [("start", "span", {"class": "page"}), ("data", str(pages[link])), ("end", "span")]
            if tag == box[0]:
                box[1] -= 1
                box = box if box[1] else None
    return out, seen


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


def make_pdf(page, text, out, seconds=None):
    """Prints text (rebuild's copy) to out with Edge, under one limit of seconds (EDGE_SECONDS when None)."""
    seconds = seconds or EDGE_SECONDS
    edge = find_edge()
    if not edge:
        raise BriefError("Microsoft Edge was not found on this machine, so no PDF can be made here; "
                         "a Word file can: run again with --docx")
    part = out.with_name(f".{out.stem}-printing.pdf")
    part.unlink(missing_ok=True)
    copy, profile = None, Path(tempfile.mkdtemp(prefix="make-brief-edge-"))
    deadline = time.monotonic() + seconds  # one limit for the launch and the print together
    try:
        # a fresh name no one can plant or collide with, beside the page so pictures/ resolves
        fd, name = tempfile.mkstemp(prefix=".make-brief-", suffix=".html", dir=page.parent)
        copy = Path(name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        subprocess.run([str(edge), *EDGE_FLAGS, f"--user-data-dir={profile}", f"--print-to-pdf={part}",
                        copy.as_uri()], capture_output=True, timeout=seconds)
        wait_for_edge(profile, deadline)
    except (subprocess.TimeoutExpired, BriefError):
        end_edge(profile)
        part.unlink(missing_ok=True)
        raise BriefError(f"Edge did not finish printing within {seconds} s") from None
    finally:
        if copy:
            copy.unlink(missing_ok=True)
        remove_profile(profile)
    if not part.is_file() or part.stat().st_size == 0:
        part.unlink(missing_ok=True)
        raise BriefError("Edge ended without writing the PDF")
    os.replace(part, out)


def chapter_pages(pdf, ids):
    """({id: the page it is on}, the page count), read from the PDF's own structure (module notes)."""
    data = pdf.read_bytes()
    try:
        start = int(re.findall(rb"startxref\s+(\d+)", data)[-1])
        head = re.match(rb"xref\s+(\d+)\s+(\d+)\s+", data[start:])  # Edge writes one classic table, 20 bytes a row
        first, count, rows = int(head.group(1)), int(head.group(2)), start + head.end()
        offsets = {first + i: int(data[rows + 20 * i: rows + 20 * i + 10]) for i in range(count)
                   if data[rows + 20 * i + 17: rows + 20 * i + 18] == b"n"}

        def obj(num):  # a dictionary object holds no stream, so its first endobj is its own
            return data[offsets[num]: data.index(b"endobj", offsets[num])]

        def ref(body, key):
            return int(re.search(rb"/" + key + rb"\s+(\d+)\s+0\s+R", body).group(1))

        visited = set()

        def leaves(num):  # the page tree, in order, however deep it nests; a node met twice is refused
            if num in visited:
                raise ValueError("a page tree node is met twice")
            visited.add(num)
            body = obj(num)
            if b"/Type /Pages" not in body:
                return [num]
            kids = re.search(rb"/Kids\s*\[(.*?)\]", body, re.S).group(1)
            return [leaf for kid in re.findall(rb"(\d+)\s+0\s+R", kids) for leaf in leaves(int(kid))]
        catalog = obj(ref(data[start:], b"Root"))
        order = {num: n for n, num in enumerate(leaves(ref(catalog, b"Pages")), 1)}
        dests = {name.decode(): int(num) for name, num in
                 re.findall(rb"/(" + IN_PAGE.encode() + rb")\s*\[\s*(\d+)\s+0\s+R", obj(ref(catalog, b"Dests")))}
    except (AttributeError, IndexError, KeyError, ValueError, RecursionError):
        raise BriefError("the printed book's page tree or chapter links could not be read") from None
    missing = [i for i in ids if order.get(dests.get(i)) is None]
    if missing:
        raise BriefError(f'the printed book has no place for #{missing[0]}: its chapter\'s first heading must carry '
                         f'id="{missing[0]}"')
    return {i: order[dests[i]] for i in ids}, len(order)


def book_chapters(folder):
    chapters = sorted(p for p in (folder / "chapters").glob("*.html") if p.is_file())
    for p in chapters:
        if not CHAPTER_NAME.fullmatch(p.name):
            raise BriefError(f"chapters\\{p.name} is not named by its position, NN.html")
    if not chapters:
        raise BriefError("the chapters folder beside the book page holds no chapter (NN.html)")
    if len({len(p.stem) for p in chapters}) > 1:  # so name order is number order
        raise BriefError("the chapter files' numbers differ in width (such as 01.html beside 100.html); "
                         "pad them all to one width")
    return chapters


def make_book(page, look, out):
    """Prints the book twice: once to read each chapter's page, once with those pages in the contents. The second
    must land every chapter on the page the contents name, or no book is written. Returns the pages and the count."""
    chapters = book_chapters(page.parent)
    check, ids = check_page(page, chapters), [f"ch{c.stem}" for c in chapters]
    if not find_edge():
        raise BriefError("Microsoft Edge was not found on this machine, so no book can be made here; "
                         "a book has no Word form")
    first, second = (out.with_name(f".{out.stem}-{n}.pdf") for n in ("first", "second"))

    def printed(pages, to):
        events, seen = number_contents(check.events, pages)
        missing = [i for i in ids if i not in seen]
        if missing:
            raise BriefError(f'the contents (the element with id="contents") has no link to #{missing[0]}')
        copy = SimpleNamespace(events=events, styles=check.styles, heading=check.heading)
        make_pdf(page, rebuild(copy, BOOK_LOOKS[look]), to, BOOK_SECONDS)
        return chapter_pages(to, ids)
    try:
        pages, _ = printed(dict.fromkeys(ids, "000"), first)  # three digits hold the place of the numbers to come
        landed, count = printed(pages, second)
        moved = [i for i in ids if landed[i] != pages[i]]
        if moved:
            raise BriefError(f"on the second print {moved[0]} moved from page {pages[moved[0]]} to page "
                             f"{landed[moved[0]]}, so no book was written")
        os.replace(second, out)
    finally:
        first.unlink(missing_ok=True)
        second.unlink(missing_ok=True)
    return landed, count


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
            if href and WEB_LINK.match(href):  # an in-page link (#...) keeps only its text, as Word cannot follow it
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
    kind.add_argument("--book", choices=sorted(BOOK_LOOKS), help="print a playlist's book page, with the chapter files "
                      "joined in at " + BOOK_MARK + ", to PDF in that look")
    args = ap.parse_args(argv)
    page = Path(args.page).resolve()
    out = page.with_suffix(".docx" if args.docx else ".pdf")
    try:
        if page.suffix.lower() not in (".html", ".htm") or not page.is_file():
            raise BriefError(f"not an HTML page: {args.page}")
        if args.book:
            pages, count = make_book(page, args.book, out)
        elif BOOK_MARK in page.read_text(encoding="utf-8"):
            raise BriefError(f"this page holds {BOOK_MARK}, so it is a playlist's book: make it with --book white "
                             f"or --book black")
        elif args.pdf:
            make_pdf(page, rebuild(check_page(page)), out)
        else:
            make_docx(page, check_page(page), out)
    except BriefError as e:  # one line, whatever line breaks (U+2028, a form feed) the page put in a tag name or id
        print("error: " + " ".join(str(e).splitlines()), file=sys.stderr)
        return 1
    except Exception as e:  # noqa: BLE001 - last resort: one clear line, non-zero exit
        print(f"error: unexpected {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    print(out)
    if args.book:
        print(f"{count} pages; chapters start on " + ", ".join(f"page {p} ({i})" for i, p in pages.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
