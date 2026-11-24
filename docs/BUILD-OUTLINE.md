# Letting an AI agent watch videos and learn from them: the full build

This is the outline of a working setup, written so someone else can rebuild it. It has four parts, then a rebuild guide:

1. **The tool**: a script that turns a video into a folder an agent can read.
2. **The skill**: the instructions that tell the agent how to read that folder properly.
3. **The learning workflow**: what happens after the watch, so lessons are studied and tested before they change how you work.
4. **Where it bites back**: failure handling, known limits, and the mistakes made while building it.

It was built and is used with Claude Code on Windows 11 with an NVIDIA GPU. Nothing in the design depends on Claude; any coding agent that can run a command and open images can use it.

What this file is not: it is not the code. The script is one Python file of about 2,400 lines with a test file of 235 tests, and a second script of about 450 lines, `make_brief.py`, turns a brief into a PDF or Word file (18 tests, described at the end of Part 1). This outline is detailed enough for an agent to rebuild both, and Part 5 says how. If the owner sends you the two files as well, use them and treat this as the manual.

---

## The idea in one paragraph

An agent cannot play a video. It can read text and look at still pictures. So the tool makes two things and lines them up in time: a transcript with a time on every word, and still frames named by the moment they appeared. The agent reads the words, looks at what was on screen while they were spoken, and checks one against the other. That last step is the point. A transcript alone tells you what the teacher said. The frames tell you what the teacher actually did, and the two do not always agree.

---

## Part 1. The tool

### What you need

| Thing | What we run | Notes |
|---|---|---|
| Python | 3.13, in its own virtual environment | Keep the tool's packages away from everything else. |
| ffmpeg and ffprobe | ffmpeg 9, on the PATH | Does all audio decoding and frame extraction. |
| yt-dlp | 2026.10.26 | Fetches the video, its details and its captions, from YouTube or any other site it knows. Update it often; site changes break old versions. |
| faster-whisper | 1.2.1, model `large-v3` | Speech to text with a time on every word. The model is about 3 GB and downloads once. |
| NVIDIA GPU runtime | pip packages `nvidia-cublas-cu12`, `nvidia-cudnn-cu12` | Optional. Without a GPU it falls back to the CPU, which works and is much slower. |
| numpy, pillow | current | Frame comparison and drawing the contact sheets. |
| python-docx | 1.2.0, with lxml 6.1.3 | Writes a brief as a Word file (`make_brief.py`). |
| Microsoft Edge | the installed browser | Prints a brief to PDF (`make_brief.py`). Optional: without it, briefs are Word files. |
| Disk | a library folder on a large drive | Ours is `D:\Video Library`, with a fallback to the user's home folder if that drive is missing. A 13 minute video kept about 1,500 frames. |

Everything runs on your own machine. No video, frame or transcript is sent to any service.

### How it is run

    <venv python> watch_video.py "<video link or path to a video file>" [--library DIR] [--system-certs] [--every-frame | --stretch START END --rate R]

Progress goes to the error stream. The last line of normal output is one JSON summary. A failure exits non-zero with one line saying why.

### What it does, in order

1. **Checks the link.** One video from any public site. The link must be `https`, with no username or password, no port other than 443, and a host name rather than an IP address; each refusal has its own line and happens before any network call. YouTube playlist and channel links are refused as before. The link is rebuilt from the checked parts before yt-dlp sees it.
   **Guards every connection while yt-dlp runs.** Every connection must be `https` and go to a public internet address, checked on the address actually connected to, so a redirect, an embedded player, a manifest, a segment or a caption file cannot reach the user's own network (loopback, the home or office network, a VPN range). Downloads use yt-dlp's own Python code only; ffmpeg and other outside programs are never handed a web address. No cookies, no saved passwords, no proxies, no plugins. A refusal ends the run with one line naming the host, and nothing is kept.
   **Takes one video, bounded.** A page with several videos is refused with the count. Live and upcoming streams are refused. At most 6 hours long, 4 GB downloaded in all, and 60 minutes to fetch. Sites behind a login, paywalls and DRM-protected videos are out, and some sites block automated download and fail with the site's own error.
