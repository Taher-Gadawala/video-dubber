"""Step 4: Put each English clip at its original timestamp and build one full audio track."""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np
from tqdm import tqdm

SAMPLE_RATE = 24000   # edge-tts voices are 24 kHz
MAX_SPEEDUP = 1.4     # faster than this starts to sound unnatural
MAX_OVERFLOW = 1.0    # seconds a line may run past its slot instead of being cut off
SILENCE_THRESHOLD = 500   # samples quieter than this (out of 32767) count as silence


def decode_clip(mp3_path: Path, speed: float = 1.0) -> np.ndarray:
    """Use ffmpeg to turn an MP3 into raw 16-bit samples, sped up if needed."""
    command = ["ffmpeg", "-loglevel", "error", "-i", str(mp3_path)]
    if speed != 1.0:
        command += ["-af", f"atempo={speed:.3f}"]   # changes speed without changing pitch
    command += ["-ac", "1", "-ar", str(SAMPLE_RATE), "-f", "s16le", "-"]   # "-" = send output to Python, not a file
    raw = subprocess.run(command, capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16)


def trim_silence(clip: np.ndarray) -> np.ndarray:
    """Cut the quiet padding edge-tts adds at the start and end of each clip."""
    loud = np.flatnonzero(np.abs(clip.astype(np.int32)) > SILENCE_THRESHOLD)
    if len(loud) == 0:
        return clip
    return clip[loud[0]:loud[-1] + 1]


def fade_out(clip: np.ndarray, ms: int = 30) -> np.ndarray:
    """Fade the last few milliseconds so a cut-off clip doesn't end with a click."""
    n = min(len(clip), int(SAMPLE_RATE * ms / 1000))
    if n == 0:
        return clip
    faded = clip.astype(np.float32)
    faded[-n:] *= np.linspace(1.0, 0.0, n)
    return faded.astype(np.int16)


def audio_length_seconds(wav_path: Path) -> float:
    """Length of a WAV file in seconds."""
    with wave.open(str(wav_path), "rb") as f:
        return f.getnframes() / f.getframerate()


def build_dubbed_track(segments: list[dict], work_dir: Path) -> Path:
    """Write the full English audio track, with every line placed at its original time."""
    out_path = work_dir / "dubbed.wav"
    if out_path.exists():
        print("[align] Already done, skipping")
        return out_path

    tts_dir = work_dir / "tts"
    total_seconds = audio_length_seconds(work_dir / "audio.wav")   # dubbed track = same length as original
    temp_path = work_dir / "dubbed.part.wav"
    sped_up = trimmed = missing = 0

    with wave.open(str(temp_path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)              # 16-bit
        out.setframerate(SAMPLE_RATE)
        cursor = 0                        # how many samples we've written so far

        for i, seg in enumerate(tqdm(segments, desc="[align]")):
            clip_path = tts_dir / f"{i:05d}.mp3"
            if not clip_path.exists():
                missing += 1
                continue

            # This line's time slot: from its start until the next line starts
            start_sample = int(seg["start"] * SAMPLE_RATE)
            next_start = segments[i + 1]["start"] if i + 1 < len(segments) else total_seconds
            slot_end = int(next_start * SAMPLE_RATE)
            available = slot_end - max(start_sample, cursor)
            limit = available + int(MAX_OVERFLOW * SAMPLE_RATE)   # allow a small spill-over
            if limit <= 0:
                trimmed += 1
                continue

            clip = trim_silence(decode_clip(clip_path))
            if len(clip) > available:                         # English is longer than the slot
                speed = min(len(clip) / max(available, 1), MAX_SPEEDUP)
                clip = trim_silence(decode_clip(clip_path, speed))
                sped_up += 1
            if len(clip) > limit:                             # too long even with speed-up + spill-over
                clip = fade_out(clip[:limit])
                trimmed += 1

            if start_sample > cursor:                         # fill the gap before this line with silence
                out.writeframes(bytes(2 * (start_sample - cursor)))
                cursor = start_sample
            out.writeframes(clip.tobytes())
            cursor += len(clip)

        end_sample = int(total_seconds * SAMPLE_RATE)
        if end_sample > cursor:                               # silence until the video ends
            out.writeframes(bytes(2 * (end_sample - cursor)))

    temp_path.replace(out_path)
    print(f"[align] Done. {len(segments)} lines: {sped_up} sped up, {trimmed} trimmed, {missing} missing")
    return out_path


if __name__ == "__main__":
    work = Path("work/test")
    segments = json.loads((work / "segments.json").read_text(encoding="utf-8"))
    build_dubbed_track(segments, work)
