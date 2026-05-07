import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app import core
from app.config import settings
from app.tasks import celery, run_transcription

app = FastAPI(title="Urdu YouTube Transcriber")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="frontend"), name="static")


class TranscribeRequest(BaseModel):
    url: str = Field(..., min_length=8, max_length=2048)


@app.get("/")
def index():
    return FileResponse("frontend/index.html")


@app.post("/api/transcribe")
def start_transcription(req: TranscribeRequest):
    try:
        url = core.validate_youtube_url(req.url)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    task = run_transcription.delay(url)
    return {"job_id": task.id}


@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    try:
        result = celery.AsyncResult(job_id)
        state = result.state

        if state == "SUCCESS":
            return {"status": "done", "title": result.result.get("title")}
        elif state == "FAILURE":
            try:
                error = str(result.info)
            except Exception:
                error = "Task failed unexpectedly"
            return {"status": "failed", "error": error}
        elif state in ("DOWNLOADING", "TRANSCRIBING", "PROCESSING"):
            try:
                meta = result.info if isinstance(result.info, dict) else {}
            except Exception:
                meta = {}
            return {
                "status": state.lower(),
                "step": meta.get("step", ""),
                "percent": meta.get("percent", 0),
            }
        else:
            return {"status": "pending"}
    except Exception:
        return {"status": "pending"}


@app.get("/api/download/{job_id}")
def download_file(job_id: str):
    result = celery.AsyncResult(job_id)

    if result.state != "SUCCESS":
        raise HTTPException(status_code=404, detail="File not ready")

    path = result.result.get("output_path", "")
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="File not found on server")

    return FileResponse(
        path,
        filename=os.path.basename(path),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    )
