# Building a brief

A brief is a document for a reader, built from one or more watched videos. The notes are yours; the brief is theirs.

## 1. Ask once

Before writing, ask these together in one message. Skip any the user's request already answers.

1. What is the brief for: a person to learn from, to teach others, or curiosity? Skip it when the user answered the purpose question at the start of the watch. A model to learn from gets a ledger, which `MODEL-LEARNING.md` beside this file sets out. When the purpose is a model and a person or teaching, the brief comes after the learning conversation and closes with what was taken away and adopted, as `MODEL-LEARNING.md` section 7 says.
2. How should it read: plain working style, the video's own energy, or a voice you name?
3. Are there more videos on this topic to watch before I build it?
4. How deep should it go? Give these as examples: an overview (the cover and one page, the main points only), a working brief (a length that grows with the video, every claim with its time), or a full treatment (every event with what happens, what it points at and why it matters; every connection and easter egg; frames beside every point; a glossary; as long as it takes).

Format. The brief is a PDF. Make a Word file only when the user asks for one, and both when they ask for both. A Markdown brief only when the user asks for Markdown in so many words; then write `<topic>.md` in place of the page and the PDF or Word file, run no script, and keep every rule below.

Purpose picks the structure below. Voice is the user's choice alone: it follows their answer, whatever the purpose and whatever the video feels like. The video's own energy covers the page as well as the words: its colours, its pace and its register (section 3, Look). Start the tool on the first video while the questions are open, and wait for the answers before writing.

Length. Depth and the length of the videos set it together; several videos count as their total length.

- Overview: one page after the cover, whatever the length.
- Working brief: for learning, about one page for each 30 minutes watched; for teaching, about one and a half; for an explainer, as long as the references need. Never under one page.
- Full treatment: as long as it takes.

Pictures and tables count toward the length; the cover does not. Never cut an entry below its "why" to meet the rate. The rate is where to aim, never a quota: a thin video gets a shorter brief. Ask before passing ten pages.

## 2. Watch every video first

Each video gets its own full watch and its own notes (SKILL.md steps 1 to 3) before any brief text is written. You are ready to write when every video the user named has finished notes.

## 3. Write the brief

Folder: where the user says. Otherwise `briefs\YYYY-MM-DD - <topic>` in the folder you are working in. `<topic>` is the topic with the characters `\ / : * ? " < > | ' %`, the dollar sign, the backtick, the curly quotation marks (U+2018 to U+201E) and control characters removed, for the folder and the files. The folder holds:

- `<topic>.md` instead of the page and the file below, only when the user asked for Markdown.
- `<topic>.html`: the working page the brief is written in; the file the user receives takes the same name.
- `<topic>.pdf` or `<topic>.docx`: the brief the user receives, made from the page.
- `sources.md`: your working record: the user's answers, then each video numbered V1, V2 and so on with title, channel, link, posted date, length, video folder path and notes path, then every outside source used.
- `pictures`: each frame used, copied from `02 frames` and named by video and time (`V1 00h08m25s500.jpg`, keeping the frame's full name so two frames in one second stay apart).

Write the brief once, in the user's language (SKILL.md, the video's language), as one HTML page:

- The `<head>` opens with `<meta charset="utf-8">`, then exactly `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">`. Styling sits in one `<style>` block with no `url(`, `@import`, `image-set`, backslash or `<`.
- The body holds headings, paragraphs, lists, tables, bold, italic, links, and pictures as `<figure><img src="pictures/V1 00h08m25s500.jpg"><figcaption>V1 08:25</figcaption></figure>`, each captioned with its time (and its video, when the brief draws on more than one), sized as Look says. These are what the Word file carries; anything else reaches it as plain text.
- A right-to-left paragraph carries `dir="rtl"`.

