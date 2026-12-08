"""make_brief.py: turn a brief's working HTML page into the file a reader gets, a PDF or a Word document.

Usage: <venv python> make_brief.py <page.html> --pdf | --docx | --book white|black

The file is written beside the page with the page's name and the new extension (`<topic>.html` gives `<topic>.pdf`),
so the page is named for the topic. It replaces an earlier file of that name only once the new one is complete.
Exit 0 prints the file's path (a book adds two lines: its page count, the pages each chapter and the Conclusion span
and any page left with a gap at its foot, then each chapter's word count and its conclusion's); anything else prints
one line saying why and exits 1.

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
  style block or style attribute (one chapter's style would restyle every page), and carry no id but its own chNN,
  its sections' chNN-s1 onward and its conclusion's chNN-end; the seat's own part may carry no id that begins ch, nor
  one that begins mb- (TOOL_ID, the ids the tool gives what it measures). Chapter names of different widths are
  refused, so name order is number order. A page holding BOOK_MARK is refused under --pdf and --docx, and a book has
  no Word form.
- A chapter's parts (PLAYLIST.md section 5, book standard revision 3) are named by class, read from the raw attribute
  as one case-sensitive value (CHAPTER_CLASSES): only credit or leftout on <p>, learn, words, end or pair on <div>,
  who on <span>, and none on a figure; revision 2's short, small, medium and full are refused by name. Every figure
  holds one <img> then one <figcaption> (white space apart), no figure holds another and no <img> or <figcaption>
  stands anywhere else, inside a caption included; a caption's first <b> or <strong> holds the figure's number N.M
  as a whole pair (N the chapter's position without leading zeros, M its order in the chapter, so 7.1 never matches
  7.10; each part at most four digits, so a longer run is no number and the caption is refused; digits of any script
  and the Arabic decimal mark or full-width full stop count; the number only, never the word "Figure", since a
  chapter is in the user's language). Every picture carries data-crop: four whole numbers in ASCII digits from 0 to
  100, one space apart, its left, top, right and bottom edges, left below right and top below bottom (crop_of). Its
  headings are its one <h2>, <h3> and <h4>. Its shape is read from a tree of its events (chapter_shape): no words
  stand outside its elements (the book is printed from its elements, so they would vanish); an <h3> is a
  label with no id in the learn or words <div>, a section outside every <div> (chNN-s1 onward, in order), or the
  conclusion's chNN-end; an <h4> comes after the first section unless it is in the conclusion; there is at least one
  section and exactly one <div class="end">, at the top level after the last section, holding that <h3>, at least one
  <p>, then one <h4> and an <ol> of exactly two <li>, no other <h4> at any depth, and no figure or quote; only <p class="leftout"> follows it, at
  least one; a <div class="pair"> holds exactly two figures and nothing else, and is never inside another.
- Times and "I" (B1): wherever the chapter's own prefix (V07) is followed by a space and a digit, the time must be in
  the one form, (V07 4:12) or (V07 1:04:12): the prefix directly after (, no leading zero on the first part, then ),
  " to ", a comma or a semicolon, and a link around the time holds neither bracket. Those times are all links or all
  plain text. Code and a quote's own words are not read; a quote's speaker line is (time_form). In a Left out or
  Limits line, <p class="leftout">, a time with no prefix, such as 2:29, is refused; nowhere else. The words I, I'm,
  I've, I'd and I'll are refused in the chapter's own words unless the word before begins with a capital letter
  (Type I errors); its title, credit line, quotes, code, <q> and words between paired double quotation marks are not
  its own (no_i). That check is skipped only when the book page's <html lang> is given and is not English. Known
  limits, all narrow on purpose: "So I looked" passes, a time after another chapter's prefix is not read, and in a
  comma list of times only the first is read, so a plain time after a linked first one passes.
- The book page's parts (book_shape): its body opens with <div class="cover"> holding only, in order, <p
  class="series">, the <h1>, one <p>, a <figure> holding only its <img> when the book has a picture, and <p
  class="facts">; the <h1>, the picture and the classes cover, series and facts are the cover's alone. Then <nav
  id="contents"> holding only its <h2>, and at most one more <h2> before BOOK_MARK. After it: <div id="handoffs">
  holding only <p data-after="chNN"> elements, one for each chapter in the book and none for another, each of text,
  bold, italic, <code> and links only; <h2 id="conclusion"> with its <h3 id="conclusion-s1"> onward, in order, at
  least one; and <h2 id="glossary">, after the Conclusion. data-crop and data-after are read raw beside the parse
  (PageCheck.raw), never as attributes of the rebuilt copy, so a plain brief rebuilds byte for byte as before. A
  refusal that repeats a chapter's own text (a class, an id, a tag name, a file name) gives at most its first 40
  characters, says it was cut, and shows control and format characters escaped (echo).
- Pictures (cut_pictures, B3): each is opened by Pillow as a JPEG or PNG and nothing else, with Pillow's
  decompression-bomb warning raised as an error, so a picture past its pixel limit or past PICTURE_PIXELS (read from its
  header) is refused as too large, and the cuts together may come to CUTS_BYTES at most; it is cut
  to its crop and saved as a JPEG at quality 92 into a fresh folder .make-brief-cuts-<random> beside the book page,
  which is removed when the run ends, however it ends. The pictures folder is only read. A figure prints at its
  crop's share of the frame's width times 10 in (FRAME_INCHES), at most 5.3 in wide and 3.4 in tall, and at most
  2.5 in wide in a pair; the cover's picture at most 6.3 in wide and 4 in tall.
- The look (BOOK_STYLE, in BOOK_LOOKS' colours): a serif body on a 5.3 in measure, sans-serif headings and labels,
  four heading levels, logical properties so a right-to-left chapter mirrors, long links, code and words wrapped
  inside the measure (anywhere: without it a long unbroken link makes Edge shrink the whole printed page), table
  cells at least 4.3em wide so a short word such as the bold header Exposure stays whole beside a long cell
  (measured on Edge 158 from the scale each page is drawn at: 4.2em broke that header; a table of up to 7 columns
  prints at full size, and one of 8 or more makes Edge shrink every page of the book, 8 columns to 88.5 percent;
  at 4.5em 7 columns shrank to 97.6 percent), and no box: no border, background,
  shadow or outline on or behind any text and no line down an edge, the page's background and the table's row rules
  apart. The cover has page 1 alone, with no page number and no margin (@page :first), its title sized by its
  length to keep to about three lines (TITLE_FIT, a wide character counted twice), never under TITLE_FLOOR, and its
  facts line at the foot below the picture. The contents,
  "What this book teaches" (the one other <h2> before the chapters, which the tool marks mb-page), every chapter
  (opened by the "Chapter N" label the tool writes), the Conclusion and the Glossary each start a new page.
  Headings keep with what follows; figures, pairs, quotes, the two questions and a table that fits on a page are kept
  whole, and a table row never splits; each caption sits under its picture.
- The book is printed (make_book) from a copy the tool assembles (assemble): the cover's title, line, picture and
  facts given ids to measure; the contents' lines written from the book's headings (each chapter's <h2> with
  "Chapter N", under it its sections and its conclusion, then the Conclusion with its sections, and the Glossary),
  each with its pages in a fixed width (the placeholder 000-000 lays out as wide as a real span); each chapter with
  its label, a zero-height mark above each figure or pair at its top level (above any headings directly over it),
  and its hand-off set after its conclusion and before Left out; and a hidden block of links naming every measured
  id, so Edge writes each one's place without moving the layout. Each place is read from the PDF (chapter_pages:
  the classic xref table, the page tree walked in order however deep it nests, a node met twice refused, and the
  catalog's /Dests, where Edge writes each target as /XYZ 0 y 0, y being 792 less its depth; measured on Edge 158).
  Then the dead-space pass (settle, B6): while a figure or pair opens a page with more than 0.75 in left at the foot
  of the page before, it moves down past the next block of its chapter (a run of headings goes with the block after
  it), never past another figure or pair and never into the conclusion; the move is kept only when that gap shrinks,
  else it is undone and the figure set aside. The pass stops when no figure qualifies, after as many prints as the
  book has figures plus 3, or PASS_SECONDS after its first print. Each contents line then gets its pages (spans,
  B5): a chapter's run to the page before the next chapter or the Conclusion; a section's to the page its next
  heading starts on, or the page before when that heading opens its page; a chapter's conclusion's to its chapter's
  last page; the Conclusion's to the page before the Glossary; the Glossary's is its first page only. The last
  print carries those pages and the book is written only when, on it, every span holds, every chapter's label is
  the first thing on its page (its depth is its 0.55 in top margin, which Edge keeps after a forced break, and
  nothing measured before it is on that page) and every caption is on its picture's page, below it (verify, B7).
  The second line gives each chapter's word count, its text split on white space, leaving out figure captions, the
  who-is-speaking paragraph (a top-level <p> with no class before the chapter's first section), <div class="end">
  and every <p class="leftout"> (alt text is never an event), and its conclusion's, the text of <div class="end"> up
  to its <h4>. Known limit: a language written without spaces is undercounted. BOOK_SECONDS is
  the limit for each print: a book of 12 chapters, 78 pages and 61 pictures of 1280x720 (38.5 MB) printed 50 times,
  49 in the dead-space pass and the last, in 125 s on the owner's machine, about 2.5 s a print, so 300 s a print
  leaves room for a playlist at its cap of 200 videos; PASS_SECONDS bounds the pass as a whole.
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
  never up; a JPEG with no JFIF or Exif header (ffmpeg writes some frames with only a comment) gets a JFIF header in
  memory, the file left as it is; a picture Word still cannot read is refused with its name.
- Known limits of the Word file: numbered lists are numbered as text ("1. "), because Word's own numbering runs on
  across separate lists; a picture inside a table is left out with a warning; a table inside a table is flattened
  into its cell; a paragraph inside a list item starts a plain paragraph; CSS styling is not carried over.
"""
import argparse
import bisect
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import warnings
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
BOOK_SECONDS = 300  # per print; measured about 2.5 s a print for 12 chapters and 61 pictures (module notes)
CHAPTER_CLASSES = {"p": {"credit", "leftout"}, "div": {"learn", "words", "end", "pair"},
                   "span": {"who"}}  # the only classes a chapter may give, by element; a figure takes none
