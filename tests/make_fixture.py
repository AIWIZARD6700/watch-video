"""Builds the test fixtures with ffmpeg and Windows speech synthesis (Windows only: System.Speech).

fixture.mp4                25 s, three static scenes (red 0-8 s, green 8-16 s, blue 16-25 s) plus spoken English.
fixture_silent.mp4         same video with a silent audio track.
fixture_static_noaudio.mp4 10 s of one unchanging grey picture, no audio stream.
fixture_jitter_noaudio.mp4 30 s at 10 fps of a stripe pattern that jumps every 2nd frame (ffmpeg scene score high 5 times a second), no audio stream.
fixture_audio_only.m4a     the speech track alone, no video stream.
"""
import subprocess
from pathlib import Path

SENTENCE = ("The quick brown fox jumps over the lazy dog. "
            "Testing one two three four five. "
            "Kortex builds careful software.")
FILES = ("fixture.mp4", "fixture_silent.mp4", "fixture_static_noaudio.mp4",
         "fixture_jitter_noaudio.mp4", "fixture_audio_only.m4a")


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def make(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    wav = out_dir / "speech.wav"
    ps = ("Add-Type -AssemblyName System.Speech;"
          "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
          f"$s.SetOutputToWaveFile('{wav}');$s.Speak('{SENTENCE}');$s.Dispose()")
    run(["powershell", "-NoProfile", "-Command", ps])
    # Three static scenes: solid colour plus a box in a different place, so each differs a lot.
    scenes = [("red", 10, 10, 8), ("green", 200, 100, 8), ("blue", 400, 200, 9)]
    lavfi = ""
    for i, (colour, x, y, t) in enumerate(scenes):
        lavfi += (f"color=c={colour}:s=640x360:r=10:d={t},"
                  f"drawbox=x={x}:y={y}:w=120:h=80:color=white:t=fill[v{i}];")
    lavfi += "[v0][v1][v2]concat=n=3:v=1:a=0[v]"
    # The first -i is input 0, so the audio is always "0:a".
    for name, audio in (("fixture.mp4", ["-i", str(wav)]),
                        ("fixture_silent.mp4", ["-f", "lavfi", "-i", "anullsrc=r=22050:cl=mono"])):
        run(["ffmpeg", "-y", *audio, "-filter_complex", lavfi,
             "-map", "[v]", "-map", "0:a", "-t", "25", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             "-c:a", "aac", str(out_dir / name)])
    for name, src in (("fixture_static_noaudio.mp4", "color=c=gray:s=640x360:r=10:d=10"),
                      ("fixture_jitter_noaudio.mp4", "color=c=gray:s=320x180:r=10:d=30,format=yuv420p,geq=lum='mod(X*3+Y*5+floor(N/2)*61,256)':cb=128:cr=128")):
        run(["ffmpeg", "-y", "-f", "lavfi", "-i", src, "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
             str(out_dir / name)])
    run(["ffmpeg", "-y", "-i", str(wav), "-vn", "-c:a", "aac", str(out_dir / "fixture_audio_only.m4a")])
    wav.unlink()
