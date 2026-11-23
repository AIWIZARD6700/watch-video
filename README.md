# watch-video

![A robot sits on the floor of a dark room, watching a presenter on a wall screen through a beam of warm light](docs/hero.webp)

**Your coding agent can't watch a video. This gives it eyes.**

Paste a video link, from YouTube or any other public site. Your agent reads every word with its timestamp, looks at what was on screen at that moment, and tells you what the video actually showed, not only what the transcript says.

- **It checks the words against the screen.** Code on a slide, a book held up to the camera, a diagram nobody explains out loud.
- **It builds a brief from one video or several**, for you or for a class, and a ledger when you want a model to learn from one.
- **It can study with you.** A workflow that argues each lesson through with you before it changes how your agents work.
- **The tool runs on your machine and uploads nothing.** Your agent then reads the folder the way it reads any of your files.

Works with Claude Code and Codex on Windows.

![How watch-video works: a video goes in, the tool writes a folder of timed words and frames on your machine, and your agent reads them and answers or builds a brief](docs/how-it-works.svg)

## How it works

An agent cannot play video. This tool turns one video link or one local video file into a folder holding a transcript with a time on every word, still frames named by the moment they appeared, one contact sheet per minute, and an index lining the two up. From a link it also keeps the view and like counts and the tags the site reports, and, for a YouTube video, the pinned comment and the next ten top comments; asking for the comments makes extra requests to YouTube. The agent reads the words, looks at what was on screen while they were spoken, and checks one against the other.

Everything runs on your own machine. A downloaded video file is deleted when the run ends.

