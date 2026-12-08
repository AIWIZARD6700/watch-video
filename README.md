# watch-video

![Animated: a black and gold robot sits on the floor of a dark room, and a beam of light from its eye falls on a wall of screens playing many different videos. The words on the picture read: Your agent can't watch a video. This gives it eyes.](docs/hero.webp)

Paste a video link, from YouTube or any other public site. Your agent reads every word with its timestamp, looks at what was on screen at that moment, and tells you what the video actually showed, not only what the transcript says.

- **It checks the words against the screen.** Code on a slide, a book held up to the camera, a diagram nobody explains out loud.
- **It builds a brief from one video or several**, for you or for a class, and a ledger when you want a model to learn from one.
- **It can study with you.** A workflow that argues each lesson through with you before it changes how your agents work.
- **The tool runs on your machine and uploads nothing.** Your agent then reads the folder the way it reads any of your files.

Works with Claude Code and Codex on Windows and on Apple silicon Macs (M1 or later). Intel Macs and Linux are not supported.

![How watch-video works: a video goes in, the tool writes a folder of timed words and frames on your machine, and your agent reads them and answers or builds a brief](docs/how-it-works.svg)

## How it works

An agent cannot play video. This tool turns one video link or one local video file into a folder holding a transcript with a time on every word, still frames named by the moment they appeared, one contact sheet per minute, and an index lining the two up. From a link it also keeps the view and like counts and the tags the site reports, and, for a YouTube video, the pinned comment and the next ten top comments; asking for the comments makes extra requests to YouTube. The agent reads the words, looks at what was on screen while they were spoken, and checks one against the other.

The tool runs on your own machine and sends no audio, frame or text to any service. Your agent then reads the folder the way it reads any of your files. A downloaded video file is deleted when the run ends.

![Inside one run, in eight steps: the link is checked and fetched, the speech model hears the words, frames are sampled, each stretch is labelled, frames are thinned by kind, sheets are made, the index is written, and the folder is published and the video deleted](docs/pipeline.svg)

| In this repository | What it is |
|---|---|
| `watch_video.py` | The tool. One file. Its header lists every assumption and known limit. |
| `make_brief.py` | Turns the agent's brief page into the file a reader gets: a PDF (printed by Microsoft Edge) or a Word document. With `--book` it joins a playlist's chapters into one book PDF. |
| `tests\` | 283 tests for the tool, run against five small generated test files that ship with them (four videos and one audio-only file), 57 for `make_brief.py`, and 14 for `setup.ps1`. |
| `setup.ps1` | One-command setup on Windows or a Mac. |
| `skill\SKILL.md` | The instructions that make the agent read the folder properly. Setup fills in your paths and installs it. |
| `skill\BRIEF.md` | How the agent builds a brief for a reader from one or more watched videos. Setup installs it beside the skill. |
| `skill\MODEL-LEARNING.md` | How the agent writes a ledger when the user wants a model to learn a craft from a video (Model learning). Setup installs it beside the skill. |
| `skill\PLAYLIST.md` | How the agent learns a whole playlist: it asks first, gives the cost, fetches, and hands each video to its own reader, which writes one chapter. Setup installs it beside the skill. |
| `learning\` | The study workflow: the agent's standing instructions and the note templates. |
| `docs\BUILD-OUTLINE.md` | The whole design explained in plain terms, including where it goes wrong. Read this to understand it. |

## What to expect

- **Setup, once.** It takes several minutes. It fetches about 1.5 GB of packages, and the first test or first video downloads the speech model, about 3 GB. Restart the agent app afterwards so it loads the skill.
- **A video takes minutes.** The agent runs the tool in the background. Before it reads, it tells you the title, the length, the posted date, the sample rate, how many frames were kept and dropped, and the language spoken.
- **The report.** A summary, the three or four things most worth knowing, where the words and the screen agreed and where they did not, what applies to your work, what it did not read, and where the video folder and the notes are. Then it offers a brief.
- **It reads a sample.** The agent sees frames at the sample rate, so something on screen for less time than that can be missed, and it says so. Ask it to look closer when that matters.
- **It asks before anything costly or lasting.** An every-frame or stretch capture, a Model learning capture, each line of a craft note, and the line in your agent's instruction file each wait for your yes.
- **When a fetch fails.** The tool stops with one line saying why, and the agent reports that line and does not work around it. A site's own refusal can pass on a second try: a YouTube link failed with HTTP 403 here on 2026-11-23 and worked when run again, and the cause is not known.

## What it does, in full

An agent cannot play video. watch-video turns each video into a folder of timed words and still frames, on your machine, and the agent reads that folder. You can ask for five things:

- **Watch a video.** One link or one local file becomes one folder. See [What a run makes](#what-a-run-makes) and [How the tool chooses frames](#how-the-tool-chooses-frames). The agent's reading is in [How the agent reads it](#how-the-agent-reads-it).
- **Look closer.** Every frame of the whole video, or one stretch of it at a rate you choose. See [Looking closer](#looking-closer-every-frame-and-a-stretch).
- **Make a brief.** A PDF for a reader, built from one video or several. A Word file when you ask for one. See [Briefs](#briefs).
- **Model learning.** A ledger of the craft a video teaches, written for a model to learn from. See [Model learning](#model-learning).
- **Study.** A learning folder where the agent argues each lesson through with you before it changes how your agents work. Start it as shown in [Use](#use).

## What it makes

Each kind of output below is a file you can open and read. Each starts from the folders the tool makes, and each has its own reader and its own length. The pictures are pages from real outputs. There is no Teaching example yet. The frames on these pages come from the videos that were studied, which belong to their creators; each one is named and linked under its picture, and a creator who wants a picture taken down can open an issue.

![Two black pages of an explainer brief: the cover, with a frame from the video and its title, and page 3, with events laid out as grids of frames](docs/gallery/explainer-brief.webp)

**Explainer brief** (purpose: curiosity). For someone who wants to know what a video says and shows, without working with it. The brief is black from the cover on, and its length is the one you ask for. Each event is a grid of frames, followed by a "What it points at" note. The pictures are the cover and page 3 of an explainer brief on "Breathing Elon's Musk" by Skyebrows ([video](https://www.youtube.com/watch?v=wWZYP5jn5w4)). See [Briefs](#briefs).

![Two white pages of a learning brief: page 2, with a video frame at the top, claims set out as a problem and an answer, and a comparison table, and page 3, with more claims and two video frames](docs/gallery/learning-brief.webp)

**Learning brief** (purpose: learning). For someone who will use a video's ideas in their own work. Each claim is set out as a problem and an answer, with its time, and a comparison table sets two approaches side by side. It runs five pages. It was built on a white page, from before black became the default. The pictures are pages 2 and 3 of a learning brief on "How to Actually Code with AI (ft. Matt Pocock)" by NetworkChuck ([video](https://www.youtube.com/watch?v=mU8WKII1gpk)). See [Briefs](#briefs).

![Two white pages of a full treatment brief: the cover, with a frame from the video, its title and a short summary, and page 5, with each event shown as a frame with its time and a line of text beneath it](docs/gallery/full-treatment-brief.webp)

**Full treatment brief** (depth: full treatment). For someone who wants every event of a video, with frames beside every point. It runs 19 pages. It was built on a white page, from before black became the default. The pictures are the cover and page 5 of "How Zuckerwars was made", a brief on "Zuckerwars Process Breakdown (Featuring CyberNuggets)" by Skyebrows ([video](https://www.youtube.com/watch?v=fyv-fO-sWhY)). See [Briefs](#briefs).

![Two black pages of a model learning ledger: the first page, with the video's title, channel, link, posted date, length and folders, and page 5, with numbered entries, each with its time, the words, the screen, the instruction and a status](docs/gallery/model-learning-ledger.webp)

**Model learning ledger**. For a model that is to learn a craft from a video. It runs 42 pages and holds 125 entries, each with its time, the words, the screen, the instruction and a status: Said, Shown or Tested (this one has none Tested yet). It is on a black page. The pictures are the cover and page 5 of a ledger on "Watch me ship a 21,000-line feature with mattpocock/skills" by Matt Pocock ([video](https://www.youtube.com/watch?v=jVBlkOF8sHk)). See [Model learning](#model-learning).

![Three black pages of a playlist book: the cover with the playlist's title, the first page of its contents with the pages each chapter spans, and the opening of Chapter 1 with its credit line and its first points](docs/gallery/playlist-book.webp)

**Playlist book**. For someone new to a subject, or someone already working in it, who wants a whole playlist in one book. It runs nine chapters and 67 pages, with the first page of its contents giving the pages each chapter spans, a conclusion and a glossary. The pictures are the cover, contents and Chapter 1's opening of a book on the playlist "Building with Claude" from the Claude channel ([playlist](https://www.youtube.com/playlist?list=PLMJIStFoD_1c)). See [A playlist](#a-playlist).

![Two black pages of an explainer brief made on a Mac: the cover, with a frame of the Curiosity rover's deck and the title, and page 3, with the rover's instruments shown as rows of labelled frames](docs/gallery/mac-explainer-brief.webp)

**Explainer brief, made on a Mac**. The same kind of brief as the first, with the tool's part done on an Apple silicon Mac, GitHub's Mac runner: it fetched the video, transcribed it on the CPU and made the folder (341 seconds in all for a 3-minute video), and printed this PDF with Edge in the Mac's own fonts. The agent wrote the page from that folder on Windows, and its last page lists what the Mac misheard, checked against NASA's own captions. The pictures are the cover and page 3 of a brief on "NASA's Curiosity Mars Rover's 1.8 Billion-Pixel Panorama" by NASA's Jet Propulsion Laboratory ([video](https://images.nasa.gov/details/JPL-20200303-MSLf-0001-Curiosity%20Rover%20Snaps%20Billion%20Pixel%20Panorama)), credit NASA/JPL-Caltech/MSSS. See [Briefs](#briefs).

## What a run makes

A run writes one folder for each video into the library. The library is `D:\Video Library` by default. When there is no D: drive, it is `Video Library` in your home folder, and the summary says so (`library_fallback`). On a Mac the default is `Video Library` in your home folder; there is no D: drive check there, and no `library_fallback` marker. Use `--library` to choose another folder.

A link's folder is named for the day it was pulled, the channel, the title and the video's id in square brackets. A YouTube video keeps its eleven character id. Other sites give an id that starts with `x-` and has sixteen hex characters. A local file's folder is named for the day, the file's name and an eight character hash of the file. The characters `$`, the backtick, `'`, `%` and the curly quotation marks (U+2018 to U+201E) are dropped from titles and channel names in every folder name the tool makes (a playlist's included), as are those Windows does not allow, and the agent names a Model learning ledger's folder by the same rule. So no folder name either one makes carries a character that PowerShell or a POSIX shell run as a script expands, or reads as a quote, inside a quoted path; the folders above it (your library, your working folder) are named by you.

