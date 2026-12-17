"""Automated video dubbing: YouTube URL in, English-dubbed video out."""
import argparse
import json
import re
import time
from pathlib import Path

from align import build_dubbed_track
from download import download_video, extract_audio
from mux import mux
from transcribe import transcribe_and_translate
from tts import generate_speech


def video_id_from_url(url: str) -> str:
    """Get YouTube's 11-character video ID so each video gets its own work folder."""
    match = re.search(r"(?:v=|youtu\.be/|shorts/)([\w-]{11})", url)
    return match.group(1) if match else "video"


def main():
    parser = argparse.ArgumentParser(description="Dub a YouTube video into English.")
    parser.add_argument("url", help="YouTube link (any language)")
    parser.add_argument("--model", default="medium", help="Whisper model: small (fast) or medium (better)")
    parser.add_argument("--voice", default="en-US-GuyNeural", help="edge-tts voice (see: edge-tts --list-voices)")
    args = parser.parse_args()

    work_dir = Path("work") / video_id_from_url(args.url)
    work_dir.mkdir(parents=True, exist_ok=True)
    timings = {}
    total_start = time.perf_counter()

    def run_stage(name, func, *func_args):
        """Run one step, print a header, and record how long it took."""
        print(f"\n=== {name.upper()} ===")
        start = time.perf_counter()
        result = func(*func_args)
        timings[name] = round(time.perf_counter() - start, 1)
        print(f"[{name}] took {timings[name]} s")
        return result

    video = run_stage("download", download_video, args.url, work_dir)
    audio = run_stage("extract_audio", extract_audio, video, work_dir)
    segments = run_stage("transcribe", transcribe_and_translate, audio, work_dir, args.model)
    run_stage("tts", generate_speech, segments, work_dir, args.voice)
    dubbed = run_stage("align", build_dubbed_track, segments, work_dir)
    output = run_stage("mux", mux, video, dubbed, work_dir / "dubbed_output.mp4")

    total = round(time.perf_counter() - total_start, 1)
    report = {"url": args.url, "model": args.model, "voice": args.voice,
              "segments": len(segments), "stage_seconds": timings, "total_seconds": total}
    (work_dir / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\nDone in {total / 60:.1f} min -> {output}")


if __name__ == "__main__":
    main()