Then make the file with the command in SKILL.md step 5: `--pdf`, and `--docx` only when the user asked for Word. A page for Word has no margin table (Look), no picture inside a table, and no time links: Word leaves out every picture inside a table and prints a link's address after its text. The script does not refuse such a page; it prints a warning for each picture it leaves out. So make the Word file from the page with those three things taken out. Of those three, the script warns only of a picture inside a table: check the page yourself for the margin table and for time links, read what the script prints, and treat a warning about a picture as a page still to fix. Then, unless the user asked for Word alone, put them back and make the PDF. When the script refuses a page it says which rule; fix the page and run it again. When it says Edge is missing, tell the user and offer Word.

### Look

Cover. Every brief opens on one frame from the video, full width across the top of the first page: the most striking frame that still says at a glance what the video is. Choose it yourself, without asking, and give its time in the Sources. The title sits at its lower edge, then a pitch of two or three sentences, then the short version. The frame is an ordinary picture; a colour fade under the title joins it to the page.

Colours. The page is black (`#000000`) with body text `#f2f2f2`, secondary text `#b8b8b8` and links `#8ab4ff`, whatever the voice. The video's own energy keeps the black page and takes its heading colours and label colours from the video: reduce two or three frames that look different from each other to their most common colours and use those values, and record the frames in `sources.md`. When the user asks for a white page, for printing or any other reason, the page is white with dark text. Body text, secondary text, links, headings and labels each keep a contrast of at least 4.5 to 1 against the page: on a white page use darker values for secondary text and links, and lighten or darken a colour taken from the video until it passes. A Word file is black text on white whatever the page, because it carries no colour: tell the user the black page is in the PDF only.

A coloured page in a PDF. The PDF engine leaves the page margin white, and a black page is a coloured page. Set `@page { size: Letter; margin: 0; }`, put the background on both `html` and `body`, add `print-color-adjust: exact`, and place everything after the cover in one table whose `thead` and `tfoot` each hold one empty row as tall as the margin you want; those rows repeat on every page.

Pace and register. In the video's own energy, the writing moves as the video moves: a fast-cut video gets short paragraphs and rows of frames, a slow one gets longer passages; headings speak in the video's register.

A report in prose. Each event is an entry: a heading, a line saying how sure it is, then paragraphs. Lay facts out as a table only where the reader compares the same facts across several items, such as a timeline or a cue list.

Frames beside the point. An entry's frames sit beside its text or directly above it. A claim about two moments shows a frame of each, side by side. Size follows weight: the events that carry the video get the full width, several frames and the longest write-up; a passing one gets a compact entry.

Every mark earns its place. Each thing on the page carries information; the only decoration is the video's frames, the colours Colours takes from it, and the cover's fade. Labels, opinions and notes are plain text set apart by a bold word, a heading or a thin rule across the page. No box or card around anything, and no coloured bar, stripe or line down the side of anything. Wide-spaced capitals are for section lines alone. Text is larger than 10 px.

Full pages. Only the cover forces a new page. After making the file, look at every page: fix a white band, a broken picture, an entry out of its order, or a page other than the cover or the last that ends more than a quarter empty.

### Structure by purpose

In a working brief or a full treatment, the walk-through goes event by event (SKILL.md, "Events and ties"), in time order (a teaching brief: in teaching order, its item 2). Each entry says what happens (what is on screen, its times, how many cuts), what it points at or claims, and why it matters: why the joke lands, why the method works, what would go wrong without it. An entry with no "why" is unfinished.

A working brief or a full treatment then carries two sections before Sources. Connections: each tie from the notes, with both times, the shared thing and its kind; in a learning or teaching brief the "builds on" ties come first, as what rests on what. Easter eggs: each one with its frame. A section with nothing in it says "none found" in one line. In every brief, an overview included, the short version on the cover names the two or three connections that carry the video.

**Learning** (for a person to learn from)

1. What it is and why it matters to the reader's work, in three to five sentences.
2. Each claim in order: the claim in plain words, the problem it answers, their solution, how it worked for them.
3. What was new, what the reader already does, where it does not fit.
4. What to test on the reader's own work, and how they would know.
5. Books, links, repos and people the video recommends.