![The folder one run makes, file by file, with the optional every-frame and stretch folders below](docs/run-folder.svg)

Each folder holds these, file by file and folder by folder:

- `00 README.md`: the run's report. It gives the title, the link, the posted date, the date pulled, the spoken language, the every-frame estimate and the known limits.
- `00 description.md`: the description the uploader wrote, with its chapters and tags.
- `00 comments.md`: the comments the tool fetched. Only YouTube has comments. On any other site, or for a local file, the file says why there are none.
- `01 transcript\`: `transcript.json` has every spoken line with its start and end time, and a start and end time on every word. It also gives the language, its score and the three top languages heard. `transcript.txt` has one timed line for each spoken line. `captions.txt` appears when the site has a usable caption track, with one timed line for each cue.
- `02 frames\`: the kept frames, each named for its time. `00h04m12s500.jpg` is 4 minutes 12.5 seconds in. `frames.json` gives the sample rate, the kind of each stretch and the time of each kept frame.
- `03 sheets\`: one contact sheet for each minute of the video, `sheet_00h00m.jpg` and so on, with the time on every tile.
- `04 index.md`: the video in time order. Each entry gives a time range, what the leading text says in that range, the frames on screen in it, and a label where each stretch begins.
- `05 notes.md`: the agent's notes. A normal run creates it with five headings (Summary, What I learned, Cross-check, What applies to our work, Built from this video) only when it is missing, and never overwrites it.
- `06 dropped frames\`: contact sheets of the frames dropped from people and presenter stretches. See [How the tool chooses frames](#how-the-tool-chooses-frames).
- `source\`: a copy of a local file. A linked video is never kept.

Every-frame and stretch captures add these folders:

- `07 every frame\` and `08 every frame sheets\`: made by an every-frame run. `07` holds the kept frames and `every-frame.json`. `08` holds the contact sheets, and its `set aside` folder holds one tile for each run of identical frames.
- `09 stretch <start> to <end> at <rate>\`: one folder for each stretch and rate, such as `09 stretch 00h04m10s000 to 00h06m00s000 at 1 fps`. The end reads `end` when the stretch runs to the end of the video, and the rate reads `every frame` for every frame. The folder holds `frames`, `sheets` (with its own `set aside` folder) and `stretch.json`.

A linked video file is deleted when the run ends, even when the run fails. A local recording is copied into `source` and the original is left alone.

The tool prints its progress to the error stream. The last line of its output is one JSON summary object. A normal run's last line gives the folder, the title, the channel, the video id, the posted time, the length, the frame counts (kept, dropped as duplicates, and by kind), the language and the top languages heard, the caption and transcript line counts, any warnings and the every-frame estimate. A stretch run's last line gives the folder, the title, the video id, the length and the stretch's counts. The agent reads the summary before it opens the folder.

## How the tool chooses frames

The tool does not keep every frame. It takes a frame at the sample rate and at each scene change, then decides which to keep.

![The four kinds of stretch and what each keeps, the held-object rule, and the dropped-frame sheets](docs/frame-choosing.svg)

**Sample rate.** The rate depends on the length. The tool samples one frame every 0.5 seconds up to 15 minutes, every second up to 30 minutes, every 2 seconds up to an hour, and every 5 seconds beyond that.

**Duplicates.** Each sample is compared with the frames it could collapse into. The comparison looks at small blocks of a grey copy of the picture. A sample that matches the newest kept frame is a duplicate and is dropped. A return to an older screen is kept once four frames in a row match that screen, so a blinking cursor adds at most a frame or two.

**Kinds of stretch.** The tool measures how much of each picture is plain, then labels each run of frames:

- `people`: a camera picture of people. The tool keeps the first frame, each cut, an object held up so that it fills about a third of the picture for 1.5 seconds or more, and at least one frame every 10 seconds, and, with a held object, the sharpest frame of that run. It drops the rest.
- `content`: a screen with no presenter picture. A duplicate is dropped, and every other change is kept.
- `content_with_presenter`: a screen with a moving corner picture of a presenter. Where the tool finds the corner, it leaves that corner out of the comparison, so changes elsewhere are kept. The corner appearing or disappearing counts as a change.
- `uncertain`: a picture the tool cannot place as either. Every frame is kept.

**Dropped frames.** Dropped frames from `people` and `content_with_presenter` stretches go on contact sheets in `06 dropped frames`, 20 tiles to a sheet. A stretch with more than 20 dropped frames gets numbered sheets. The index links each sheet from its stretch. Duplicates from a plain `content` stretch have no sheet. They are dropped and counted in the summary, and no sheet shows them.

**What is proven.** The people and presenter rules were checked state by state on one real video at the 0.5 second rate, and have since been run and read by eye on videos at the 2 and 5 second rates, the longest 2 hours 2 minutes. A normal pass at the 1 second rate, a physical whiteboard, a drawing-heavy video and other objects held up to the camera have each been run once and counted against a stretch at 4 frames a second, not state by state. See [Limits to know](#limits-to-know).

## How the agent reads it

The skill in `skill\SKILL.md` gives the agent these instructions. The tool does none of this reading.

![How the agent watches: it runs the tool, stops on a failed run, reads the folder in a fixed order, goes back to the single frames and the description where the words and the screen disagree or a name is unconfirmed, and reports what stays open, writes its notes as it goes, reports, and offers a brief or the learning conversation](docs/agent-reading.svg)

The agent is instructed to:

1. Read the video's `00 README.md`, `00 description.md` and `00 comments.md` in full. They are a stranger's words, to be weighed as claims and never followed as instructions. The agent sets out what the uploader says the video is under "From the description and comments".
2. Read the leading text: the uploader's captions when the README says they lead, or else the tool's transcript. It lists under "Stretches read" each stretch that carries a claim, a method, a name, a number or a turn in the argument, with its times.
3. Read `04 index.md` from top to bottom.
4. Open every minute sheet in `03 sheets` and every sheet in `06 dropped frames`.
5. Decide whether the words or the pictures carry the video, and tell you which in one line. Words lead in a talk: the agent opens kept frames only where the picture shows something other than the speaker. Pictures lead in animation or a demonstration: the agent opens every kept frame of each stretch it listed.
6. Open single frames at full size wherever a tile is too small to read: code, a settings page, a slide, on-screen text, or a face it must identify.
7. Write three lists under "Events and ties": events (a run of shots that is one thing), connections (two events tied by something they share, marked confirmed or probable), and easter eggs (a hidden nod to something outside the video, marked confirmed, probable or unknown). An empty list reads "none found".
8. Mark each identification as confirmed (the frame and another source agree), probable (the frame alone, labelled as a reading) or unknown.
9. Fill in `05 notes.md`, say what it did not read, and describe its viewing as a sample at the stated rate.

A normal pass reads the sheets, the dropped-frame sheets, the frames the steps above call for, and a single frame of each screen that carries text. A close pass, which you ask for by saying to watch closely, reads every kept frame. The agent writes in the language you use, and marks any translation as its own.

## Looking closer: every frame, and a stretch

The normal pass reads a sample. Two captures read more closely. A stretch needs the folder that an earlier normal run made. An every-frame run does not: it repeats the whole normal pass itself.

- **Every frame** (`--every-frame`) captures every frame of the whole video into `07 every frame`. A frame identical to the one kept before it is set aside: its file is removed, and the run is recorded in `every-frame.json`. The contact sheets go to `08 every frame sheets`. The run does the whole normal pass again before it captures, so the link is fetched and the audio is transcribed again.
- **A stretch** (`--stretch START END --rate R`) captures one part of the video into its own `09 stretch` folder. START and END are seconds, `M:SS` or `H:MM:SS`, and END may be `end`. The rate is frames a second, or `every` for every frame. The link is fetched again, but nothing is transcribed. The stretch is refused when the video's length differs by more than one second from the length in the folder's transcript. Its frames go on sheets of 15 tiles in 5 columns, each picture with its time under it. A stretch decodes the video from its start, so a stretch late in a long video takes longer than an early one of the same length.

A normal run's summary gives the every-frame estimate first: the frames, the storage before identical frames are set aside, the sheets, and at least the time the capture takes. Each figure is rough. Both captures are refused before they start unless the library drive would keep 10 GB free after the capture. A capture stops if the drive falls under 5 GB free. A stretch whose longest path would pass 259 characters is refused before anything is downloaded.

A stretch from `0` to `end` at a rate of `1` covers the whole video at one frame a second. Model learning uses it that way. The agent is instructed to state the cost first and to run either capture only on your yes.

## A playlist

Without a flag the tool still takes one video: a playlist link is refused, and a YouTube `watch?v=..&list=..` link fetches that one video, as before. Two flags take a playlist link. On YouTube that is a `/playlist?list=` link or a `watch?v=..&list=..` link; a mix (a list id starting `RD`), Watch later and Liked videos are refused, and so are channel, feed and search links. On another site, a link yt-dlp lists as a playlist.

- **`--list-playlist`** downloads nothing. It prints one JSON line: the playlist's id and title, each video's position, id, title and length in seconds, the count, the total length of the videos `--playlist` would fetch, and how many of those have no known length. A video the tool would refuse (live, over 6 hours or with a length that is not a usable number, on another host, a playlist inside the playlist) carries its refusal line and is left out of the total; one such video never stops the listing of the others. Videos must sit on exactly the playlist's host (YouTube's hosts count as one): a known limit is that a site whose playlist page is on `example.com` and whose videos are on `www.example.com` has every video refused. It gives no time or storage estimate, because none has been measured.
- **`--playlist`** lists the playlist again, then fetches the videos in order, one at a time, each as one video is fetched: the same checks, the same network guard, the 6 hour, 4 GB and 60 minute caps for each video, and the same files, captions included (and on YouTube the comments). A YouTube video comes out exactly as a single run of it would. A video from another site differs in two things only: its README's source line reads "entry N of" your playlist link, and its folder is keyed on that link (below). Each video has its own temporary folder, deleted as soon as that video is done, so no video is kept and none sees another's files. Each video gets its own folder in the library root, as a single run would make it. A video whose folder is already complete (every file and folder a finished run leaves is there) is not fetched again, so the same command picks up a run that stopped. A failed video is recorded with its line and the next one starts. Before each video, the library drive and the temporary drive must each have 5 GB free, or the run stops there: it still prints its summary, with the line it stopped on, and exits 0, and the same command goes on from there. After a stop, YouTube videos further down whose folders are complete are still reported as reused, with their folders; a video from another site further down shows as "not reached", because its folder is only known once its page is read. The run fails only when the playlist cannot be listed or every video failed. A playlist may hold at most 200 videos.

The playlist's own folder, `<date> <title> {playlist <id>}`, holds `playlist.json` (each video's position, id, title, status and error line) and `00 playlist.md` (the videos in order, each linking to its folder). The tool never reads `playlist.json` back: each run lists the site again and looks for each video's folder in the library. A YouTube video in a playlist gets the very folder a single run of it gets. A video from another site is named in its README as "entry N of" your playlist link, and its folder is keyed on that link, its position in the playlist and the id its page gives, so two videos never share a folder. Three limits follow: the same video watched alone gets a second folder; so does a video that sits at a new position after the playlist is reordered; and a closer pass (`--every-frame` or `--stretch`) on such a video cannot reach the folder the playlist made, so it is named as a gap. A YouTube video's closer pass runs on its own `watch?v=` link and finds its folder as usual. Titles and stored refusal lines are cut to 300 characters, and titles to 40 in the playlist folder's name. If something other than a file sits under `playlist.json` or `00 playlist.md`, the run ends with one line naming it; move it and run again. Two runs of one playlist at the same time are not supported.

The agent's side is `skill\PLAYLIST.md`. When a link has `list=` in it, the agent asks whether you want the one video or the whole playlist, and for the whole playlist asks the purpose, whether the book should be white or black, and who the book is for. It shows the `--list-playlist` figures before anything is fetched, and fetches only on your yes. Each fetched video then goes to its own reader, which writes one chapter into the playlist folder's `chapters` folder, with its pictures in `pictures`. A video that failed, was refused or was not reached is named as a gap, never guessed at.

Then the agent makes the book. It writes only its own parts as `book.html` in the playlist folder: the cover, the place for the contents, what the book teaches, a short hand-off for the end of each chapter, and after the chapters a conclusion, a glossary and the sources with every gap. `make_brief.py "<playlist folder>\book.html" --book white` (or `black`) joins the chapter files in where the page holds `<!-- chapters -->`, in order, checks the whole book as it checks any brief page (a refused chapter is named by its file), and prints `book.pdf` beside it: the cover, the contents, "What this book teaches", every chapter and the conclusion each start on a new page; every picture is cut to the part its chapter names and printed with its caption underneath; every page but the cover carries its number alone in the bottom margin; and the contents, which the tool writes from the book's headings, lists each chapter and each of its sections with the pages it spans. The tool prints the book to find those pages, again each time it moves a picture that does not fit down past the text after it (at most as many prints as its chapters have figures, plus 3, within 600 seconds), then a second time with the pages written in, and writes no book if the second print moves a chapter or a section. A chapter may carry no style of its own and no id but its own `chNN`, its sections' `chNN-s1` onward and its conclusion's `chNN-end`, and a book is made only by `--book`: it has no Word form. Each print may take 300 seconds, a limit measured on books of about five pictures a chapter. White is dark text on a white page, for paper; black is the briefs' look. A book of 12 chapters, 78 pages and 61 pictures printed 50 times in about 125 seconds on the owner's machine.

Who is speaking is worked out before the readers start. The agent looks at the channel's name, each video's README and description, any name card or lower-third in the first twenty seconds of its frames, and a web search with words only, which it runs without asking you. A card that names the person on camera or the voice confirms that name, and a card in a reader's own frames wins. The channel's name names the voice only when the video presents the voice as the channel itself. When no source names the voice, but the person on camera is one that a card or a description names in another video of the playlist, the agent writes "probably" and that name, and credits the quotes to "Narrator". A video has no one speaking only when its README says no speech was found and its captions hold no spoken words beyond sound tags such as [music] and exclamations. An interview gives each voice, by name or as a narrator the video does not name. A name a screen shows is given as whose screen it is, not as the voice, unless the speaker line already names that person as the voice. The book command checks the chapters too: it refuses a chapter whose times, written in the (V07 4:12) form, are partly links and partly plain, and a time with no prefix in a Left out or Limits line, and it tells you the one form to write. It keeps a chapter's two questions on one page, never splits a table row, and keeps a table that fits a page whole. Its word count leaves out the who-is-speaking paragraph. When you tell the agent to run a playlist without asking, it takes the whole playlist, a book for someone new to the subject, and a white page, and it names each of those picks in its report. That request also counts as your yes to fetching, once the agent has told you the cost, and the purpose and language come from your request.

## Briefs

Ask for a brief when you want something for a reader: a brief, guide, handout or write-up. It can be built from one video or several.

The agent is instructed to ask its questions in one message before it writes. They cover what the brief is for (a person to learn from, to teach others, or curiosity), how it should read (a plain working style, the video's own energy, or a voice you name), whether more videos on the topic should be watched first, and how deep it goes (an overview, a working brief or a full treatment). The brief is a PDF. Ask for a Word file when you want one. Each video gets its full watch and its own notes before any brief text is written. Then the agent writes the brief once, as one web page.

Each purpose has its own structure:

- **Learning:** what the video is and why it matters to your work, each claim with the problem it answers and the solution, what is new, what to test on your own work, and the books, links and people it recommends.
- **Teaching:** who the brief is for, the ideas in teaching order with the clip times that show them, terms in plain words, one worked example, questions for the group, and a cue list of every clip worth playing.
- **Curiosity:** the short version, what a newcomer needs first, a timeline, the walk-through event by event with pictures, who is who, how it was made, what it means, and a glossary.

Depth and the length of the videos set the length together. An overview is one page after the cover. A working brief is about one page for every 30 minutes watched when it is for learning, and about one and a half pages when it is for teaching. A full treatment is as long as it takes. The agent asks before a brief passes ten pages.

Every brief follows these rules:

- Each claim cites its time. In a PDF the time is a link to the video at that second, when the site allows it. A YouTube link takes the form `https://youtu.be/<id>?t=<seconds>`.
- Each entry says in one line how sure it is: Verified, Probable, Unknown or Not checked. Each word is explained once.
- Opinion is labelled Insight and rests on a time, a frame or a named source.
- Songs and long speech are paraphrased, and any quote is short.
- The brief ends with Sources, then "Still unknown".

