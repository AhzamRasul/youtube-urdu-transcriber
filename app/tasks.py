from celery import Celery

from app import core
from app.config import settings

celery = Celery(
    "urdu_transcriber",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    result_expires=3600,
)


@celery.task(bind=True)
def run_transcription(self, url: str):
    core.check_ffmpeg()
    job_suffix = (self.request.id or "job")[:8]

    self.update_state(state="DOWNLOADING", meta={"step": "Downloading audio...", "percent": 0})
    audio_file, title = core.download_audio(
        url,
        settings.output_dir,
        settings.cookies_file,
        filename_suffix=job_suffix,
    )

    self.update_state(state="TRANSCRIBING", meta={"step": "Transcribing speech...", "percent": 0})
    segments_gen, duration = core.transcribe_audio(
        audio_file,
        model_size=settings.model_size,
        device=settings.device,
        compute_type=settings.compute_type,
        cpu_threads=settings.cpu_threads,
    )

    segments = []
    for seg in segments_gen:
        segments.append(seg)
        percent = min(int(seg.end / duration * 100), 99) if duration else 0
        self.update_state(
            state="TRANSCRIBING",
            meta={"step": "Transcribing speech...", "percent": percent},
        )

    self.update_state(state="PROCESSING", meta={"step": "Building document...", "percent": 99})
    paragraphs = core.build_paragraphs(segments, settings.pause_threshold)
    output_path = core.save_docx(
        paragraphs,
        title,
        settings.output_dir,
        settings.en_word_threshold,
        filename_suffix=job_suffix,
    )

    return {"title": title, "output_path": output_path}
