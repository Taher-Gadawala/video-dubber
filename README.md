# Automated Video Dubbing

Give it a YouTube link in any language. It gives back the same video with natural English speech, timed to when the original speaker talks.

```
python main.py "https://www.youtube.com/watch?v=VIDEO_ID" --voice en-US-GuyNeural
```

Built for the Idealabs Digital internship assignment. Runs fully on CPU (no NVIDIA GPU needed) with free, open-source tools.

## Results

| Source video | Language | Length | Processing time | Lines | Sped up | Cut off |
|---|---|---|---|---|---|---|
| [Horst Lüning talk](https://www.youtube.com/watch?v=q7GGfGhT1G8) | German | 27.8 min | 18.6 min | 380 | 54 | 0 |
| [Jancovici, Nuclear power lecture](https://www.youtube.com/watch?v=t0Xp6CCte0U) | French | 2 h 10 min | 89.9 min | 2,031 | 478 | 2 |

Both ran faster than real time on a Windows laptop (Intel i9, CPU only). Transcription is about 85% of the processing time.

Dubbed videos and walkthrough: [Google Drive folder](https://drive.google.com/drive/folders/1vqbZ5RbkCqlS5bAJSxANV0b7dNzCekse?usp=sharing)

## How it works

| Step | File | What it does | Saves |
|---|---|---|---|
| 1. Download | `download.py` | yt-dlp downloads up to 720p H.264 video; ffmpeg extracts 16 kHz mono audio for Whisper | `video.mp4`, `audio.wav` |
| 2. Transcribe + translate | `transcribe.py` | faster-whisper (`medium`, int8 on CPU) turns the speech into English text in one pass, with word-level timestamps | `segments.json` |
| 3. Voice | `tts.py` | edge-tts generates one English clip per line, 5 requests in parallel, with retries | `tts/00000.mp3 …` |
| 4. Timing | `align.py` | Places each clip at its original timestamp, speeds it up when needed, and builds one full audio track | `dubbed.wav` |
| 5. Output | `mux.py` | Replaces the original audio track, copying the video stream without re-encoding | `dubbed_output.mp4` |

`main.py` runs the steps in order, prints progress for each one, and records how long each took in `report.json`. Every file in `work/<video-id>/` is the output of one step, so you can open any of them to inspect that stage.

## Key decisions

**Resumable by design.** Each step saves its output and is skipped if that output already exists. If a 2-hour run fails during voice generation, rerunning the same command picks up from there instead of redoing an hour of transcription. Files are written under a temporary name and renamed only when complete, so a crash never leaves a half-written file that looks finished.

**Whisper translates directly.** `task="translate"` transcribes and translates in one pass and gives timestamps for free, with one model instead of two. I chose `medium` over `small` after comparing both against the human-written subtitles on a 3-minute test clip: `small` mistranslated several lines, including one where it dropped a "not" and flipped the meaning.

**Sync starts at the first spoken word.** Segment timestamps from Whisper can include silence before the speech. Using the first word's timestamp makes each English line start when the speaker actually starts.

**Timing without cutting sentences.** The first full run cut off 96 of 380 lines because the English didn't fit. Three changes took that to 0:
1. Trim the silence the TTS voice adds at the start and end of each clip.
2. Speak 10% faster natively (edge-tts `rate`), then speed up with ffmpeg `atempo` (which keeps the pitch) only when needed, capped at 1.4x.
3. Let a line run up to 1 second past its slot instead of cutting it. The next line starts when this one ends, so the delay is capped at 1 second and never builds up; the next pause in speech brings it back in sync.

Lines that are shorter than their slot are followed by silence rather than slowed down, because slowed speech sounds unnatural.

**Memory-safe for long videos.** The dubbed track is written to disk in order (silence, clip, silence, clip …) instead of being built in memory, so a 2-hour video uses about as much RAM as a 2-minute one.

**No re-encoding.** `ffmpeg -c:v copy` keeps the original picture exactly and takes seconds.

## Setup (Windows)

Requires **Python 3.12** and **FFmpeg** on your PATH (`ffmpeg -version` should work).

```
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Python 3.12 rather than 3.13+ because several audio libraries don't support the newest versions yet.

## Usage

```
python main.py URL [--model small|medium] [--voice VOICE]
```

- `--model`: `medium` (default, better translation) or `small` (about 3x faster, for testing)
- `--voice`: any edge-tts voice, for example `en-US-GuyNeural` (male) or `en-US-JennyNeural` (female). List them all with `edge-tts --list-voices`.

Output goes to `work/<video-id>/dubbed_output.mp4`, with stage timings in `report.json`. Each step can also be run on its own for testing (`python transcribe.py`, `python align.py` …).

## Limitations and next steps

- **Literal translations.** Whisper translates while it listens, so idioms sometimes come out word for word. For example, the German saying "Jeder ist seines Glückes Schmied" ("everyone makes their own luck") became "you are your own smith". Next step: transcribe in the source language, then translate whole passages with an LLM or NLLB for natural phrasing.
- **One voice for everyone.** Quiet off-mic speakers, such as audience questions, are partly missed. Next step: speaker diarization (pyannote.audio) with a distinct voice per speaker, optionally cloning the original voice (Coqui XTTS).
- **Speech only.** Background sound and music from the original are not kept. Next step: separate vocals from background (Demucs) and mix the English voice over the original background.