OLD_CLASSES = {"short", "small", "medium", "full"}  # revision 2's names, refused by name
CLASSES_LINE = ("the classes are credit or leftout on <p>, learn, words, end or pair on <div>, who on <span>, and a "
                "figure takes none")
BOOK_CLASSES = {("div", "cover"), ("p", "series"), ("p", "facts")}  # the only classes the book page may give
CROP = re.compile(r"([0-9]{1,3}) ([0-9]{1,3}) ([0-9]{1,3}) ([0-9]{1,3})")  # ASCII digits only, never \d
TOOL_ID = "mb-"  # the prefix of the ids the tool gives what it measures; the book page may give none
# the one time form after a chapter's prefix: H:MM:SS, MM:SS or M:SS, no leading zero but 0 alone, then ), " to ", , or ;
TIME = re.compile(r"(?:[1-9][0-9]*:[0-5][0-9]:[0-5][0-9]|(?:0|[1-9][0-9]?):[0-5][0-9])(?=\)| to |,|;)")
I_WORD = re.compile(r"(?<![\w'’])I(?:['’](?:m|ve|d|ll))?(?![\w'’/])")  # I, I'm, I've, I'd, I'll; not I/O
QUOTED = re.compile('"[^"]*"|“[^”]*”')  # words between paired double quotation marks, straight or curly
# picture sizes (B3), from the hand-made sample: 0.0052 in for each pixel of a frame 1920 wide (about 10 in for the whole
# frame) puts screen text near 8 to 9 point
FRAME_INCHES = 10
MEASURE, TALLEST, PAIR_WIDEST = 5.3, 3.4, 2.5  # the text width, a picture's height at most, a paired picture's width
COVER_WIDE, COVER_TALLEST = 6.3, 4.0
TITLE_FIT = 1900  # the cover title's size in points times its length in characters that keeps it to three lines
TITLE_FLOOR = 12  # no cover title prints smaller (10px is 7.5 pt); a title longer than three lines at it takes more
# a picture's pixels at most (4096 x 4096: a frame is at most 1920 wide, a tall one 1920 x 3413), and the cuts' bytes at
# most for one book (1 GiB: a book's 61 pictures of 1280x720 came to 38.5 MB, so room for about 1600 such figures)
PICTURE_PIXELS, CUTS_BYTES = 4096 * 4096, 1 << 30
# the standard JFIF header (version 1.1, density 1:1, no thumbnail), the one Pillow writes, put after a frame's opening marker
JFIF_HEADER = b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
PAGE_PT, CONTENT_PT = 792, 9.2 * 72  # Letter's height; the content height, the 11 in page less two 0.9 in margins
LABEL_TOP = 0.55 * 72  # a chapter label's top margin, kept after its forced break (measured 39.0 on Edge 158)
GAP_PT = 0.75 * 72  # a gap at a page's foot above a picture that opens the next page, more than this is dead space
PASS_SECONDS = 600  # the dead-space pass's limit, from its first print
PLACEHOLDER = "000-000"  # as wide as the widest span, so the real numbers do not move the layout
# a figure's number N.M as a whole pair, in any script's digits, with a full stop (or the full-width one) or the
# Arabic decimal mark
FIGURE_NUMBER = re.compile(r"(?<!\d)(?<!\d[.\u066b\uff0e])(\d{1,4})[.\u066b\uff0e](\d{1,4})(?![.\u066b\uff0e]?\d)")
BOOK_STYLE = """
@page { size: Letter; margin: 0.9in 1.6in; background: %(page)s;
  @bottom-center { content: counter(page); font-family: "Segoe UI", Arial, sans-serif; font-size: 11px; color: %(soft)s } }
@page :first { margin: 0; @bottom-center { content: none } }
html, body { background: %(page)s; color: %(text)s; print-color-adjust: exact; -webkit-print-color-adjust: exact }
body { margin: 0; font-family: Georgia, "Times New Roman", serif; font-size: 11pt; line-height: 1.5; overflow-wrap: anywhere }
h1, h2, h3, h4, .cover, #contents, .chno, .credit, .learn, .words, .who, .leftout, figcaption, table {
  font-family: "Segoe UI", Arial, sans-serif }
h1, h2, h3, h4 { line-height: 1.2; break-after: avoid }
h2 { font-size: 22pt; margin: 26pt 0 12pt } h3 { font-size: 15pt; margin: 20pt 0 6pt } h4 { font-size: 11.5pt; margin: 14pt 0 3pt }
h2[id^="ch"], #conclusion { font-size: 26pt; margin-bottom: 6pt }
h2[id^="ch"], #contents h2, .mb-page, #conclusion, #glossary { margin-top: 0 }
#contents, .mb-page, #conclusion, #glossary, .chno { break-before: page }
.learn h3, .words h3, .end h4 { font-size: 9.5pt; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase;
  color: %(soft)s; margin: 12pt 0 4pt }
p { margin: 0 0 7pt; orphans: 2; widows: 2 } ul, ol { margin: 0 0 7pt; padding-inline-start: 20pt } li { margin: 0 0 3pt }
a { color: %(link)s }
code { font-family: Consolas, monospace; font-size: 10pt } pre { white-space: pre-wrap }
.cover { height: 10.98in; box-sizing: border-box; padding: 1.5in 1.1in 0.9in; display: flex; flex-direction: column;
  overflow: hidden; break-after: page }
.cover .series { font-family: "Segoe UI", Arial, sans-serif; font-size: 13pt; letter-spacing: 0.22em; text-transform: uppercase; color: %(soft)s; margin: 0 }
.cover h1 { line-height: 1.02; margin: 10pt 0 18pt; font-weight: 700 }
.cover p { font-family: Georgia, "Times New Roman", serif; font-size: 15pt; line-height: 1.4; margin: 0; max-width: 5.6in }
.cover figure { display: contents }
.cover img { display: block; margin-top: 0.55in; flex: 0 1 auto; min-height: 0; object-fit: contain; object-position: left top }
.cover img:dir(rtl) { object-position: right top }
.cover .facts { font-family: "Segoe UI", Arial, sans-serif; font-size: 11pt; color: %(soft)s; letter-spacing: 0.04em;
  margin-top: auto; padding-top: 12pt }
#contents p { margin: 0; break-inside: avoid }
#contents a { text-decoration: none; color: %(text)s }
#contents .page { float: inline-end; width: 4.5em; text-align: end; color: %(soft)s }
#contents .ch { font-size: 11pt; font-weight: 600; margin-top: 8pt }
#contents .n { color: %(soft)s; font-weight: 400; margin-inline-end: 6pt }
#contents .sec { font-size: 10pt; padding-inline-start: 16pt; margin-top: 1pt }
.chno { font-size: 12pt; letter-spacing: 0.2em; text-transform: uppercase; color: %(soft)s; margin: 0.55in 0 6pt;
  break-after: avoid }
.credit { font-size: 9.5pt; color: %(soft)s; margin: 0 0 16pt }
.learn, .words { font-size: 10.5pt; margin: 0 0 10pt }
blockquote { margin: 0 0 9pt; padding-inline-start: 20pt; font-style: italic; break-inside: avoid }
.who { display: block; font-style: normal; font-size: 9.5pt; color: %(soft)s; margin-top: 1pt }
.handoff { font-style: italic; margin-top: 10pt; break-before: avoid }
.leftout { font-size: 9pt; line-height: 1.4; color: %(soft)s; margin: 8pt 0 0; break-before: avoid }
.end ol { break-inside: avoid }
figure { margin: 6pt 0 12pt; break-inside: avoid }
figure img { display: block; height: auto; margin-inline: auto }
figcaption { font-size: 9.5pt; line-height: 1.35; color: %(soft)s; margin-top: 4pt; text-align: center }
.pair { display: flex; gap: 0.3in; align-items: flex-start; justify-content: center; margin: 6pt 0 12pt; break-inside: avoid }
.pair figure { width: min-content; margin: 0 }
.pair figcaption { text-align: start }
table { border-collapse: collapse; font-size: 10pt; break-inside: avoid } tr { break-inside: avoid } th, td { min-width: 4.3em; border-top: 1px solid %(soft)s; padding: 4px 8px; text-align: start }
.mb-mark { height: 0 } .mb-links { display: none }
"""
BOOK_LOOKS = {  # each colour at least 4.5 to 1 against its page (BRIEF.md, Colours)
    "white": BOOK_STYLE % {"page": "#ffffff", "text": "#1a1a1a", "soft": "#555555", "link": "#1a4fa0"},
    "black": BOOK_STYLE % {"page": "#000000", "text": "#f2f2f2", "soft": "#b8b8b8", "link": "#8ab4ff"},
}


