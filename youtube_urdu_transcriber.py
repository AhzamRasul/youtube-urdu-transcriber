import os
from app.core import check_ffmpeg, download_audio, transcribe_audio, build_paragraphs, save_docx

OUTPUT_DIR = os.path.join(os.getcwd(), "output")


def main():
    check_ffmpeg()

    url = input("Enter YouTube URL: ").strip()
    if not url:
        print("No URL provided.")
        return

    audio_file, title = download_audio(url, OUTPUT_DIR)
    segments = transcribe_audio(audio_file)
    paragraphs = build_paragraphs(segments)
    save_docx(paragraphs, title, OUTPUT_DIR)


if __name__ == "__main__":
    main()
