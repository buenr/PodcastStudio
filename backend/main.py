import shutil
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from .config import get_settings
from .gemini_service import VOICE_NAMES, generate_audio, generate_script
from .models import (
    DeleteSourceRequest,
    DeleteSourceResponse,
    GenerateAudioRequest,
    GenerateAudioResponse,
    GenerateScriptRequest,
    GenerateScriptResponse,
    UploadResponse,
)

app = FastAPI(title="Podcast Studio API")

# API Key Authentication
API_TOKEN = get_settings().api_token
if not API_TOKEN:
    raise RuntimeError("API token must be configured in .env file")

settings = get_settings()
cors_ports = [int(p) for p in (settings.cors_ports or "5173,5174,5176").split(",") if p.isdigit()]
allowed_origins = []
for port in cors_ports:
    allowed_origins.append("http://localhost:" + str(port))
    allowed_origins.append("http://127.0.0.1:" + str(port))
if settings.frontend_origin:
    allowed_origins.append(settings.frontend_origin)

# CORS must be registered BEFORE custom auth middleware so OPTIONS preflight
# requests receive CORS headers before hitting the token-check middleware.
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1):\d+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Bypass auth for health, cleanup, and audio file serving endpoints, and skip entirely if no token is configured
@app.middleware("http")
async def check_token(request: Request, call_next):
    if not API_TOKEN:
        return await call_next(request)
    # Skip auth for health, cleanup, and audio file serving (browsers don't send custom headers on <a> clicks)
    path = request.url.path
    if path.startswith("/api/health") or path.startswith("/api/cleanup") or path.startswith("/api/audio/"):
        return await call_next(request)
    if path.startswith("/api/"):
        auth = request.headers.get("Authorization", "")
        if auth != f"Bearer {API_TOKEN}":
            raise HTTPException(status_code=401, detail="Invalid API token")
    return await call_next(request)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_SIZE_MB = 25
MAX_SOURCES = 5


def _session_dir(session_id: str) -> Path:
    root = get_settings().session_root
    safe_id = Path(session_id).name
    path = root / safe_id
    if not path.exists():
        raise HTTPException(status_code=404, detail="Session not found.")
    return path


def _source_files(session_dir: Path) -> list[Path]:
    sources_dir = session_dir / "sources"
    if not sources_dir.exists():
        matches = list(session_dir.glob("source.*"))
        return matches
    return [p for p in sources_dir.iterdir() if p.is_file()]


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/voices")
def voices() -> dict[str, list[str]]:
    return {"voices": VOICE_NAMES}


@app.post("/api/upload", response_model=UploadResponse)
async def upload_sources(
    files: list[UploadFile] = File(...),
    session_id: str | None = Form(None)
) -> UploadResponse:
    if not session_id:
        session_id = uuid.uuid4().hex

    for file in files:
        if file.size is not None and file.size > MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=400,
                detail=f"File too large: {file.filename}. Max {MAX_UPLOAD_SIZE_MB}MB per file."
            )

    session_dir = get_settings().session_root / session_id
    session_dir.mkdir(parents=True, exist_ok=True)
    sources_dir = session_dir / "sources"
    sources_dir.mkdir(parents=True, exist_ok=True)

    existing_sources = [p for p in sources_dir.iterdir() if p.is_file()]
    if len(existing_sources) + len(files) > MAX_SOURCES:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot upload files. A maximum of {MAX_SOURCES} sources is allowed. Currently has {len(existing_sources)} files."
        )

    seen_names: set[str] = set()
    for file in files:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise HTTPException(status_code=400, detail=f"Unsupported file type: {suffix}")

        filename = Path(file.filename or "").name
        if filename in seen_names:
            raise HTTPException(status_code=409, detail=f"Duplicate filename in upload batch: {filename}")
        seen_names.add(filename)

        dest_path = sources_dir / filename
        if dest_path.exists():
            raise HTTPException(status_code=409, detail=f"Source file already exists: {filename}. Upload a different file or delete the existing one first.")

        with dest_path.open("wb") as handle:
            shutil.copyfileobj(file.file, handle)

    current_sources = [p.name for p in sources_dir.iterdir() if p.is_file()]
    return UploadResponse(
        session_id=session_id,
        sources=current_sources
    )