class BriefError(Exception):
    pass


def echo(text, quoted=True):
    """A stranger's text in a refusal line: its first 40 characters, the cut marked; quoted as repr, so a line break
    in it reads as \\n (main joins any other line break)."""
    shown = repr(text[:40])  # unquoted too, control and format characters (such as U+202E) come out escaped
    return (shown if quoted else shown[1:-1]) + (" (cut at 40 characters)" if len(text) > 40 else "")


def picture_path(src, folder):
    """The file an <img src> names, or BriefError: only pictures/<file> inside the page's own pictures folder."""
    m = PICTURE_RE.fullmatch(src or "")
    name = unquote(m.group(1)) if m else ""
    pictures = (folder / "pictures").resolve()
    ok = name not in ("", ".", "..") and not re.search(r"[/\\:\x00-\x1f]", name)
    path = (pictures / name).resolve() if ok else None
    if not path or path.parent != pictures or not path.is_file():
        raise BriefError(f"a picture must be a file in the pictures folder beside the page, named pictures/<file>: {echo(src or '')}")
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
        self.words, self.raw, self.lang = {}, {}, None  # word counts; raw data-crop and data-after by event; <html lang>
        self.figure = self.caption = None  # the chapter's open figure: "img", "caption", "in" or "end"; its number text
        self.figures = 0  # set again for each chapter (check_page)

    def handle_starttag(self, tag, attrs):
        names = [k for k, _ in attrs]
        if len(set(names)) != len(names):
            raise BriefError(f"<{echo(tag, False)}> gives an attribute twice; give each attribute once")
        a = {k: (v or "") for k, v in attrs}
        equiv = a.get("http-equiv", "").lower()
        if tag == "meta" and equiv == "content-security-policy" and " ".join(a.get("content", "").split()) == POLICY:
            self.policy = True
            return
        if not self.policy and tag not in BEFORE_POLICY:
            raise BriefError(f"the page must carry the content policy line before any other element; <{echo(tag, False)}> comes first")
        if tag in REFUSED_TAGS or (tag == "meta" and equiv == "refresh"):
            raise BriefError(f"the page holds <{tag}>, which could make the printer fetch from the network")
        if self.chapter:
            self.chapter_rules(tag, a)
        elif self.book:
            self.book_rules(tag, a)
        if a.get("id"):
            if a["id"] in self.ids:  # echo: an id holding a line break would forge a second error line
                raise BriefError(f"the id {echo(a['id'])} is given twice; give each id once")
            self.ids.add(a["id"])
        for name in a:
            if name in URL_ATTRS and (tag, name) not in (("img", "src"), ("a", "href")):
                raise BriefError(f"the page gives <{echo(tag, False)}> an address in {echo(name, False)}=; only <img src> "
                                 "and <a href> may")
        if CSS_FETCH.search(a.get("style", "")):
            raise BriefError(f"a style on <{echo(tag, False)}> names url(, @import, image-set or a backslash escape")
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
        if self.book:  # read raw, kept beside the events so Edge's copy never carries them
            self.raw[len(self.events)] = {k: a[k] for k in ("data-crop", "data-after") if k in a}
            if tag == "html" and not self.chapter and self.lang is None and "lang" in a:
                self.lang = a["lang"]
        self.events.append(("start", tag, kept))

    def chapter_rules(self, tag, a):
        """A chapter is a stranger's text joined into the book: it opens on its own heading, its only <h2> (each <h2>
        starts a page), carries no style (one chapter's style would restyle every page) and names no other chapter or
        the contents by id."""
        own, given = self.chapter, a.get("id", "")
        if self.first_pending:
            if tag != "h2" or given != own:
                raise BriefError(f'its first element must be <h2 id="{own}">, not <{echo(tag, False)}'
                                 + (f" id={echo(given)}>" if given else ">"))
            self.first_pending = False
        elif tag == "h2":
            raise BriefError("a chapter has one <h2>, its first element; give a later heading <h3>")
        if tag == "style" or "style" in a:
            raise BriefError(f"a chapter carries no style, and it gives <{echo(tag, False)}> one")
        if given and not re.fullmatch(re.escape(own) + r"(-s[1-9][0-9]*|-end)?", given):
            raise BriefError(f'a chapter may not carry id="{echo(given, False)}"; its ids are its own, {own}, its '
                             f"sections' {own}-s1 onward and its conclusion's {own}-end")
        cls = a.get("class")  # raw, one case-sensitive value (module notes)
        if cls in OLD_CLASSES:
            raise BriefError(f"a chapter may not give <{echo(tag, False)}> the class {echo(cls)}: short, small, medium "
                             f"and full are revision 2's names; {CLASSES_LINE}")
        if cls is not None and cls not in CHAPTER_CLASSES.get(tag, ()):
            raise BriefError(f"a chapter may not give <{echo(tag, False)}> the class {echo(cls)}; {CLASSES_LINE}")
        if tag in ("h1", "h5", "h6"):
            raise BriefError(f"a chapter's headings are its one <h2>, its <h3> and its <h4>; it may not use <{tag}>")
        if tag == "title":  # a title's words are read as the page's, so in a chapter they would vanish
            raise BriefError("a chapter carries no <title>; its title is its <h2>")
        if tag in ("html", "head", "body"):  # Edge would read a chapter's own dir onto the book's root
            raise BriefError(f"a chapter is a fragment and carries no <{tag}>")
        if tag == "img":
            picture_path(a.get("src"), self.folder)  # a picture from outside is named as that first
            crop_of(a.get("data-crop"))
        if tag == "figure":
            if self.figure:
                raise BriefError("a figure may not hold another figure")
            self.figure, self.caption, self.figures = "img", None, self.figures + 1
        elif self.figure in ("img", "caption", "end"):  # directly inside the figure
            if (self.figure, tag) not in (("img", "img"), ("caption", "figcaption")):
                raise BriefError(f"a figure holds one <img> then one <figcaption>, and this one holds <{echo(tag, False)}> "
                                 "there")
            self.figure = "caption" if tag == "img" else "in"
        elif tag == "img":
            raise BriefError("an <img> in a chapter is a figure's first element, before its <figcaption>")
        elif tag == "figcaption":
            raise BriefError("a <figcaption> in a chapter is a figure's second element, after its <img>")
        elif self.figure == "in" and tag in ("b", "strong") and self.caption is None:
            self.caption = []

    def book_rules(self, tag, a):
        """The book page is the seat's own, but the tool alone sets the look: no style, a class only on the cover's
        parts, and no id a chapter or the tool keeps. Its shape is book_shape's."""
        given = a.get("id", "")
        if given.startswith(("ch", TOOL_ID)):
            raise BriefError(f"the book page gives <{echo(tag, False)}> the id {echo(given)}; an id that begins ch is a chapter's, and "
                             f"one that begins {TOOL_ID} is the tool's own")
        if tag == "style" or "style" in a:
            raise BriefError(f"the book page carries no style, and it gives <{echo(tag, False)}> one; the tool sets the book's look")
        cls = a.get("class")
        if cls is not None and (tag, cls) not in BOOK_CLASSES:
            raise BriefError(f"on the book page only the cover's parts take a class: cover on its <div>, series and facts "
                             f"on its <p>; <{echo(tag, False)}> gives {echo(cls)}")
        if tag == "img":
            crop_of(a.get("data-crop"))

    def caption_number(self):
        """A caption's first <b> or <strong> carries this figure's number, N.M (module notes)."""
        n, m = int(self.chapter[2:]), self.figures
        found = [(int(x), int(y)) for x, y in FIGURE_NUMBER.findall("".join(self.caption or []))
                 if (len(x) == 1 or int(x[0])) and (len(y) == 1 or int(y[0]))]  # no leading zero
        if (n, m) not in found:
            raise BriefError(f"figure {n}.{m}'s caption must hold its number, {n}.{m}, in its first <b> or <strong>")
        self.caption = True

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in ALLOWED_TAGS and tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        self.in_style = self.in_title = False
        if tag in HEADINGS:
            self.in_heading = False
        if self.chapter and self.figure:
            if self.figure == "in" and (tag == "figcaption" or (tag in ("b", "strong") and self.caption is not True)):
                if tag == "figcaption":
                    self.figure = "end"
                if self.caption is not True:
                    self.caption_number()
            elif tag == "figure":
                if self.figure != "end":
                    raise BriefError("a figure holds one <img> then one <figcaption>, and this one ends without them")
                self.figure = None
        if tag in ALLOWED_TAGS:
            self.events.append(("end", tag))

    def handle_data(self, data):
        if self.chapter and self.first_pending and data.strip():
            raise BriefError(f'text comes before its first element, <h2 id="{self.chapter}">')
        if self.chapter and self.figure in ("img", "caption", "end") and data.strip():
            raise BriefError("a figure holds one <img> then one <figcaption>, and this one holds text outside them")
        if isinstance(self.caption, list):
            self.caption.append(data)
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
    check.head_end, check.chapters = len(check.events), []  # chapters: (id, file name, tree) in book order
    english = check.lang is None or check.lang.lower().startswith("en")  # the "I" check reads English only
    for chapter in chapters:
        name, start = f"chapters\\{chapter.name}", len(check.events)
        check.chapter, check.first_pending = f"ch{chapter.stem}", True
        check.figure, check.caption, check.figures = None, None, 0
        try:
            check.feed(chapter.read_text(encoding="utf-8"))
        except BriefError as e:
            raise BriefError(f"{name}: {e}") from None
        except UnicodeDecodeError:
            raise BriefError(f"{name} is not UTF-8 text") from None
        ends_clean(name)
        if check.first_pending:
            raise BriefError(f'{name} holds no element; it must open with <h2 id="{check.chapter}">')
        if check.figure:
            raise BriefError(f"{name} ends inside a <figure>; close it after its <figcaption>")
        root = tree(check.events[start:], start)
        try:
            check.words[check.chapter] = chapter_shape(root, check.chapter)
            time_form(root, "V" + chapter.stem)
            if english:
                no_i(root)
        except BriefError as e:
            raise BriefError(f"{name}: {e}") from None
        except RecursionError:  # the checks read the tree recursively
            raise BriefError(f"{name}: its elements nest deeper than the tool can read; nest them less") from None
        check.chapters.append((check.chapter, name, root))
    check.chapter, check.tail_start = None, len(check.events)
    check.feed(tail)
    check.close()
    if not check.policy:
        raise BriefError(f'the page has no content policy line; it must carry <meta http-equiv="Content-Security-Policy" '
                         f'content="{POLICY}">')
    if chapters:
        check.parts = book_shape(tree(check.events[:check.head_end]), tree(check.events[check.tail_start:], check.tail_start),
                                 [c for c, _, _ in check.chapters], check.raw)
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