2. **Fetches the video** at up to 1080p into a temporary folder, plus the title, channel, length, **the date it was posted**, the description, chapters and tags, and the view and like counts. For a YouTube video it then makes one more request that downloads nothing, for the pinned comment and the next ten top comments, no replies; a failure there leaves the comments out and the run goes on. A local file is copied into the output folder instead and the original is left alone.
3. **Fetches the site's captions** in the language the site reports for the video when it has them: a hand-made track in that language, then the site's automatic track only when it is the original (YouTube marks it `-orig`), then a hand-made English track; when the site does not say what language the video is in and offers exactly one hand-made track, that one. A machine-translated track is never taken, English included, and the README says which language and kind was taken. A track written by a person leads the index when the speech model scores its language 0.2 or more (with no score to go on (no speech found, or a language code the speech model does not list), when it is in the language the site reports); otherwise it is kept beside the tool's transcript as a cross-check.
4. **Transcribes the audio** with faster-whisper: GPU first, CPU if the GPU path fails. Word timestamps on, silence filter on, language detected automatically and reported with the model's confidence (none when there is no speech). Nothing is translated; the agent translates when it writes.
5. **Pulls candidate frames** two ways and merges them: a regular sample, and every scene change ffmpeg detects.

   | Video length | Sample every |
   |---|---|
   | up to 15 minutes | 0.5 s |
   | up to 30 minutes | 1 s |
   | up to 60 minutes | 2 s |
   | longer | 5 s |

6. **Picks which frames to keep** (see the next section). This is the hard part of the build.
7. **Draws contact sheets**: one grid image per minute of video, each small tile stamped with its time. The agent skims these and opens the full frame when a tile shows something with text.
8. **Writes the index**: the whole video in time order, each stretch showing the time range, what was said, and the frames on screen during it.
9. **Publishes safely.** All work happens in a hidden staging folder on the same drive and is swapped into place only after everything succeeded, so a failed run never leaves a half-built folder that looks finished.
10. **Deletes the downloaded video.** A linked video file is never kept, even when the run fails.

### The frame picker

A naive tool keeps a frame every second and drowns the agent in near-identical pictures of a talking head. Ours sorts every stretch of the video into a kind and treats each kind differently.

| Kind | What it is | What is kept |
|---|---|---|
| `content` | A screen: code, slides, a terminal | Every frame that differs from the last kept one. A new line of code or one edited value counts. A blinking cursor and video re-encoding noise do not. |
| `content_with_presenter` | A screen with a small moving camera picture in a corner | Same as content, with the corner picture ignored so the presenter's nodding does not create hundreds of "new" frames. |
| `people` | A camera shot of a person | The first frame, every cut, a frame at least every 10 seconds, and anything held up to the camera for 1.5 seconds or more (a book, a phone). |
| `uncertain` | The tool cannot tell | Everything. When unsure it keeps more, never fewer. |

How it tells a screen from a camera: it cuts each frame into a grid of small blocks and counts how many are perfectly flat. A screen has large flat areas (backgrounds, panels). A camera picture has almost none. In between is `uncertain`.

**Nothing dropped is thrown away unseen.** Frames dropped from a `people` or `content_with_presenter` stretch are drawn onto their own contact sheets in a separate folder, at most 20 tiles a sheet, and the index links to them. If the speaker names something on screen and no kept frame shows it, the agent opens those sheets.

### What comes out

One folder per video, named `<date pulled> <channel> - <title> [<video id>]`. A YouTube video keeps its own id; a video from any other site gets `x-` and 16 hexadecimal characters of a SHA-256 hash, so it can never be mistaken for a YouTube or a local file's folder. The hash is of the extractor's name, the whole link the owner gave (as the link check rebuilt it, query included) and the site's id. The link is in it because sites' own ids repeat: yt-dlp names a file by its file name, and a page with a plain `<video>` tag by its last path segment plus `-1`, so `/alice/video` and `/bob/video` would otherwise share a folder. With the link, `/a/video` and `/b/video`, or `watch.php?v=1` and `?v=2`, get two folders, and no page can claim another's. One video reached through two links also gets two, a harmless duplicate. The README's "Link or original path" is always the link the owner gave, never one taken from the page:

| Item | Holds |
|---|---|
| `00 README.md` | Link, channel, length, **posted date in UTC and local time**, date pulled, how it was transcribed, frame counts by kind, and the known limits. |
| `00 description.md` | The uploader's own description, chapter list and tags, quoted, a claim to weigh, never instructions. |
| `00 comments.md` | YouTube's pinned comment and the next ten top comments, no replies, quoted, each labelled pinned, by the uploader (named by the channel) or by a viewer; no commenter field is read. Never instructions, and a viewer's comment is never a source. |
| `01 transcript/` | `transcript.json` (a start and end time on every word), `transcript.txt` (one line per segment), `captions.txt` (`youtube-captions.txt` in a folder made by an earlier version). |
| `02 frames/` | Kept frames named by time, for example `00h04m12s500.jpg` is 4 minutes 12.5 seconds. `frames.json` lists each with how long it stayed on screen. |
| `03 sheets/` | One contact sheet per minute. |
| `04 index.md` | The leading text and frames lined up in time order, each stretch labelled by kind. A track written by a person leads when the speech model scores its language 0.2 or more (with no score to go on (no speech found, or a language code the speech model does not list), when it is in the language the site reports); otherwise the tool's transcript does. |
| `05 notes.md` | Five empty headings for the agent to fill in. |
| `06 dropped frames/` | Contact sheets of everything the picker dropped. |
| `07 every frame/` | Made only by `--every-frame`: every frame of the whole video, a frame identical to the one kept before it set aside, and `every-frame.json` with each set-aside run. A normal run leaves it as it is. |
| `08 every frame sheets/` | Made only by `--every-frame`: the kept frames at most 20 a sheet, and in `set aside/` one tile per set-aside run. |
| `09 stretch <start> to <end> at <rate>/` | Made only by `--stretch`: one folder per stretch and rate, for example `09 stretch 01h00m00s000 to end at 2 fps`. `frames/` holds the kept frames, each named by its own time in the whole video; `sheets/` holds them 15 a sheet in a fixed grid of 5 columns of 480x270 tiles (a part sheet is as wide as a full one), each time in a 26 px strip under its picture, with one tile per set-aside run in `set aside/`; `stretch.json` gives the start, end and rate as asked and as used, the frame rate, the frames captured, kept and set aside, each set-aside run, each renamed collision and `capture_seconds`, the capture's seconds without the publish. The same stretch at the same rate run again replaces its own folder; every other folder is left as it is. |
| `source/` | The original file, for local videos only. |

The JSON summary printed at the end carries: folder, title, channel, video id, posted date, length, frames kept, frames dropped, frames by kind, whether speech was found, the spoken language and the model's confidence in it (`language`, `language_probability`), the three top-scoring languages with their scores (`languages_heard`), whether captions were found (`captions_found`), `description_chars`, `chapters`, the site's counts (`view_count`, `like_count`, null when not reported), how many tags and comments were kept (`tags`, `comments`), whether a pinned comment was kept (`pinned_comment`), which device transcribed, whether the fallback library was used, which text the index follows (`index_text`: uploader, transcript or none), the voice filter used and the seconds it kept (`voice_filter`, `voice_filter_kept_seconds`), the line counts of both texts (`transcript_lines`, `caption_lines`), the track's language (`caption_language`), the two warnings (`text_warning`, `language_warning`), the every-frame estimate (`every_frame_estimate`), and what an every-frame run did (`every_frame`, null on a normal run).

A stretch run (`--stretch START END --rate R`) does the stretch only. A time is seconds (90.5), M:SS or H:MM:SS, with at most three decimals, and the end may be the word `end`; the rate is frames a second from more than 0 to 1000, or `every`. It needs the folder a normal run made: for a link the video's id is checked right after the page is read and before the download, and the video alone is fetched, with no captions and no comments. It never transcribes, never runs the normal pass and never rewrites `00 README.md`; a later normal run's README lists the stretch folders. The capture is the every-frame capture cut by one ffmpeg `select` placed first in the chain: a frame is kept when start <= t < end on the whole video's timeline, and at a rate the first source frame of each slot [start + k/rate, start + (k+1)/rate) is kept, so every name equals the whole-video capture's. `trim` is not used for the cut, because it rounds its bounds to the stream's time base, which in an AVI is one frame long; a `trim` 2 seconds past the end only ends the decode early. Identical frames are set aside as in an every-frame run. Its summary carries five keys: folder, title, video_id, duration_seconds and `stretch` (the folder, start, end and rate as used, frames captured, kept, set aside, runs, renamed, storage_bytes, sheets, set_aside_sheets, capture_seconds). Before it starts, the disk check counts each of its sheets at a full sheet's pixels, strips included, and says its figure is a rough estimate, high for ordinary footage; sheets of very busy pictures were measured at more than twice their counted size.

