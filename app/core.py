import os
import re
import time
import shutil
from datetime import timedelta

import yt_dlp
from faster_whisper import WhisperModel
from docx import Document
from docx.shared import Pt


def check_ffmpeg():
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg not found. Install it and add to PATH.")


def download_audio(url: str, output_dir: str, cookies_file: str = "") -> tuple[str, str]:
    os.makedirs(output_dir, exist_ok=True)

    ydl_opts = {
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best[ext=mp4]/best",
        "outtmpl": os.path.join(output_dir, "%(title)s.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "quiet": True,
        "no_warnings": True,
    }

    if cookies_file and os.path.exists(cookies_file):
        ydl_opts["cookiefile"] = cookies_file

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        filename = ydl.prepare_filename(info)

    audio_file = os.path.splitext(filename)[0] + ".mp3"
    title = info.get("title", "transcript")
    return audio_file, title


def transcribe_audio(
    audio_file: str,
    model_size: str = "large-v3",
    device: str = "cpu",
    compute_type: str = "int8",
    cpu_threads: int = 8,
) -> tuple:
    model = WhisperModel(
        model_size,
        device=device,
        compute_type=compute_type,
        cpu_threads=cpu_threads,
    )

    segments, info = model.transcribe(
        audio_file,
        beam_size=5,
        language="ur",
        task="transcribe",
        vad_filter=True,
    )

    return segments, info.duration


def build_paragraphs(segments: list, pause_threshold: float = 2.5) -> list[str]:
    paragraphs = []
    current = ""
    last_end = 0.0

    for seg in segments:
        text = seg.text.strip()
        if not text:
            continue

        if seg.start - last_end > pause_threshold and current:
            paragraphs.append(current.strip())
            current = ""

        current += " " + text
        last_end = seg.end

    if current:
        paragraphs.append(current.strip())

    return paragraphs


def _is_english_word(word: str) -> bool:
    return re.match(r"^[A-Za-z0-9\-]+$", word) is not None


def _apply_english_rule(text: str, en_word_threshold: int) -> str:
    words = text.split()
    chunks = []
    current: list[str] = []
    current_type = None

    for w in words:
        is_eng = _is_english_word(w)
        if current_type is None:
            current_type = is_eng
            current.append(w)
        elif is_eng == current_type:
            current.append(w)
        else:
            chunks.append((current_type, current))
            current = [w]
            current_type = is_eng

    if current:
        chunks.append((current_type, current))

    parts = []
    for is_eng, words in chunks:
        if is_eng and len(words) >= en_word_threshold:
            parts.append("\n" + " ".join(words))
        else:
            parts.append(" ".join(words))

    return " ".join(parts)


def _deduplicate_lines(lines: list[str]) -> list[str]:
    cleaned = []
    prev = ""
    for line in lines:
        line = line.strip()
        if line and line.lower() != prev.lower():
            cleaned.append(line)
            prev = line
    return cleaned


def save_docx(
    paragraphs: list[str],
    title: str,
    output_dir: str,
    en_word_threshold: int = 4,
) -> str:
    os.makedirs(output_dir, exist_ok=True)
    safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
    output_path = os.path.join(output_dir, f"{safe_title}.docx")

    doc = Document()
    doc.add_heading(safe_title, 0)

    for para in paragraphs:
        para = _apply_english_rule(para, en_word_threshold)
        lines = _deduplicate_lines(para.split("\n"))
        p = doc.add_paragraph("\n".join(lines))
        for run in p.runs:
            run.font.name = "Segoe UI"
            run.font.size = Pt(12)

    doc.save(output_path)
    return output_path
