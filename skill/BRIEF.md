# Building a brief

A brief is a document for a reader, built from one or more watched videos. The notes are yours; the brief is theirs.

## 1. Ask once

Before writing, ask these together in one message. Skip any the user's request already answers.

1. What is the brief for: AI or a human to learn from, to teach others, or curiosity?
2. How should it read: plain working style, the video's own energy, or a voice you name?
3. Are there more videos on this topic to watch before I build it?
4. How deep should it go? Give these as examples: an overview (one page, the main points only), a working brief (a length that grows with the video, every claim with its time), or a full treatment (every claim, every example, pictures throughout, a glossary, as long as it takes).
5. PDF or Word?

Format. The brief is a PDF unless the user chooses Word, and both when they ask for both. A Markdown brief only when the user asks for Markdown in so many words; then write `<topic>.md` in place of the page and the PDF or Word file, run no script, and keep every rule below.

Purpose picks the structure below. Voice is the user's choice alone: it follows their answer, whatever the purpose and whatever the video feels like. Start the tool on the first video while the questions are open, and wait for the answers before writing.

Length. Depth and the length of the videos set it together; several videos count as their total length.

- Overview: one page, whatever the length.
- Working brief: for learning, about one page for each 30 minutes watched; for teaching, about one and a half; for an explainer, as long as the references need. Never under one page.
- Full treatment: as long as it takes.

Pictures and tables count toward the length. The rate is where to aim, never a quota: a thin video gets a shorter brief. Ask before passing ten pages.

## 2. Watch every video first

Each video gets its own full watch and its own notes (SKILL.md steps 1 to 3) before any brief text is written. You are ready to write when every video the user named has finished notes.

## 3. Write the brief

Folder: where the user says. Otherwise `briefs\YYYY-MM-DD - <topic>` in the folder you are working in. `<topic>` is the topic with `\ / : * ? " < > |` removed, for the folder and the files. The folder holds:

- `<topic>.md` instead of the page and the file below, only when the user asked for Markdown.
- `<topic>.html`: the working page the brief is written in; the file the user receives takes the same name.
- `<topic>.pdf` or `<topic>.docx`: the brief the user receives, made from the page.
- `sources.md`: your working record: the user's answers, then each video numbered V1, V2 and so on with title, channel, link, posted date, length, video folder path and notes path, then every outside source used.
- `pictures`: each frame used, copied from `02 frames` and named by video and time (`V1 00h08m25s500.jpg`, keeping the frame's full name so two frames in one second stay apart).

Write the brief once, in the user's language (SKILL.md, the video's language), as one HTML page:

- The `<head>` opens with `<meta charset="utf-8">`, then exactly `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">`. Styling sits in one `<style>` block with no `url(`, `@import`, `image-set`, backslash or `<`.
- The body holds headings, paragraphs, lists, tables, bold, italic, links, and pictures as `<figure><img src="pictures/V1 00h08m25s500.jpg"><figcaption>V1 08:25</figcaption></figure>`, small, each captioned with its video and time. These are what the Word file carries; anything else reaches it as plain text.
- A right-to-left paragraph carries `dir="rtl"`.

Then make the file with the command in SKILL.md step 5, `--pdf` or `--docx`. The script refuses a page that breaks these rules and says which rule; fix the page and run it again. When it says Edge is missing, tell the user and offer Word.

### Structure by purpose

**Learning** (for an AI or a person to learn from)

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

1. The short version: plot or point in plain words.
2. What a newcomer needs to know first.
3. A timeline of the video.
4. The walk-through, section by section, with pictures: what is on screen, then what it refers to.
5. Who is who.
6. How it was made, when the video or its maker says.
7. What it means, in its own section.
8. Glossary.

### Rules every brief follows

- **Cite each claim** with its video and time: (V1 03:12). A point two videos make cites both.
- **Where videos disagree, set both out** with their times and say they disagree. Each creator's claim stays in that creator's name.
- **Label each identification** confirmed, probable or unknown, as SKILL.md defines them.
- **Paraphrase songs and long speech.** Quote a short phrase at most, with its time.
- **Interpretation has its own section** and is marked as this brief's reading. On a contested matter give the other side. Taking a video's energy is a matter of voice; its opinions stay attributed to it.
- **End on Sources, then "Still unknown".** Sources lists each video's title, channel, language, link, posted date and length, then every outside source; local paths and the user's answers stay in `sources.md`. "Still unknown" closes the brief and covers the whole set of videos: what could not be identified, confirmed, opened or translated with confidence.
- **Say what was translated.** When a video's language is not the brief's, the opening lines name the language the video speaks and say the translation is the writer's.
- **Describe the viewing truthfully**: a sample at the stated rate, plus the dropped-frame sheets.
- **Layout is plain at the edges.** Tell items apart with headings, labels, full dates and rules across the page. Boxes, cards, quotes and list items keep an even border or none; no coloured bar or stripe down a side. Text is larger than 10 px.

The brief is done when every claim carries a citation, every video in Sources is cited at least once, Sources and "Still unknown" close it, and the file the user chose exists: the path the script printed, or the `.md` file.

## 4. Report

Give the user the path of the file they chose, the videos it drew on, and what is in "Still unknown".