@app.post("/api/delete-source", response_model=DeleteSourceResponse)
def delete_source(request: DeleteSourceRequest) -> DeleteSourceResponse:
    try:
        session_dir = _session_dir(request.session_id)
        sources_dir = session_dir / "sources"
        filename = Path(request.filename).name
        file_path = sources_dir / filename

        if not file_path.exists() or not file_path.is_file():
            raise HTTPException(status_code=404, detail=f"Source file not found: {filename}")

        file_path.unlink()

        current_sources = []
        if sources_dir.exists():
            current_sources = [p.name for p in sources_dir.iterdir() if p.is_file()]
        return DeleteSourceResponse(
            session_id=request.session_id,
            sources=current_sources,
            deleted=filename,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/script", response_model=GenerateScriptResponse)
def script(request: GenerateScriptRequest) -> GenerateScriptResponse:
    try:
        session_dir = _session_dir(request.session_id)
        source_paths = _source_files(session_dir)
        if not source_paths:
            raise HTTPException(status_code=404, detail="No source files found for this session.")
        result = generate_script(get_settings(), source_paths, request.style)
        return GenerateScriptResponse(
            session_id=request.session_id,
            **result,
            progress=100,
            message="Script generation complete."
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/audio", response_model=GenerateAudioResponse)
def audio(request: GenerateAudioRequest) -> GenerateAudioResponse:
    try:
        session_dir = _session_dir(request.session_id)
        output_path = session_dir / "podcast.wav"
        result = generate_audio(
            settings=get_settings(),
            turns=request.turns,
            voice_a=request.voice_a,
            voice_b=request.voice_b,
            style=request.style,
            output_path=output_path,
        )
        return GenerateAudioResponse(
            session_id=request.session_id,
            audio_url=f"/api/audio/{request.session_id}/podcast.wav",
            filename="podcast.wav",
            duration_seconds=result.get("duration_seconds", 0),
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/audio/{session_id}/{filename}")
def download_audio(session_id: str, filename: str) -> FileResponse:
    if filename != "podcast.wav":
        raise HTTPException(status_code=404, detail="Audio not found.")
    path = _session_dir(session_id) / Path(filename).name
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Audio not found.")
    return FileResponse(path, media_type="audio/wav", filename=filename)


@app.post("/api/cleanup")
def cleanup_old_sessions() -> dict[str, int]:
    """Delete all sessions except the most recent one."""
    root = get_settings().session_root
    if not root.exists():
        return {"cleaned": 0, "remaining": 0}
    
    sessions = sorted([p for p in root.iterdir() if p.is_dir()])
    if len(sessions) <= 1:
        return {"cleaned": 0, "remaining": len(sessions)}
    
    cleaned = 0
    for session_dir in sessions[:-1]:
        try:
            shutil.rmtree(session_dir)
            cleaned += 1
        except Exception:
            pass
    
    return {"cleaned": cleaned, "remaining": len(sessions)}


def _cleanup_temp_dir(temp_dir: Path) -> None:
    """Safely remove a temporary directory."""
    try:
        shutil.rmtree(temp_dir)
    except Exception:
        pass


@app.post("/api/preview")
async def preview(
    voice: str,
    text: str = "Hello",
    background_tasks: BackgroundTasks = BackgroundTasks(),
) -> FileResponse:
    """Generate a quick preview of audio for a given voice."""
    from .gemini_service import generate_audio, StyleSettings, ScriptTurn
    from pathlib import Path
    import tempfile

    try:
        temp_dir = Path(tempfile.mkdtemp(prefix="podcast_preview_"))
        preview_path = temp_dir / "preview.wav"
        turns = [ScriptTurn(speaker="Host A", text=text)]
        generate_audio(
            settings=get_settings(),
            turns=turns,
            voice_a=voice,
            voice_b="Puck",
            style=StyleSettings(),
            output_path=preview_path,
        )
        background_tasks.add_task(_cleanup_temp_dir, temp_dir)
        return FileResponse(preview_path, media_type="audio/wav", filename="preview.wav")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preview generation failed: {exc}")