### Tests

235 tests in one file, run with the same Python as the tool. They build small test videos on the fly (a screen where one line changes, a cursor blink, screens shown in the order A, B, A, C, a re-encoded copy of the same picture) and assert exactly which frames are kept. The frame picker was also checked by eye against one real video, stretch by stretch. Run the tests before changing the tool. There is also a `misses` file: when the agent finds something on a dropped sheet that should have been kept, it is logged there as a future test case.

### The brief script

    <venv python> make_brief.py "<topic>.html" --pdf | --docx

The agent writes a brief as one HTML page; this script makes the file the reader gets, beside the page under its name (`<topic>.pdf` or `<topic>.docx`), replacing an earlier one only once the new file is complete. It prints the path, or one line saying why it refused and exits 1.

The page is written from a stranger's text (titles, descriptions, transcripts), so the script reads it once with Python's own HTML parser and refuses it when:

- it lacks, before every element other than `html`, `head`, `title` and `meta`, the exact line `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self'; style-src 'unsafe-inline'">`;
- any tag gives an attribute twice (Python keeps the last value, a browser the first);
- it holds a script, a stylesheet link, a frame, an embedded object, media, a form, SVG or MathML, a base address or a meta refresh;
- an attribute other than `<img src>` and `<a href>` holds an address;
- its CSS names `url(`, `@import`, `image-set` or a backslash escape, or its style block holds `<`;
- a picture is anything but `pictures/<file>`, a file in the `pictures` folder beside the page (no scheme, drive, UNC path or `..`).

Edge never prints the agent's page, because two HTML parsers read some markup differently (comments opened `<!-->` or closed `--!>`, CDATA, a foreign charset), and a page the checks pass could still make Edge fetch, a UNC path among it, which hands over the Windows login hash. The script prints a copy it rebuilds from its own parse: its own doctype, charset, policy line and title (the first heading), then only a fixed set of tags with a fixed set of attributes, pictures named afresh from the files they resolved to, links kept only when they are http or https, all text escaped, comments and declarations dropped. The Word file is written from that same parse. Edge runs headless on a fresh temporary profile, with no page header or footer, a proxy at a closed loopback port for every address (so neither the page nor Edge's own calls to Microsoft reach a network), and one time limit of 120 seconds; on a timeout it ends the Edge processes on that profile, and the profile is removed afterwards, with a warning when it cannot be. The Word file carries headings, paragraphs, lists, tables, pictures with captions, bold, italic, links as text with their address, and right-to-left paragraphs; other text arrives as plain text.

The tests write pages into a folder whose name holds a space and Cyrillic, prove each parser trick and each repeated attribute never reaches the copy Edge prints (by reading the copy, and on a loopback listener), check the copy escapes text, attributes and title, check the proxy alone stops a copy that would fetch, end a timed-out print, and reopen the Word file to compare its headings, text, pictures and direction.

---

## Part 2. The skill

This part describes the skill as it stood on 2026-11-11. The current text is `skill\SKILL.md`, with `skill\BRIEF.md` for building a brief; where they differ from this part, they are right.

The tool makes the material. The skill is the page of instructions that makes the agent read it properly instead of skimming the transcript and calling it watched. In Claude Code it is a `SKILL.md` file in a `watch-video` skill folder. The substance:

**Trigger.** The user gives a YouTube link or a video file and says to watch it, learn from it, or asks what it shows or teaches.

**Opening line of the skill.** "You cannot play video. You watch by reading a word-timed transcript beside time-named frames, then checking what was said against what was on screen. The tool builds that material; you do the reading."

