# Building a brief

A brief is a document for a reader, built from one or more watched videos. The notes are yours; the brief is theirs.

## 1. Ask once

Before writing, ask these four together in one message. Skip any the user's request already answers.

1. What is the brief for: AI or a human to learn from, to teach others, or curiosity?
2. How should it read: plain working style, the video's own energy, or a voice you name?
3. Are there more videos on this topic to watch before I build it?
4. How deep should it go? Give these as examples: an overview (one page, the main points only), a working brief (the length given under its structure below, every claim with its time), or a full treatment (every claim, every example, pictures throughout, a glossary, as long as it takes).

Purpose picks the structure below. Depth sets the length; the lengths below are the working-brief default. Voice is the user's choice alone: it follows their answer, whatever the purpose and whatever the video feels like. Start the tool on the first video while the questions are open, and wait for the answers before writing.

## 2. Watch every video first

Each video gets its own full watch and its own notes (SKILL.md steps 1 to 3) before any brief text is written. You are ready to write when every video the user named has finished notes.

## 3. Write the brief

Folder: where the user says. Otherwise `briefs\YYYY-MM-DD - <topic>` in the folder you are working in, holding:

- `brief.md`: the brief.
- `sources.md`: the user's four answers, then each video numbered V1, V2 and so on with title, channel, link, posted date, length, video folder path and notes path, then every outside source used.
- `pictures`: each frame used, copied from `02 frames` and named by video and time (`V1 00h08m25s500.jpg`, keeping the frame's full name so two frames in one second stay apart).

Write Markdown. When the user asks for a designed document or a PDF, build one HTML page and print it to PDF, with pictures small and each captioned with its video and time.

### Structure by purpose

**Learning** (for an AI or a person to learn from; about two pages as a working brief)

1. What it is and why it matters to the reader's work, in three to five sentences.
2. Each claim in order: the claim in plain words, the problem it answers, their solution, how it worked for them.
3. What was new, what the reader already does, where it does not fit.
4. What to test on the reader's own work, and how they would know.
5. Books, links, repos and people the video recommends.
6. Still unknown.

**Teaching** (for someone else's class; three to five pages as a working brief)

1. Who it is for, and what they will be able to do afterwards.
2. The ideas in teaching order, simplest first, each with the clip times that show it.
3. Terms, defined in plain words.
4. One worked example taken from the video, with frames.
5. Questions or an exercise for the group.
6. Instructor's cue list: every clip worth playing, start to end time, and why.
7. Sources. Still unknown.

**Explainer** (curiosity; as a working brief, as long as the references need, and ask before passing ten pages)

1. The short version: plot or point in plain words.
2. What a newcomer needs to know first.
3. A timeline of the video.
4. The walk-through, section by section, with pictures: what is on screen, then what it refers to.
5. Who is who.
6. How it was made, when the video or its maker says.
7. What it means, in its own section.
8. Glossary.
9. Still unknown, then sources.

### Rules every brief follows

- **Cite each claim** with its video and time: (V1 03:12). A point two videos make cites both.
- **Where videos disagree, set both out** with their times and say they disagree. Each creator's claim stays in that creator's name.
- **Label each identification** confirmed, probable or unknown, as SKILL.md defines them.
- **Paraphrase songs and long speech.** Quote a short phrase at most, with its time.
- **Interpretation has its own section** and is marked as this brief's reading. On a contested matter give the other side. Taking a video's energy is a matter of voice; its opinions stay attributed to it.
- **Close on "Still unknown"**, covering the whole set of videos: what could not be identified, confirmed or opened.
- **Describe the viewing truthfully**: a sample at the stated rate, plus the dropped-frame sheets.
- **Layout is plain at the edges.** Tell items apart with headings, labels, full dates and rules across the page. Boxes, cards, quotes and list items keep an even border or none; no coloured bar or stripe down a side. Text is larger than 10 px.

The brief is done when every claim carries a citation, every video in `sources.md` is cited at least once, and "Still unknown" is present.

## 4. Report

Give the user the brief's path, the videos it drew on, and what is in "Still unknown".