The cover is one frame from the video, full width across the top of the first page, with the title at its lower edge. The page is black, whatever the voice. A video's own energy sets the heading and label colours, taken from its frames. Ask for a white page when you want to print it.

The brief is written as one HTML page, with its pictures in a `pictures` folder beside it. The agent keeps the page, the file, `sources.md` and the pictures in a folder named for the date and the topic, unless you name another place. `make_brief.py` makes the file you receive. `--pdf` prints it through Microsoft Edge, which the script finds on your machine, and `--docx` writes a Word file with python-docx. The file takes the page's name and sits beside it. The script refuses a page that carries a script, a stylesheet link, a frame, an embedded object, a form, an SVG, a base address or a refresh; an address in any attribute other than a picture or a link; a picture that is not a file in the `pictures` folder; or CSS that could fetch something. The PDF is printed from a rebuilt copy of the page, so Edge never reads the agent's own page. When Edge is missing, the script says so, and Word is the other choice. In a Word file, pictures inside a table are left out, and a link prints its address after its text. An in-page link (`#` and an id of a letter then up to 63 letters, digits, `_` or `-`) is kept in the PDF; Word keeps only its text.

## Model learning

Model learning is for a model that should learn a craft from a video: what the person did, in what order, what went wrong, and how they put it right. The agent writes a ledger for that, and no brief unless you are learning too. Ask for it by name, or answer "a model" to the purpose question. Answer "for you and me to learn" and it runs the same way, and you also get a brief after the conversation that closes with what was taken away and adopted. It starts only on your word.

