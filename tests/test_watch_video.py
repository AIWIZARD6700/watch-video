"""Tests for watch_video.py. Plain unittest, no extra dependencies.

Run everything: <venv python> tests\\test_watch_video.py
Run one class:  <venv python> tests\\test_watch_video.py -k DedupeTest

Classes:
  DedupeTest        collapse_duplicates on generated 1920x1080 PIL screens (no ffmpeg, no Whisper)
  PureFunctionTest  small functions: bands, names, VTT, URLs, ids, index, sheets, sweep, model lookup
  PipelineTest      the real script on no-audio fixtures and with a faked yt-dlp (no Whisper, fast)
  WatchVideoTest    the real command line on the speech fixture (uses Whisper; first-ever run downloads the model)

Library for runs: _scratch-library\\_test\\<name>; each test folder is recreated fresh and left in place afterwards.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from unittest import mock

import yt_dlp
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
TOOL = HERE.parent
SCRIPT = TOOL / "watch_video.py"
LIB = TOOL / "_scratch-library" / "_test"
FX = HERE / "fixtures"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(TOOL))
import make_fixture  # noqa: E402
import watch_video as wv  # noqa: E402

KNOWN_WORDS = {"quick", "brown", "fox", "jumps", "lazy", "dog", "testing", "builds", "careful", "software"}  # not "five": Whisper writes 12345
NAME_RE = re.compile(r"^\d\dh\d\dm\d\ds\d{3}\.jpg$")
FRAME_LINK_RE = re.compile(r"\]\((02%20frames/[^)]+)\)")
SPEECH, SILENT = FX / "fixture.mp4", FX / "fixture_silent.mp4"
STATIC, JITTER, AUDIO_ONLY = FX / "fixture_static_noaudio.mp4", FX / "fixture_jitter_noaudio.mp4", FX / "fixture_audio_only.m4a"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def seconds_from_name(name):
    h, m, s, ms = map(int, re.match(r"(\d\d)h(\d\d)m(\d\d)s(\d{3})", name).groups())
    return h * 3600 + m * 60 + s + ms / 1000


def fresh(name):
    d = LIB / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d


def run_tool(source, lib, *extra):
    p = subprocess.run([sys.executable, str(SCRIPT), str(source), "--library", str(lib), *extra],
                       capture_output=True, text=True, encoding="utf-8")
    summary = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 else None
    return p, summary


def run_main(*args):
    """Run watch_video.main in this process; returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = wv.main(list(args))
    return code, out.getvalue(), err.getvalue()


