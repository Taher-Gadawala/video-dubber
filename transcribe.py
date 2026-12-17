"""Step 2: Turn the speech into English text with timestamps, using Whisper."""
import json
import os
import wave
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel
from tqdm import tqdm


def load_wav(path: Path) -> np.ndarray:
    """Read our 16 kHz mono WAV into the float array Whisper expects (values between -1 and 1)."""
    with wave.open(str(path), "rb") as wav_file:
        raw_bytes = wav_file.readframes(wav_file.getnframes())
    samples = np.frombuffer(raw_bytes, dtype=np.int16)   # ffmpeg wrote 16-bit samples
    return samples.astype(np.float32) / 32768.0          # scale to -1.0 ... 1.0


def transcribe_and_translate(audio_path: Path, work_dir: Path, model_size: str = "medium") -> list[dict]:
    """Return a list of segments: [{"start": 1.2, "end": 4.8, "text": "English text"}, ...]"""
    segments_path = work_dir / "segments.json"
    if segments_path.exists():
        print("[transcribe] Already done, loading segments.json")
        return json.loads(segments_path.read_text(encoding="utf-8"))

    print(f"[transcribe] Loading Whisper '{model_size}' on CPU (int8)")
    model = WhisperModel(
        model_size,
        device="cpu",
        compute_type="int8",                 # smaller and faster on CPU, tiny accuracy cost
        cpu_threads=os.cpu_count() // 2,     # roughly the number of physical cores
    )

    segments_iter, info = model.transcribe(
        load_wav(audio_path),
        task="translate",                    # speech in any language -> English text
        vad_filter=True,                     # skip silence and music-only parts
        beam_size=5,
        condition_on_previous_text=False,    # stops Whisper getting stuck repeating a line on long videos
        word_timestamps=True,                # exact time of each word → tighter sync
    )
    print(f"[transcribe] Detected language: {info.language} ({info.language_probability:.0%} confidence)")

    segments = []
    with tqdm(total=round(info.duration), unit="s", desc="[transcribe]") as bar:
        for seg in segments_iter:            # the real work happens here, one segment at a time
            text = seg.text.strip()
            if text:
                start = seg.words[0].start if seg.words else seg.start   # when the first word is actually spoken
                end = seg.words[-1].end if seg.words else seg.end
                segments.append({"start": round(start, 2), "end": round(end, 2), "text": text})
            bar.update(max(0, round(seg.end) - bar.n))

    segments_path.write_text(json.dumps(segments, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[transcribe] Saved {len(segments)} segments")
    return segments


if __name__ == "__main__":
    # Quick test on the clip from download.py
    work = Path("work/test")
    transcribe_and_translate(work / "audio.wav", work)