# ---------- a book's parts, read as a tree ----------

def tree(events, base=0):
    """The events as nested [tag, attributes, children, start event, end event]. An end tag closes the nearest open
    element of its name and is ignored when none is open (html.parser closes nothing itself); an element left open
    ends with the events."""
    root = ["", {}, [], None, None]
    stack, opened = [root], {}  # how many of each tag are open, so an end tag is matched without a scan
    for n, (kind, value, *attrs) in enumerate(events, base):
        if kind == "data":
            stack[-1][2].append(value)
        elif kind == "start":
            node = [value, attrs[0], [], n, n]
            stack[-1][2].append(node)
            if value not in VOID:
                stack.append(node)
                opened[value] = opened.get(value, 0) + 1
        elif opened.get(value):
            while True:
                node = stack.pop()
                node[4] = n
                opened[node[0]] -= 1
                if node[0] == value:
                    break
    for node in stack[1:]:
        node[4] = base + len(events) - 1
    return root


def kids(node):
    return [c for c in node[2] if isinstance(c, list)]


def walk(node, up=()):
    """Every element under node in document order, with its ancestors below node, outermost first."""
    for c in kids(node):
        yield c, up
        yield from walk(c, up + (c,))


def class_of(node):
    return node[1].get("class")


def strings(node, skip=lambda c: False):
    """The text under node, leaving out the elements skip names and all they hold."""
    for c in node[2]:
        if isinstance(c, str):
            yield c
        elif not skip(c):
            yield from strings(c, skip)


def heading_text(node):
    return " ".join("".join(strings(node)).split())


def stray_text(node):
    return any(isinstance(c, str) and c.strip() for c in node[2])


def crop_of(value):
    """data-crop's four whole numbers, left, top, right and bottom, each a percentage of the frame (B1), or BriefError."""
    m = CROP.fullmatch(value or "")
    box = tuple(map(int, m.groups())) if m else ()
    if not box or max(box) > 100 or box[0] >= box[2] or box[1] >= box[3]:
        raise BriefError("a picture's data-crop is four whole numbers from 0 to 100, one space apart: its left, top, right "
                         "and bottom edges, left below right and top below bottom; this one gives "
                         + (echo(value) if value is not None else "none"))
    return box


def segments(node, skip, out=None):
    """Each block's text with its inline elements joined, as [text, [(start, end) of each link]], leaving out the
    elements skip names."""
    out = [["", []]] if out is None else out
    for c in node[2]:
        if isinstance(c, str):
            out[-1][0] += c
        elif skip(c):
            continue
        elif c[0] in INLINE:
            seg, start = out[-1], len(out[-1][0])
            segments(c, skip, out)
            if c[0] == "a" and out[-1] is seg:
                seg[1].append((start, len(seg[0])))
        else:
            out.append(["", []])
            segments(c, skip, out)
            out.append(["", []])
    return out


