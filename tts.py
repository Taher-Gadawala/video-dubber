"""Step 3: Turn each English segment into speech with edge-tts (Microsoft's free neural voices)."""
import asyncio
import json
from pathlib import Path

import edge_tts
from tqdm import tqdm

MAX_PARALLEL = 5   # how many clips to request at the same time
MAX_RETRIES = 3    # network calls sometimes fail, so try again before giving up
RATE = "+10%"      # speak 10% faster than default: sounds more natural than stretching audio afterwards


async def synthesize_one(index: int, text: str, voice: str, out_path: Path, limiter: asyncio.Semaphore):
    """Generate one MP3 for one segment. Skip it if it already exists."""
    if out_path.exists():
        return
    temp_path = out_path.with_suffix(".part")    # write to a temp name first...
    async with limiter:                           # ...and wait for a free slot (max 5 at once)
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                await edge_tts.Communicate(text, voice, rate=RATE).save(str(temp_path))
                temp_path.replace(out_path)       # rename only once the file is complete
                return
            except Exception as error:
                if attempt == MAX_RETRIES:
                    print(f"\n[tts] WARNING: segment {index} failed, it will be silent: {text!r} ({error})")
                    return
                await asyncio.sleep(2 * attempt)  # wait a bit longer after each failure


async def synthesize_all(segments: list[dict], voice: str, tts_dir: Path):
    limiter = asyncio.Semaphore(MAX_PARALLEL)
    jobs = [
        synthesize_one(i, seg["text"], voice, tts_dir / f"{i:05d}.mp3", limiter)
        for i, seg in enumerate(segments)
    ]
    for job in tqdm(asyncio.as_completed(jobs), total=len(jobs), desc="[tts]"):
        await job


def generate_speech(segments: list[dict], work_dir: Path, voice: str = "en-US-GuyNeural") -> Path:
    tts_dir = work_dir / "tts"
    tts_dir.mkdir(exist_ok=True)
    print(f"[tts] Generating {len(segments)} clips with voice {voice}")
    asyncio.run(synthesize_all(segments, voice, tts_dir))
    return tts_dir


if __name__ == "__main__":
    work = Path("work/test")
    segments = json.loads((work / "segments.json").read_text(encoding="utf-8"))
    generate_speech(segments, work)