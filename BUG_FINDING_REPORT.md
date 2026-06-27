# Bug Finding Report — Podcast Studio

**Date:** 2026-06-27  
**Codebase:** `C:\Users\RNA\Documents\Python Scripts\Podcast`  
**Files Analyzed:** `backend/`, `frontend/src/`, `docker-compose.yml`

---

## Summary

| Severity | Count |
|----------|-------|
| **High**   | 1 |
| **Medium** | 2 |
| **Low**    | 4 |
| **Total**  | **7** |

---

## Resolved Bugs (Previously Filed)

The following bugs from the original report have been **fixed**:

| ID | Severity | File | Fix Applied |
|----|----------|------|-------------|
| CR-1 | Critical | `backend/main.py` | Added `Path(filename).name` sanitization in `download_audio` |
| CR-2 | Critical | `backend/main.py` | Duplicate filename detection in `upload_sources` (409 on conflict) |
| H-1 | High | `backend/main.py` | `CORSMiddleware` now registered before `check_token` auth middleware |
| H-2 | High | `backend/main.py` | `preview` writes to a temp session dir with cleanup + error handling |
| H-3 | High | `backend/gemini_service.py` | Renamed `_generate_silence` → `_generate_silence_pcm` with documentation |
| M-1 | Medium | `backend/main.py` | `preview` now uses `get_settings()` instead of `Settings()` |
| M-3 | Medium | `backend/models.py` | Added `min_length=1` to all `StyleSettings` string fields |
| M-4 | Medium | `backend/gemini_service.py` | Actual duration calculated from PCM bytes (`len(combined_pcm) / (24000 * 2)`) |
| M-5 | Medium | `backend/gemini_service.py` | `duration_seconds` now returns real duration, not heuristic estimate |
| L-1 | Low | `backend/gemini_service.py` | `_extract_json` validates JSON object, catches `JSONDecodeError`, checks type |
| L-3 | Low | `frontend/src/lib/api.ts` | `cleanupSessions` uses `request` helper instead of bare `fetch` |
| L-4 | Low | `frontend/src/lib/api.ts` | `absoluteAudioUrl` checks for absolute URLs before prefixing |
| L-5 | Low | `backend/models.py` / `main.py` | Created `DeleteSourceResponse` model; endpoint uses it |

---

## Active Bugs

### H-1: Preview Endpoint Race Condition on File Cleanup

**File:** `backend/main.py` — `preview` endpoint  

**Issue:** After creating the `FileResponse`, the endpoint immediately unlinks the file and removes the temp directory:

```python
response = FileResponse(preview_path, media_type="audio/wav", filename="preview.wav")
# Clean up the temp directory after serving
preview_path.unlink(missing_ok=True)
temp_dir.rmdir()
return response
```

Starlette's `FileResponse` opens the file lazily during streaming (in `__call__`). By unlinking the file and removing the directory *before* the response starts streaming, there is a race condition: the file may be deleted before the client reads it, causing a 500 Internal Server Error or a broken response.

**Impact:** The preview endpoint may fail intermittently depending on timing. The user may hear silence or get an error.

**Fix:** Use `BackgroundTasks` to defer cleanup until after the response is sent, or omit cleanup entirely (temp dirs are ephemeral):

```python
@app.post("/api/preview")
async def preview(voice: str, text: str = "Hello", background_tasks: BackgroundTasks = None):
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
        if background_tasks:
            background_tasks.add_task(_cleanup_temp_dir, temp_dir)
        return FileResponse(preview_path, media_type="audio/wav", filename="preview.wav")
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Preview generation failed: {exc}")
```

---

### M-1: Frontend `deleteSource` Response Type Mismatch

**File:** `frontend/src/lib/api.ts` — `deleteSource` function  

**Issue:** The backend `delete_source` endpoint now returns a `DeleteSourceResponse` model with three fields: `session_id`, `sources`, and `deleted`. However, the frontend `deleteSource` function casts the response as:

```typescript
return request<{ session_id: string; sources: string[] }>("/api/delete-source", { ... });
```

The `deleted` field from the backend response is silently ignored at the type level. This is not a runtime error but the type definition is inaccurate and could mislead a developer expecting a different shape.

**Impact:** Low — the function works correctly at runtime. But the TypeScript type is stale and could mask future changes.

**Fix:** Update the response type to match the backend model:

```typescript
export async function deleteSource(sessionId: string, filename: string) {
  return request<{ session_id: string; sources: string[]; deleted: string }>(
    "/api/delete-source",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ session_id: sessionId, filename }),
    },
  );
}
```

---

### M-2: `cleanup_sessions.py` Uses Deprecated `datetime.utcnow()`

**File:** `backend/cleanup_sessions.py` — `cleanup_old_sessions` function  

**Issue:** The script uses `datetime.utcnow()` which has been deprecated since Python 3.12. It returns a naive datetime (no timezone info), which can cause issues when comparing with timezone-aware datetimes elsewhere.

