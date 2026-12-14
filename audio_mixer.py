"""
Audio & Voiceover Pipeline (v2):
- Generates energetic AI voiceover narration via edge-tts (Indian English / Hindi)
- Synthesizes/loads copyright-free upbeat background music
- Mixes Voiceover (0 dB) + Background Music (-18 dB ducked loop) cleanly with FFmpeg
"""

import os
import re
import glob
import math
import random
import asyncio
import subprocess
from typing import Dict, Any, Optional, Tuple
import numpy as np
from scipy.io import wavfile
import imageio_ffmpeg

AUDIO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio")
os.makedirs(AUDIO_DIR, exist_ok=True)


def _clean_for_speech(text: str) -> str:
    """Normalizes currency, abbreviations, and symbols so TTS reads them naturally."""
    if not text:
        return ""
    s = str(text)
    s = s.replace("₹", "Rupees ").replace("Rs.", "Rupees ").replace("Rs ", "Rupees ")
    s = re.sub(r"\s*[-–]\s*", " to ", s)
    s = s.replace("&", " and ").replace("/", " or ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_narration_script(exam_data: Dict[str, Any], method_name: str, language: str = "en") -> str:
    """Builds a punchy 14-20 second vertical-reel narration script (~38 words max) with a strong 3s hook."""
    org = (exam_data.get("org_short") or exam_data.get("org_name") or "Government")[:18]
    table = exam_data.get("table", {})
    vac = _clean_for_speech(table.get("Total Vacancies", exam_data.get("vacancy_callout", "multiple posts")))[:28]
    qual = _clean_for_speech(str(table.get("Qualification", "12th or Graduate")).split(",")[0])[:28]
    salary = _clean_for_speech(table.get("Salary / Pay") or table.get("Stipend / Pay") or "govt pay scale")[:32]
    last_date = _clean_for_speech(str(table.get("Application Last Date", "soon")).split("(")[0])[:22]

    if language == "hi":
        return (
            f"Big Government Job Alert! {org} mein {vac} ki bharti aayi hai! "
            f"Salary {salary}. Qualification {qual}. "
            f"Last date {last_date}. Apply link ke liye comment mein LINK likhein aur save karein!"
        )

    if method_name == "dark_urgency_countdown":
        return (
            f"Stop scrolling! {org} last date is {last_date}! "
            f"{vac} open, salary {salary}, {qual} eligible. "
            f"Save this reel now and comment LINK to apply!"
        )

    if method_name == "eligibility_hook_table":
        return (
            f"Attention {qual} students! {org} has announced {vac}! "
            f"Salary {salary}, apply before {last_date}. "
            f"Comment PDF below for the official notification link!"
        )

    return (
        f"Big government job alert! {org} just announced {vac}! "
        f"Salary {salary}. {qual} candidates can apply before {last_date}. "
        f"Comment LINK below for the apply link and save this reel!"
    )


def get_media_duration(media_path: str) -> float:
    """Probes media duration via FFmpeg stderr."""
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    res = subprocess.run([ffmpeg_exe, "-i", media_path], stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True, errors="ignore")
    for line in res.stderr.splitlines():
        if "Duration:" in line:
            try:
                part = line.split("Duration:")[1].split(",")[0].strip()
                h, m, s = part.split(":")
                return float(h) * 3600 + float(m) * 60 + float(s)
            except Exception:
                pass
    return 0.0


def generate_voiceover(
    exam_data: Dict[str, Any],
    output_path: str,
    method_name: str = "kinetic_voiceover_reveal",
    voice: str = "en-IN-PrabhatNeural",
    rate: str = "+14%",
    language: str = "en",
) -> Tuple[Optional[str], float]:
    """Synthesizes voiceover narration via edge-tts and returns (path, duration_seconds)."""
    script = build_narration_script(exam_data, method_name=method_name, language=language)
    try:
        import edge_tts

        async def _synth():
            comm = edge_tts.Communicate(script, voice=voice, rate=rate)
            await comm.save(output_path)

        asyncio.run(_synth())
        if os.path.exists(output_path) and os.path.getsize(output_path) > 1000:
            dur = get_media_duration(output_path)
            print(f"[Audio] Voiceover synthesized ({voice}, {dur:.2f}s) -> {os.path.basename(output_path)}")
            return output_path, dur
    except Exception as e:
        print(f"[Audio Warning] edge-tts voiceover failed ({e}); continuing with background track.")
    return None, 0.0


def synthesize_royalty_free_ambient_loop(output_path: str, duration_sec: float = 30.0, sample_rate: int = 44100):
    """
    Synthesizes an energetic, modern copyright-free marimba + pulse corporate beat
    (Cmaj9 -> Am9 -> Fmaj7 -> G6) with rhythmic drive for short-form retention.
    """
    total_samples = int(duration_sec * sample_rate)
    t = np.linspace(0, duration_sec, total_samples, endpoint=False)
    audio = np.zeros(total_samples, dtype=np.float32)

    chord_duration = 2.0  # Faster 2s chord motion (~120 BPM feel)
    chords = [
        [261.63, 329.63, 392.00, 493.88],  # Cmaj7
        [220.00, 261.63, 329.63, 392.00],  # Am7
        [174.61, 220.00, 261.63, 329.63],  # Fmaj7
        [196.00, 246.94, 293.66, 392.00],  # G6
    ]

    for chord_idx in range(int(math.ceil(duration_sec / chord_duration))):
        start_time = chord_idx * chord_duration
        end_time = min(start_time + chord_duration, duration_sec)
        idx_start = int(start_time * sample_rate)
        idx_end = int(end_time * sample_rate)
        sub_len = idx_end - idx_start
        if sub_len <= 0:
            continue

        chord_notes = chords[chord_idx % len(chords)]
        sub_t = np.linspace(0, end_time - start_time, sub_len, endpoint=False)

        # Upbeat eighth-note arpeggio plucks
        for step in range(8):
            step_delay = step * 0.25
            if step_delay >= (end_time - start_time):
                break
            freq = chord_notes[step % len(chord_notes)]
            mask = sub_t >= step_delay
            dt = np.maximum(0, sub_t - step_delay)
            pluck_env = np.exp(-6.0 * dt) * mask
            audio[idx_start:idx_end] += (
                0.22 * np.sin(2 * np.pi * freq * sub_t) + 0.08 * np.sin(4 * np.pi * freq * sub_t)
            ) * pluck_env

        # Soft punchy pulse on beats 0, 0.5, 1.0, 1.5
        for beat in range(4):
            bt = beat * 0.5
            mask = sub_t >= bt
            dt = np.maximum(0, sub_t - bt)
            kick_env = np.exp(-18.0 * dt) * mask
            kick_freq = 65.0 + 70.0 * np.exp(-35.0 * dt)
            audio[idx_start:idx_end] += 0.25 * np.sin(2 * np.pi * kick_freq * dt) * kick_env

    # Warm pad bed
    for pf in [130.81, 164.81, 196.00]:
        audio += 0.04 * np.sin(2 * np.pi * pf * t)

    max_val = np.max(np.abs(audio))
    if max_val > 0:
        audio = audio / max_val * 0.72

    delay_samples = int(0.008 * sample_rate)
    stereo = np.column_stack((audio, np.roll(audio, delay_samples)))
    wavfile.write(output_path, sample_rate, (stereo * 32767).astype(np.int16))
    return output_path


def ensure_background_track() -> str:
    """Finds an existing music track in assets/audio or synthesizes an upbeat loop."""
    extensions = ("*.mp3", "*.wav", "*.m4a", "*.aac", "*.ogg")
    existing_files = []
    for ext in extensions:
        for p in glob.glob(os.path.join(AUDIO_DIR, ext)):
            if not os.path.basename(p).startswith(("vo_", "test_")):
                existing_files.append(p)

    if existing_files:
        return random.choice(existing_files)

    default_synth_path = os.path.join(AUDIO_DIR, "upbeat_alert_loop.wav")
    print(f"[Audio] Synthesizing upbeat copyright-free background beat -> {default_synth_path}")
    synthesize_royalty_free_ambient_loop(default_synth_path, duration_sec=32.0)
    return default_synth_path


def mix_audio_into_video(
    video_path: str,
    output_path: str,
    target_db: float = -18.0,
    custom_audio_path: str = None,
    voiceover_path: Optional[str] = None,
) -> str:
    """
    Mixes voiceover (0 dB, clear foreground) + looped background music (-18 dB) into video.
    Falls back cleanly to music-only at -18 dB if no voiceover is provided.
    """
    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    audio_file = custom_audio_path or ensure_background_track()
    duration = get_media_duration(video_path) or 18.0
    fade_out_start = max(0.5, duration - 1.2)
    linear_bg = 10.0 ** (target_db / 20.0)

    if voiceover_path and os.path.exists(voiceover_path):
        # Mix Voiceover (input 2) at 1.25x clear level + Background Beat (input 1) ducked at -18dB
        filter_complex = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration:.2f},"
            f"volume={linear_bg:.4f},afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.2f}:d=1.2[bg];"
            f"[2:a]apad=whole_dur={duration:.2f},atrim=0:{duration:.2f},volume=1.25[vo];"
            f"[bg][vo]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", video_path,
            "-i", audio_file,
            "-i", voiceover_path,
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            output_path,
        ]
        print(f"[Audio] Mixing Voiceover + '{os.path.basename(audio_file)}' ({target_db} dB) -> {os.path.basename(output_path)}")
    else:
        filter_complex = (
            f"[1:a]aloop=loop=-1:size=2e+09,atrim=0:{duration:.2f},"
            f"volume={linear_bg:.4f},afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.2f}:d=1.2[aout]"
        )
        cmd = [
            ffmpeg_exe, "-y",
            "-i", video_path,
            "-i", audio_file,
            "-filter_complex", filter_complex,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-shortest",
            output_path,
        ]
        print(f"[Audio] Mixing background track '{os.path.basename(audio_file)}' at {target_db} dB -> {os.path.basename(output_path)}")

    sub_res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="ignore")
    if sub_res.returncode != 0:
        raise RuntimeError(f"FFmpeg audio mix failed: {sub_res.stderr[-400:]}")

    return output_path


if __name__ == "__main__":
    track = ensure_background_track()
    print(f"Background audio ready at: {track}")