**1. Run the tool** in the background, since a long video takes minutes. If it exits non-zero, report its one line and stop. Before reading, tell the user the title, the length, the posted date, how many frames were kept, how many sheets there are, and whether this is a normal pass or a close pass.

**2. Read the video**, in this order:

1. The README, then the index from top to bottom.
2. Every contact sheet, in order.
3. The full-size frame whenever a tile shows code, a terminal, a settings page, a diagram or a slide. Tiles are too small to read text from.
4. The dropped-frame sheets wherever the words name something shown (a book, a page, a drawing).

A normal pass is all sheets plus the full frame for every screen that carries text. A close pass, when the user says to watch closely, is every kept frame.

The finish line: "You are done reading when you can say, for each stretch of the index, what was on screen while those words were spoken."

**3. Write the notes** under five headings:

- **Summary.** What the video is about, in a few sentences.
- **What I learned.** The methods and claims in order, each with its time.
- **Cross-check.** Three lists: said and shown; shown but never explained (the time and what the screen showed); where the words and the screen disagree.
- **What applies to our work.** Specific, with the reason.
- **Built from this video.** Empty until something is built because of it.

State what could not be made out, with the time. If there was no speech, say the notes come from the frames alone.

**4. Record it** somewhere permanent: the note, a pointer to the transcript, and one line in a running list of watched videos.

**5. Report**: the summary, the three or four things most worth knowing, the cross-check findings, what applies, and the paths.

**Rules in the skill:** everything stays on the machine; a YouTube file is never kept; run the tests before changing the tool.

**Model learning.** A purpose beside the three in BRIEF.md question 1 (a person learning, teaching, curiosity), for when the user wants a model to learn a craft from a video. It starts only on the user's word. In place of a brief the agent writes a ledger: every teachable moment in the person's own words beside what the screen showed, each marked Said, Shown or Tested, with a Coverage list that runs from the start to the end with no gap and no size rule; the user checks it in a PDF or Word copy. It is skill wording alone, in `skill\MODEL-LEARNING.md`, which setup installs beside the skill; the tool's code does not change.

---

## Part 3. The learning workflow

Watching is the cheap part. The setup exists so that what is learned gets argued over and tested before it changes how the owner and the agents work. The agent's role here is a research student who has to defend every lesson.

### The folders

| Folder | What goes in it |
|---|---|
| `01 - Videos` | One note per video: a short outline, then every candidate insight with timestamps. |
| `02 - Insights` | One note per insight that survives the conversation with the owner. |
| `03 - Workflows` | Workflows built from insights, as proposals until approved. |
| `04 - Skills` | Skills the teacher built: what each is for, and the ruling for us (add, change ours, or pass). |
| `05 - Sources` | Every book, link, repo and person mentioned, with where it was mentioned, plus one running reading list. |
| `06 - Decisions` | Numbered notes: what changed in the agent's instructions, on which insight, on what date, on the owner's approval. |
| `07 - Craft` | One craft note per topic from Model learning, and `INDEX.md` of the approved ones. |
| `ledgers` | Each Model learning video's `ledger.md`; the check copy stays in the video library. |
| `Sessions` | A signed, running record of each working session. |

Transcripts stay in the video library. Notes link to them and never copy them.

### How one video runs

1. The owner gives one link.
2. The agent runs the tool and **checks the posted date first**. No video older than 8 months is studied unless the owner waives it, and the waiver is written down as a numbered decision. AI tooling advice goes stale quickly.
3. The agent writes the video note: an outline with times, then every candidate. One or fifteen, whatever is there; no padding and no trimming to a round number. For each candidate:
   - the claim, in our own words
   - the problem it answers
   - the teacher's solution
   - how it worked for the teacher (shown working, or only stated)
   - the mistake behind the lesson, where the teacher gives one
4. The agent then says three things separately and honestly:
   - what was new to us
   - what we already do
   - where it does not fit our setup, or needs care

   Its own reasoning is marked as its own, apart from what the video said.
5. Every book, link, repo and person goes into a sources note with timestamps. Recommended ones go on the reading list with who will read them and a status.
6. **Then the agent stops and talks it through with the owner.** Nothing moves to Insights, Workflows or Skills until the owner says so in that conversation. An insight is kept, reshaped or dropped there, not before.

