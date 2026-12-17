"""Step 5: Replace the original audio with the dubbed track, without re-encoding the video."""
import subprocess
from pathlib import Path


def mux(video_path: Path, dubbed_wav: Path, output_path: Path) -> Path:
    """Copy the original video stream and add the dubbed English audio as the only audio track."""
    if output_path.exists():
        print("[mux] Already done, skipping")
        return output_path
    print("[mux] Combining video with dubbed audio")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-i", str(video_path),        # input 0: original video
         "-i", str(dubbed_wav),        # input 1: our English audio
         "-map", "0:v:0",              # take the video stream from input 0
         "-map", "1:a:0",              # take the audio stream from input 1
         "-c:v", "copy",               # copy the video as-is: no quality loss, takes seconds
         "-c:a", "aac", "-b:a", "192k",
         "-shortest",
         str(output_path)],
        check=True,
    )
    print(f"[mux] Saved {output_path}")
    return output_path


if __name__ == "__main__":
    work = Path("work/test")
    video = next(p for p in work.glob("video.*") if p.suffix in (".mp4", ".mkv", ".webm"))
    mux(video, work / "dubbed.wav", work / "output.mp4")