def chapter_shape(root, own):
    """B1's shape: sections, one conclusion after them holding its questions, only Left out lines after it, each <h3>
    and <h4> where it belongs, and pairs of two figures. Returns the word counts B8 prints."""
    if stray_text(root):  # the book is printed from the chapter's elements, so words outside them would vanish
        raise BriefError("a chapter's words stand inside its elements, such as a <p>; this one has words outside every "
                         "element")
    sections, ends = [], []
    for n, (node, up) in enumerate(walk(root)):
        tag, given, parent = node[0], node[1].get("id"), up[-1] if up else root
        divs = [u for u in up if u[0] == "div"]
        in_end = parent[0] == "div" and class_of(parent) == "end"
        if given and given != own and tag != "h3":
            raise BriefError(f"the id {echo(given)} belongs on an <h3>, a section's or the conclusion's")
        if tag == "h3":
            if given is None and any(class_of(u) in ("learn", "words") for u in divs):
                continue
            if given and given.startswith(own + "-s"):
                if divs:
                    raise BriefError(f"a section's <h3> stands outside every <div>, and <h3 id={echo(given)}> is inside one")
                if given != f"{own}-s{len(sections) + 1}":
                    raise BriefError(f"the sections' ids count from {own}-s1 in order: {own}-s{len(sections) + 1} comes "
                                     f"next, not {echo(given)}")
                sections.append(n)
            elif not (given == own + "-end" and in_end):
                raise BriefError(f"an <h3> in a chapter is a label in the learn or words <div> with no id, a section with "
                                 f"the id {own}-s1 onward outside every <div>, or the conclusion's, {own}-end, first in "
                                 '<div class="end">; this one is none of them')
        elif tag == "h4" and not in_end and not sections:
            raise BriefError(f'a point\'s <h4> comes after the chapter\'s first section, <h3 id="{own}-s1">')
        elif tag == "div" and class_of(node) == "end":
            ends.append((node, up, n))
        elif tag == "div" and class_of(node) == "pair" and (
                any(class_of(u) == "pair" for u in divs) or [c[0] for c in kids(node)] != ["figure", "figure"]
                or stray_text(node)):
            raise BriefError('<div class="pair"> holds exactly two figures and nothing else, and is never inside another')
    if not sections:
        raise BriefError(f'a chapter has at least one section, <h3 id="{own}-s1">')
    if len(ends) != 1:
        raise BriefError(f'a chapter has exactly one conclusion, <div class="end">, and this one has {len(ends)}')
    end, up, at = ends[0]
    if up or sections[-1] > at:
        raise BriefError('the conclusion, <div class="end">, stands at the chapter\'s top level after its last section')
    parts = kids(end)
    names = [c[0] for c in parts]
    if (names[:1] != ["h3"] or parts[0][1].get("id") != own + "-end" or names[-2:] != ["h4", "ol"]
            or set(names[1:-2]) != {"p"} or [c[0] for c in kids(parts[-1])] != ["li", "li"]
            or any(c[0] in ("figure", "blockquote") for c, _ in walk(end)) or [c[0] for c, _ in walk(end)].count("h4") != 1):
        raise BriefError(f'<div class="end"> holds <h3 id="{own}-end">, at least one <p>, then one <h4> and an <ol> of '
                         "exactly two <li>, and no figure or quote")
    top = kids(root)
    after = top[next(i for i, c in enumerate(top) if c is end) + 1:]
    if not after or any(c[0] != "p" or class_of(c) != "leftout" for c in after):
        raise BriefError('a chapter ends with its Left out line, <p class="leftout">, after its conclusion, and holds '
                         "nothing else there")
    first = next((i for i, c in enumerate(top) if c[0] == "h3" and c[1].get("id") == own + "-s1"), 0)
    speaker = {id(c) for c in top[:first] if c[0] == "p" and class_of(c) is None}  # who is speaking: no class, before s1
    left_out = lambda c: (c[0] == "figcaption" or id(c) in speaker  # noqa: E731
                          or (c[0], class_of(c)) in (("div", "end"), ("p", "leftout")))
    words = sum(len(s.split()) for s in strings(root, left_out))
    h4 = next(i for i, c in enumerate(end[2]) if isinstance(c, list) and c[0] == "h4")
    return words, sum(len(s.split()) for c in end[2][:h4] for s in ([c] if isinstance(c, str) else strings(c)))


def one_time(match):
    """A time as B1 writes it: no leading zero on its first part, and h:mm:ss from the hour on."""
    s = 0
    for part in match[0].split(":"):
        s = s * 60 + int(part)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def time_form(root, prefix):
    """B1's one time form, wherever the chapter's own prefix is followed by a space and a digit: (V07 4:12). Those
    cited times are all links or all plain text. In a Left out or Limits line, <p class="leftout">, every time carries
    a prefix: a bare 2:29 there is refused."""
    code = lambda c: c[0] == "code"  # noqa: E731
    clock = r"(?:[0-9]+:)?[0-9]+:[0-5][0-9]"  # a stretch or list after a prefix, (V07 3:55 to 4:04), is one match
    for node, _ in walk(root):
        if node[0] == "p" and class_of(node) == "leftout":
            for m in re.finditer(rf"(?<![0-9A-Za-z:])(V[0-9]+ )?({clock})(?:(?: to |, ?|; ?){clock})*(?![0-9])",
                                 "".join(strings(node, code))):
                if not m[1]:  # the advice is the whole run in the one form, so 00:17 becomes 0:17 and 120:00 2:00:00
                    raise BriefError(f"the time {echo(m[0])} in a Left out or Limits line has no prefix; write it with "
                                     f"the chapter's own, as ({prefix} {re.sub(clock, one_time, m[0])}), or, when it "
                                     "is not a time in the video, write it without the colon")
    texts = segments(root, lambda c: c[0] in ("code", "blockquote"))
    for quote_, _ in walk(root):  # a quote's words are the speaker's; its credit line is the chapter's
        if quote_[0] == "blockquote":
            texts += [s for who, _ in walk(quote_) if who[0] == "span" and class_of(who) == "who"
                      for s in segments(["", {}, [who]], code)]
    plain, linked = None, False  # the first plain cited time; whether any is a link
    for text, links in texts:
        fenced = bytearray(len(text))  # 1 under each link that holds a bracket, so each time looks at its own span only
        inside = bytearray(len(text))  # 1 under every link
        for a, b in links:
            inside[a:b] = b"\x01" * (b - a)
            if "(" in text[a:b] or ")" in text[a:b]:
                fenced[a:b] = b"\x01" * (b - a)
        for m in re.finditer(rf"(?<![0-9A-Za-z]){prefix}(?= [0-9])", text):
            s, t = m.start(), TIME.match(text, m.end() + 1)
            end = t.end() if t else m.end() + 2
            if not t or s == 0 or text[s - 1] != "(" or 1 in fenced[s:end]:
                raise BriefError(f"the time {echo(text[max(0, s - 1):m.end() + 10])} is not in the one form, "
                                 f"({prefix} 4:12) or ({prefix} 1:04:12): the prefix directly after (, no leading zero on "
                                 "the first part, then ), ' to ', a comma or a semicolon, and a link around the time holds "
                                 "neither bracket")
            if inside[s]:
                linked = True
            elif plain is None:
                plain = text[max(0, s - 1):m.end() + 10]
    if linked and plain is not None:
        raise BriefError(f"the time {echo(plain)} is plain where the chapter's other times are links: on YouTube every time "
                         "is a link, and a video from another site has none")


def no_i(root):
    """B1's "no I" in the chapter's own words: the word I, or I'm, I've, I'd, I'll, unless the word before it begins
    with a capital letter (Type I errors). Its title, credit line, quotes, code and quoted words are not its own."""
    skip = lambda c: c[0] in ("h2", "blockquote", "code", "q") or (c[0], class_of(c)) == ("p", "credit")  # noqa: E731
    for text, _ in segments(root, skip):
        text = QUOTED.sub(" ", text)
        # each word once, with the place of its first letter or digit, so the check stays linear
        runs = [(r.start() + f.start(), f.group()) if (f := re.search(r"[^\W_]", r.group())) else (r.start(), "")
                for r in re.finditer(r"\S+", text)]
        starts = [s for s, _ in runs]  # a word's first letter or digit, else its start: in order, so bisect finds them
        for m in I_WORD.finditer(text):
            i = bisect.bisect_right(starts, m.start()) - 1  # the word holding this I
            if starts[i] == m.start():  # nothing comes before the I in its own word, as in "(I": read the word before
                i -= 1
            if not (runs[i][1] if i >= 0 else "").isupper():
                raise BriefError(f"its own words say {echo(text[max(0, m.start() - 20):m.end() + 20].strip())}; a "
                                 'chapter speaks to the person as "you" and never says "I" outside a quote')


