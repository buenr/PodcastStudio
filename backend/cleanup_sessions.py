"""Cleanup old sessions - removes sessions older than the configured max age."""
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import get_settings


def cleanup_old_sessions(max_age_hours: int = 24) -> dict[str, int]:
    """Delete all sessions older than max_age_hours."""
    root = Path(get_settings().session_root)
    if not root.exists():
        return {"cleaned": 0, "remaining": 0}
    
    cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
    
    cleaned = 0
    for session_dir in root.iterdir():
        if not session_dir.is_dir():
            continue
        try:
            mod_time = datetime.fromtimestamp(session_dir.stat().st_mtime)
            if mod_time < cutoff:
                shutil.rmtree(session_dir)
                cleaned += 1
            print(f"Cleaned up old session: {session_dir.name}")
        except (OSError, PermissionError):
            continue
    
    return {"cleaned": cleaned, "remaining": sum(1 for p in root.iterdir() if p.is_dir())}


if __name__ == "__main__":
    result = cleanup_old_sessions()
    print(f"Cleanup complete: {result}")
