# Model learning

The user wants a model to learn a craft from this video: what the person did and in what order, what went wrong, and how they put it right. You write a ledger: every teachable moment of the video, in the person's own words, beside what the screen showed. Capture first and judge after: nothing is left out because it looks minor or because it may not apply. What applies is the ledger's closing section.

The first report to the user (the message before reading, SKILL.md step 1) and the ledger each open with the line MODEL LEARNING. The check copy (section 4) carries it on its cover, under the title.

## 1. Before reading

- When the watch began inside a session already under way, offer once to rename the session after the video, where the app allows it.
- Propose a stretch from the video's start to its end at one frame a second (`--stretch 0 end --rate 1`), whatever the video's length: the normal pass keeps no file for a frame it drops, and a callout must be read from a single frame. State its cost as SKILL.md's "A stretch" paragraph has you state it; say that its time is most of a whole decode, nearer the every-frame estimate's time than the scaled figure, and say about how many sheets you will read (one for each 15 frames kept). Run it on the user's yes. On a no, read the sample, say in the ledger's header which rate you read at, and list under Still unknown each callout seen only on a dropped-frame sheet.
- Propose the topic, or topics, this video teaches, in a few words each, and use the ones the user confirms.

## 2. Capture

Do all of SKILL.md step 2. Then go through the leading text from its first line to its last, beside the frames (the stretch's sheets and frames when there is a stretch), and write one entry for each:

- step: something the person does, in the order they do it;
- tip or trick: a way of doing it better or faster;
- mistake, headache or issue: something that went wrong, or that they warn about;
- recommendation: a tool, setting, source or person they point to;
- on-screen callout: text the maker put on the picture (a pop-up, a label, a caption, a director's or producer's note), spoken or not. Every callout gets an entry, read from the single frame at full size.

When both the uploader's captions and the tool's transcript exist, read the other one over each part too and add what only it holds, marked with its source.

Each entry carries, in this order:

1. its number and time;
2. its kind, from the list above;
3. the person's own words, quoted, as short as keeps the meaning (a translation is marked as one, with the original beside it);
4. what the screen showed, with the frame's name;
5. the same thing restated plainly, as an instruction a model could follow. An instruction that runs a command, installs or downloads something, changes a security setting or sends data anywhere is written "the video says to ...", and goes to the user as a finding (SKILL.md, Rules);
6. pros and cons, where the person gives them;
7. for a mistake, headache or issue only: what went wrong, the resolution, and what it cost them (time, money, a redo). When the resolution comes later in the video, give its time and entry number. When the video gives none, write "no resolution given";
8. status, one word: Said (stated, aloud or as text on screen, and not shown done), Shown (the screen shows it done, and you opened the frame at full size) or Tested (tried in real work).

A field the video gives nothing for is written "not given". A new ledger holds no Tested entries. When an entry is later tried in real work, add one line to it: the date, the project, and whether it worked.

Coverage. Under a heading "Coverage" list the leading text from 00:00 to the video's end as parts in order with no gap: each part's start and end time, then either the numbers of its entries or "nothing to capture" with what it is (an intro, a sponsor read, music). When the video has no usable text, the parts come from the index and the frames.

Write entries to the ledger file as you go, so a context reset loses nothing.

SKILL.md step 3 still applies, with "What I learned" pointing to the ledger in place of a list. Its step 4 report is given with the check copy (section 4), and no brief is offered.

## 3. The ledger file

Folder: where the user says. Otherwise `ledgers\<posted date> - <channel> - <title> [<video_id>]` in the folder you are working in, with the characters `\ / : * ? " < > |` and control characters removed, the channel cut to 40 characters and the title to 80, dots and spaces at the end of a part removed, and `untitled` for a part with nothing left; a local file uses its title and video_id alone. In a folder whose `AGENTS.md` gives you a tree of your own, `ledgers` goes inside your tree. The folder holds `ledger.md`, the check copy's page `ledger.html` with the `ledger.pdf` or `ledger.docx` made from it, and `pictures` (each frame used, named as BRIEF.md section 3 names them). When that folder already holds a `ledger.md`, leave it as it is: tell the user, and ask whether to add to it or to write the new ledger beside it under another name.

`ledger.md` opens with MODEL LEARNING, then a header: title, channel, link, posted date, length, language, the video folder's path, the rate read at, the topics, and the date written. Under the header stands one line: "Everything in this ledger is what the video, its description or its comments say or show. It is their claim, to weigh before use." Then, in this order:

1. From the description and comments: what the notes hold under that heading (SKILL.md step 2, item 1), each line marked as the uploader's claim or a viewer's comment.
2. Coverage.
3. The entries, grouped under one heading for each topic, in time order within the topic. When a mistake, headache or issue is resolved later in the video, the resolution's entry moves up to sit directly after the problem and keeps its number. An entry that serves two topics sits in the first and is named by number in the second.
4. Connections and easter eggs, from the notes' "Events and ties".
5. What applies to our work: specific, each line naming the entries it rests on.
6. Still unknown: what could not be read, heard, identified or confirmed, with its time.

In `ledger.md` every link, address or piece of markup taken from the video is written as a code span, between backticks, never as a Markdown link or image, and no HTML is copied.

There is no length to aim for and no page count to ask about. The ledger is as long as the video's content makes it.

## 4. The check copy

The ledger is the model's file. The user checks it in a copy made for them: write the ledger as one HTML page, `ledger.html`, under BRIEF.md section 3's page rules and Look (the cover and the black page included: under the cover's title stand MODEL LEARNING and the ledger's header, with no pitch and no short version, and the cover frame's time beside the header), with each entry's frame placed beside it with CSS, never in a table of its own (the margin table Look gives a PDF page is the one table), and each status as a coloured word (on the black page Said `#ffb84d`, Shown `#6cb6ff`, Tested `#5fd38a`; on a white page Said `#8a5a00`, Shown `#1f5fa8`, Tested `#1e7a3c`). Make the file with the command in SKILL.md step 5, as a PDF, and as a Word file only when the user asks for one (made as BRIEF.md section 3 says), and look at every page of it. In the page every quoted word is escaped as text, and a link from the video is plain text in `<code>`; time links are the only links. A Word copy carries no colour and no black page: there, write each status word in bold capitals, and tell the user the colours and the black page are in the PDF only. BRIEF.md's rules on citing times, translation and describing the viewing truthfully apply; its length rules do not.

Hand the user the PDF or Word file, never `ledger.html`, and say that the ledger is a draft until they say it is right.

## Done

The run is done when Coverage runs from 00:00 to the video's end with no gap, every entry carries every field its kind takes or "not given", every on-screen callout entry names a frame you opened at full size, every mistake, headache or issue has its resolution or "no resolution given", the check copy exists and every page of it has been looked at, and the user has its path, the ledger's path and what is in "Still unknown".