def tree_snapshot(folder):
    return {str(p.relative_to(folder)): sha(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()}


def make_outputs(d, tag):
    """The SWAP items, each holding text that names the run (tag) that wrote it."""
    d.mkdir(parents=True, exist_ok=True)
    for name in wv.SWAP:
        if name.endswith(".md"):
            (d / name).write_text(f"{tag} {name}", encoding="utf-8")
        else:
            (d / name).mkdir()
            (d / name / "x.txt").write_text(f"{tag} {name}", encoding="utf-8")


def temp_leftovers():
    return set(Path(tempfile.gettempdir()).glob("watch-video-*"))


def dead_pid():
    """The pid of a process that has just finished."""
    p = subprocess.run([sys.executable, "-c", "import os; print(os.getpid())"], capture_output=True, text=True)
    return int(p.stdout)


def backdate(*paths, hours=4):
    t = time.time() - hours * 3600
    for p in paths:
        os.utime(p, (t, t))


def build_fixtures():
    if not all((FX / n).exists() for n in make_fixture.FILES):
        make_fixture.make(FX)


# ---------- DedupeTest: synthetic screens ----------

CODE = [
    "import os", "import sys", "from pathlib import Path", "",
    "def load_config(path: Path) -> dict:", "    with open(path, encoding='utf-8') as f:",
    "        return json.load(f)", "", "class Runner:", "    def __init__(self, cfg):",
    "        self.cfg = cfg", "        self.jobs = []", "", "    def add(self, job):",
    "        self.jobs.append(job)", "", "    def run(self):", "        for job in self.jobs:",
    "            job.start()", "            job.wait(timeout=30)", "",
] * 2
BASE = CODE[:28]
NEW_LINE = "        result = self.cfg.get('retries', 3)"


def screen(lines, size=14, cursor=None, fg=(212, 212, 212), bg=(30, 30, 30)):
    """A 1920x1080 code-editor style frame. cursor = (x offset, row, width) draws a block cursor."""
    im = Image.new("RGB", (1920, 1080), bg)
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\consola.ttf", size)
    except OSError:
        font = ImageFont.load_default(size=size)
    lh = int(size * 1.4)
    for i, line in enumerate(lines):
        y = 40 + i * lh
        if y > 1060:
            break
        d.text((60, y), line, fill=fg, font=font)
    if cursor:
        x, row, w = cursor
        d.rectangle((60 + x, 40 + row * lh, 60 + x + w, 40 + row * lh + size), fill=fg)
    return im


def collapse(images, qualities=None):
    """Save the images as JPEGs and run the real collapse_duplicates; returns the kept list."""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        out = td / "out"
        out.mkdir()
        cands = []
        for i, im in enumerate(images):
            p = td / f"c{i}.jpg"
            im.save(p, quality=(qualities[i] if qualities else 92))
            cands.append((float(i), p))
        return wv.collapse_duplicates(cands, out, float(len(images)))


def collapse_timed(images, order, step):
    """images = {key: PIL image}; order = list of keys, candidate i is images[order[i]] at i*step seconds.
    Each image is saved once and reused, so long sequences stay fast."""
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        out = td / "out"
        out.mkdir()
        paths = {}
        for key, im in images.items():
            paths[key] = td / f"{key}.jpg"
            im.save(paths[key], quality=92)
        cands = [(i * step, paths[k]) for i, k in enumerate(order)]
        return wv.collapse_duplicates(cands, out, len(order) * step)


def slides():
    return {"A": screen(BASE),
            "B": screen(["Slide 2: deploy", "", "- build the image", "- push to the registry", "- roll out"], size=40),
            "C": screen(["Slide 3: monitor", "", "- dashboards", "- alerts"], size=40)}


class DedupeTest(unittest.TestCase):
    # item 4
    def test_return_to_an_earlier_screen_is_kept(self):
        kept = collapse_timed(slides(), ["A"] * 20 + ["B"] * 20 + ["A"] * 20 + ["C"] * 20, 0.5)  # 10 s each
        self.assertEqual([k["seconds"] for k in kept], [0.0, 10.0, 20.0, 30.0])
        self.assertEqual([k["held_seconds"] for k in kept], [10.0, 10.0, 10.0, 10.0])

    def test_blink_of_60_candidates_keeps_at_most_two(self):
        on, off = screen(BASE, cursor=(400, 5, 7)), screen(BASE)
        self.assertLessEqual(len(collapse_timed({"on": on, "off": off}, ["off", "on"] * 30, 0.5)), 2)

    def test_new_40_char_line_at_14px_is_kept(self):
        self.assertEqual(len(collapse([screen(BASE), screen(BASE + [NEW_LINE])])), 2)

    def test_value_edit_is_kept(self):
        edited = list(BASE)
        edited[19] = edited[19].replace("30", "60")
        self.assertNotEqual(edited, BASE)
        self.assertEqual(len(collapse([screen(BASE), screen(edited)])), 2)

    def test_new_ls_line_is_kept(self):
        self.assertEqual(len(collapse([screen(BASE), screen(BASE + ["$ ls"])])), 2)

    def test_rewritten_line_is_kept(self):
        edited = list(BASE)
        edited[10] = "        self.cfg = load_config(cfg)"
        self.assertEqual(len(collapse([screen(BASE), screen(edited)])), 2)

    def test_jpeg_reencode_of_the_same_frame_is_dropped(self):
        a = screen(BASE)
        self.assertEqual(len(collapse([a, a], qualities=[92, 60])), 1)

    def test_blinking_cursor_over_six_frames_keeps_at_most_two(self):
        on, off = screen(BASE, cursor=(400, 5, 7)), screen(BASE)
        self.assertLessEqual(len(collapse([off, on, off, on, off, on])), 2)

    # round 3, item 1
    def test_a_return_after_a_short_detour_is_kept_however_long_it_lasts(self):
        kept = collapse_timed(slides(), ["A"] * 20 + ["B"] * 3 + ["A"] * 600, 0.5)  # A 10 s, B 1.5 s, A 300 s
        self.assertEqual([k["seconds"] for k in kept], [0.0, 10.0, 11.5], "the second A starts where it reappeared")
        self.assertEqual([k["held_seconds"] for k in kept], [10.0, 1.5, 300.0])

    def test_a_long_return_is_kept_at_5_second_sampling_too(self):
        kept = collapse_timed(slides(), ["A"] * 4 + ["B"] * 3 + ["A"] * 120, 5.0)  # A 20 s, B 15 s, A 10 min
        self.assertEqual([k["seconds"] for k in kept], [0.0, 20.0, 35.0])

    def test_a_blink_back_and_forth_after_a_short_detour_is_still_absorbed(self):
        kept = collapse_timed(slides(), ["A"] * 20 + ["B"] * 3 + ["A", "B"] * 30, 0.5)
        self.assertEqual([k["seconds"] for k in kept], [0.0, 10.0])

    def test_a_b_c_d_then_a_is_kept_as_new(self):
        order = ["A"] * 20 + ["B"] * 20 + ["C"] * 20 + ["D"] * 20 + ["A"] * 20  # A has left the 3-frame window
        s = slides()
        s["D"] = screen(["Slide 4: rollback", "", "- revert", "- verify"], size=40)
        kept = collapse_timed(s, order, 0.5)
        self.assertEqual([k["seconds"] for k in kept], [0.0, 10.0, 20.0, 30.0, 40.0])


# ---------- PureFunctionTest ----------

ROLLING_VTT = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:03.000 align:start position:0%
all right so here we are<00:00:01.500><c> in front</c><c.colorE5E5E5><00:00:02.000><c> of the</c>

00:00:03.000 --> 00:00:03.010 align:start position:0%
all right so here we are in front of the

00:00:03.010 --> 00:00:05.000 align:start position:0%
all right so here we are in front of the
elephants

00:00:05.000 --> 00:00:05.010 align:start position:0%
elephants
"""
MANUAL_VTT = """WEBVTT

intro
01:02:03.500 --> 01:02:05.000
Hello there.

2
01:02:05.000 --> 01:02:06.000
Second line
with two lines
"""


class PureFunctionTest(unittest.TestCase):
    def test_sample_interval_bands(self):
        mmss = lambda m, s: m * 60 + s  # noqa: E731
        cases = [(mmss(14, 59), 0.5), (mmss(15, 0), 0.5), (mmss(15, 1), 1.0), (mmss(29, 59), 1.0),
                 (mmss(30, 0), 1.0), (mmss(30, 1), 2.0), (mmss(59, 59), 2.0), (mmss(60, 0), 2.0),
                 (mmss(60, 1), 5.0)]
        for seconds, want in cases:
            self.assertEqual(wv.sample_interval(seconds), want, seconds)

    def test_frame_name_past_one_hour_and_sort_order(self):
        self.assertEqual(wv.frame_name(3640.0), "01h00m40s000.jpg")
        self.assertEqual(wv.frame_name(0.5), "00h00m00s500.jpg")
        times = [0.0, 59.999, 3599.5, 3600.0, 3640.0, 7199.999, 36000.0]
        names = [wv.frame_name(t) for t in times]
        self.assertEqual(names, sorted(names))
        self.assertEqual(len(set(names)), len(names))

    def test_parse_vtt_rolling_auto_captions(self):
        self.assertEqual(wv.parse_vtt(ROLLING_VTT),
                         [(1.0, "all right so here we are in front of the"), (3.01, "elephants")])

    def test_parse_vtt_manual_with_hours_and_cue_ids(self):
        self.assertEqual(wv.parse_vtt(MANUAL_VTT),
                         [(3723.5, "Hello there."), (3725.0, "Second line"), (3725.0, "with two lines")])

    def test_pick_caption_prefers_manual_over_auto(self):
        both = {"subtitles": {"en": [{}]}, "automatic_captions": {"en": [{}], "en-orig": [{}]}}
        self.assertEqual(wv.pick_caption(both), ("manual", "en"))
        manual_gb = {"subtitles": {"en-GB": [{}]}, "automatic_captions": {"en": [{}]}}
        self.assertEqual(wv.pick_caption(manual_gb), ("manual", "en-GB"))
        self.assertEqual(wv.pick_caption({"automatic_captions": {"en-orig": [{}], "fr": [{}]}}), ("auto", "en-orig"))
        self.assertEqual(wv.pick_caption({"subtitles": {"fr": [{}]}}), (None, None))

    def test_check_source_url_allows_only_youtube_single_videos(self):
        for ok in ("https://www.youtube.com/watch?v=jNQXAC9IVRw", "https://youtube.com/watch?v=jNQXAC9IVRw",
                   "http://m.youtube.com/watch?v=jNQXAC9IVRw", "https://youtu.be/jNQXAC9IVRw",
                   "https://www.youtube.com/shorts/jNQXAC9IVRw",
                   "https://www.youtube.com/watch?v=jNQXAC9IVRw&list=PLx&index=2",
                   "HTTPS://WWW.YOUTUBE.COM/watch?v=jNQXAC9IVRw"):
            wv.check_source_url(ok)
        for bad in ("https://evil.example/watch?v=abc", "https://youtube.com.evil.example/watch?v=abc",
                    "https://www.youtube.com@evil.example/watch?v=abc", "http://localhost:8000/x.mp4",
                    "https://vimeo.com/12345", "https://notyoutube.com/watch?v=abc"):
            with self.assertRaisesRegex(wv.WatchError, "only YouTube links"):
                wv.check_source_url(bad)

    def test_check_source_url_refuses_playlists_and_channels(self):
        for bad in ("https://www.youtube.com/playlist?list=PLabc", "https://www.youtube.com/@somebody/videos",
                    "https://www.youtube.com/channel/UCabc", "https://www.youtube.com/c/Name",
                    "https://www.youtube.com/user/Name", "https://www.youtube.com/feed/subscriptions",
                    "https://www.youtube.com/results?search_query=x", "https://youtu.be/"):
            with self.assertRaisesRegex(wv.WatchError, "playlist|channel|not a video"):
                wv.check_source_url(bad)

    # item 1
    def test_pid_alive_sees_this_process_and_not_a_finished_one(self):
        self.assertTrue(wv.pid_alive(os.getpid()))
        self.assertFalse(wv.pid_alive(dead_pid()))

    def test_sweep_keeps_old_folders_of_running_pids_and_removes_those_of_dead_pids(self):
        root = fresh("sweep-pid")
        dead = dead_pid()
        live_tmp, dead_tmp = root / f"watch-video-{os.getpid()}-abc", root / f"watch-video-{dead}-abc"
        live_stage, dead_stage = root / f".watch-video-stage-{os.getpid()}", root / f".watch-video-stage-{dead}"
        for d in (live_tmp, dead_tmp, live_stage, dead_stage):
            d.mkdir()
            (d / "video.mp4").write_bytes(b"x")
        backdate(live_tmp, dead_tmp, live_stage, dead_stage)
        wv.sweep_stale(root, "watch-video-*")
        wv.sweep_stale(root, ".watch-video-stage-*")
        self.assertTrue(live_tmp.exists(), "a back-dated folder of a running pid must survive")
        self.assertTrue(live_stage.exists())
        self.assertFalse(dead_tmp.exists())
        self.assertFalse(dead_stage.exists())

    # item 6
    def test_check_source_url_rebuilds_the_link_from_the_validated_host(self):
        self.assertEqual(wv.check_source_url("https://user:pass@youtube.com:8443/watch?v=abc&t=5#frag"),
                         "https://youtube.com/watch?v=abc&t=5")
        self.assertEqual(wv.check_source_url("http://m.youtube.com:80/watch?v=X"), "https://m.youtube.com/watch?v=X")
        self.assertEqual(wv.check_source_url("https://evil.example@www.youtube.com/watch?v=Y"),
                         "https://www.youtube.com/watch?v=Y")
        self.assertEqual(wv.check_source_url("HTTPS://YOUTU.BE/abc123?t=9"), "https://youtu.be/abc123?t=9")

    def test_real_yt_dlp_with_our_options_has_no_generic_extractor(self):
        opts = wv.ydl_base_options()
        self.assertEqual(opts["extract_flat"], "in_playlist")
        with yt_dlp.YoutubeDL(opts) as y:  # no network: with Generic allowed this link would be fetched instead
            with self.assertRaisesRegex(yt_dlp.utils.DownloadError, "No suitable extractor"):
                y.extract_info("https://example.com/video.mp4", download=False)

    def test_module_notes_state_the_absorb_cutoff_and_the_punctuation_limit(self):
        doc = " ".join(wv.__doc__.split())
        self.assertIn("2 s or less at 0.5 s sampling (20 s at 5 s sampling)", doc)
        self.assertIn("one-character punctuation edit in small code text", doc)
        self.assertNotIn("under 2 s", doc)

    def test_validate_video_id(self):
        for ok in ("jNQXAC9IVRw", "a_b-C", "9319315b", "x" * 64):
            wv.validate_video_id(ok)
        for bad in ("", "x" * 65, "..\\..\\escaped]", "a/b", "a b", "id]", "ünï", None):
            with self.assertRaisesRegex(wv.WatchError, "video id"):
                wv.validate_video_id(bad)

    def test_pacific_time_follows_the_us_daylight_saving_switches(self):
        def at(*t):
            wall, zone = wv.us_pacific(datetime(*t, tzinfo=timezone.utc))
            return f"{wall:%Y-%m-%d %H:%M} {zone}"
        self.assertEqual(at(2026, 3, 8, 9, 59), "2026-03-08 01:59 PST")  # second Sunday of March, just before 02:00
        self.assertEqual(at(2026, 3, 8, 10, 0), "2026-03-08 03:00 PDT")
        self.assertEqual(at(2026, 11, 1, 8, 59), "2026-11-01 01:59 PDT")  # first Sunday of November
        self.assertEqual(at(2026, 11, 1, 9, 0), "2026-11-01 01:00 PST")
        self.assertEqual(at(2026, 1, 1, 5, 0), "2025-12-31 21:00 PST")  # the Pacific date can be a day earlier
        self.assertEqual(at(2006, 10, 29, 8, 59), "2006-10-29 01:59 PDT")  # before 2007: last Sunday of October
        self.assertEqual(at(2006, 10, 29, 9, 0), "2006-10-29 01:00 PST")
        self.assertEqual(at(2006, 4, 2, 10, 0), "2006-04-02 03:00 PDT")  # before 2007: first Sunday of April

    def test_posted_from_info_skips_values_that_are_not_real_dates(self):
        launch = 1108339200  # 2005-02-14 00:00 UTC
        self.assertEqual(wv.posted_from_info({"timestamp": launch}), "2005-02-14T00:00:00Z")
        # a bad timestamp neither fails the run nor becomes a date: it falls through to upload_date
        for ts in (-86400, 10**11, 10**12, 10**20, float("inf"), float("nan"), 0, True, launch - 1):
            self.assertEqual(wv.posted_from_info({"timestamp": ts, "upload_date": "20260429"}), "2026-04-29", ts)
            self.assertIsNone(wv.posted_from_info({"timestamp": ts}), ts)
        for day in ("20261340", "00000000", "20260230", "２０２６０４２９", "٢٠٢٦٠٤٢٩", "2026-04-29", 20260429):
            self.assertIsNone(wv.posted_from_info({"upload_date": day}), day)

    def test_index_lists_the_frame_already_on_screen_when_speech_starts_before_the_next_frame(self):
        frames = [{"file": wv.frame_name(t), "seconds": t, "held_seconds": h} for t, h in ((0.0, 10.0), (10.0, 30.0))]
        segs = [{"start": 5.0, "end": 15.0, "text": "Starts over picture A and ends over picture B."},
                {"start": 20.0, "end": 30.0, "text": "Second sentence, picture B still held."}]
        index = wv.build_index("probe", segs, frames, 40.0)
        block = [b for b in re.split(r"\n(?=## )", index) if "Starts over picture A" in b][0]
        a, b = wv.frame_name(0.0), wv.frame_name(10.0)
        self.assertIn(a, block)
        self.assertIn(b, block)
        self.assertLess(block.index(a), block.index(b))
        self.assertRegex(block, r"On screen at the start: \[00:00:00\.000\]")
        # a segment whose first frame starts with the speech gets no extra line
        self.assertEqual(index.count("On screen at the start"), 1)

    def _sheet_count(self, duration):
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "f").mkdir()
            (td / "s").mkdir()
            Image.new("RGB", (64, 36), "red").save(td / "f" / wv.frame_name(0.0))
            wv.make_sheets([{"file": wv.frame_name(0.0), "seconds": 0.0, "held_seconds": duration}],
                           td / "f", td / "s", duration)
            return len(list((td / "s").glob("*.jpg")))

    def test_sheets_use_ceil_of_minutes(self):
        self.assertEqual(self._sheet_count(25.0), 1)
        self.assertEqual(self._sheet_count(60.0), 1)  # exact minute: no empty extra sheet
        self.assertEqual(self._sheet_count(60.5), 2)
        self.assertEqual(self._sheet_count(120.0), 2)

    def test_sweep_stale_removes_old_watch_video_folders_only(self):
        root = fresh("sweep")
        old, young, other = root / "watch-video-old", root / "watch-video-fresh", root / "unrelated-old"
        for d in (old, young, other):
            d.mkdir()
            (d / "video.mp4").write_bytes(b"x")
        four_hours_ago = time.time() - 4 * 3600
        for d in (old, other):
            os.utime(d, (four_hours_ago, four_hours_ago))
        wv.sweep_stale(root, "watch-video-*")
        self.assertFalse(old.exists())
        self.assertTrue(young.exists())
        self.assertTrue(other.exists())

    def test_model_lookup_tries_the_local_cache_first(self):
        with mock.patch("faster_whisper.utils.download_model", return_value="cached-path") as dm:
            self.assertEqual(wv.resolve_model_path(), "cached-path")
        dm.assert_called_once()
        self.assertTrue(dm.call_args.kwargs["local_files_only"])

    def test_model_lookup_downloads_only_when_the_cache_misses(self):
        with mock.patch("faster_whisper.utils.download_model", side_effect=[OSError("not cached"), "downloaded"]) as dm:
            self.assertEqual(wv.resolve_model_path(), "downloaded")
        self.assertEqual(dm.call_count, 2)
        self.assertTrue(dm.call_args_list[0].kwargs["local_files_only"])
        self.assertFalse(dm.call_args_list[1].kwargs.get("local_files_only", False))


# ---------- PipelineTest: no Whisper needed ----------

VTT = "WEBVTT\n\n00:00:01.000 --> 00:00:02.000\nHello from the captions\n"


def fake_ydl(info, fail_captions=False, calls=None, forbid_download=False):
    """A stand-in for yt_dlp.YoutubeDL: no network. The 'download' is a copy of the static fixture.
    calls (a list) receives one entry per use: (kind, url, options)."""
    class FakeYDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, url, download=False):
            if calls is not None:
                calls.append(("extract", url, self.opts))
            return dict(info)

        def download(self, urls):
            if calls is not None:
                calls.append(("download", urls[0], self.opts))
            if forbid_download:
                raise AssertionError("the download was reached")
            out = Path(self.opts["outtmpl"]).parent
            if self.opts.get("skip_download"):
                if fail_captions:
                    raise yt_dlp.utils.DownloadError("HTTP Error 429: Too Many Requests")
                (out / "video.en.vtt").write_text(VTT, encoding="utf-8")
            else:
                shutil.copy(STATIC, out / "video.mp4")
    return FakeYDL


LINK = "https://www.youtube.com/watch?v=abcDEF12345"
GOOD_INFO = {"id": "abcDEF12345", "title": "A video", "channel": "Chan"}


class PipelineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_fixtures()
        LIB.mkdir(parents=True, exist_ok=True)
        cls.static_lib = fresh("static")
        cls.static_p, cls.static = run_tool(STATIC, cls.static_lib)
        cls.jitter_p, cls.jitter = run_tool(JITTER, fresh("jitter"))

    # item 1
    def test_static_video_with_no_scene_change_succeeds(self):
        self.assertEqual(self.static_p.returncode, 0, self.static_p.stderr)
        self.assertEqual(self.static["frames_kept"], 1)
        frames = json.loads((Path(self.static["folder"]) / "02 frames" / "frames.json").read_text("utf-8"))["frames"]
        self.assertAlmostEqual(frames[0]["held_seconds"], 10.0, delta=0.3)

    def test_jittery_video_keeps_a_bounded_number_of_frames(self):
        self.assertEqual(self.jitter_p.returncode, 0, self.jitter_p.stderr)
        # 30 s: 60 samples + <=60 gated scene candidates keeps ~80; without the 0.5 s gate the same clip keeps 120
        self.assertLessEqual(self.jitter["frames_kept"], 100)
        self.assertGreater(self.jitter["frames_kept"], 3)

    # item 13
    def test_no_audio_stream_is_reported_as_not_transcribed(self):
        f = Path(self.static["folder"])
        t = json.loads((f / "01 transcript" / "transcript.json").read_text("utf-8"))
        self.assertFalse(t["transcribed"])
        self.assertIsNone(t["model"])
        self.assertIn("not transcribed (no audio stream)", t["note"])
        self.assertEqual(t["segments"], [])
        readme = (f / "00 README.md").read_text("utf-8")
        self.assertIn("not transcribed (no audio stream)", readme)
        self.assertNotIn("large-v3", readme)
        self.assertFalse(self.static["has_speech"])
        self.assertIsNone(self.static["transcription_device"])

    # item 6
    def test_keep_source_flag_is_gone(self):
        p = subprocess.run([sys.executable, str(SCRIPT), str(STATIC), "--library", str(fresh("keep")), "--keep-source"],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("unrecognized arguments", p.stderr)

    def test_local_file_is_always_copied_to_source(self):
        self.assertTrue(self.static["source_kept"])
        self.assertEqual(sha(Path(self.static["folder"]) / "source" / STATIC.name), sha(STATIC))

    def test_link_is_never_kept(self):
        lib = fresh("link")
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl(GOOD_INFO)):
            before = temp_leftovers()
            code, out, err = run_main(LINK, "--library", str(lib))
        self.assertEqual(code, 0, err)
        s = json.loads(out.strip().splitlines()[-1])
        self.assertFalse(s["source_kept"])
        self.assertFalse((Path(s["folder"]) / "source").exists())
        self.assertEqual(Path(s["folder"]).name[11:], "Chan - A video [abcDEF12345]")
        self.assertEqual(temp_leftovers() - before, set(), "the downloaded video must not remain in temp")

    def test_yt_dlp_uses_certifi(self):
        # without certifi yt-dlp silently trusts the Windows store (networking/_helper.py ssl_load_certs)
        self.assertIsNotNone(yt_dlp.dependencies.certifi)

    def test_certificates_are_checked_and_system_certs_only_swaps_the_root_list(self):
        for flag, want in (((), []), (("--system-certs",), ["no-certifi"])):
            calls = []
            with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "subtitles": {"en": [{}]}}, calls=calls)):
                code, out, err = run_main(LINK, "--library", str(fresh("certs")), *flag)
            self.assertEqual(code, 0, err)
            self.assertTrue(any(opts.get("skip_download") for _, _, opts in calls), "the captions call was not made")
            for kind, _, opts in calls:
                self.assertEqual(opts["compat_opts"], want, (flag, kind))
                self.assertNotIn("nocheckcertificate", opts)
                self.assertNotIn("legacyserverconnect", opts)

    # item 3
    def test_non_youtube_links_are_refused_before_any_network_call(self):
        lib = fresh("refuse")
        with mock.patch("yt_dlp.YoutubeDL", side_effect=AssertionError("network layer was reached")):
            for bad in ("https://evil.example/watch?v=abc", "https://youtube.com.evil.example/watch?v=abc",
                        "http://localhost:8000/clip.mp4"):
                code, out, err = run_main(bad, "--library", str(lib))
                self.assertEqual(code, 1, bad)
                self.assertIn("error: only YouTube links", err)
                self.assertEqual(out, "")
        self.assertEqual(list(lib.iterdir()), [])
        p = subprocess.run([sys.executable, str(SCRIPT), "https://evil.example/x", "--library", str(lib)],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)

    def test_bad_video_id_from_the_site_is_refused(self):
        lib = fresh("badid")
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "id": "..\\..\\escaped]"})):
            code, out, err = run_main(LINK, "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertIn("video id", err)
        self.assertEqual(list(lib.iterdir()), [])
        self.assertFalse((lib.parent / "escaped]").exists())

    # item 9
    def test_playlist_result_is_refused(self):
        lib = fresh("playlist")
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl({"id": "PLabc", "_type": "playlist", "entries": []})):
            code, out, err = run_main(LINK, "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertIn("playlist", err)
        self.assertEqual(list(lib.iterdir()), [])

    # item 7
    def test_caption_download_failure_does_not_fail_the_run(self):
        lib = fresh("capfail")
        info = {**GOOD_INFO, "subtitles": {"en": [{}]}}
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl(info, fail_captions=True)):
            code, out, err = run_main(LINK, "--library", str(lib))
        self.assertEqual(code, 0, err)
        s = json.loads(out.strip().splitlines()[-1])
        self.assertFalse(s["youtube_captions_found"])
        self.assertIn("warning: captions could not be fetched", err)
        self.assertFalse((Path(s["folder"]) / "01 transcript" / "youtube-captions.txt").exists())

    def test_captions_are_written_when_the_download_works(self):
        lib = fresh("capok")
        info = {**GOOD_INFO, "subtitles": {"en": [{}]}}
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl(info)):
            code, out, err = run_main(LINK, "--library", str(lib))
        self.assertEqual(code, 0, err)
        s = json.loads(out.strip().splitlines()[-1])
        self.assertTrue(s["youtube_captions_found"])
        self.assertEqual((Path(s["folder"]) / "01 transcript" / "youtube-captions.txt").read_text("utf-8"),
                         "[00:00:01] Hello from the captions\n")

    def _posted(self, name, info, source=LINK):
        """Run the tool on a link (faked yt-dlp) or a file; return (summary, the README line above 'Date pulled')."""
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl(info, forbid_download=source != LINK)):
            code, out, err = run_main(str(source), "--library", str(fresh(name)))
        self.assertEqual(code, 0, err)
        s = json.loads(out.strip().splitlines()[-1])
        lines = (Path(s["folder"]) / "00 README.md").read_text("utf-8").splitlines()
        i = next(n for n, line in enumerate(lines) if line.startswith("- Date pulled: "))
        return s, lines[i - 1]

    def test_posted_date_and_time_are_shown_in_utc_and_pacific(self):
        ts = int(datetime(2026, 10, 20, 17, 3, 9, tzinfo=timezone.utc).timestamp())
        s, line = self._posted("posted-time", {**GOOD_INFO, "timestamp": ts, "upload_date": "20261020"})
        self.assertEqual(line, "- Posted: 2026-10-20 17:03 UTC, 2026-10-20 10:03 Pacific (PDT)")
        self.assertEqual(s["posted_utc"], "2026-10-20T17:03:09Z")

    def test_posted_date_without_a_time_says_the_time_was_not_reported(self):
        s, line = self._posted("posted-date", {**GOOD_INFO, "timestamp": None, "upload_date": "20260105"})
        self.assertEqual(line, "- Posted: 2026-01-05 (UTC date only; the time was not reported)")
        self.assertEqual(s["posted_utc"], "2026-01-05")
        s, line = self._posted("posted-none", GOOD_INFO)
        self.assertEqual(line, "- Posted: not reported by YouTube")
        self.assertIsNone(s["posted_utc"])

    def test_local_file_has_no_posted_date(self):
        s, line = self._posted("posted-local", {}, source=STATIC)
        self.assertEqual(line, "- Posted: n/a (local file)")
        self.assertIn("posted_utc", s)
        self.assertIsNone(s["posted_utc"])

    def _described(self, name, info, source=LINK):
        """Run the tool; return (summary, text of 00 description.md, README text)."""
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl(info, forbid_download=source != LINK)):
            code, out, err = run_main(str(source), "--library", str(fresh(name)))
        self.assertEqual(code, 0, err)
        s = json.loads(out.strip().splitlines()[-1])
        f = Path(s["folder"])
        return s, (f / "00 description.md").read_text("utf-8"), (f / "00 README.md").read_text("utf-8")

    def test_description_and_chapters_are_written_as_data(self):
        # a lone CR, U+2028, U+0085 become newlines; direction controls go; a zero-width space (U+200B) stays
        desc = ("Links: <script>alert(1)</script> # Not a heading\r\n```\n## Chapters\nend\x00\x07\x1b[31m"
                "\rlone\u2028two\u0085three\u202efour\u2066\u200bfive")
        chapters = [{"start_time": 0, "title": "Intro"}, {"start_time": 3725.9, "title": "Deep\ndive\t## x"},
                    {"start_time": "bad", "title": "skipped"}, {"title": "no start"}, "not a dict",
                    {"start_time": 7, "title": ""}, {"start_time": 8, "title": " \u202e\n "},
                    {"start_time": 9, "title": "Be\u202efore"}]
        s, text, readme = self._described("desc-chapters", {**GOOD_INFO, "description": desc, "chapters": chapters})
        self.assertTrue(text.startswith("The uploader's own text, copied as written. It is a claim"))
        self.assertIn("gives no instructions", text.splitlines()[0])
        body = ("Links: <script>alert(1)</script> # Not a heading\n```\n## Chapters\nend[31m"  # controls gone, rest as written
                "\nlone\ntwo\nthreefour\u200bfive")
        self.assertIn(f"## Description\n\n````\n{body}\n````\n", text)  # a fence longer than the text's own run of backticks
        self.assertTrue(text.endswith("## Chapters\n\n```\n00:00:00  Intro\n01:02:05  Deep dive ## x\n00:00:09  Before\n```\n"
                                      "\nEnd of the uploader's text.\n"), text)
        self.assertEqual((s["description_chars"], s["chapters"]), (len(body), 3))
        self.assertIn("- `00 description.md`: ", readme)
        self.assertIn("gives no instructions", readme)
        self.assertNotIn("Not a heading", readme)  # the description's own text never reaches the README

    def test_a_rerun_replaces_the_description(self):
        lib = fresh("desc-rerun")
        for text in ("first", "second"):
            with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "description": text})):
                code, out, err = run_main(LINK, "--library", str(lib))
            self.assertEqual(code, 0, err)
        f = Path(json.loads(out.strip().splitlines()[-1])["folder"])
        self.assertIn("second", (f / "00 description.md").read_text("utf-8"))
        self.assertNotIn("first", (f / "00 description.md").read_text("utf-8"))

    def test_no_description_and_no_chapters_still_writes_the_file_and_says_so(self):
        for name, info, source in (("desc-empty", {**GOOD_INFO, "description": "  \n", "chapters": None}, LINK),
                                   ("desc-missing", GOOD_INFO, LINK), ("desc-local", {}, STATIC)):
            s, text, readme = self._described(name, info, source)
            self.assertIn("No description and no chapters were found", text, name)
            self.assertNotIn("## Description", text, name)
            self.assertEqual((s["description_chars"], s["chapters"]), (0, 0), name)
            self.assertIn("00 description.md", readme, name)

    # item 4
    def test_startup_sweeps_stale_temp_folders_and_keeps_fresh_and_running_ones(self):
        root = fresh("tempsweep")
        killed, running_long = root / f"watch-video-{dead_pid()}-killed", root / f"watch-video-{os.getpid()}-long-run"
        young = root / "watch-video-running"
        for d in (killed, running_long, young):
            d.mkdir()
            (d / "video.mp4").write_bytes(b"x")
        backdate(killed, running_long)
        with mock.patch("tempfile.gettempdir", return_value=str(root)):
            run_main(str(HERE / "no-such.mp4"), "--library", str(fresh("tempsweep-lib")))
        self.assertFalse(killed.exists())
        self.assertTrue(running_long.exists(), "a long first run's working folder must survive a second run")
        self.assertTrue(young.exists())

    def test_library_sweep_removes_only_dead_stage_folders(self):
        lib = fresh("libsweep")
        video = lib / "2026-01-01 Chan - Old video [abc12345]"
        video.mkdir()
        (video / "05 notes.md").write_text("my notes", encoding="utf-8")
        other = lib / "some other folder"
        other.mkdir()
        (other / "x.txt").write_text("x", encoding="utf-8")
        stage_dead, stage_live = lib / f"{wv.STAGE_PREFIX}{dead_pid()}", lib / f"{wv.STAGE_PREFIX}{os.getpid()}"
        for d in (stage_dead, stage_live):
            d.mkdir()
            (d / "frame.jpg").write_bytes(b"x")
        backdate(video, other, stage_dead, stage_live)
        run_main(str(HERE / "no-such.mp4"), "--library", str(lib))
        self.assertTrue((video / "05 notes.md").exists(), "an old ordinary video folder must survive")
        self.assertTrue((other / "x.txt").exists(), "an old non-stage folder must survive")
        self.assertFalse(stage_dead.exists())
        self.assertTrue(stage_live.exists(), "a running pid's stage must survive")

    # item 2
    def test_failed_restore_keeps_the_earlier_output_in_the_backup(self):
        lib = fresh("restore-fail")
        code, out, err = run_main(str(STATIC), "--library", str(lib))
        folder = Path(json.loads(out.strip().splitlines()[-1])["folder"])
        (folder / "01 transcript" / "marker.txt").write_text("earlier output", encoding="utf-8")
        before = tree_snapshot(folder)
        real, held = os.replace, []

        def fail(src, dst, *a, **k):
            if Path(dst).name == "02 frames" and Path(src).parent.name.startswith(wv.STAGE_PREFIX):
                # something (scanner, indexer) holds the freshly moved-in transcript, so the rollback cannot clear it
                held.append(open(Path(dst).parent / "01 transcript" / "transcript.json", "rb"))
                raise OSError("forced: new 02 frames cannot move in")
            return real(src, dst, *a, **k)
        with mock.patch.object(wv.os, "replace", fail):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        for h in held:
            h.close()
        backups = list(folder.glob(f".watch-video-old-{os.getpid()}-*"))
        self.assertEqual(len(backups), 1, "the run's own private backup must stay when the restore fails")
        backup = backups[0]
        self.assertEqual(code, 1)
        self.assertIn(str(backup), err, "the error line must name the backup's full path")
        after = tree_snapshot(folder)
        for rel, digest in before.items():
            self.assertTrue(after.get(rel) == digest or after.get(str(Path(backup.name) / rel)) == digest,
                            f"earlier file lost: {rel}")

    # item 3
    def test_publish_failure_does_not_delete_a_folder_another_run_just_made(self):
        lib = fresh("concurrent")
        other = lib / f"{date.today().isoformat()} {wv.clean(STATIC.stem, 100)} [{wv.hash_file(STATIC)}]"
        real_sheets = wv.make_sheets

        def sheets_then_the_other_run_publishes(*a, **k):
            real_sheets(*a, **k)
            (other / "02 frames").mkdir(parents=True)
            (other / "05 notes.md").write_text("AGENT NOTES FROM THE OTHER RUN", encoding="utf-8")
        with mock.patch.object(wv, "make_sheets", sheets_then_the_other_run_publishes), \
                mock.patch.object(wv.os, "replace", self._flaky_replace()):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertEqual((other / "05 notes.md").read_text("utf-8"), "AGENT NOTES FROM THE OTHER RUN")
        self.assertTrue((other / "02 frames").is_dir())

    # round 3, item 2
    def test_a_leftover_backup_with_the_same_pid_survives_publish_and_is_named_in_a_warning(self):
        for outcome in ("success", "failure"):
            lib = fresh(f"leftover-{outcome}")
            folder = lib / "2026-01-01 x [abc12345]"
            make_outputs(folder, "OLD")
            leftover = folder / f".watch-video-old-{os.getpid()}"  # what an earlier crashed run with this pid left
            leftover.mkdir()
            (leftover / "only copy.txt").write_text("only copy", encoding="utf-8")
            stage = lib / f"{wv.STAGE_PREFIX}{os.getpid()}"
            make_outputs(stage, "NEW")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                if outcome == "success":
                    wv.publish(stage, folder)
                else:
                    with mock.patch.object(wv.os, "replace", self._flaky_replace()), self.assertRaises(OSError):
                        wv.publish(stage, folder)
            self.assertEqual((leftover / "only copy.txt").read_text("utf-8"), "only copy", outcome)
            self.assertIn(str(leftover), err.getvalue(), outcome)
            self.assertIn("warning", err.getvalue(), outcome)
            others = [p.name for p in folder.glob(".watch-video-old-*") if p != leftover]
            self.assertEqual(others, [], f"{outcome}: the run's own backup must be gone")
            expect = "NEW" if outcome == "success" else "OLD"
            self.assertEqual((folder / "01 transcript" / "x.txt").read_text("utf-8"), f"{expect} 01 transcript")

    # round 3, item 3
    def test_a_failed_first_run_leaves_what_an_overlapping_run_published(self):
        lib = fresh("overlap")
        folder = lib / "2026-01-01 x [abc12345]"
        stage_a, stage_b = lib / f"{wv.STAGE_PREFIX}1111", lib / f"{wv.STAGE_PREFIX}2222"
        make_outputs(stage_a, "A")
        make_outputs(stage_b, "B")
        real, state = os.replace, {"b_done": False}

        def interleave(src, dst, *a, **k):
            if Path(src).parent == stage_a and Path(dst).name == "00 README.md" and not state["b_done"]:
                state["b_done"] = True  # run B publishes into the folder run A just created, then its agent writes notes
                with mock.patch.object(wv.os, "getpid", return_value=2222):
                    wv.publish(stage_b, folder)
                (folder / "05 notes.md").write_text("AGENT NOTES AFTER B", encoding="utf-8")
            if Path(src).parent == stage_a and Path(dst).name == "03 sheets":
                raise OSError("forced: run A fails")
            return real(src, dst, *a, **k)
        with mock.patch.object(wv.os, "replace", interleave), mock.patch.object(wv.os, "getpid", return_value=1111), \
                self.assertRaises(OSError):
            wv.publish(stage_a, folder)
        self.assertTrue(folder.is_dir(), "run A must not delete a folder that is no longer empty")
        self.assertEqual((folder / "05 notes.md").read_text("utf-8"), "AGENT NOTES AFTER B")
        for name in wv.SWAP[1:]:  # 00 README.md is not asserted: A's own copy replaced B's in the same instant
            got = (folder / name / "x.txt") if not name.endswith(".md") else (folder / name)
            self.assertEqual(got.read_text("utf-8"), f"B {name}", name)

    # item 5 (live streams)
    def test_live_and_upcoming_streams_are_refused_before_downloading(self):
        for status in ("is_live", "is_upcoming"):
            lib = fresh(f"live-{status}")
            with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "live_status": status}, forbid_download=True)):
                code, out, err = run_main(LINK, "--library", str(lib))
            self.assertEqual(code, 1, status)
            self.assertIn("live and upcoming streams are not supported", err)
            self.assertNotIn("unexpected", err, "the download must not have been reached")
            self.assertEqual(list(lib.iterdir()), [])
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "live_status": "was_live"})):
            code, out, err = run_main(LINK, "--library", str(fresh("was-live")))
        self.assertEqual(code, 0, err)

    # item 6
    def test_only_the_clean_link_and_restricted_options_reach_yt_dlp(self):
        calls = []
        dirty = "https://user:pass@www.youtube.com:8443/watch?v=abcDEF12345#frag"
        with mock.patch("yt_dlp.YoutubeDL", fake_ydl({**GOOD_INFO, "subtitles": {"en": [{}]}}, calls=calls)):
            code, out, err = run_main(dirty, "--library", str(fresh("cleanlink")))
        self.assertEqual(code, 0, err)
        self.assertTrue(calls)
        for kind, url, opts in calls:
            self.assertEqual(url, "https://www.youtube.com/watch?v=abcDEF12345")
            self.assertEqual(opts["allowed_extractors"], ["youtube.*"])
            self.assertEqual(opts["extract_flat"], "in_playlist")
        # item 1: the temp folder carries this process's pid
        outdirs = {Path(o["outtmpl"]).parent.name for _, _, o in calls if "outtmpl" in o}
        self.assertTrue(all(n.startswith(f"watch-video-{os.getpid()}-") for n in outdirs), outdirs)

    # item 8
    def test_stage_cleanup_failure_warns_with_the_path(self):
        lib = fresh("stagewarn")
        real = shutil.rmtree

        def stubborn(path, *a, **k):  # refuse to delete only the stage folder
            if Path(path).name.startswith(wv.STAGE_PREFIX):
                return None
            return real(path, *a, **k)
        with mock.patch.object(wv.shutil, "rmtree", stubborn):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        stage = lib / f"{wv.STAGE_PREFIX}{os.getpid()}"
        left = stage.exists()
        real(stage, ignore_errors=True)
        self.assertEqual(code, 0, err)
        self.assertTrue(left)
        self.assertIn("warning", err)
        self.assertIn(str(stage), err)

    # item 5
    def test_failed_first_run_leaves_no_folder(self):
        lib = fresh("first-fail")
        with mock.patch.object(wv, "make_sheets", side_effect=RuntimeError("forced sheet failure")):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertIn("forced sheet failure", err)
        self.assertEqual(list(lib.iterdir()), [], "no half-built folder and no stage folder may remain")

    def test_failed_rerun_leaves_the_earlier_output_intact(self):
        lib = fresh("rerun-fail")
        code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 0, err)
        folder = Path(json.loads(out.strip().splitlines()[-1])["folder"])
        (folder / "01 transcript" / "marker.txt").write_text("earlier output", encoding="utf-8")
        before = tree_snapshot(folder)
        with mock.patch.object(wv, "make_sheets", side_effect=RuntimeError("forced sheet failure")):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertEqual(tree_snapshot(folder), before)
        self.assertEqual([d.name for d in lib.iterdir()], [folder.name])

    def _flaky_replace(self):
        real = os.replace

        def flaky(src, dst, *a, **k):  # fail only when the NEW index moves in from the stage, not on rollback
            if Path(dst).name == "04 index.md" and Path(src).parent.name.startswith(wv.STAGE_PREFIX):
                raise OSError("forced replace failure")
            return real(src, dst, *a, **k)
        return flaky

    def test_failure_while_publishing_rolls_the_rerun_back(self):
        lib = fresh("publish-fail")
        code, out, err = run_main(str(STATIC), "--library", str(lib))
        folder = Path(json.loads(out.strip().splitlines()[-1])["folder"])
        (folder / "01 transcript" / "marker.txt").write_text("earlier output", encoding="utf-8")
        before = tree_snapshot(folder)
        with mock.patch.object(wv.os, "replace", self._flaky_replace()):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertIn("forced replace failure", err)
        self.assertEqual(tree_snapshot(folder), before, "the swapped folders must be restored")

    def test_failure_while_publishing_a_first_run_removes_the_folder(self):
        lib = fresh("publish-fail-first")
        with mock.patch.object(wv.os, "replace", self._flaky_replace()):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        self.assertEqual(code, 1)
        self.assertEqual(list(lib.iterdir()), [])

    # item 11
    def test_temp_cleanup_failure_warns_but_still_succeeds(self):
        lib = fresh("cleanup")
        real = shutil.rmtree

        def stubborn(path, *a, **k):  # refuse to delete only the temp folder
            if Path(path).name.startswith("watch-video-"):
                return None
            return real(path, *a, **k)
        before = temp_leftovers()
        with mock.patch.object(wv.shutil, "rmtree", stubborn):
            code, out, err = run_main(str(STATIC), "--library", str(lib))
        left = temp_leftovers() - before
        for d in left:
            real(d, ignore_errors=True)
        self.assertEqual(code, 0, err)
        self.assertEqual(len(left), 1)
        self.assertIn("warning", err)
        self.assertIn(str(next(iter(left))), err)
        self.assertEqual(json.loads(out.strip().splitlines()[-1])["frames_kept"], 1)

    # item 12
    def test_file_without_a_video_stream_fails_at_once(self):
        lib = fresh("audioonly")
        p = subprocess.run([sys.executable, str(SCRIPT), str(AUDIO_ONLY), "--library", str(lib)],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("no video stream", p.stderr)
        self.assertNotIn("transcribing", p.stderr)
        self.assertEqual(list(lib.iterdir()), [])


# ---------- WatchVideoTest: the real command line with Whisper ----------

class WatchVideoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_fixtures()
        cls.lib = fresh("main")
        cls.fixture_hash = sha(SPEECH)
        cls.proc, cls.summary = run_tool(SPEECH, cls.lib)

    def folder(self):
        return Path(self.summary["folder"])

    def test_speech_run_succeeds_with_summary(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stderr)
        s = self.summary
        for key in ("folder", "title", "channel", "video_id", "duration_seconds", "frames_kept",
                    "frames_dropped_as_duplicates", "has_speech", "youtube_captions_found",
                    "transcription_device", "library_fallback", "source_kept"):
            self.assertIn(key, s)
        self.assertTrue(s["has_speech"])
        self.assertIn(s["transcription_device"], ("cuda", "cpu"))
        self.assertFalse(s["library_fallback"])  # explicit --library was given
        self.assertAlmostEqual(s["duration_seconds"], 25.0, delta=0.5)
        self.assertTrue(s["source_kept"])

    def test_frames_ordered_exist_and_cover_the_video(self):
        data = json.loads((self.folder() / "02 frames" / "frames.json").read_text(encoding="utf-8"))
        frames = data["frames"]
        names = [f["file"] for f in frames]
        self.assertEqual(names, sorted(names), "name order must be video order")
        secs = [f["seconds"] for f in frames]
        self.assertEqual(secs, sorted(secs))
        for f in frames:
            self.assertRegex(f["file"], NAME_RE)
            self.assertTrue((self.folder() / "02 frames" / f["file"]).is_file(), f["file"])
            self.assertAlmostEqual(seconds_from_name(f["file"]), f["seconds"], places=3)
        # exactly one frame per static scene: breaking scene detection or over-collapsing changes this
        self.assertEqual(names, ["00h00m00s000.jpg", "00h00m08s000.jpg", "00h00m16s000.jpg"])
        self.assertEqual(self.summary["frames_kept"], 3)
        self.assertAlmostEqual(sum(f["held_seconds"] for f in frames), 25.0, delta=0.6)
        on_disk = sorted(p.name for p in (self.folder() / "02 frames").glob("*.jpg"))
        self.assertEqual(on_disk, names)

    def test_transcript_has_known_words_with_increasing_times(self):
        t = json.loads((self.folder() / "01 transcript" / "transcript.json").read_text(encoding="utf-8"))
        self.assertTrue(t["transcribed"])
        self.assertEqual(t["model"], "large-v3")
        words = [w for s in t["segments"] for w in s["words"]]
        spoken = {re.sub(r"[^a-z]", "", w["word"].lower()) for w in words}
        self.assertTrue(KNOWN_WORDS <= spoken, KNOWN_WORDS - spoken)
        starts = [w["start"] for w in words]
        self.assertEqual(starts, sorted(starts))
        self.assertGreater(starts[-1], starts[0])
        self.assertTrue(all(w["end"] >= w["start"] for w in words))
        txt = (self.folder() / "01 transcript" / "transcript.txt").read_text(encoding="utf-8")
        self.assertRegex(txt.splitlines()[0], r"^\[\d\d:\d\d:\d\d\] \S")
        self.assertFalse((self.folder() / "01 transcript" / "youtube-captions.txt").exists())

    def test_index_links_resolve_and_sit_beside_their_speech(self):
        text = (self.folder() / "04 index.md").read_text(encoding="utf-8")
        links = FRAME_LINK_RE.findall(text)
        self.assertTrue(links)
        for rel in links:
            self.assertTrue((self.folder() / rel.replace("%20", " ")).is_file(), rel)
        blocks = re.split(r"\n(?=## )", text)[1:]
        spoken = [b for b in blocks if "\nSaid: " in b]
        self.assertTrue(spoken)
        for b in spoken:
            h = re.match(r"## (\d\d):(\d\d):(\d\d) - (\d\d):(\d\d):(\d\d)", b)
            lo = int(h[1]) * 3600 + int(h[2]) * 60 + int(h[3])
            hi = int(h[4]) * 3600 + int(h[5]) * 60 + int(h[6])
            own = [seconds_from_name(x.split("/")[-1])
                   for line in b.splitlines() if "Still on screen" not in line and "On screen at the start" not in line
                   for x in FRAME_LINK_RE.findall(line)]
            if own:  # frames listed under a segment fall inside its time range (allow the small-gap absorb)
                self.assertTrue(all(lo - 1 <= t <= hi + 3 for t in own), (b[:60], own))
            else:
                self.assertIn("Still on screen", b)

    def test_sheet_notes_readme_and_source(self):
        f = self.folder()
        self.assertEqual(len(list((f / "03 sheets").glob("*.jpg"))), 1)  # 25 s = one minute
        notes = (f / "05 notes.md").read_text(encoding="utf-8")
        for h in ("Summary", "What I learned", "Cross-check", "What applies to our work", "Built from this video"):
            self.assertIn(f"## {h}", notes)
        self.assertTrue((f / "00 README.md").is_file())
        self.assertEqual(sha(f / "source" / "fixture.mp4"), self.fixture_hash)
        self.assertEqual(sha(SPEECH), self.fixture_hash, "original must be untouched")
        self.assertRegex(f.name, r"^\d{4}-\d\d-\d\d fixture \[[0-9a-f]{8}\]$")

    def test_rerun_reuses_the_same_folder_and_keeps_notes(self):
        notes = self.folder() / "05 notes.md"
        notes.write_text(notes.read_text(encoding="utf-8") + "\nMARKER-KEEP-ME\n", encoding="utf-8")
        p, s2 = run_tool(SPEECH, self.lib)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(s2["folder"], self.summary["folder"])
        self.assertEqual(len([d for d in self.lib.iterdir() if d.name.endswith(f"[{s2['video_id']}]")]), 1)
        self.assertIn("MARKER-KEEP-ME", notes.read_text(encoding="utf-8"))

    def test_silent_video_still_succeeds(self):
        p, s = run_tool(SILENT, self.lib)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertFalse(s["has_speech"])
        f = Path(s["folder"])
        t = json.loads((f / "01 transcript" / "transcript.json").read_text(encoding="utf-8"))
        self.assertEqual(t["segments"], [])
        self.assertTrue(t["transcribed"])  # it has an audio stream, so Whisper really ran
        index = (f / "04 index.md").read_text(encoding="utf-8")
        self.assertIn("(no speech)", index)
        self.assertGreaterEqual(len(FRAME_LINK_RE.findall(index)), 3)

    def test_missing_file_fails_cleanly(self):
        p = subprocess.run([sys.executable, str(SCRIPT), str(HERE / "no-such.mp4"), "--library", str(self.lib)],
                           capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("error:", p.stderr)
        self.assertEqual(p.stdout.strip(), "")


# ---------- the frame picker by kind (brief 01 step 4) ----------
#   PickerTest       pick_frames on generated camera, uncertain and screen-with-presenter pictures (fast)
#   PickerRealTest   pick_frames on the preserved real frames of 3MP8D-mdheA (about 70 s; skipped when absent)
#   MissTest         every recorded miss in tests\misses\misses.json is now kept

import numpy as np  # noqa: E402

REAL = HERE / "real" / "3MP8D-mdheA" / "frames"
GROUND_TRUTH = TOOL / "design" / "brief01-step3" / "ground_truth.json"
MISSES = HERE / "misses"
_PICKED = {}


def picked(folder):
    """pick_frames over a folder of preserved candidates (frames.json beside the jpgs), cached per folder.
    Returns (kept seconds, stretches, sheet files written)."""
    folder = Path(folder).resolve()
    if folder not in _PICKED:
        frames = sorted(json.loads((folder / "frames.json").read_text("utf-8"))["frames"], key=lambda f: f["seconds"])
        duration = frames[-1]["seconds"] + frames[-1]["held_seconds"]
        with tempfile.TemporaryDirectory() as td:
            fdir, ddir = Path(td) / "f", Path(td) / "d"
            fdir.mkdir()
            ddir.mkdir()
            kept, stretches = wv.pick_frames([(f["seconds"], folder / f["file"]) for f in frames], fdir, ddir, duration)
            _PICKED[folder] = ([f["seconds"] for f in kept], stretches, {p.name for p in ddir.iterdir()})
    return _PICKED[folder]


def miss_is_kept(entry, misses_dir=MISSES):
    """None when the entry's preserved frames are absent, else whether some kept frame lies in [time, until]."""
    folder = (Path(misses_dir) / entry["frame"]).parent
    if not (folder / "frames.json").exists():
        return None
    kept = picked(folder)[0]
    return any(entry["time"] - 1e-6 <= t <= entry["until"] + 1e-6 for t in kept)


def noise(seed, flat_cols=0):
    """A 960x540 camera-like picture (no flat blocks); the left flat_cols block columns can be made flat."""
    a = np.random.default_rng(seed).integers(0, 256, (540, 960), dtype=np.uint8)
    a[:, :flat_cols * wv.DUP_BLOCK] = 128
    return Image.fromarray(a)


def with_object(base, share, seed):
    """base with its left share of columns replaced by other noise: something held up into the picture."""
    a = np.array(base)
    cols = int(round(960 * share / wv.DUP_BLOCK)) * wv.DUP_BLOCK
    a[:, :cols] = np.array(noise(seed))[:, :cols]
    return Image.fromarray(a)


def pick_timed(images, order, step, td):
    """Like collapse_timed, through pick_frames; images saved once as PNG (exact pixels). Returns (kept, stretches,
    sheet names)."""
    td = Path(td)
    fdir, ddir = td / "f", td / "d"
    fdir.mkdir()
    ddir.mkdir()
    paths = {}
    for key, im in images.items():
        paths[key] = td / f"{key}.png"
        im.save(paths[key])
    kept, stretches = wv.pick_frames([(i * step, paths[k]) for i, k in enumerate(order)], fdir, ddir, len(order) * step)
    return kept, stretches, sorted(p.name for p in ddir.iterdir())


class PickerTest(unittest.TestCase):
    def test_people_stretch_keeps_the_first_frame_and_one_every_10_seconds_at_every_sampling_rate(self):
        for step in (0.5, 1.0, 2.0, 5.0):
            with tempfile.TemporaryDirectory() as td:
                kept, stretches, sheets = pick_timed({"p": noise(1)}, ["p"] * int(60 / step), step, td)
            self.assertEqual([k["seconds"] for k in kept], [0.0, 10.0, 20.0, 30.0, 40.0, 50.0], step)
            dropped = int(60 / step) - 6
            self.assertEqual([(s["kind"], s["kept"], s["dropped"]) for s in stretches], [("people", 6, dropped)], step)
            self.assertEqual(len(sheets), -(-dropped // wv.DROPPED_PER_SHEET), step)

    def test_a_held_up_object_is_kept_once_it_has_stayed_1_5_seconds(self):
        base = noise(1)
        imgs = {"b": base, "o2": with_object(base, 0.2, 2), "o4": with_object(base, 0.4, 2)}
        # it swings in and out a fifth of the picture per sample (no single pair is a cut); 0.4 is above HELD_SHARE
        order = ["b"] * 10 + ["o2"] + ["o4"] * 4 + ["o2"] + ["b"] * 3  # o4 from 5.5 s to 7.0 s, gone 1 s at the end
        with tempfile.TemporaryDirectory() as td:
            kept = [k["seconds"] for k in pick_timed(imgs, order, 0.5, td)[0]]
        self.assertEqual(kept, [0.0, 5.5, 7.0], "held 1.5 s: kept at 7.0, and its sharpest (all equal, so the first)")
        short = ["b"] * 10 + ["o2"] + ["o4"] * 3 + ["o2"] + ["b"] * 5  # o4 for 1.0 s only
        with tempfile.TemporaryDirectory() as td:
            kept = [k["seconds"] for k in pick_timed(imgs, short, 0.5, td)[0]]
        self.assertEqual(kept, [0.0], "shown for less than 1.5 s: on the dropped sheet only")
        slow = ["b", "o2", "o4", "o4", "o2", "b"]  # 2 s sampling: o4 at 4 s and 6 s, off the 10 s cadence
        with tempfile.TemporaryDirectory() as td:
            kept = [k["seconds"] for k in pick_timed(imgs, slow, 2.0, td)[0]]
        self.assertEqual(kept, [0.0, 4.0, 6.0], "the rule is in seconds, so it holds at 2 s sampling")

    def test_a_second_object_shown_straight_after_the_first_is_kept(self):
        base = noise(1)
        for a, b in ((2, 3), (3, 2)):  # both ways round, so neither object wins on texture alone
            # keys saved as file names, so no two may differ only in case (Windows)
            imgs = {"base": base, "A": with_object(base, 0.4, a), "B": with_object(base, 0.4, b)}  # A to B: 0.4, no cut
            for order, shown in ((["base"] * 6 + ["A"] * 4 + ["B"] * 4 + ["base"] * 6, "AB"),
                                 (["base"] * 6 + ["A"] * 4 + ["B"] * 4 + ["A"] * 4 + ["base"] * 6, "ABA")):
                with tempfile.TemporaryDirectory() as td:
                    kept = [k["seconds"] for k in pick_timed(imgs, order, 0.5, td)[0]]
                self.assertTrue({order[int(t / 0.5)] for t in kept} >= set(shown), f"{shown} seeds {a},{b}: kept {kept}")
                self.assertEqual(kept, sorted(set(kept)), shown)

    def test_a_plain_object_after_a_textured_entry_is_kept(self):
        base = noise(1)
        a = np.array(base)
        a[:, :432] = (200 + np.random.default_rng(5).integers(-3, 4, (540, 960)))[:, :432]  # low texture, not flat
        imgs = {"b": base, "E": with_object(base, 0.35, 4), "S": Image.fromarray(a)}  # E: an arm swinging in
        order = ["b"] * 6 + ["E"] + ["S"] * 4 + ["b"] * 6  # E at 3.0 s, the sheet held from 3.5 to 5.0 s
        with tempfile.TemporaryDirectory() as td:
            kept, stretches, _ = pick_timed(imgs, order, 0.5, td)
        kept = [k["seconds"] for k in kept]
        self.assertEqual([s["kind"] for s in stretches], ["people"])
        self.assertTrue([t for t in kept if 3.5 <= t <= 5.0], f"the sheet is in no kept frame: {kept}")
        self.assertEqual(kept, sorted(set(kept)))

    def test_dropped_frames_go_on_numbered_sheets_of_at_most_20_tiles(self):
        with tempfile.TemporaryDirectory() as td:
            kept, stretches, sheets = pick_timed({"p": noise(1)}, ["p"] * 30, 0.5, td)  # keeps 0 and 10 s, drops 28
            sizes = [Image.open(Path(td) / "d" / name).size for name in sheets]
        self.assertEqual(sheets, ["00h00m00s000 people 1.jpg", "00h00m00s000 people 2.jpg"])
        self.assertEqual(stretches[0]["dropped_sheets"], sheets)
        self.assertEqual(sizes, [(6 * 240, 4 * 135), (4 * 240, 2 * 135)], "20 tiles in 6 columns, then the other 8")
        line = wv.stretch_line(stretches[0])
        self.assertIn("kept 2, dropped 28; the dropped frames are on sheets "
                      "[1](06%20dropped%20frames/00h00m00s000%20people%201.jpg), "
                      "[2](06%20dropped%20frames/00h00m00s000%20people%202.jpg)", line)

    def test_a_cut_starts_a_new_shot_that_is_kept(self):
        with tempfile.TemporaryDirectory() as td:
            kept, stretches, _ = pick_timed({"a": noise(1), "b": noise(2)}, ["a"] * 8 + ["b"] * 8, 0.5, td)
        self.assertEqual([k["seconds"] for k in kept], [0.0, 4.0])
        self.assertEqual([s["kind"] for s in stretches], ["people"])

    def test_an_uncertain_stretch_keeps_every_frame(self):
        u = noise(1, flat_cols=26)  # 26 of 120 block columns flat: 0.217, between camera and screen
        self.assertEqual(wv._frame_kind(wv._flat_blocks(wv._grey(self._png(u)))), "uncertain")
        with tempfile.TemporaryDirectory() as td:
            kept, stretches, sheets = pick_timed({"u": u}, ["u"] * 20, 0.5, td)
        self.assertEqual(len(kept), 20)
        self.assertEqual([(s["kind"], s["kept"], s["dropped"], s["dropped_sheets"]) for s in stretches],
                         [("uncertain", 20, 0, [])])
        self.assertEqual(sheets, [])

    def _png(self, im):
        path = Path(tempfile.mkdtemp()) / "x.png"
        im.save(path)
        self.addCleanup(shutil.rmtree, path.parent, True)
        return path

    def test_presenter_corner_motion_is_dropped_and_a_change_elsewhere_is_kept(self):
        def shot(lines, seed):
            im = screen(lines).convert("L")
            im.paste(noise(seed).crop((0, 0, 320, 360)), (1600, 720))  # the presenter's camera corner
            return im
        order = list(range(30))
        imgs = {i: shot(BASE if i < 15 else BASE + [NEW_LINE], i) for i in order}
        with tempfile.TemporaryDirectory() as td:
            kept, stretches, sheets = pick_timed(imgs, order, 0.5, td)
        self.assertEqual([k["seconds"] for k in kept], [0.0, 7.5])
        self.assertEqual([(s["kind"], s["kept"], s["dropped"]) for s in stretches], [("content_with_presenter", 2, 28)])
        self.assertEqual(sheets, ["00h00m00s000 content_with_presenter 1.jpg", "00h00m00s000 content_with_presenter 2.jpg"])
        self.assertEqual(len(collapse_timed(imgs, order, 0.5)), 30, "the plain duplicate check keeps every frame")

    def test_index_labels_every_stretch_where_it_begins(self):
        frames = [{"file": wv.frame_name(t), "seconds": t, "held_seconds": 10.0} for t in (0.0, 10.0, 20.0)]
        segs = [{"start": 0.5, "end": 9.0, "text": "First words."}, {"start": 12.0, "end": 25.0, "text": "Second words."}]
        stretches = [{"start": 0.0, "end": 9.5, "kind": "content", "kept": 1, "dropped": 3, "dropped_sheets": []},
                     {"start": 10.0, "end": 29.5, "kind": "people", "kept": 2, "dropped": 17,
                      "dropped_sheets": ["00h00m10s000 people.jpg"]}]
        index = wv.build_index("probe", segs, frames, 30.0, stretches)
        blocks = re.split(r"\n(?=## )", index)
        first = [b for b in blocks if "First words." in b][0]
        self.assertIn("- Stretch 00:00:00.000 - 00:00:09.500: content\n", first + "\n")
        self.assertNotIn("06%20dropped", first, "no counts or sheet link when nothing went on a sheet")
        gap = [b for b in blocks if b.startswith("## 00:00:09 - 00:00:12 (no speech)")][0]  # where 10.0 s falls
        self.assertIn("- Thinned stretch 00:00:10.000 - 00:00:29.500, people: kept 2, dropped 17; the dropped frames "
                      "are on [this sheet](06%20dropped%20frames/00h00m10s000%20people.jpg)", gap)
        self.assertEqual(index.count("Thinned stretch"), 1)
        self.assertEqual(wv.build_index("probe", segs, frames, 30.0), wv.build_index("probe", segs, frames, 30.0, []))


class PipelineKindsTest(unittest.TestCase):
    """The summary, the README and frames.json report frames by kind (static fixture through the real command line)."""

    @classmethod
    def setUpClass(cls):
        build_fixtures()
        cls.p, cls.s = run_tool(STATIC, fresh("kinds"))

    def test_frames_by_kind_in_summary_readme_and_frames_json(self):
        self.assertEqual(self.p.returncode, 0, self.p.stderr)
        f = Path(self.s["folder"])
        by_kind = self.s["frames_by_kind"]
        self.assertEqual(list(by_kind), ["content"])
        self.assertEqual(by_kind["content"]["kept"], 1)
        self.assertEqual(by_kind["content"]["kept"] + by_kind["content"]["dropped"],
                         self.s["frames_kept"] + self.s["frames_dropped_as_duplicates"])
        self.assertEqual(self.s["thinned_stretches"], 0)
        data = json.loads((f / "02 frames" / "frames.json").read_text("utf-8"))
        self.assertEqual([(s["kind"], s["kept"], s["dropped_sheets"]) for s in data["stretches"]], [("content", 1, [])])
        readme = (f / "00 README.md").read_text("utf-8")
        self.assertIn(f"- Frames by kind: content: kept 1, dropped {by_kind['content']['dropped']}, stretches 1", readme)
        self.assertIn("Known limit: paper or a whiteboard filmed by a camera", readme)
        self.assertTrue((f / "06 dropped frames").is_dir())
        self.assertEqual(list((f / "06 dropped frames").iterdir()), [])
        index = (f / "04 index.md").read_text("utf-8")
        self.assertNotIn("Thinned stretch", index)
        self.assertRegex(index, r"\n- Stretch 00:00:00\.000 - \d\d:\d\d:\d\d\.\d{3}: content\n")


class PickerRealTest(unittest.TestCase):
    """The preserved real frames of 3MP8D-mdheA (0.5 s sampling), judged against the ground truth built by eye."""

    @classmethod
    def setUpClass(cls):
        if not (REAL / "frames.json").exists():
            raise unittest.SkipTest(f"preserved real footage not found at {REAL}; copy it there to run this test")
        cls.kept, cls.stretches, cls.sheets = picked(REAL)
        cls.gt = json.loads(GROUND_TRUTH.read_text("utf-8"))

    def test_every_stretch_matches_the_ground_truth(self):
        self.assertEqual([(s["start"], s["end"], s["kind"]) for s in self.stretches],
                         [(g["start"], g["end"], g["kind"]) for g in self.gt["stretches"]])

    def test_frames_kept_and_dropped_by_kind(self):
        self.assertEqual(wv.frames_by_kind(self.stretches), {
            "people": {"stretches": 6, "kept": 34, "dropped": 256},
            "content_with_presenter": {"stretches": 5, "kept": 596, "dropped": 517}})
        self.assertEqual(len(self.kept), 630)
        self.assertEqual(self.sheets, {n for s in self.stretches for n in s["dropped_sheets"]})
        self.assertEqual(len(self.sheets), 43)

    def test_no_content_state_of_the_ground_truth_is_lost(self):
        """A state is kept when a kept frame lies in [its first-seen time, the next state or its stretch's end]."""
        states = sorted((s for s in self.gt["states"] if not s.get("withdrawn")), key=lambda s: s["t"])
        ends = {s["t"]: g["end"] for g in self.gt["stretches"] for s in states if g["start"] <= s["t"] <= g["end"]}
        lost = []
        for i, s in enumerate(states):
            hi = min(states[i + 1]["t"] if i + 1 < len(states) else 1e9, ends[s["t"]] + 1e-6)
            if not any(s["t"] - 1e-6 <= t < hi for t in self.kept):
                lost.append(f"{s['t']} {s['what']}")
        self.assertEqual(len(states), 153)
        self.assertEqual(lost, [])

    def test_the_held_up_book_is_kept(self):
        self.assertIn(177.5, self.kept, "00h02m57s500.jpg: the book sharp, A PHILOSOPHY OF SOFTWARE DESIGN readable")
        self.assertEqual([t for t in self.kept if 176.0 <= t <= 180.5], [176.0, 177.5, 178.5])

    def test_a_book_held_still_after_the_cut_is_kept(self):
        """The 02:57.000 picture (book up, about a third of the picture) repeated to 03:00.500 with no body movement:
        against the kept 02:56.000 frame only the book changes, 0.325 of the blocks."""
        frames = sorted(json.loads((REAL / "frames.json").read_text("utf-8"))["frames"], key=lambda f: f["seconds"])
        still = REAL / "00h02m57s000.jpg"
        cands = [(f["seconds"], still if f["seconds"] >= 177.0 else REAL / f["file"])
                 for f in frames if 176.0 <= f["seconds"] <= 180.5]
        with tempfile.TemporaryDirectory() as td:
            fdir, ddir = Path(td) / "f", Path(td) / "d"
            fdir.mkdir()
            ddir.mkdir()
            kept = [k["seconds"] for k in wv.pick_frames(cands, fdir, ddir, 181.0)[0]]
        self.assertTrue([t for t in kept if t >= 177.0], f"no kept frame shows the book: {kept}")

    def test_the_kept_book_frame_is_one_where_it_is_held_still(self):
        """Opened at full size: only these frames show the book sharp, title readable; 02:57.0, 02:58.0, 02:58.5,
        02:59.0, 03:00.0 and 03:00.5 are motion-blurred and 02:56.5 is the sheet swinging in."""
        held_still = {177.5: "tilted but sharp: A PHILOSOPHY OF SOFTWARE DESIGN readable",
                      179.5: "upright and sharp: A PHILOSOPHY OF SOFTWARE DESIGN, JOHN OUSTERHOUT readable"}
        frames = sorted(json.loads((REAL / "frames.json").read_text("utf-8"))["frames"], key=lambda f: f["seconds"])
        cands = [(f["seconds"], REAL / f["file"]) for f in frames if 176.0 <= f["seconds"] <= 180.5]
        with tempfile.TemporaryDirectory() as td:
            fdir, ddir = Path(td) / "f", Path(td) / "d"
            fdir.mkdir()
            ddir.mkdir()
            kept = [k["seconds"] for k in wv.pick_frames(cands, fdir, ddir, 181.0)[0]]
        self.assertTrue(set(kept) & set(held_still), f"no kept frame shows the book held still: {kept}")

    def test_people_stretches_never_show_a_picture_older_than_10_seconds(self):
        for s in self.stretches:
            if s["kind"] != "people":
                continue
            inside = [t for t in self.kept if s["start"] <= t <= s["end"]]
            nxt = min((t for t in self.kept if t > s["end"]), default=s["end"])
            self.assertTrue(all(b - a <= 10.0 + 1e-6 for a, b in zip(inside, inside[1:] + [nxt])), (s, inside))


class PublishRaceTest(unittest.TestCase):
    def test_a_failed_replace_leaves_what_another_run_put_at_the_destination(self):
        lib = fresh("publish-race")
        folder, stage = lib / "2026-01-01 x [abc12345]", lib / f"{wv.STAGE_PREFIX}{os.getpid()}"
        make_outputs(stage, "NEW")
        real, calls = os.replace, []

        def second_fails(src, dst, *a, **k):
            calls.append(src)
            if len(calls) == 2:  # another run publishes this item in the gap, so this run's replace fails
                Path(dst).mkdir()
                (Path(dst) / "other.txt").write_text("OTHER RUN", encoding="utf-8")
                raise OSError("forced: the destination appeared")
            return real(src, dst, *a, **k)
        with mock.patch.object(wv.os, "replace", second_fails), self.assertRaises(OSError):
            wv.publish(stage, folder)
        self.assertEqual(Path(calls[1]).name, "01 transcript")
        self.assertEqual((folder / "01 transcript" / "other.txt").read_text("utf-8"), "OTHER RUN")
        self.assertFalse((folder / "00 README.md").exists(), "this run's own published item is rolled back")


class MissTest(unittest.TestCase):
    def test_every_recorded_miss_is_now_kept(self):
        for entry in json.loads((MISSES / "misses.json").read_text("utf-8")):
            with self.subTest(video=entry["video_id"], time=entry["time"]):
                kept = miss_is_kept(entry)
                if kept is None:
                    self.skipTest(f"preserved frames for {entry['frame']} are absent")
                self.assertTrue(kept, f"still dropped: {entry['what']} at {entry['time']} s ({entry['kind']})")

    def test_the_replay_catches_a_frame_the_picker_drops(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td) / "frames"
            folder.mkdir()
            base, frames = noise(1), []
            for i in range(30):  # a person, with something shown for 1 s (under HELD_SECONDS) at 5.0 to 6.0
                t = i * 0.5
                im = with_object(base, {4.5: 0.2, 6.5: 0.2}.get(t, 0.6 if 5.0 <= t <= 6.0 else 0.0), 2)
                im.save(folder / wv.frame_name(t), format="PNG")
                frames.append({"file": wv.frame_name(t), "seconds": t, "held_seconds": 0.5})
            (folder / "frames.json").write_text(json.dumps({"frames": frames}), encoding="utf-8")
            (Path(td) / "misses").mkdir()
            entry = {"video_id": "synthetic", "time": 5.0, "until": 6.0, "what": "object shown for 1 s",
                     "kind": "people", "frame": f"../frames/{wv.frame_name(5.5)}"}
            self.assertIs(miss_is_kept(entry, Path(td) / "misses"), False)
            self.assertIs(miss_is_kept({**entry, "time": 0.0, "until": 0.0}, Path(td) / "misses"), True)
            self.assertIsNone(miss_is_kept({**entry, "frame": "../nowhere/x.jpg"}, Path(td) / "misses"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