| In this repository | What it is |
|---|---|
| `watch_video.py` | The tool. One file. Its header lists every assumption and known limit. |
| `make_brief.py` | Turns the agent's brief page into the file a reader gets: a PDF (printed by Microsoft Edge) or a Word document. |
| `tests\` | 235 tests for the tool, run against five small generated test videos that ship with them, and 18 for `make_brief.py`. |
| `setup.ps1` | One-command Windows setup. |
| `skill\SKILL.md` | The instructions that make the agent read the folder properly. Setup fills in your paths and installs it. |
| `skill\BRIEF.md` | How the agent builds a brief for a reader from one or more watched videos. Setup installs it beside the skill. |
| `skill\MODEL-LEARNING.md` | How the agent writes a ledger when the user wants a model to learn a craft from a video (Model learning). Setup installs it beside the skill. |
| `learning\` | The study workflow: the agent's standing instructions and the note templates. |
| `docs\BUILD-OUTLINE.md` | The whole design explained in plain terms, including where it goes wrong. Read this to understand it. |

## What you need

- Windows 10 or 11.
- A coding agent that can run commands and open images: Claude Code (or the Claude desktop app's Code tab), or Codex desktop or CLI. The chat websites cannot do this.
- About 6 GB of disk for the packages and the speech model, plus room for your video library.
- An NVIDIA graphics card makes transcription fast. Without one it still works on the CPU, much slower.

- git, to clone the repository. Without git, use Download ZIP below.

What setup fetches, and from where: Python 3.13 and ffmpeg through winget if they are missing (it accepts the winget source and package agreements for you), the Python packages from PyPI (about 1.5 GB, `pycryptodomex` among them, which lets yt-dlp decrypt AES-128 streams in Python), and on the first test or first video the speech model from Hugging Face (about 3 GB, once). After that the only network use is fetching the video from the link you give.

## Certificates

The tool checks every site's security certificate and never skips the check.

It trusts the Mozilla root list from the `certifi` package, not the Windows certificate store. Setup installs `certifi`. To refresh the list later, run `.venv\Scripts\python.exe -m pip install -U certifi` in the tool folder.

Why: an out-of-date certificate in a Windows certificate store can make a good site look expired. That is what happened on the machine this was built on.

A company network with its own certificates needs `--system-certs`, which trusts the Windows store instead. The check stays on either way.

## Install

One machine, one agent, one brief. Paste the matching brief to the agent on that machine. Change the two folders to suit.

### Brief for Claude

> Clone https://github.com/AIWIZARD6700/watch-video into `C:\Tools\watch-video`. Read `README.md` and `setup.ps1` before running anything, and tell me what setup will change on this machine. Then run this in PowerShell:
> `powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent claude -LearningDir "C:\AI Learning"`
> Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each take several minutes: run them in the background and wait for them to finish. If setup times out, run it again; that is safe. Report: setup's last lines, whether it found an NVIDIA GPU, and the test totals (ran, failed, skipped). Change no file in the repository. If any step fails, stop and show me the exact error.

### Brief for Codex

> Clone https://github.com/AIWIZARD6700/watch-video into `C:\Tools\watch-video`. Read `README.md` and `setup.ps1` before running anything, and tell me what setup will change on this machine. Then run this in PowerShell:
> `powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent codex -LearningDir "C:\AI Learning"`
> Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each take several minutes: run them in the background and wait for them to finish. If setup times out, run it again; that is safe. Report: setup's last lines, whether it found an NVIDIA GPU, and the test totals (ran, failed, skipped). Change no file in the repository. If any step fails, stop and show me the exact error.

Then restart the agent app so it loads the skill.

### Without git: Download ZIP

If the machine has no git, get the files through the browser:

1. Open https://github.com/AIWIZARD6700/watch-video, choose **Code**, then **Download ZIP**.
2. Unzip it and rename the folder so the path is `C:\Tools\watch-video` (the ZIP unpacks as `watch-video-main`). Unzip it anywhere except the Temp folder: the tool clears old folders there whose names start with `watch-video-`.
3. Paste this brief (use `-Agent codex` on the Codex machine):

> The folder `C:\Tools\watch-video` already holds the watch-video repository. Read `README.md` and `setup.ps1` there before running anything, and tell me what setup will change on this machine. Then run this in PowerShell:
> `powershell -ExecutionPolicy Bypass -File "C:\Tools\watch-video\setup.ps1" -Agent claude -LearningDir "C:\AI Learning"`
> Then run the tests in PowerShell with the lines setup prints at the end. Setup and the tests each take several minutes: run them in the background and wait for them to finish. If setup times out, run it again; that is safe. Report: setup's last lines, whether it found an NVIDIA GPU, and the test totals (ran, failed, skipped). If any step fails, stop and show me the exact error.

A ZIP is a snapshot. To get a later fix, download it again, unzip over the same folder, and run setup again.

Setup options: `-Library "E:\Video Library"` chooses where video folders go (default `D:\Video Library`, or `Video Library` in your home folder when there is no D: drive). `-Agent both` installs for both agents on one machine. Running setup again is safe.

A passing test run of the tool ends with `Ran 235 tests` and `OK (skipped=1)`: the seven tests that need preserved footage of a real video count as one skip, because that footage is not shipped. The brief script's run ends with `Ran 18 tests` and `OK` (its four tests that run Microsoft Edge are skipped, and say why, on a machine without it).

## Use

**Just watch a video.** In any folder, tell the agent: "Watch this video: <link>". It runs the tool, reads the folder, and reports.

**Study a video.** Open the agent in your learning folder (`C:\AI Learning` above) and give it a link. The instructions there (`AGENTS.md`) make it check how old the video is, write a note with every candidate lesson and its timestamp, say what is new and what does not fit, record the sources, and then stop and talk it through with you. Nothing changes in your agents' instructions without your approval, written down as a numbered decision. One rule to expect: a video posted more than 8 months ago is studied only when you waive the rule for it, because advice about AI tools goes stale quickly.

## Two agents on two computers

The tool and the video library are separate on each machine, and that is fine. The learning folder is the part worth sharing, so each agent can read what the other learned: make it its own private git repository, or put it in a synced folder, and point `-LearningDir` at it on both machines. Each agent writes only its own tree (`Claude\` or `Codex\`) and the shared `Sessions\` folder, so the two do not collide.

## Optional: a code map (Trail-Code, formerly Graft)

watch-video does not need a code map and runs the same without one. A map matters only when your agents start changing the tool's own code: it lets them trace which functions call which before they edit, instead of guessing.

If you already run Trail-Code, add this folder the way you add any repository of yours. Names to know, checked on 2026-11-11:

- The project is `trailhq/Trail-Code` on GitHub (it was named Graft; the old address redirects).
- The npm package is still `@nanonets/graft`, version 0.29.0, and the command is still `graft`.
- Run it from the tool folder (`C:\Tools\watch-video`). `graft --help` and the Trail-Code README are the authority on the current commands; this package was built on a machine running 0.18.0, where `graft init` wires the agents and builds the map, and `graft check` reports whether it is current.
- The map it writes (a `graft` folder) is a cache. It can be rebuilt at any time and is no part of this package.

After any change to `watch_video.py`, run the tests before using it again.

## Limits to know

- One `https` video link from a public site, or a local file. A link with a username or password, a port other than 443 or an IP address for its host is refused, and so are playlists, pages with several videos, and live streams. The site's captions are taken in the language the site reports for the video, or in English when they were written by a person; a machine translation is never taken. A track written by a person leads the index, cue by cue, when the speech model scores its language 0.2 or more (with no score to go on (no speech found, or a language code the speech model does not list), when it is in the language the site reports), and the tool's own transcript is made every time as the cross-check. Every caption, transcript line and site title written into the index and the README is escaped: no image, tag, embed or Markdown link can form; a bare web address may still show as a clickable link, and nothing is fetched unless it is clicked. When the speech filter keeps little of the audio (a song, speech over music) it is lowered and the README says so. The tool translates nothing: the agent writes its notes and briefs in your language and says the translation is its own.
- While a link is fetched, every connection must be `https` and go to a public internet address, so a page cannot steer the tool into your own network. Downloads use yt-dlp's own Python code; ffmpeg is never handed a web address. A refusal ends the run with one line and nothing is kept.
- An encrypted (AES-128) HLS stream, common on news sites, works: yt-dlp decrypts it in Python, and its key is fetched under the same rules as every other connection. A stream yt-dlp can only fetch through ffmpeg is refused, and the refusal says so in plain words.
- A network that answers public names with private addresses (some proxies, DNS filters and company networks) is refused, because the tool cannot tell that from a page steering it into your network.
- At most 6 hours long, 4 GB downloaded and 60 minutes to fetch, a page that is still arriving included. yt-dlp reads a web page, and any compressed response, whole into memory.
- No logins: sites behind a login, paywalled and DRM-protected videos are out. Some sites block automated download and fail with the site's own error.
- Proven by eye on short screen-recording videos with a presenter. Unproven on videos over 15 minutes, two-person podcasts, and drawing-heavy videos.
- A caption, a whiteboard or a small held object over a talking head can be missed by the kept frames. Nothing is thrown away unseen: dropped frames are on their own contact sheets.
- Every frame (`--every-frame`) is captured only when the library drive would keep 10 GB free, and stops under 5 GB. A run killed during it leaves its working folder (`.watch-video-stage-<number>` in the library), which may be large, until a later run deletes it after 3 hours.
- A stretch (`--stretch START END --rate R`) captures one part of a video into its own `09 stretch ...` folder, at a rate or every frame, under the same disk guards. It needs the folder a normal run made, and it fetches a link again but transcribes nothing again. Its kept frames go on sheets of 15 tiles of 480x270 in 5 columns, each time in a strip under its picture; the disk check counts every sheet at its full size, a rough estimate that is high for ordinary footage (sheets of very busy pictures can pass it). Its capture still decodes the video from its start, so a late stretch takes longer than an early one; the capture's seconds are `capture_seconds` in its `stretch.json` and the summary. A run whose deepest path would pass 259 characters is refused before anything is downloaded.
- The Codex skill is the same text as the Claude one and is less proven in practice.
- Downloading from YouTube is restricted by YouTube's terms, and many other sites have terms of their own. This tool is for private study: it keeps the video file only for the length of the run and the tool itself sends nothing anywhere.

The full list is in the header of `watch_video.py` and in Part 4 of `docs\BUILD-OUTLINE.md`.

## Languages

The speech model (Whisper large-v3 through faster-whisper) runs on this machine; no audio, frame or text is sent to any service. It writes the transcript in the language spoken, and the tool itself translates nothing. The agent reading the video writes its notes and briefs in your language and marks them as its own translation.

The language is named from the first 30 seconds of speech. The README of each video gives the top languages the model scored, with their scores, and says "uncertain between" two of them when the scores do not settle it. A language outside the list below is named as the nearest one the model knows, and a low score is the only sign of it. Accuracy differs by language and is weaker for the less widely recorded ones.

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

## Licence and status

MIT: see `LICENSE`. Use it, change it, share it; keep the notice. It comes with no warranty.

Setup installs software on your machine and has been run on only a few Windows machines. Read `setup.ps1` before you run it; the install briefs above tell your agent to do the same and to say what it will change.
