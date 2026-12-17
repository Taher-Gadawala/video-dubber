"""Step 1: Download the YouTube video and pull out the audio for Whisper."""
import subprocess
import sys
from pathlib import Path

import yt_dlp


def download_video(url: str, work_dir: Path) -> Path:
    """Download the video into work_dir. Skip it if it's already there."""
    existing = [p for p in work_dir.glob("video.*") if p.suffix in (".mp4", ".mkv", ".webm")]
    if existing:
        print(f"[download] Already downloaded, skipping: {existing[0].name}")
        return existing[0]

    print(f"[download] Downloading {url}")
    options = {
        # Best video up to 720p plus best audio; fall back to a single file if needed
        "format": "bestvideo[height<=720][vcodec^=avc1]+bestaudio[ext=m4a]/bestvideo[height<=720]+bestaudio/best",
        "outtmpl": str(work_dir / "video.%(ext)s"),
        "merge_output_format": "mp4",
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(url, download=True)

    video_path = Path(info["requested_downloads"][0]["filepath"])
    print(f"[download] Saved video: {video_path.name}")
    return video_path


def extract_audio(video_path: Path, work_dir: Path) -> Path:
    """Make a 16 kHz mono WAV, which is the format Whisper expects."""
    audio_path = work_dir / "audio.wav"
    if audio_path.exists():
        print("[download] Audio already extracted, skipping")
        return audio_path

    print("[download] Extracting audio with ffmpeg")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error",
         "-i", str(video_path),
         "-vn",            # no video
         "-ac", "1",       # mono
         "-ar", "16000",   # 16 kHz sample rate
         str(audio_path)],
        check=True,
    )
    return audio_path


if __name__ == "__main__":
    # Quick test: python download.py <youtube-url>
    work = Path("work/test")
    work.mkdir(parents=True, exist_ok=True)
    video = download_video(sys.argv[1], work)
    audio = extract_audio(video, work)
    print(f"Done: {video} and {audio}")