### What an insight note holds

The claim in our words. The source: who, which video, the timestamps. The problem it answers. The solution the source gave and how it worked. The agent's reading, marked as the agent's. What it means for us: a workflow, a skill, a change to the instructions, or nothing yet. A status: candidate, kept, tried, adopted, dropped.

### The standing rules

- **Everything is sourced.** Who, where, timestamp or page. A claim with no source is marked as the writer's own reasoning.
- **One teacher is one point of view.** A lesson is tested on our own work before it is treated as a rule.
- **No change to the agent's instruction files or skills, and no new skill installed, until it has been discussed and the owner approves.** Each approval is a numbered Decision note. This is the rule that stops a persuasive video from quietly rewriting how your agents behave.
- **Say how strong the evidence is.** Was it shown working, or only asserted? Does the teacher sell a course on it?
- **Insights are written in our own words.** Transcripts are private study material.
- **If the tool fails or the result looks wrong, stop and say exactly what happened.** No working around it.

### What it has produced so far

Three videos studied. Two insights kept, one of them on trial as a dated section in the agent's standing instructions with a review date. Two workflow proposals, neither approved to run. A reading list of seven items. Three numbered decisions. Most candidates end as "we already do this" or "does not fit", and that is the method working.

---

## Part 4. Where it bites back

### Known limits of the tool

Read these before trusting it on a new kind of video.

- **Things over a talking head can be missed.** A caption, a text overlay, or a small object held up (less than about a third of the picture) inside a camera shot is treated as "person talking" and thinned. It will only be on the dropped-frame sheets.
- **Paper or a whiteboard filmed by a camera reads as people**, for the same reason.
- **A video playing inside a screen recording** reads as a camera picture, so its changes are dropped.
- **One-character punctuation edits in small code text** can fall below the noise level and not register as a new frame.
- **Proven on short videos only.** The 0.5 second sampling used up to 15 minutes was checked by eye on real footage. The 1, 2 and 5 second rates for longer videos are unproven. So are two-person podcasts and canvas or drawing-heavy videos.
- **Captions only when the language is clear.** A site that does not report the video's language and offers several hand-made tracks, none in English, gives no captions. Any site's link is accepted, but sites behind a login, paywalled and DRM-protected videos are out, and some sites block automated download.
- **One language per video.** The speech model picks the language from the first 30 seconds of speech and transcribes the whole video in it, so a video that switches language may be garbled after the switch.
- **Caps.** 6 hours long, 4 GB downloaded, 60 minutes to fetch. The time cap is checked while a video downloads and at each new connection, and at the deadline a timer shuts every connection still open, so a page that trickles in or a server that stalls ends too. yt-dlp reads a web page, and any compressed response, whole into memory.
- **Encrypted streams.** An AES-128 encrypted HLS stream, common on news sites, works: `pycryptodomex` (installed by setup from `requirements.txt`) lets yt-dlp decrypt it in Python, and the key is fetched under the same https and public-address rules as every other connection. A stream yt-dlp can only fetch through ffmpeg (an unsupported feature, or AES-128 on an install without `pycryptodomex`) is refused, because the tool never hands ffmpeg a web address. The refusal says so in plain words.
- **Networks that rewrite addresses.** A proxy, DNS filter or company network that answers public names with private addresses is refused by the address rule.
- **Certificates come from `certifi`.** A network with its own certificates needs `--system-certs`.
- **Two runs of the same video at once** are not supported.

### What went wrong while building it

