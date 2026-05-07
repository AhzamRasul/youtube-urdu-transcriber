from app.config import settings
from app.core import (
    build_paragraphs,
    check_ffmpeg,
    download_audio,
    save_docx,
    transcribe_audio,
    validate_youtube_url,
)


def main():
    check_ffmpeg()

    url = input("Enter YouTube URL: ").strip()
    if not url:
        print("No URL provided.")
        return

    try:
        url = validate_youtube_url(url)
    except ValueError as exc:
        print(f"Invalid URL: {exc}")
        return

    audio_file, title = download_audio(url, settings.output_dir, settings.cookies_file)
    segments_gen, _duration = transcribe_audio(
        audio_file,
        model_size=settings.model_size,
        device=settings.device,
        compute_type=settings.compute_type,
        cpu_threads=settings.cpu_threads,
    )
    paragraphs = build_paragraphs(list(segments_gen), settings.pause_threshold)
    output_path = save_docx(
        paragraphs,
        title,
        settings.output_dir,
        settings.en_word_threshold,
    )
    print(f"Transcript saved to: {output_path}")


if __name__ == "__main__":
    main()