def book_shape(head, tail, chapters, raw):
    """B2: the cover, the empty contents, at most one more page before the chapters, a hand-off for each chapter, the
    Conclusion with its sections, and the Glossary. Returns the parts the tool sets."""
    body = head
    while kids(body) and kids(body)[0][0] in ("html", "body"):
        body = kids(body)[0]
    top, every = kids(body), [n for root in (head, tail) for n, _ in walk(root)]
    cover = top[0] if top and (top[0][0], class_of(top[0])) == ("div", "cover") else None
    if cover is None:
        raise BriefError('the book page has no cover: its body opens with <div class="cover">')
    parts = kids(cover)
    names = [(c[0], class_of(c)) for c in parts]
    picture = next((c for c in parts if c[0] == "figure"), None)
    if (names != [("p", "series"), ("h1", None), ("p", None)] + [("figure", None)] * bool(picture) + [("p", "facts")]
            or stray_text(cover) or picture and ([c[0] for c in kids(picture)] != ["img"] or stray_text(picture))):
        raise BriefError('the cover, <div class="cover">, holds only, in order: <p class="series">, the <h1>, one <p>, '
                         'a <figure> holding one <img> and no caption when it has a picture, and <p class="facts">')
    inside = {id(cover)} | {id(n) for n, _ in walk(cover)}
    stray = next((n for n in every if (n[0] in ("h1", "figure", "img") or class_of(n)) and id(n) not in inside), None)
    if stray:
        raise BriefError(f"on the book page the <h1>, the picture and the classes cover, series and facts are the cover's "
                         f"alone, and <{stray[0]}> stands outside it")
    nav = next((n for n, _ in walk(head) if n[1].get("id") == "contents"), None)
    if nav is None:
        raise BriefError('the book page has no contents before the chapters line: <nav id="contents"><h2>Contents</h2>'
                         "</nav>")
    if nav[0] != "nav" or [c[0] for c in kids(nav)] != ["h2"] or stray_text(nav):
        raise BriefError('the contents is <nav id="contents"> holding its <h2> and nothing else: the tool writes its '
                         "lines, so type none")
    own = [n for n, up in walk(head) if n[0] == "h2" and not any(u is nav for u in up)]
    if len(own) > 1:
        raise BriefError(f"before the chapters line the book page has one <h2> besides the contents', What this book "
                         f"teaches, and this one has {len(own)}")
    box = next((n for n, _ in walk(tail) if n[1].get("id") == "handoffs"), None)
    if box is None or box[0] != "div":
        raise BriefError('the book page has no hand-offs after the chapters line: <div id="handoffs">')
    handoffs = {}
    for c in box[2]:
        if isinstance(c, str):
            if c.strip():
                raise BriefError('the hand-offs, <div id="handoffs">, hold only <p data-after="chNN"> elements')
            continue
        after = raw.get(c[3], {}).get("data-after")
        if c[0] != "p" or after is None:
            raise BriefError('the hand-offs, <div id="handoffs">, hold only <p data-after="chNN"> elements')
        if any(n[0] not in ("b", "strong", "i", "em", "code", "a") for n, _ in walk(c)):
            raise BriefError("a hand-off holds text, bold, italic, <code> and links only")
        if after not in chapters:
            raise BriefError(f"the hand-off after {echo(after)} names a chapter that is not in the book")
        if after in handoffs:
            raise BriefError(f"the hand-off after {after} is given twice")
        handoffs[after] = c
    lacking = [c for c in chapters if c not in handoffs]
    if lacking:
        raise BriefError(f'chapter {lacking[0]} has no hand-off, <p data-after="{lacking[0]}">')
    order = [n for n, _ in walk(tail)]
    found = {k: next((n for n in order if n[1].get("id") == k), None) for k in ("conclusion", "glossary")}
    for k, part in (("conclusion", "Conclusion"), ("glossary", "Glossary")):
        if found[k] is None or found[k][0] != "h2":
            raise BriefError(f'the book page has no {part} after the chapters line: <h2 id="{k}">')
    start, stop = (next(i for i, n in enumerate(order) if n is found[k]) for k in ("conclusion", "glossary"))
    if stop < start:
        raise BriefError("the Glossary comes after the Conclusion")
    sections = []
    for n in order[start + 1:]:
        if n[0] == "h2":
            break
        if n[0] == "h3":
            if n[1].get("id") != f"conclusion-s{len(sections) + 1}":
                raise BriefError(f'the Conclusion\'s <h3> carry the ids conclusion-s1 onward, in order: this one should '
                                 f'be id="conclusion-s{len(sections) + 1}"')
            sections.append(n)
    if not sections:
        raise BriefError('the Conclusion has at least one section, <h3 id="conclusion-s1">')
    return SimpleNamespace(cover=cover, picture=picture, nav=nav, teaches=own[0] if own else None, box=box,
                           handoffs=handoffs, conclusion=found["conclusion"], sections=sections,
                           glossary=found["glossary"])


# ---------- PDF ----------

def find_edge():
    if sys.platform == "darwin":  # Edge on a Mac: the same browser and print engine, in its app bundle
        for apps in (Path("/Applications"), Path.home() / "Applications"):
            path = apps / "Microsoft Edge.app" / "Contents" / "MacOS" / "Microsoft Edge"
            if path.is_file():
                return path
        return None
    if sys.platform != "win32":  # Linux: Microsoft's Edge package puts its launcher on the PATH; winreg is Windows only
        for name in ("microsoft-edge-stable", "microsoft-edge"):
            found = shutil.which(name)
            if found:
                return Path(found)
        return None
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


def profile_pattern(profile):
    """pgrep and pkill read their pattern as an extended regex: the profile path is matched as the literal text it is."""
    return "--user-data-dir=" + re.sub(r"([][.^$*+?(){}|\\])", r"\\\1", str(profile))


def edge_holds(profile):
    """True while an Edge browser runs on this profile: it keeps `lockfile` open with no sharing and drops it at exit.
    Off Windows nothing holds a file that way, so a process whose command line names this fresh profile is looked for."""
    if os.name != "nt":
        # 1 is "no such process"; an error from pgrep itself counts as held, so the profile is never removed under Edge
        return subprocess.run(["pgrep", "-f", "--", profile_pattern(profile)], capture_output=True).returncode != 1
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
        if os.name != "nt":  # matched on this run's own fresh profile folder, never the user's Edge
            subprocess.run(["pkill", "-KILL", "-f", "--", profile_pattern(profile)], capture_output=True, timeout=30)
            return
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
    """({id: (the page it is on, its depth in points from the top of that page's content area)}, the page count), read
    from the PDF's own structure (module notes). Edge writes each target as /XYZ 0 y 0, y being PAGE_PT less the depth
    (measured on Edge 158), and writes one only for an id a link names."""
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
        dests = {name.decode(): (int(num), PAGE_PT - float(y)) for name, num, y in re.findall(
            rb"/(" + IN_PAGE.encode() + rb")\s*\[\s*(\d+)\s+0\s+R\s*/XYZ\s+[-\d.]+\s+([-\d.]+)", obj(ref(catalog, b"Dests")))}
    except (AttributeError, IndexError, KeyError, ValueError, RecursionError):
        raise BriefError("the printed book's page tree or chapter links could not be read") from None
    missing = [i for i in ids if order.get(dests.get(i, (None,))[0]) is None]
    if missing:
        raise BriefError(f"the printed book has no place for #{missing[0]}")
    return {i: (order[dests[i][0]], dests[i][1]) for i in ids}, len(order)


def book_chapters(folder):
    chapters = sorted(p for p in (folder / "chapters").glob("*.html") if p.is_file())
    for p in chapters:
        if not CHAPTER_NAME.fullmatch(p.name):
            raise BriefError(f"chapters\\{echo(p.name, False)} is not named by its position, NN.html")
    if not chapters:
        raise BriefError("the chapters folder beside the book page holds no chapter (NN.html)")
    if len({len(p.stem) for p in chapters}) > 1:  # so name order is number order
        raise BriefError("the chapter files' numbers differ in width (such as 01.html beside 100.html); "
                         "pad them all to one width")
    return chapters