**Teaching** (for someone else's class)

1. Who it is for, and what they will be able to do afterwards.
2. The ideas in teaching order, simplest first, each with the clip times that show it.
3. Terms, defined in plain words.
4. One worked example taken from the video, with frames.
5. Questions or an exercise for the group.
6. Instructor's cue list: every clip worth playing, start to end time, and why.

**Explainer** (curiosity)

1. The short version, on the cover: plot or point in plain words.
2. What a newcomer needs to know first.
3. A timeline of the video.
4. The walk-through, event by event, with pictures: what is on screen, then what it refers to.
5. Who is who.
6. How it was made, when the video or its maker says.
7. What it means, in its own section.
8. Glossary.

### Rules every brief follows

- **Cite each claim with its time, and link the time.** (03:12), or (V1 03:12) when the brief draws on more than one video. In a PDF every time is a link that opens the video at that second when the site has such a link; for YouTube, `https://youtu.be/<video_id>?t=<seconds>`. On a site with no time link, for a local recording, and in a Word file, the time is plain text. A point two videos make cites both.
- **Where videos disagree, set both out** with their times and say they disagree. Each creator's claim stays in that creator's name.
- **Show how sure each entry is**, in one plain line under its heading, each word followed by what it covers: "Verified the sale of 2018. Not checked which rocket is drawn." Verified: for what is on screen, you opened the frame at full size; for an identification or a connection, SKILL.md's confirmed; for a fact about the world, an outside source the sentence names. Probable and Unknown: as SKILL.md defines them. Not checked: stated from general knowledge with no check. Explain the four words once, near the top.
- **Paraphrase songs and long speech.** Quote a short phrase at most, with its time.
- **Opinion is labelled Insight** and says what it rests on: a time, a frame or a named source. It may stand wherever it helps. An Insight with nothing to rest on is cut. On a contested matter give the other side. Taking a video's energy is a matter of voice and look; its opinions stay attributed to it.
- **End on Sources, then "Still unknown".** Sources lists each video's title, channel, language, link, posted date and length, then every outside source; local paths and the user's answers stay in `sources.md`. "Still unknown" closes the brief and covers the whole set of videos: what could not be identified, confirmed, opened or translated with confidence. A source is named in the sentence that uses it, by who and when ("reported by CNBC, 1 February 2018"), and listed in Sources with its address. The reader never sees a source code or number.
- **Say what was translated.** When a video's language is not the brief's, the opening lines name the language the video speaks and say the translation is the writer's.
- **Describe the viewing truthfully**: a sample at the stated rate, plus the dropped-frame sheets.
- **Hand over the file, never the working page.** The page's pictures may not load in a preview; the PDF or Word file is the brief.

The brief is done when every claim carries a citation with its time linked where the site allows, every entry says how sure it is and why it matters, every claim about two moments shows both frames, in a working brief or a full treatment Connections and Easter eggs each hold their entries or "none found", every video in Sources is cited at least once, Sources and "Still unknown" close it, the file the user chose exists (the path the script printed, or the `.md` file), and you have looked at every page of it.

### A playlist's book

A playlist's book (`PLAYLIST.md` section 7) keeps this file's rules for links (the head's two lines, time links, a description's link as plain text in `<code>`), sources (named in the sentence that uses them, with the book's Sources part) and the page check, which for a book is the look `PLAYLIST.md` section 7 sets out, in place of "look at every page" (on your own pages, a page that ends a chapter or a part may end part empty). Its pictures, and its chapters whole, follow `PLAYLIST.md` section 5, not this file. "Only the cover forces a new page" and "Ask before passing ten pages" do not apply: the tool starts the cover, the contents, "What this book teaches", every chapter and the Conclusion on a new page, and a book is as long as its playlist. Nor do Look's colours and margin table, the length rates, Structure by purpose, or the Sources and "Still unknown" endings: the tool sets the book's look, white or black, and `PLAYLIST.md` sets its parts.

## 4. Report

Give the user the path of the file they chose, the videos it drew on, and what is in "Still unknown".