```python
cutoff = datetime.utcnow() - timedelta(hours=max_age_hours)
```

**Impact:** Deprecation warning in Python 3.12+, potential subtle bugs if the system clock changes or timezone-aware datetimes are introduced.

**Fix:** Use `datetime.now(timezone.utc)`:

```python
cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
```

(The `timezone` import is already present at the top of the file.)

---

### L-1: Redundant Local Import in `cleanup_old_sessions` API Endpoint

**File:** `backend/main.py` — `cleanup_old_sessions` endpoint  

**Issue:** The endpoint re-imports `get_settings` locally:

```python
@app.post("/api/cleanup")
def cleanup_old_sessions() -> dict[str, int]:
    from .config import get_settings
    root = get_settings().session_root
```

The module-level import `from .config import get_settings` is already available. The local import is unnecessary and inconsistent with the rest of the codebase.

**Impact:** Cosmetic — the code works correctly. But it adds confusion and a tiny overhead on every call.

**Fix:** Remove the local import:

```python
@app.post("/api/cleanup")
def cleanup_old_sessions() -> dict[str, int]:
    root = get_settings().session_root
    ...
```

---

### L-2: `generate_script` Does Not Validate LLM Response Has `title` and `summary` Fields

**File:** `backend/gemini_service.py` — `generate_script` function  

**Issue:** After `_extract_json` parses the response, the code accesses `data.get("title")` and `data.get("summary")` with fallbacks. While `_extract_json` now validates that the result is a dict (fix L-1), there is no explicit check that the required top-level keys (`title`, `summary`, `turns`) exist in the parsed JSON. The `_extract_json` function returns any dict, so a valid-but-incomplete JSON response like `{"title": "foo"}` would pass through without error.

```python
data = _extract_json(response.text or "{}")
turns = [...]
return {
    "title": data.get("title") or "Untitled Episode",
    "summary": data.get("summary") or "",
    "turns": turns,
}
```

**Impact:** A partially-complete LLM response would silently lose data (empty `summary`, generic `title`) without raising an error, making debugging harder.

**Fix:** Add a structural check after parsing:

```python
data = _extract_json(response.text or "{}")
for key in ("title", "summary", "turns"):
    if key not in data:
        raise ValueError(f"Missing required field in LLM response: '{key}'")
```

---

### L-3: `_extract_json` May Strip Nested Braces Incorrectly

**File:** `backend/gemini_service.py` — `_extract_json` function  

**Issue:** The function finds the first `{` and the last `}` to delimit the JSON object:

```python
start = cleaned.find("{")
end = cleaned.rfind("}")
if start < 0 or end < start:
    raise ValueError("No valid JSON object found in LLM response.")
cleaned = cleaned[start : end + 1]
```

If the LLM output contains multiple JSON-like structures (e.g., a JSON array *and* a JSON object), or if there's text after the closing `}` containing a `}`, `rfind` could grab the wrong closing brace. Similarly, if the first `{` is inside a string literal, it would be incorrectly used as the start delimiter.

**Impact:** Low — in practice, the Gemini API with `response_mime_type="application/json"` should return a single clean JSON object. But malformed or multi-part responses could cause subtle parsing errors.

**Fix:** Use a proper JSON scanner that respects string boundaries, or use `json.JSONDecoder().raw_decode` to find the first complete JSON value:

```python
import json
from json.decoder import JSONDecodeError

def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").removeprefix("json").strip()
    try:
        decoder = json.JSONDecoder()
        data, idx = decoder.raw_decode(cleaned)
    except JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in LLM response: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in LLM response, got {type(data).__name__}.")
    return data
```

---

## Previous Cosmetic / Informational Items (Unchanged)

The following items from the original report were informational and remain unchanged:

| ID | Severity | File | Status |
|----|----------|------|--------|
| C-1 | Cosmetic | `docker-compose.yml` | Hardcoded `8000:8000` port mapping — acceptable for dev |
| C-2 | Cosmetic | `backend/main.py` | `check_token` uses `startswith("/api/")` — works correctly |
| C-3 | Cosmetic | `backend/models.py` | `StyleSettings` has hardcoded defaults — by design |
| C-4 | Cosmetic | `backend/main.py` | `preview` now has error handling (M-2 fix added it) |

---

## Recommendations (Priority Order)

1. **Fix H-1** — Use `BackgroundTasks` in `preview` to defer temp file cleanup until after response is sent
2. **Fix M-2** — Update frontend `deleteSource` response type to include `deleted` field
3. **Fix M-3** — Replace `datetime.utcnow()` with `datetime.now(timezone.utc)` in `cleanup_sessions.py`
4. **Fix L-1** — Remove redundant local import of `get_settings` in `cleanup_old_sessions` endpoint
5. **Fix L-2** — Add structural validation for required fields in `_extract_json` caller
6. **Fix L-3** — Use `json.JSONDecoder.raw_decode` for more robust JSON extraction