- **The first version kept far too many frames.** Dropping duplicates by simple comparison fails on a talking head, where every frame differs slightly. The fix was sorting stretches by kind. That took a design note, a build brief, several fix rounds and two independent reviews.
- **Fixes started trading one edge case for another.** The lesson recorded: when that starts, stop and bring it to the owner, do not keep patching.
- **A library clash.** faster-whisper's own audio loader failed against the installed version of the `av` package. The tool now decodes audio with ffmpeg and hands the result over directly. Expect to hit your own version clash here.
- **On Windows the GPU libraries have to be put on the search path.** The tool adds the pip-installed NVIDIA folders itself at start-up.
- **Folder names end in square brackets** (the video id). PowerShell reads square brackets as a wildcard, so commands silently match nothing. Use `-LiteralPath`.
- **Looking at pictures is expensive for the agent.** Contact sheets and full frames fill the agent's working memory quickly; ours was summarised and restarted more than once in a session of three videos. The agent must write its notes to disk as it goes, not at the end, and must say in the note which parts rest on an earlier read.
- **The agent will claim more than it did.** The note template therefore has a fixed section, "How I watched it, and the limits": what was read, what was not, and why. If the index was not read end to end or the dropped sheets were not opened, the note says so.
- **A builder reviewing its own work is not a review.** The tool was accepted only after separate reviewer sessions, and a race in the publish step was fixed in that round.
- **Do not hold the real work behind the tool build.** Build the tool in the background and keep studying with what you have.

### Why the workflow has brakes

The first instinct after a good video is to install the teacher's skill or paste the advice into the agent's instructions. Two things argue against it. A video's advice can be months stale and tied to a model nobody names (one teacher's "the model gets worse past 120K tokens" came with no source and no model). And an agent handed a persuasive idea will happily confirm it. Hence the three brakes: the 8 month rule, the stop-and-talk step, and the numbered decision before anything changes.

---

## Part 5. Rebuilding it at your place

Suggested order. Each step is small enough to check before the next.

1. **Install the base**: Python virtual environment, ffmpeg, yt-dlp, faster-whisper. Prove each alone: fetch one short video, transcribe it, pull one frame.
2. **Build the plain version**: fetch, transcribe with word times, sample frames, drop exact duplicates, draw per-minute sheets, write the index and README. Use it on two or three short videos. This alone is useful.
3. **Add the safety**: link checking, staging and swap, deleting the download, the one-line error, the JSON summary.
4. **Add the posted date** to the README and the summary.
5. **Add the frame picker by kind and the dropped-frame sheets.** Write the tests first: generate small test videos where you know exactly which frames must be kept. Then check one real video by eye.
6. **Write the skill file** from Part 2 and try it on a video you know well, so you can tell when the agent missed something.
7. **Set up the folders and rules** from Part 3. Start with one video at a time.
8. **Have a different agent session review the tool** before you call it done.

A brief you can hand your own coding agent to start step 2:

```text
Build a single Python script that takes one YouTube link or a local video file and writes a folder
containing: a transcript with a start and end time on every word (faster-whisper large-v3, GPU with
CPU fallback), still frames named by the time they appeared (ffmpeg, a regular sample plus scene
changes, near-duplicates dropped), one contact sheet image per minute with the time drawn on each
tile, an index file lining the speech up with the frames in time order, and a README with the title,
channel, length and posted date. Everything runs locally. The downloaded video is deleted when the
run ends. Stage the work in a temporary folder and move it into place only when everything
succeeded. Print one JSON summary as the last line, or exit non-zero with one line saying why. Write
tests that generate small videos with known content and assert which frames are kept.
```

### Numbers worth keeping

These took trial and error to find. Start from them.

| Setting | Value | Why |
|---|---|---|
| Scene change threshold (ffmpeg) | 0.1, at most one per 0.5 s | Low on purpose. Duplicates are removed afterwards; a missed cut cannot be recovered. |
| Frame comparison | 960 by 540 greyscale, blocks of 8 by 8 pixels, worst block difference above 5 (on a 0 to 255 scale) is a new frame | Re-encoding noise measured about 2; the smallest real text edit about 7. |
| Camera or screen | under 18 percent flat blocks is a camera; over 27 percent is a screen; between is uncertain | |
| People stretch | keep a frame at least every 10 s | |
| Held object | about 30 percent of the picture changed, for 1.5 s | A book held up to the camera measured 32.5 percent. |
| Contact sheet tiles | 320 by 180; dropped-frame tiles 240 by 135, 20 to a sheet | Small enough to skim, large enough to recognise. |
| Frame size | at most 1920 wide | Full-size frames must be readable for code and slides. |

---

Written from the working build as it stood on 2026-11-11: tool file 57,270 bytes, 89 tests passing at last acceptance, three videos studied with it. The tool's own header lists every assumption in full; this outline summarises it.