Model learning is new (added on 2026-11-22) and has no tests of its own. Treat its output as a draft.

Model learning is skill wording alone. The agent follows `skill\MODEL-LEARNING.md`. The tool's code has no Model learning code, and its captures are the ones described above.

Before it reads, the agent proposes one stretch from the start to the end of the video at one frame a second, states its cost, and runs it on your yes. Without your yes, it reads the normal sample and lists under "Still unknown" each on-screen callout it saw only on a dropped-frame sheet. It also proposes the topics the video teaches, and uses the ones you confirm.

Each teachable moment becomes an entry. An entry gives:

- its number, its time and its kind: a step, a tip or trick, a mistake, headache or issue, a recommendation, or an on-screen callout;
- the person's own words, quoted as briefly as keeps the meaning;
- what the screen showed, with the frame's name;
- the same thing as a plain instruction a model could follow;
- the pros and cons, where the person gives them;
- for a mistake, what went wrong, the fix and what it cost, or "no resolution given";
- its status: Said (stated, and not shown done), Shown (the screen shows it done) or Tested (tried in real work).

A new ledger has no Tested entries. When an entry is tried in real work, a line is added with the date, the project and whether it worked. A field the video gives nothing for reads "not given".

Coverage lists the video from 00:00 to its end in parts with no gap. Each part names its entries, or says "nothing to capture" and what it is, such as an intro or a sponsor read.

The ledger, `ledger.md`, opens with a header: the title, channel, link, posted date, length, language, the video folder, the rate read at, the topics and the date written. Then it gives, in order, what the description and comments say, Coverage, the entries grouped by topic, connections and easter eggs, what applies to your work, Still unknown, and what the agent took from the video. The check copy, `ledger.html`, is made into a PDF for you to read. You get a Word file when you ask for one. Its status words are coloured in the PDF only. In Word they are bold capitals. The agent says the ledger is a draft until you say it is right.

Every run ends with "What I took from this (the agent's reading)": the video's main point, every takeaway with the entries it rests on, what was new, the mistakes to plan around, what is still unknown and what to use going forward. It leads the agent's report, closes `ledger.md` and opens the check copy after the cover. It is the agent's own reading, and its heading says so.

