import os
import re
import shutil
from typing import Optional
from urllib.parse import parse_qs, urlparse, urlunparse

ALLOWED_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
}


def validate_youtube_url(url: str) -> str:
    """Return a normalized YouTube video URL or raise ValueError."""
    value = (url or "").strip()
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower().rstrip(".")

    if parsed.scheme not in {"http", "https"}:
        raise ValueError("URL must start with http:// or https://.")

    if host not in ALLOWED_YOUTUBE_HOSTS:
        raise ValueError("Only YouTube video URLs are supported.")

    if host == "youtu.be":
        if parsed.path.strip("/"):
            return urlunparse(parsed._replace(fragment=""))
        raise ValueError("YouTube short links must include a video ID.")

    query = parse_qs(parsed.query)
    has_watch_id = parsed.path == "/watch" and bool(query.get("v", [""])[0])
    path_parts = parsed.path.strip("/").split("/", 1)
    has_path_id = (
        len(path_parts) == 2
        and path_parts[0] in {"shorts", "live", "embed"}
        and bool(path_parts[1])
    )

    if not (has_watch_id or has_path_id):
        raise ValueError("Please paste a direct YouTube video, Shorts, live, or embed URL.")

    return urlunparse(parsed._replace(fragment=""))


def check_ffmpeg():
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("FFmpeg not found. Install it and add to PATH.")


def download_audio(
    url: str,
    output_dir: str,
    cookies_file: str = "",
    filename_suffix: Optional[str] = None,
) -> tuple[str, str]:
    import yt_dlp

    os.makedirs(output_dir, exist_ok=True)
    safe_suffix = (
        _safe_filename(filename_suffix or "", fallback="")
        if filename_suffix
        else ""
    )
    suffix_part = f"-{safe_suffix}" if safe_suffix else ""

    ydl_opts = {
        "format": "bestaudio[ext=m4a]/bestaudio[ext=webm]/bestaudio/best[ext=mp4]/best",
        "outtmpl": os.path.join(output_dir, f"%(id)s-%(title).200s{suffix_part}.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }],
        "noplaylist": True,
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
    from faster_whisper import WhisperModel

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
            parts.append("\n" + " ".join(words) + "\n")
        else:
            parts.append(" ".join(words))

    return re.sub(r" *\n *", "\n", " ".join(parts)).strip()


def _deduplicate_lines(lines: list[str]) -> list[str]:
    cleaned = []
    prev = ""
    for line in lines:
        line = line.strip()
        if line and line.lower() != prev.lower():
            cleaned.append(line)
            prev = line
    return cleaned


def _safe_filename(
    value: str,
    fallback: str = "transcript",
    max_length: int = 120,
) -> str:
    cleaned = re.sub(r'[\\/*?:"<>|]', "", value or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().strip(".")
    if not cleaned:
        return fallback
    return cleaned[:max_length].rstrip(" .") or fallback


def _unique_path(directory: str, stem: str, extension: str) -> str:
    candidate = os.path.join(directory, f"{stem}{extension}")
    if not os.path.exists(candidate):
        return candidate

    counter = 2
    while True:
        candidate = os.path.join(directory, f"{stem}-{counter}{extension}")
        if not os.path.exists(candidate):
            return candidate
        counter += 1


def save_docx(
    paragraphs: list[str],
    title: str,
    output_dir: str,
    en_word_threshold: int = 4,
    filename_suffix: Optional[str] = None,
) -> str:
    from docx import Document
    from docx.shared import Pt

    os.makedirs(output_dir, exist_ok=True)
    safe_title = _safe_filename(title)
    safe_suffix = (
        _safe_filename(filename_suffix or "", fallback="")
        if filename_suffix
        else ""
    )
    output_stem = f"{safe_title}-{safe_suffix}" if safe_suffix else safe_title
    output_path = _unique_path(output_dir, output_stem, ".docx")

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
