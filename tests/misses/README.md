# Misses

A miss is something shown in a video that the frame picker dropped: no kept frame shows it. Every miss found is
recorded here, and `MissTest` in `tests\test_watch_video.py` replays each one: the test fails while the tool would
still drop it, so a miss changes the rule once and cannot come back unnoticed.

## Format

`misses.json` is a JSON list, one object per miss:

| Field | What it holds |
|---|---|
| `video_id` | the YouTube id, or the 8-character hash a local file gets |
| `time` | seconds from the start: the first moment the missed thing is fully on screen |
| `until` | seconds: the last moment it is still on screen (equal to `time` for a single frame) |
| `what` | what was missed, in words |
| `kind` | the label the tool gave that stretch (`people`, `content_with_presenter`, `content`, `uncertain`) |
| `frame` | path of a frame that shows it, inside a folder of preserved candidate frames, relative to this folder |

Example (not a real miss):

    [{"video_id": "3MP8D-mdheA", "time": 177.0, "until": 180.5,
      "what": "book held up to the camera", "kind": "people",
      "frame": "../real/3MP8D-mdheA/frames/00h02m59s500.jpg"}]

The test runs the picker over the whole folder that holds `frame` (it needs that folder's `frames.json`) and passes
when some kept frame lies between `time` and `until`. When the folder is absent the entry is skipped with its reason.

## Preserving the candidate frames of a new video

The tool deletes a YouTube video after a run and keeps only the picked frames, so a miss needs the candidates saved
first. That takes a version of the tool that keeps nearly every candidate, dropping only near-duplicates (a
candidate whose worst 8x8 block differs by 5.0 or less from a kept frame, so a very small change can be missing).
That version is not shipped in this repository. Run it on the same link with `--library` pointing at a scratch
folder and copy its `02 frames` folder to `tests\real\<video id>\frames`, as was done for 3MP8D-mdheA.