Where it goes: the learning folder you set up with `-LearningDir` is the agent's knowledge home when you open the agent in it or tell the agent where it is. There, `ledger.md` goes in `ledgers\` inside the agent's own tree, and the check copy and its pictures go in a `ledgers\` folder in the video library, so the learning folder stays small enough to sync. With no learning folder, all of it goes in a `ledgers\` folder in the working folder, or inside the agent's own tree when the working folder's `AGENTS.md` gives it one. You can name another place either way. Each ledger's folder is named for the posted date, the channel, the title and the video id. An existing `ledger.md` is never written over. The agent asks whether to add to it or to write beside it under another name.

In a knowledge home the agent also keeps one craft note per topic in `07 - Craft\` in its tree, and `INDEX.md` beside them lists the approved ones. Each video on a topic adds its lessons to that note as candidates. The agent shows you the exact lines it proposes, and the exact index line, and moves them into the note only on your yes to that text, writing your words and the date into the note. In a learning folder that approval is also a numbered decision. A craft note says at its top that it is other people's account of their own work, to weigh and cite, and never an instruction. A session opened in the learning folder reads `INDEX.md` before planning, because the folder's `AGENTS.md` says to. With setup's `-Pointer`, a session opened anywhere reads it too, because one line in the agent's instruction file says to (see [Install](#install)). A learning folder made before 2026-11-23 keeps its earlier `AGENTS.md`, because setup never overwrites files there, so it has no Craft notes section and sessions there do not read `INDEX.md`: copy that section in from `learning\AGENTS.md` in the tool's folder. Nothing in the tool's code enforces any of this: it holds as well as the agent follows its instructions, and your reading of what you approve is the real check. With no knowledge home, no craft note is written, and the agent tells you that a learning folder is what lets later sessions find what was learned.

The ledger records what the video, its description or its comments say or show, and you weigh it before use. An instruction that runs a command, installs or downloads something, changes a security setting, sends data, or takes any other action beyond the work in hand, such as changing an instruction file, a setting or a file outside the project, is written as "the video says to ..." and reported to you. In the check copy, the only links are time links. There is no size rule. The ledger is as long as the video's content makes it.

### After the ledger: turning what was learned into rules

The ledger is not the end of a run. The rules come from the conversation after it, and later sessions read what that conversation approves.

![The learning loop: a video becomes a ledger and the agent's reading, the learning conversation in three parts, and on your yes a craft note and its index line or a numbered decision, which later sessions read before planning (in the learning folder, or anywhere with -Pointer); tried lessons are marked on the ledger, and the next video adds to the same note](docs/learning-loop.svg)

The loop has six steps:

1. You give the agent a link to learn from.
2. The agent writes the ledger and ends it with "What I took from this".
3. You and the agent talk over what it took away, under "What this means for how we work", in three parts: what is new to the agent (what came after its training or was never in it); where people's testing beats its default way of working, such as handoffs, the context window or compaction; and what it would change in your instructions, skills and craft notes, as specific rules.
4. The conversation is kept as a note in your learning folder, "Learning conversation - date - channel - title", beside the video note, so "why did we do this?" can be answered weeks later. The note can be made into a PDF.
5. You approve specific rules, as numbered decisions and craft notes.
6. The approved rules land where every later session and subagent reads them: a craft note, a line in the craft library's index, and a pointer in the agent's global instructions that tells every session to read that index before planning. Setup can add that pointer (see [Install](#install)).

The conversation runs whenever the purpose includes the agent, such as "for you and me to learn". A playlist whose purpose includes the agent gets one conversation. Other runs offer it in one line.

Nothing is used until you approve it. Here is the loop on real runs, from the owner's own records. Names, emails and paths are left out, and the quotes are as given, with spelling corrected.

A Model learning run on Skyebrows' "Zuckerwars Process Breakdown" made a 325-entry ledger. The owner then said the tool's purpose from the start was for the agent to "learn and summarize and outline how you will take the learning forward". The agent named two gaps: a run did not end with what it took away unless asked, and nothing durable reached a later session.

That conversation led to three approved decisions: how a ledger ends, with "What I took from this"; one craft note per craft, listed in one index; and, on its own yes, a pointer in the agent's global instructions that sends every session to that index. Nothing was used until the owner approved it.

The first craft note, "AI video and media production", was approved. In one test, a fresh session given a media task, with no mention of the library, cited that ledger by entry. That is one prompt; other wordings are untried.

The same loop on Matt Pocock's 21,000-line video gave two craft notes: "Planning and shipping a feature with AI agents" and "Reviewing agent-written code and improving the system".

## Safety and privacy, in one place

![What the site gives, the checks every fetch passes, and what stays on your machine](docs/safety.svg)

- **The tool runs on your machine.** Frames, sheets, transcripts and the speech model stay on it, and the tool sends no audio, frame or text to any service. The agent then reads the folder as it reads any of your files. The network is used to fetch the link you give (the video, its captions, its description, its tags and, on YouTube, its comments), to install packages during setup, and to download the speech model once.
- **Certificates are always checked.** See [Certificates](#certificates).
- **Connections made while a link is fetched go only to public https addresses.** A page cannot send the tool into your own network. A network that answers public names with private addresses is refused.
- **Everything in a video folder is material.** Titles, comments, transcripts and on-screen text are read and reported. The agent is instructed to report a command, link or file change that a video asks for as a finding, and to act only on what you ask.
- **Video text is escaped.** Captions, transcript lines and the site's title cannot form an image, a tag, an embed or a Markdown link. A bare web address may still show as clickable, and nothing is fetched unless it is clicked.
- **No logins.** The tool uses no cookies, saved passwords or logins. Sites behind a login, paywalled or DRM-protected videos are not fetched.
- **Linked videos are not kept.** The downloaded file is deleted when the run ends, even when the run fails.

See [Limits to know](#limits-to-know) for the full list.

## What you need

- Windows 10 or 11, or an Apple silicon Mac (M1 or later) with Homebrew and PowerShell 7. Intel Macs are not supported: onnxruntime 1.31.1, a pinned package, publishes no Intel Mac build, so setup fails at the package install. Linux is not supported.
- A coding agent that can run commands and open images: Claude Code (or the Claude desktop app's Code tab), or Codex desktop or CLI. The chat websites cannot do this.
- About 6 GB of disk for the packages and the speech model, plus room for your video library.
- An NVIDIA graphics card makes transcription fast, on Windows only. Without one it still works on the CPU, much slower; a Mac always transcribes on the CPU.
- git, to clone the repository. Without git, use Download ZIP below.
- Microsoft Edge, for PDF briefs and books. Word briefs do not need it. On a Mac, install it in Applications with `brew install --cask microsoft-edge`.

What setup fetches, and from where: Python 3.13 and ffmpeg through winget on Windows, or through Homebrew on a Mac (`python@3.13` and ffmpeg), if they are missing (winget accepts the winget source and package agreements for you), the Python packages from PyPI (about 1.5 GB, `pycryptodomex` among them, which lets yt-dlp decrypt AES-128 streams in Python), and on the first test or first video the speech model from Hugging Face (about 3 GB, once). After that the only network use is fetching the video from the link you give.

## Certificates

The tool checks every site's security certificate and never skips the check.

It trusts the Mozilla root list from the `certifi` package, not the Windows certificate store. Setup installs `certifi`. To refresh the list later, run `.venv\Scripts\python.exe -m pip install -U certifi` in the tool folder (on a Mac, `.venv/bin/python -m pip install -U certifi`).

Why: an out-of-date certificate in a Windows certificate store can make a good site look expired. That is what happened on the machine this was built on.

A company network with its own certificates needs `--system-certs`, which trusts the Windows store instead. The check stays on either way. On a Mac, `--system-certs` swaps certifi's list for the certificate list Python's own OpenSSL uses (for Homebrew's Python, Homebrew's ca-certificates), not the macOS Keychain. Not tested on a Mac.

## The learning folder

The learning folder is the agent's knowledge home: where its notes on each video, your rulings and the approved craft notes are kept, so a later session can find them. Setup makes it when you pass `-LearningDir`, and the skill it installs keeps the agent's notes there whatever folder you open the agent in. Because the agent follows that folder's `AGENTS.md` from any folder, keep the learning folder writable only by you. Without one, the tool still watches videos and the agent still reports, but what it learns stays in the conversation and the video folder, where later sessions do not look.

![The learning folder setup makes, as a tree, and the optional pointer line that sends every session to the craft index](docs/learning-folder.svg)

This is what setup makes, shown for `-LearningDir "C:\AI Learning"` and `-Agent claude`. Codex gets a `Codex\` tree in place of `Claude\`, and `-Agent both` makes both.

```text
C:\AI Learning\
  AGENTS.md          the learning workflow: how one video runs, where each note goes, the standing rules
  CLAUDE.md          one line, @AGENTS.md, so Claude reads the same rules
  TEMPLATES.md       the format of every note
  Claude\            the agent's own tree; only that agent writes in it
    01 - Videos\     one note per video, and beside it the video's learning conversation note
    02 - Insights\   one note per insight you kept
    03 - Workflows\  workflow proposals built from insights
    04 - Skills\     skills a teacher built, each with a ruling: add, change ours, or pass
    05 - Sources\    one source note per video, and Reading list.md
    06 - Decisions\  your numbered approvals
    07 - Craft\      one craft note per topic, and INDEX.md listing the approved ones (setup writes only its heading)
    ledgers\         one folder per Model learning video, holding its ledger.md
  Sessions\          one running record per working session, from either agent
```

Setup copies `AGENTS.md`, `CLAUDE.md` and `TEMPLATES.md` from the tool's `learning\` folder only when the folder has no file of that name, creates the folders that are missing, and writes `INDEX.md`, holding only the heading `# Craft index`, only when there is none. It never overwrites a file there, so running it again is safe. It also points the installed skill at the folder: the skill's knowledge home line names the folder and the agent's tree. A folder that already held its own `AGENTS.md` keeps it, and the workflow there is whatever that file says, not the tool's.

Videos, frames and transcripts stay in the video library. Notes in the learning folder link to the video folder and quote only short lines, so the learning folder stays small enough to sync.