def book_model(check):
    """What the tool sets and measures, from the checked trees: each chapter's top-level blocks (the dead-space pass
    reorders them), every picture in book order (the cover's is 0) with its chapter file, caption and whether it is
    paired, and the contents' headings as (id, text, kind, label), kind top, sec or end."""
    parts, pictures, chapters, entries = check.parts, {}, [], []
    if parts.picture:
        pictures[0] = (None, kids(parts.picture)[0], None, False)
    for cid, name, root in check.chapters:
        chapters.append(SimpleNamespace(id=cid, name=name, blocks=kids(root)))
        entries.append((cid, heading_text(kids(root)[0]), "top", f"Chapter {int(cid[2:])}"))
        for node, up in walk(root):
            given = node[1].get("id", "")
            if node[0] == "h3" and given.startswith(cid + "-"):
                entries.append((given, heading_text(node), "end" if given.endswith("-end") else "sec", None))
            elif node[0] == "figure":
                img, caption = kids(node)
                pictures[len(pictures) + (not parts.picture)] = (name, img, caption, bool(up) and class_of(up[-1]) == "pair")
    entries.append(("conclusion", heading_text(parts.conclusion), "top", None))
    entries += [(n[1]["id"], heading_text(n), "sec", None) for n in parts.sections]
    entries.append(("glossary", heading_text(parts.glossary), "top", None))
    number = {id(img): k for k, (_, img, _, _) in pictures.items()}
    return SimpleNamespace(parts=parts, pictures=pictures, chapters=chapters, entries=entries, number=number,
                           figures=sum(1 for name, *_ in pictures.values() if name), watch={}, cut={})


def cut_pictures(check, model, folder, cuts):
    """Cuts each picture to its crop with Pillow, as JPEG or PNG only, into the cuts folder as the tool's own JPEG named
    by figure order, and sizes it (B3): {id of its <img>: (its path from the playlist folder, its width in inches)}."""
    from PIL import Image
    written = 0
    for k, (name, img, _, pair) in model.pictures.items():
        box, path = crop_of(check.raw[img[3]].get("data-crop")), picture_path(img[1].get("src"), folder)
        where = name or "the book page"
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(path, formats=("JPEG", "PNG")) as frame:
                    w, h = frame.size
                    if w * h > PICTURE_PIXELS:  # read from its header; nothing is decoded yet
                        raise Image.DecompressionBombError("past PICTURE_PIXELS")
                    left, top = min(round(w * box[0] / 100), w - 1), min(round(h * box[1] / 100), h - 1)
                    cut = frame.crop((left, top, max(round(w * box[2] / 100), left + 1), max(round(h * box[3] / 100), top + 1)))
                    cut = cut.convert("RGB")
        except (Image.DecompressionBombWarning, Image.DecompressionBombError):
            raise BriefError(f"{where}: the picture {echo(path.name)} is too large for the tool to open safely") from None
        except (OSError, ValueError, SyntaxError):
            raise BriefError(f"{where}: the picture {echo(path.name)} cannot be read as a JPEG or PNG") from None
        try:
            cut.save(cuts / f"{k}.jpg", "JPEG", quality=92)
        except OSError:
            raise BriefError(f"{where}: the cut of the picture {echo(path.name)} could not be saved in the cuts folder beside "
                             "the book page") from None
        written += (cuts / f"{k}.jpg").stat().st_size
        if written > CUTS_BYTES:
            raise BriefError(f"{where}: the book's pictures, cut to their crops, come to more than {CUTS_BYTES >> 20} MB, "
                             "the most the tool writes for one book; use fewer or smaller pictures")
        wide, high = cut.size
        if name is None:
            width = min(COVER_WIDE, COVER_TALLEST * wide / high)
        else:
            width = min((box[2] - box[0]) / 100 * FRAME_INCHES, PAIR_WIDEST if pair else MEASURE, TALLEST * wide / high)
        model.cut[id(img)] = (f"{quote(cuts.name)}/{k}.jpg", width)


def flat(node, extra):
    """The events of node and all it holds, each element with its own attributes or the tool's from extra."""
    out = [("start", node[0], extra.get(id(node), node[1]))]
    for c in node[2]:
        out += [("data", c)] if isinstance(c, str) else flat(c, extra)
    return out + ([] if node[0] in VOID else [("end", node[0])])


def unit_of(block):
    """A top-level figure or pair (the dead-space pass moves these), else None."""
    return block if block[0] == "figure" or (block[0], class_of(block)) == ("div", "pair") else None


def first_img(block):
    return next(n for n, _ in walk(["", {}, [block]]) if n[0] == "img")


def assemble(check, model, pages):
    """The events Edge prints and the ids it measures, in book order: the book page's parts with the contents written
    (pages, or the placeholder), the cover sized, every chapter as it now stands with its label, marks, measured ids
    and hand-off, and the hidden links that give every measured id its place (B4 to B6)."""
    parts, wanted, swap, after = model.parts, set(), {}, {}

    def own(node, name):  # a measured element keeps an id it already has
        given = node[1].get("id") or TOOL_ID + name
        wanted.add(given)
        return {**node[1], "id": given}
    title, what, picture, facts = (kids(parts.cover)[n] for n in (1, 2, -2, -1))
    width = sum(1 + (unicodedata.east_asian_width(ch) in ("W", "F")) for ch in heading_text(title))  # a wide character counts twice
    swap[title[3]] = {**own(title, "title"), "style": f"font-size: {max(TITLE_FLOOR, min(60, TITLE_FIT / max(1, width))):.1f}pt"}
    swap[what[3]], swap[facts[3]] = own(what, "what"), own(facts, "facts")
    if parts.picture:
        img = kids(picture)[0]
        src, width = model.cut[id(img)]
        swap[img[3]] = {**img[1], "src": src, "style": f"width: {width:.3f}in"}
        after[img[3]] = [("start", "div", {"class": "mb-mark", "id": TOOL_ID + "cover"}), ("end", "div")]
        wanted.add(TOOL_ID + "cover")
    if parts.teaches:
        swap[parts.teaches[3]] = {**parts.teaches[1], "class": "mb-page"}
    after[kids(parts.nav)[0][4]] = contents_lines(model.entries, pages)
    wanted.update(i for i, *_ in model.entries)
    events = [("start", e[1], swap[n]) if n in swap else e for n, e in enumerate(check.events[:check.head_end])]
    events = [x for n, e in enumerate(events) for x in [e] + after.get(n, [])]
    links_at = len(events)
    for ch in model.chapters:
        label = TOOL_ID + ch.id
        events += [("start", "p", {"class": "chno", "id": label}), ("data", f"Chapter {int(ch.id[2:])}"), ("end", "p")]
        wanted.add(label)
        extra, marks = {}, {}
        for node, _ in walk(["", {}, ch.blocks]):
            if node[0] == "figure":  # a chapter's figure holds one <img> then one <figcaption> (chapter_rules)
                img, caption = kids(node)
                k, (src, width) = model.number[id(img)], model.cut[id(img)]
                extra[id(img)] = {**img[1], "src": src, "style": f"width: {width:.3f}in", "id": f"{TOOL_ID}f{k}"}
                extra[id(caption)] = {**caption[1], "id": f"{TOOL_ID}c{k}"}
        wanted.update(a["id"] for a in extra.values())
        for i, block in enumerate(ch.blocks):
            if unit_of(block):  # the mark goes above the run of headings directly over the figure, never under one
                j = i
                while j and ch.blocks[j - 1][0] in ("h3", "h4"):
                    j -= 1
                marks[id(ch.blocks[j])] = model.number[id(first_img(block))]
        for k, node in model.watch.items():
            if any(node is b for b in ch.blocks):
                extra[id(node)] = own(node, f"n{k}")
        for block in ch.blocks:
            if id(block) in marks:
                events += [("start", "div", {"class": "mb-mark", "id": f"{TOOL_ID}m{marks[id(block)]}"}), ("end", "div")]
                wanted.add(f"{TOOL_ID}m{marks[id(block)]}")
            events += flat(block, extra)
            if (block[0], class_of(block)) == ("div", "end"):
                given = {k: v for k, v in parts.handoffs[ch.id][1].items() if k in ("dir", "lang")}  # its own direction
                events += [("start", "p", {"class": "handoff", **given})]
                events += [x for c in parts.handoffs[ch.id][2] for x in ([("data", c)] if isinstance(c, str) else flat(c, {}))]
                events += [("end", "p")]
    box = range(parts.box[3], parts.box[4] + 1)
    events += [e for n, e in enumerate(check.events[check.tail_start:], check.tail_start) if n not in box]
    ids = [e[2]["id"] for e in events if e[0] == "start" and e[2].get("id") in wanted]
    links = [("start", "div", {"class": "mb-links"})] + [x for i in ids for x in (("start", "a", {"href": "#" + i}), ("end", "a"))]
    return events[:links_at] + links + [("end", "div")] + events[links_at:], ids


def contents_lines(entries, pages):
    """The contents' lines (B5): each heading's text as a link to it, its pages at the line's end."""
    out = []
    for i, text, kind, label in entries:
        out += [("start", "p", {"class": "ch" if kind == "top" else "sec"}), ("start", "span", {"class": "page"}),
                ("data", pages[i] if pages else PLACEHOLDER), ("end", "span"), ("start", "a", {"href": "#" + i})]
        out += [("start", "span", {"class": "n"}), ("data", label), ("end", "span"), ("data", " ")] if label else []
        out += [("data", text), ("end", "a"), ("end", "p")]
    return out


def spans(entries, at):
    """Each contents heading's pages as text, from the places one print gave them (B5): a chapter's to the page before
    the next chapter or the Conclusion; a section's to the page its next heading starts on, or the page before when
    that heading is first on its page; a chapter's conclusion to its chapter's last page; the Conclusion's to the page
    before the Glossary; the Glossary's first page only."""
    first, last, chapter = {i: at[i][0] for i, *_ in entries}, {}, None
    tops = [i for i, _, kind, _ in entries if kind == "top"]
    last.update({a: first[b] - 1 for a, b in zip(tops, tops[1:])})
    last[tops[-1]] = first[tops[-1]]
    for n, (i, _, kind, _) in enumerate(entries):
        if kind == "top":
            chapter = i
        elif kind == "end":
            last[i] = last[chapter]
        else:
            following = entries[n + 1][0]
            last[i] = first[following] - (abs(at[following][1]) <= 1)
    return {i: f"{first[i]}-{last[i]}" if last[i] > first[i] else str(first[i]) for i, *_ in entries}


def open_gaps(model, at):
    """[(picture number, page, gap in points)], in book order, for each top-level figure or pair that opens a page
    with more than GAP_PT left at the foot of the page before (B6, B8)."""
    out = []
    for ch in model.chapters:
        for block in filter(unit_of, ch.blocks):
            k = model.number[id(first_img(block))]
            mark, picture = at[f"{TOOL_ID}m{k}"], at[f"{TOOL_ID}f{k}"]
            if picture[0] > mark[0] and CONTENT_PT - mark[1] > GAP_PT:
                out.append((k, mark[0], CONTENT_PT - mark[1]))
    return out


def settle(model, printed):
    """B6's dead-space pass. A figure that opens a page over a gap moves down past the next block of its chapter (a
    run of headings goes with the block after it); the move is kept only when the gap at the foot of that page
    shrinks, else undone and the figure set aside. It stops when no figure qualifies, after as many prints as the book
    has figures plus 3, or PASS_SECONDS after its first print began. Returns the places that match the book as it
    stands (an undone move leaves the print before it true)."""
    start, aside = time.monotonic(), set()
    at, count = printed()
    prints = 1
    while True:
        todo = [g for g in open_gaps(model, at) if g[0] not in aside]
        if not todo or prints >= model.figures + 3 or time.monotonic() - start >= PASS_SECONDS:
            return at, count
        k, page, gap = todo[0]
        ch, i = next((ch, i) for ch in model.chapters for i, b in enumerate(ch.blocks)
                     if unit_of(b) and model.number[id(first_img(b))] == k)
        n = i + 1
        while n < len(ch.blocks) and ch.blocks[n][0] in ("h3", "h4"):
            n += 1
        if n >= len(ch.blocks) or unit_of(ch.blocks[n]) or (ch.blocks[n][0], class_of(ch.blocks[n])) == ("div", "end"):
            aside.add(k)  # never past another figure or pair, never into the conclusion, never out of its chapter
            continue
        unit, moved = ch.blocks[i], ch.blocks[i + 1:n + 1]
        ch.blocks[i:n + 1] = moved + [unit]
        model.watch = {k: moved[0]}
        now, now_count = printed()
        prints, model.watch = prints + 1, {}
        mark, came = now[f"{TOOL_ID}m{k}"], now[moved[0][1].get("id") or f"{TOOL_ID}n{k}"]
        if mark[0] == page:
            left = CONTENT_PT - mark[1] if now[f"{TOOL_ID}f{k}"][0] > page else 0
        else:  # the moved text started on that page and runs to its foot, or it did not come up at all
            left = 0 if came[0] == page else gap
        if left < gap:
            at, count = now, now_count
        else:
            ch.blocks[i:n + 1] = [unit] + moved
            aside.add(k)


def verify(model, pages, at):
    """B7, on the last print: every contents heading spans the pages its line names, every chapter's label is the
    first thing on its page, and every caption is on its picture's page, below it."""
    landed = spans(model.entries, at)
    wrong = next((i for i, *_ in model.entries if landed[i] != pages[i]), None)
    if wrong:
        raise BriefError(f"on the last print {wrong} spans pages {landed[wrong]}, not {pages[wrong]} as its contents line "
                         "says, so no book was written")
    order = list(at)
    for ch in model.chapters:
        label = TOOL_ID + ch.id
        page, depth = at[label]
        if abs(depth - LABEL_TOP) > 1 or any(at[i][0] >= page for i in order[:order.index(label)]):
            raise BriefError(f"on the last print {ch.id}'s label, Chapter {int(ch.id[2:])}, is not the first thing on page "
                             f"{page}, so no book was written")
    for k, (name, *_) in model.pictures.items():
        if name:
            picture, caption = at[f"{TOOL_ID}f{k}"], at[f"{TOOL_ID}c{k}"]
            if caption[0] != picture[0] or caption[1] <= picture[1]:
                raise BriefError(f"on the last print a caption in {name} is not under its picture on page {picture[0]}, "
                                 "so no book was written")


def make_book(page, look, out):
    """Cuts the pictures, prints the book until the dead-space pass settles, then once more with the contents' pages,
    and writes it only when that last print passes verify. Returns the contents' pages, the page count, the pages with
    a gap left at their foot, and each chapter's word counts."""
    chapters = book_chapters(page.parent)
    check = check_page(page, chapters)
    if not find_edge():
        raise BriefError("Microsoft Edge was not found on this machine, so no book can be made here; "
                         "a book has no Word form")
    model = book_model(check)
    work, final = (out.with_name(f".{out.stem}-{n}.pdf") for n in ("work", "final"))

    def printed(pages=None, to=work):
        events, ids = assemble(check, model, pages)
        copy = SimpleNamespace(events=events, styles=check.styles, heading=check.heading)
        make_pdf(page, rebuild(copy, BOOK_LOOKS[look]), to, BOOK_SECONDS)
        return chapter_pages(to, ids)
    cuts = Path(tempfile.mkdtemp(prefix=".make-brief-cuts-", dir=page.parent))
    try:
        cut_pictures(check, model, page.parent, cuts)
        at, _ = settle(model, printed)
        pages = spans(model.entries, at)
        at, count = printed(pages, final)
        verify(model, pages, at)
        os.replace(final, out)
    finally:
        shutil.rmtree(cuts, ignore_errors=True)
        if cuts.exists():
            print(f"warning: could not remove the pictures' cuts folder {cuts}; delete it by hand", file=sys.stderr)
        work.unlink(missing_ok=True)
        final.unlink(missing_ok=True)
    return pages, count, sorted({p for _, p, _ in open_gaps(model, at)}), check.words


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
            data = path.read_bytes()
            # ffmpeg writes some frames with a comment and no JFIF header, which python-docx does not recognise; checked
            # before add_picture, because a refused add_picture has already left an empty paragraph behind
            if data[:3] == b"\xff\xd8\xff" and data[6:10] not in (b"JFIF", b"Exif"):
                self.doc.add_picture(io.BytesIO(data[:2] + JFIF_HEADER + data[2:]))
            else:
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
            pages, count, gaps, words = make_book(page, args.book, out)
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
        foot = f"; gap at the foot of page{'s' * (len(gaps) > 1)} {', '.join(map(str, gaps))}" if gaps else ""
        print(f"{count} pages; " + ", ".join(f"{i} {pages[i]}" for i in [*words, "conclusion"]) + foot)
        print("words: " + ", ".join(f"{i} {n} (conclusion {c})" for i, (n, c) in words.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