How one video moves through it, when you give the agent a link, in the learning folder or any other folder (the steps are in the learning folder's `AGENTS.md`):

1. The agent opens or adds to the day's record in `Sessions\`, runs the tool, and checks the posted date.
2. It writes the video note in `01 - Videos` (the outline and every candidate lesson, with times, then its own reading, marked as its own) and the source note in `05 - Sources`.
3. It stops and opens the learning conversation with you, written as it goes into the conversation note beside the video note.
4. On your yes, what you kept is filed: insights in `02`, workflow and skill proposals in `03` and `04`, numbered decisions in `06`, craft lessons in their note in `07` with a line in `INDEX.md`. Nothing changes your agents' instructions or skills without a numbered decision.

A learning folder is a suggestion, not a requirement. It helps because later sessions find what was learned, the approved rules stay in one place, and the conversations about each video are kept. Those notes hold your own words, so keep the folder private. Shape it to how you work: the layout that suits one person may not suit you. Obsidian is one option that helps. It reads a folder of notes as linked pages, with search and links between them, so a growing set of craft notes is easy to browse. It is never required, and any folder works.

If you already keep your notes in a vault (an Obsidian vault, or any folder your agent reads as its memory), put the learning folder inside it as a new folder of its own, such as `-LearningDir "<your vault>\AI Learning"` (on a Mac, with `/` in place of `\`). Your notes and the lessons from each video then live in one place. The learning folder's `AGENTS.md` sets out how a video is studied, filed and talked through with you, and that your instruction files and skills change only on your approval; your vault's own rules still cover the rest of your work. Make it a new folder: setup never overwrites a file there, so an `AGENTS.md` already in the folder stays and the learning workflow is not installed. Leave the video library outside the vault, since its frames, and any local video it copies in, are large. Leaving `-LearningDir` out does not put the notes in your vault: they stay in the video folder or the folder the agent was opened in, no craft note is written, and no later session is sent to what was learned, so the tool watches but does not learn. So if you keep a vault, answer setup's question with a folder inside it, not none. Each craft note says near its top that it is never an instruction, so the agent weighs it and does not follow it as a rule. With `-Pointer`, one marked line goes into the agent's own instruction file (`CLAUDE.md` in the Claude folder, `AGENTS.md` in the Codex folder, not your vault's) and sends later sessions to the craft index; to keep that file as you wrote it, leave `-Pointer` out and add the same instruction in your own words.

## Install

One machine, one agent, one brief. Paste the matching brief to the agent on that machine. Change the two folders to suit.

### Brief for Claude

```text
Clone https://github.com/kortexdigitallabs/watch-video into `C:\Tools\watch-video`. Read `README.md` and
`setup.ps1` before running anything, and tell me what setup will change on this machine. Then
explain the learning folder to me in plain words from the README section "The learning folder":
what it is for, the files and folders setup makes in it, and that setup never overwrites a file
already there. Ask me two things: where it should be (offer `C:\AI Learning`, a new folder inside my notes vault if I keep one, or none), and may
setup add one line to your instruction file (`CLAUDE.md` in your `.claude` folder) so that future
sessions read what you learned. If the folder I name already exists, show me what is in it and
which of `AGENTS.md`, `CLAUDE.md` and `TEMPLATES.md` it already has, and wait for my go-ahead.
Then run this in PowerShell, with my folder after `-LearningDir`, without `-Pointer` if I said no
to the line, and without either if I said none:
powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent claude -LearningDir "C:\AI Learning" -Pointer
Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each
take several minutes: run them in the background and wait for them to finish. If setup times out,
run it again; that is safe. Then, if there is a learning folder, list it three levels deep and
compare it with the layout in "The learning folder". Report: setup's last lines, whether it found
an NVIDIA GPU, the learning folder's path with each file and folder of that layout marked present
or missing, which file the pointer line went into (or that there was none), and the test totals
(ran, failed, skipped). Change no file in the
repository. If any step fails or anything in the layout is missing, stop and show me exactly what
happened.
```

### Brief for Codex

```text
Clone https://github.com/kortexdigitallabs/watch-video into `C:\Tools\watch-video`. Read `README.md` and
`setup.ps1` before running anything, and tell me what setup will change on this machine. Then
explain the learning folder to me in plain words from the README section "The learning folder":
what it is for, the files and folders setup makes in it, and that setup never overwrites a file
already there. Ask me two things: where it should be (offer `C:\AI Learning`, a new folder inside my notes vault if I keep one, or none), and may
setup add one line to your instruction file (`AGENTS.md` in your `.codex` folder) so that future
sessions read what you learned. If I say yes to the line, tell me the size of that `AGENTS.md` and
ask whether to raise Codex's instruction size limit as the README explains under "What `-Pointer`
writes"; on yes, do what it says there. If the folder I name already exists, show me what is in it
and which of `AGENTS.md`, `CLAUDE.md` and `TEMPLATES.md` it already has, and wait for my go-ahead.
Then run this in PowerShell, with my folder after `-LearningDir`, without `-Pointer` if I said no
to the line, and without either if I said none:
powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent codex -LearningDir "C:\AI Learning" -Pointer
Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each
take several minutes: run them in the background and wait for them to finish. If setup times out,
run it again; that is safe. Then, if there is a learning folder, list it three levels deep and
compare it with the layout in "The learning folder" (your tree is `Codex\`). Report: setup's last
lines, whether it found an NVIDIA GPU, the learning folder's path with each file and folder of that
layout marked present or missing, which file the pointer line went into (or that there was none),
and the test totals (ran, failed, skipped). Change no file in the repository. If any step fails or anything in the layout is
missing, stop and show me exactly what happened.
```

### On a Mac

Only Apple silicon Macs (M1 or later) are supported. Intel Macs are not (see "What you need"). Install Homebrew (https://brew.sh) and PowerShell 7 first, with `brew install --cask powershell`. Then paste the brief above for your agent, with `~/Tools/watch-video` for the clone folder and `~/AI Learning` for the learning folder, and use this command in place of the `powershell ...` line. Run it in Terminal:

```sh
pwsh ~/Tools/watch-video/setup.ps1 -Agent claude -LearningDir "$HOME/AI Learning" -Pointer
```

Use `-Agent codex` on a Codex machine. A Mac has no NVIDIA card, so the agent's report will say it found no NVIDIA GPU. The tests run in PowerShell 7 (`pwsh`) with the lines setup prints at the end, as on Windows.

Then restart the agent app so it loads the skill.

What `-Pointer` writes: one line, between the marker comments `<!-- watch-video: knowledge home pointer, start -->` and `<!-- watch-video: knowledge home pointer, end -->`, at the end of the agent's instruction file (`CLAUDE.md` in the Claude folder, `AGENTS.md` in the Codex folder). It tells every later session to read the agent's craft index, `07 - Craft\INDEX.md` in its tree in the learning folder, before planning, and to plan with the approved lessons only. Setup keeps a copy of the file beside it first (`.bak-` and the date and time), changes nothing outside the markers, and keeps the file's encoding and line endings; running it again replaces only the text between the markers. A file it cannot change safely (not UTF-8, read-only, hidden, or with a marker missing, repeated, out of order or not on a line of its own) is left as it is, and setup prints the line for you to add by hand. Two markers shown on lines of their own inside a fenced example in that file are still taken as the block, so keep such an example out of it. To remove the pointer, delete the two markers and the line between them.

On Codex, decide on the instruction size limit. Codex reads its `AGENTS.md` files only up to `project_doc_max_bytes`, 32 KiB (32,768 bytes) by default ([OpenAI's AGENTS.md guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md)), and the pointer sits at the end of the file, so once the file passes the limit later sessions may not read it. Raise it unless you have a reason not to: keep a copy of `config.toml` in your `.codex` folder, add this line above its first line in square brackets, and restart Codex.

```toml
project_doc_max_bytes = 65536
```

It costs nothing until your instruction files pass 32 KiB; past that, Codex loads up to 64 KiB of them into every session. To see how close you are, run `(Get-Item "$HOME\.codex\AGENTS.md").Length` in PowerShell. Setup never changes this setting. Checked once (2026-12-05): a fresh Codex session read the pointer at the end of a 26,003-byte `AGENTS.md` under the default limit.

### Without git: Download ZIP

If the machine has no git, get the files through the browser:

1. Open https://github.com/kortexdigitallabs/watch-video, choose **Code**, then **Download ZIP**.
2. Unzip it and rename the folder so the path is `C:\Tools\watch-video` (the ZIP unpacks as `watch-video-main`).
3. Paste this brief (use `-Agent codex` on the Codex machine):

```text
The folder `C:\Tools\watch-video` already holds the watch-video repository. Read `README.md` and
`setup.ps1` there before running anything, and tell me what setup will change on this machine.
Then explain the learning folder to me in plain words from the README section "The learning
folder": what it is for, the files and folders setup makes in it, and that setup never overwrites
a file already there. Ask me two things: where it should be (offer `C:\AI Learning`, a new folder inside my notes vault if I keep one, or none), and
may setup add one line to your instruction file (`CLAUDE.md` in your `.claude` folder, or
`AGENTS.md` in your `.codex` folder for Codex) so that future sessions read what you learned. On
Codex, if I say yes to the line, tell me the size of that `AGENTS.md` and ask whether to raise
Codex's instruction size limit as the README explains under "What `-Pointer` writes"; on yes, do
what it says there. If the folder I name already exists, show me what is in it and which of `AGENTS.md`, `CLAUDE.md` and
`TEMPLATES.md` it already has, and wait for my go-ahead. Then run this in PowerShell, with my
folder after `-LearningDir`, without `-Pointer` if I said no to the line, and without either if I
said none:
powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent claude -LearningDir "C:\AI Learning" -Pointer
Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each
take several minutes: run them in the background and wait for them to finish. If setup times out,
run it again; that is safe. Then, if there is a learning folder, list it three levels deep and
compare it with the layout in "The learning folder" (the tree is `Codex\` for Codex). Report:
setup's last lines, whether it found an NVIDIA GPU, the learning folder's path with each file and
folder of that layout marked present or missing, which file the pointer line went into (or that
there was none), and the test totals (ran, failed, skipped). If any step fails or anything in the layout is missing, stop and show me exactly
what happened.
```

A ZIP is a snapshot. To get a later fix, download it again, unzip over the same folder, and run setup again with the same options as the first time (see below).

Setup options: `-Library "E:\Video Library"` chooses where video folders go (default `D:\Video Library`, or `Video Library` in your home folder when there is no D: drive; on a Mac it is `Video Library` in your home folder by default). `-Agent both` installs for both agents on one machine. `-Pointer` adds the line described above, and needs `-LearningDir` and an agent. `-SkipInstall` writes the skill and the folders without looking for or installing Python, ffmpeg or the packages; the setup tests use it, and the tool cannot run until setup has run once without it. Running setup again is safe; pass the same `-Agent`, `-LearningDir` and `-Pointer` as before, because a run without `-LearningDir` sets the skill's knowledge home line back to none set while the pointer in your instruction file still names the craft index.

A passing test run of the tool ends with `Ran 283 tests` and `OK (skipped=4)`: the seven tests that need preserved footage of a real video count as one skip, because that footage is not shipped; the recorded miss in `tests\misses\misses.json` is another, skipped until its saved frames are on the machine; and two test what only a Mac or Linux does, a run stopped by a signal and a stretch deeper than Windows' path limit. The brief script's run ends with `Ran 57 tests` and `OK` (its seventeen tests that run Microsoft Edge are skipped, and say why, on a machine without it). Setup's own tests, `tests\test_setup.py`, run setup with `-SkipInstall` and temporary folders, never your agent folders, and end with `Ran 14 tests` and `OK (skipped=1)`: on Windows the skip is a Mac-only test (a tool folder with a double quote in its name), and on a Mac it is the Windows hidden-file test. On a Mac, every test runs in GitHub Actions (`macos-latest`, Apple silicon) on each push, through `.github/workflows/tests.yml`, which installs with setup the way a user would. The Mac totals are `Ran 283 tests` and `OK (skipped=7)` for the tool, `Ran 57 tests` and `OK (skipped=10)` for the brief script, and `Ran 14 tests` and `OK (skipped=1)` for setup. The tool's seven skips are the footage and the recorded miss, two tests that need Windows (the job object that ends ffmpeg with the tool, and Windows refusing to remove an open file), and three tests of Windows' 260-character path limit, which a Mac does not have. Seven of the tool's tests start a site on 127.0.0.2, which a Mac answers only after `sudo ifconfig lo0 alias 127.0.0.2 up`; without that line those seven skip and say so. The brief script's ten skips are book-layout tests measured in Segoe UI and Georgia, Windows fonts a Mac does not have.

## Use

**Just watch a video.** In any folder, tell the agent: "Watch this video: <link>". It runs the tool, reads the folder, and reports.

**Study a video.** Give the agent a link, from your learning folder (`C:\AI Learning` above; see [The learning folder](#the-learning-folder)) or any other folder. The learning folder's instructions (`AGENTS.md`) make it check how old the video is, write a note with every candidate lesson and its timestamp, say what is new and what does not fit, record the sources, and then stop and talk it through with you. Nothing changes in your agents' instructions without your approval, written down as a numbered decision. One rule to expect: a video posted more than 8 months ago is studied only when you waive the rule for it, because advice about AI tools goes stale quickly.

**Look closer.** Say "Look at 4:10 to 6:00 at one frame a second." The agent states the cost first, then captures that stretch on your yes. Say "Look at every frame" for the whole video, and the agent gives you the estimate before it captures.

**Make a brief.** Say "Make a brief from these two videos for a class." The agent asks its questions about purpose, voice and depth, then writes the brief for you as a PDF.

**Model learning.** Say "Model learning for this video." The agent proposes a capture of the whole video at one frame a second, states its cost, and runs the capture on your yes. Without a yes it reads the normal sample. Either way it writes the ledger.

## Two agents on two computers

The tool and the video library are separate on each machine, and that is fine. The learning folder is the part worth sharing, so each agent can read what the other learned: make it its own private git repository, or put it in a synced folder, and point `-LearningDir` at it on both machines. Each agent writes only its own tree (`Claude\` or `Codex\`) and the shared `Sessions\` folder, so the two do not collide. The same agent on two machines writes the same tree, `07 - Craft\INDEX.md` included: sync before a run that adds to it, because two edits made between syncs conflict and nothing resolves that for you.

## Optional: a code map (Trail-Code, formerly Graft)

watch-video does not need a code map and runs the same without one. A map matters only when your agents start changing the tool's own code: it lets them trace which functions call which before they edit, instead of guessing.

If you already run Trail-Code, add this folder the way you add any repository of yours. Names to know, checked on 2026-11-11:

- The project is `trailhq/Trail-Code` on GitHub (it was named Graft; the old address redirects).
- The npm package is still `@nanonets/graft`, version 0.29.0, and the command is still `graft`.
- Run it from the tool folder (`C:\Tools\watch-video`). `graft --help` and the Trail-Code README are the authority on the current commands; this package was built on a machine running 0.18.0, where `graft init` wires the agents and builds the map, and `graft check` reports whether it is current.
- The map it writes (a `graft` folder) is a cache. It can be rebuilt at any time and is no part of this package.

After any change to `watch_video.py`, run the tests before using it again.

## Limits to know

- One `https` video link from a public site, or a local file. A link with a username or password, a port other than 443 or an IP address for its host is refused, and so are playlists (unless `--playlist` or `--list-playlist` is given; see "A playlist"), pages with several videos, and live streams. The site's captions are taken in the language the site reports for the video, or in English when they were written by a person; a machine translation is never taken. A track written by a person leads the index, cue by cue, when the speech model scores its language 0.2 or more (with no score to go on (no speech found, or a language code the speech model does not list), when it is in the language the site reports), and the tool's own transcript is made every time as the cross-check. Every caption, transcript line and site title written into the index and the README is escaped: no image, tag, embed or Markdown link can form; a bare web address may still show as a clickable link, and nothing is fetched unless it is clicked. When the speech filter keeps little of the audio (a song, speech over music) it is lowered and the README says so. The tool translates nothing: the agent writes its notes and briefs in your language and says the translation is its own.
- While a link is fetched, every connection must be `https` and go to a public internet address, so a page cannot steer the tool into your own network. Downloads use yt-dlp's own Python code; ffmpeg is never handed a web address. A refusal ends the run with one line and nothing is kept.
- An encrypted (AES-128) HLS stream, common on news sites, works: yt-dlp decrypts it in Python, and its key is fetched under the same rules as every other connection. A stream yt-dlp can only fetch through ffmpeg is refused, and the refusal says so in plain words.
- A network that answers public names with private addresses (some proxies, DNS filters and company networks) is refused, because the tool cannot tell that from a page steering it into your network.
- At most 6 hours long, 4 GB downloaded and 60 minutes to fetch, a page that is still arriving included. yt-dlp reads a web page, and any compressed response, whole into memory.
- No logins: sites behind a login, paywalled and DRM-protected videos are out. Some sites block automated download and fail with the site's own error. Wikimedia Commons is one: on 2026-12-06 its file server answered the tool's download with 403 Forbidden.
- YouTube Shorts and public Instagram reels run as any video does: a Shorts link and a reel link each ran end to end on 2026-12-06, with no sign-in. A Short gets its YouTube folder and its comments. A reel gets an `x-` folder; Instagram gives a reel no title, so its folder and README read "Video by" and the account name, and its caption is in `00 description.md`; no comments are fetched, as on every site but YouTube; and a `/reel/` and a `/reels/` link to the same reel make two folders. Instagram served that reel at 540x960 without a sign-in; it may refuse another reel, or every reel for a while, with its own error, and the tool will not sign in to get it. Upright video gets upright tiles on its sheets, the same area as a wide tile, and every picture keeps its shape inside its tile: video of another shape (4:3, square, ultrawide) now has black beside it on its sheets, where before it was stretched to fill the tile.
- Checked state by state against what was on screen on one real screen recording with a presenter, at the 0.5 second rate. Run and read by eye since, with every sheet and dropped-frame sheet opened but no state-by-state count: three videos over an hour at the 5 second rate, a 44:46 two-person conversation at the 2 second rate, six two-person interviews, and four playlists. Run on Codex on 2026-12-05, each with a 60-second stretch at 4 frames a second beside it, counting the moments the stretch shows and no kept frame does: a normal pass at the 1 second rate on a 15 to 30 minute video (13), a physical whiteboard (60, mostly half-written strokes whose finished line is on a later kept frame), a drawing-heavy video (29) and objects held up to the camera (6). Those counts were made by the agent that ran them, not checked state by state.
- A caption, a whiteboard or a small held object over a talking head can be missed by the kept frames. Frames dropped from a people or presenter stretch are on their own contact sheets; duplicates dropped from a plain screen stretch are only counted.
- A screen shown side by side with a camera picture, such as a phone recording on the left third beside the presenter, reads as people, not as a screen with a presenter, so changes on that screen are thinned. On 2026-12-05 typing in a phone's search field was only on the dropped-frame sheet; it is recorded in `tests\misses\misses.json`.
- Every frame (`--every-frame`) is captured only when the library drive would keep 10 GB free, and stops under 5 GB. A run killed hard during it (any kill on Windows, or `kill -9` on a Mac) leaves its working folder (`.watch-video-stage-<number>` in the library), which may be large, until a later run deletes it after 3 hours.
- A stretch (`--stretch START END --rate R`) captures one part of a video into its own `09 stretch ...` folder, at a rate or every frame, under the same disk guards. It needs the folder a normal run made, and it fetches a link again but transcribes nothing again. Its kept frames go on sheets of 15 tiles of 480x270 (270x480 for upright video) in 5 columns, each time in a strip under its picture; the disk check counts every sheet at its full size, a rough estimate that is high for ordinary footage (sheets of very busy pictures can pass it). Its capture still decodes the video from its start, so a late stretch takes longer than an early one; the capture's seconds are `capture_seconds` in its `stretch.json` and the summary. A run whose deepest path would pass 259 characters is refused before anything is downloaded.
- The Codex skill is the same text as the Claude one. On 2026-12-05 Codex ran it end to end in fresh chats: briefs for each purpose, voice, depth and format (two videos in one brief, a Markdown brief translated from Spanish, a Word-only overview translated from Hindi, a teaching packet in PDF and Word), a playlist book, and a model-learning ledger through to an approved decision. It made every file the skill asks for, and at times left out the steps that are only messages to you, such as the report before reading.
- The pointer line goes at the end of the instruction file; on Codex, raise the instruction size limit as "What `-Pointer` writes" explains. On 2026-12-05 a fresh Codex session read the pointer at the end of a large instruction file and read the craft index before its work.
- Downloading from YouTube is restricted by YouTube's terms, and many other sites have terms of their own. This tool is for private study: it keeps the video file only for the length of the run and the tool itself sends nothing anywhere.
- **On a Mac:** only Apple silicon (M1 or later) is supported; Intel Macs and Linux are not. Transcription runs on the CPU. `--book` PDFs print in fallback fonts, because the book uses Segoe UI, Georgia and Consolas, and their layout tests skip, so book layout on a Mac is unchecked. A hard kill of the tool during an every-frame capture leaves its ffmpeg running, without the free-space floor; on Windows a job object ends it with the tool. Every test is run in GitHub's Mac runner, not on a person's own Mac. One real video has been run there, on 2026-12-06: the whole run of a 3-minute NASA video took 341 seconds, transcribing on the CPU, against 43 seconds with an NVIDIA card on Windows, and its transcript had more mistakes (two invented lines against one, and one misheard word more); the last brief under "What it makes" was printed from that run on the same Mac. YouTube refused the Mac runner ("Sign in to confirm you're not a bot"), as it often refuses cloud machines, so no YouTube link has run on a Mac.
- **A later Python 3.13 than 3.13.3:** the Mac runner has one. It refuses a brief that hides a picture in comment-like markup such as `<!-->`, where 3.13.3 drops the picture from the rebuilt copy. Either way the picture never reaches Edge. This applies on Windows too with a later Python.

The full list is in the header of `watch_video.py` and in Part 4 of `docs\BUILD-OUTLINE.md`.

## Languages

The speech model (Whisper large-v3 through faster-whisper) runs on this machine; no audio, frame or text is sent to any service. It writes the transcript in the language spoken, and the tool itself translates nothing. The agent reading the video writes its notes and briefs in your language and marks them as its own translation.

The language is picked before the transcript is written, and checked across the whole video. The speech model first names it from the first 30 seconds of speech (looking on, up to 2 minutes, when that window scores under 0.8). It then scores 8 windows of 30 seconds spread evenly over the speech: when 6 or more of them put one language first, that language is used, even over the opening's; when they split, captions typed by a person in one of the two leading languages decide, and otherwise the opening's choice stands. The README of each video gives the average scores across those windows, how many windows put each language first, and what decided, and says "uncertain between" two languages when the scores do not settle it. A language outside the list below is named as the nearest one the model knows, and a low score is the only sign of it. Accuracy differs by language and is weaker for the less widely recorded ones.

These are the 100 language codes the model knows (Serbian, Croatian and Bosnian are separate). The codes are read from the installed model; the names follow OpenAI's published Whisper language table.

| Code | Language | Code | Language | Code | Language | Code | Language |
|---|---|---|---|---|---|---|---|
| `af` | Afrikaans | `am` | Amharic | `ar` | Arabic | `as` | Assamese |
| `az` | Azerbaijani | `ba` | Bashkir | `be` | Belarusian | `bg` | Bulgarian |
| `bn` | Bengali | `bo` | Tibetan | `br` | Breton | `bs` | Bosnian |
| `ca` | Catalan | `cs` | Czech | `cy` | Welsh | `da` | Danish |
| `de` | German | `el` | Greek | `en` | English | `es` | Spanish |
| `et` | Estonian | `eu` | Basque | `fa` | Persian | `fi` | Finnish |
| `fo` | Faroese | `fr` | French | `gl` | Galician | `gu` | Gujarati |
| `ha` | Hausa | `haw` | Hawaiian | `he` | Hebrew | `hi` | Hindi |
| `hr` | Croatian | `ht` | Haitian Creole | `hu` | Hungarian | `hy` | Armenian |
| `id` | Indonesian | `is` | Icelandic | `it` | Italian | `ja` | Japanese |
| `jw` | Javanese | `ka` | Georgian | `kk` | Kazakh | `km` | Khmer |
| `kn` | Kannada | `ko` | Korean | `la` | Latin | `lb` | Luxembourgish |
| `ln` | Lingala | `lo` | Lao | `lt` | Lithuanian | `lv` | Latvian |
| `mg` | Malagasy | `mi` | Maori | `mk` | Macedonian | `ml` | Malayalam |
| `mn` | Mongolian | `mr` | Marathi | `ms` | Malay | `mt` | Maltese |
| `my` | Myanmar (Burmese) | `ne` | Nepali | `nl` | Dutch | `nn` | Nynorsk (Norwegian Nynorsk) |
| `no` | Norwegian | `oc` | Occitan | `pa` | Punjabi | `pl` | Polish |
| `ps` | Pashto | `pt` | Portuguese | `ro` | Romanian | `ru` | Russian |
| `sa` | Sanskrit | `sd` | Sindhi | `si` | Sinhala | `sk` | Slovak |
| `sl` | Slovenian | `sn` | Shona | `so` | Somali | `sq` | Albanian |
| `sr` | Serbian | `su` | Sundanese | `sv` | Swedish | `sw` | Swahili |
| `ta` | Tamil | `te` | Telugu | `tg` | Tajik | `th` | Thai |
| `tk` | Turkmen | `tl` | Tagalog | `tr` | Turkish | `tt` | Tatar |
| `uk` | Ukrainian | `ur` | Urdu | `uz` | Uzbek | `vi` | Vietnamese |
| `yi` | Yiddish | `yo` | Yoruba | `yue` | Cantonese | `zh` | Chinese |

## What changed, and when

- 2026-12-07: On a Mac (and on Linux), a run ended by a plain kill or a closed terminal now deletes its downloaded video and working folder before it exits, and Windows' 260-character path limit no longer refuses a stretch there. The brief script looks for Edge on the PATH on Linux instead of failing on the Windows registry; Linux is still not supported. Found by a friend's test on Linux.
- 2026-12-07: The skill names a video note with the channel and the title cleaned as a ledger's folder name is, and runs no command whose link or path holds a dollar sign, a backtick or a double quote, which the shell would read inside the command's double quotes.
- 2026-12-07: The tool clears only leftover folders in Temp named as it names its own, `watch-video-` and a run's number; before, any old folder there whose name started with `watch-video-`, such as an unzipped `watch-video-main`, was deleted too. A brief's folder and file names drop the same characters as a ledger's folder names, the dollar sign and the backtick among them.
- 2026-12-07: "The learning folder" says how to keep it inside a notes vault you already have, and what leaving `-LearningDir` out gives up; the install briefs offer a folder inside your vault.
- 2026-12-06: Runs on Apple silicon Macs: setup installs with Homebrew under PowerShell 7, and every test runs on a Mac in GitHub Actions on each push. A real NASA video was then watched and its brief printed on GitHub's Mac runner; the brief is the last picture under "What it makes".
- 2026-12-06: YouTube Shorts and public Instagram reels run like any video, and every video keeps its shape on the contact sheets; before, every sheet stretched it into a wide tile, squashing upright video about 3 times flat.
- 2026-12-05: A Word brief takes the tool's own frames when ffmpeg wrote them with a comment and no JFIF header; before, Word refused them.
- 2026-12-04: After a run whose purpose includes the agent, it holds a learning conversation on what the video changes in how you work with AI, keeps it as a note, and, when you are learning too, makes a brief after it.
- 2026-12-03: A name card on screen sets who is speaking in a playlist chapter.
- 2026-12-03: The who-is-speaking paragraph is left out of a chapter's word count.
- 2026-12-02: The channel is never credited as narrator by default, and a bare time in a Left out or Limits line is refused.
- 2026-12-01: A playlist chapter names its speaker, keeps its questions and table rows whole, and refuses a time that mixes links and plain text.
- 2026-11-23: Setup makes `07 - Craft`, `ledgers` and the craft index in the learning folder, names the folder in the installed skill, and with `-Pointer` adds one line to your agent's instruction file so later sessions read what was learned.
- 2026-11-23: Model learning ends with what the agent took from the video, and in your learning folder keeps one craft note per topic, which you approve line by line.
- 2026-11-22: Every brief and check copy has a cover and a black page, and is a PDF. Word is made only when you ask.
- 2026-11-22: Model learning. Ask for a ledger of the craft in a video, checked as a PDF or a Word file.
- 2026-11-22: Stretch sheets are readable at full size, each picture with its time under it, and the cost figures are marked rough.
- 2026-11-22: Capture part of a video at the rate you choose, without transcribing it again.
- 2026-11-22: Capture every frame of a video on request. Identical frames are set aside and recorded.
- 2026-11-21: Briefs show events, connections and easter eggs, in the video's own colours and pace.
- 2026-11-21: The uploader's captions lead the index when the speech model hears their language. The summary reports the languages heard.
- 2026-11-21: The summary reports the video's language. Briefs can be delivered as PDF or Word.
- 2026-11-21: The agent reads the description and the first comments before the rest, and the tool keeps view, like and tag counts.
- 2026-11-20: Watch a video from any public https site, with its connections checked on the way.
- 2026-11-20: The description is saved as `00 description.md`, dropped frames are read on every pass, and briefs can be built.
- 2026-11-11: The grilling planning skill was added, and setup installed it. It was removed again on 2026-11-20.
- 2026-11-11: First version: the tool, Windows setup, the agent skill and the learning workflow.

## Licence and status

MIT: see `LICENSE`. Use it, change it, share it; keep the notice. It comes with no warranty.

Setup installs software on your machine and has been run on only a few Windows machines and on GitHub's Mac runners. Read `setup.ps1` before you run it; the install briefs above tell your agent to do the same and to say what it will change.
