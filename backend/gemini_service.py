import base64
import json
import logging
import mimetypes
import time
import wave
from pathlib import Path
from typing import Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

from google import genai
from google.genai import types

from .config import Settings
from .models import ScriptTurn, StyleSettings


VOICE_NAMES = [
    "Zephyr",
    "Puck",
    "Charon",
    "Kore",
    "Fenrir",
    "Leda",
    "Orus",
    "Aoede",
    "Callirrhoe",
    "Autonoe",
    "Enceladus",
    "Iapetus",
    "Umbriel",
    "Algieba",
    "Despina",
    "Erinome",
    "Algenib",
    "Rasalgethi",
    "Laomedeia",
    "Achernar",
    "Alnilam",
    "Schedar",
    "Gacrux",
    "Pulcherrima",
    "Achird",
    "Zubenelgenubi",
    "Vindemiatrix",
    "Sadachbia",
    "Sadaltager",
    "Sulafat",
]


def get_client(settings: Settings) -> genai.Client:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to .env before generating.")
    return genai.Client(api_key=settings.gemini_api_key)


def build_script_prompt(style: StyleSettings) -> str:
    return f"""
You are an expert podcast writer. Turn the attached source material into a two-host podcast script.

Return ONLY valid JSON with this exact shape:
{{
  "title": "short episode title",
  "summary": "one sentence source summary",
  "turns": [
    {{"speaker": "Host A", "text": "spoken line"}},
    {{"speaker": "Host B", "text": "spoken line"}}
  ]
}}

Requirements:
- Target length: about {style.target_minutes} minutes.
- Style preset: {style.preset}.
- Audience: {style.audience}.
- Goal: {style.goal}.
- Tone: {style.tone}.
- Pacing: {style.pacing}.
- Host A personality: {style.host_a_personality}.
- Host B personality: {style.host_b_personality}.
- Make it conversational, faithful to the source, and easy to follow.
- Add a short intro and outro.
- Use analogies, light jokes, and framing where they help comprehension.
- Use only Host A and Host B as speaker names.
- Keep each turn concise enough to be easy to edit.
""".strip()


def _mime_for_file(path: Path) -> str:
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


def _extract_json(text: str) -> dict[str, Any]:
    """Extract a JSON object from an LLM response string.

    Handles markdown code fences and uses json.JSONDecoder.raw_decode to
    correctly handle nested braces without being fooled by multiple JSON
    structures or stray closing braces.
    """
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").removeprefix("json").strip()
    try:
        decoder = json.JSONDecoder()
        data, _idx = decoder.raw_decode(cleaned)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Malformed JSON in LLM response: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object in LLM response, got {type(data).__name__}.")
    return data


def generate_script(settings: Settings, source_paths: list[Path], style: StyleSettings) -> dict[str, Any]:
    client = get_client(settings)
    
    parts = [types.Part.from_text(text=build_script_prompt(style))]
    for path in source_paths:
        source_bytes = path.read_bytes()
        mime_type = _mime_for_file(path)
        parts.append(types.Part.from_bytes(data=source_bytes, mime_type=mime_type))

    response = client.models.generate_content(
        model=settings.script_model,
        contents=parts,
        config=types.GenerateContentConfig(
            temperature=0.85,
            response_mime_type="application/json",
        ),
    )

    data = _extract_json(response.text or "{}")
    for key in ("title", "summary", "turns"):
        if key not in data:
            raise ValueError(f"Missing required field in LLM response: '{key}'")

    turns = [
        ScriptTurn(speaker=turn["speaker"], text=turn["text"]).model_dump()
        for turn in data.get("turns", [])
        if turn.get("speaker") in {"Host A", "Host B"} and turn.get("text")
    ]
    if not turns:
        raise RuntimeError("Gemini did not return editable podcast turns.")
    return {
        "title": data.get("title") or "Untitled Episode",
        "summary": data.get("summary") or "",
        "turns": turns,
    }


def _tts_prompt(turns: list[ScriptTurn], style: StyleSettings) -> str:
    transcript = "\n".join(f"{turn.speaker}: {turn.text}" for turn in turns)
    return f"""
TTS the following two-host podcast conversation between Host A and Host B.

DIRECTOR'S NOTES
Style: {style.tone}; preset {style.preset}.
Pacing: {style.pacing}.
Scene: A clean, modern podcast studio. The hosts sound natural, engaged, and well prepared.
Important: Speak only the transcript. Do not read these instructions aloud.

TRANSCRIPT
{transcript}
""".strip()


def _write_wave(filename: Path, pcm: bytes, channels: int = 1, rate: int = 24000, sample_width: int = 2) -> None:
    with wave.open(str(filename), "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(rate)
        wf.writeframes(pcm)


def _generate_silence_pcm(duration_ms: int = 500, sample_rate: int = 24000) -> bytes:
    """Generate raw PCM zero bytes for the specified duration in milliseconds.
    
    The returned bytes are raw 16-bit PCM samples (little-endian, 2 bytes/sample,
    mono). They are meant to be concatenated with other PCM chunks and written
    via _write_wave to produce a valid WAV file.
    """
    num_samples = int(sample_rate * duration_ms / 1000)
    return b"\x00\x00" * num_samples


def _chunk_turns(turns: list[ScriptTurn], chunk_size: int = 4) -> list[list[ScriptTurn]]:
    """Split turns into chunks of specified size."""
    chunks = []
    for i in range(0, len(turns), chunk_size):
        chunks.append(turns[i:i + chunk_size])
    return chunks


def generate_audio(
    settings: Settings,
    turns: list[ScriptTurn],
    voice_a: str,
    voice_b: str,
    style: StyleSettings,
    output_path: Path,
) -> dict[str, Any]:
    if voice_a not in VOICE_NAMES or voice_b not in VOICE_NAMES:
        raise ValueError("Unknown Gemini TTS voice.")

    logger.info(f"Starting audio generation for {len(turns)} turns")
    total_chars = sum(len(turn.text) for turn in turns)
    logger.info(f"Total transcript length: {total_chars} characters")

    # Note: estimated_duration is a rough heuristic used for logging only.
    # Actual duration is calculated from the combined PCM data below.
    logger.info(f"Estimated audio duration: {len(turns) * 25} seconds (heuristic)")

    client = get_client(settings)
    chunks = _chunk_turns(turns, chunk_size=4)
    logger.info(f"Split into {len(chunks)} chunks")

    all_pcm_chunks = []
    last_error: Exception | None = None

    for chunk_idx, chunk in enumerate(chunks):
        chunk_chars = sum(len(turn.text) for turn in chunk)
        logger.info(f"Processing chunk {chunk_idx + 1}/{len(chunks)} ({chunk_chars} chars, {len(chunk)} turns)")
        
        prompt = _tts_prompt(chunk, style)
        
        for attempt in range(3):
            try:
                start_time = time.time()
                interaction = client.interactions.create(
                    model=settings.tts_model,
                    input=prompt,
                    response_format={"type": "audio"},
                    generation_config={
                        "speech_config": [
                            {"speaker": "Host A", "voice": voice_a},
                            {"speaker": "Host B", "voice": voice_b},
                        ]
                    },
                )
                pcm = base64.b64decode(interaction.output_audio.data)
                elapsed = time.time() - start_time
                logger.info(f"Chunk {chunk_idx + 1} generated in {elapsed:.2f}s ({len(pcm)} bytes)")
                
                all_pcm_chunks.append(pcm)
                
                # Add silence between chunks (except after the last one)
                if chunk_idx < len(chunks) - 1:
                    silence = _generate_silence_pcm(duration_ms=300)
                    all_pcm_chunks.append(silence)
                    logger.info(f"Added 300ms silence buffer after chunk {chunk_idx + 1}")
                
                break
            except Exception as exc:
                last_error = exc
                logger.warning(f"Chunk {chunk_idx + 1} attempt {attempt + 1} failed: {exc}")
                time.sleep(1 + attempt)
        else:
            raise RuntimeError(f"Audio generation failed at chunk {chunk_idx + 1} after retries: {last_error}")

    # Concatenate all chunks
    combined_pcm = b"".join(all_pcm_chunks)
    logger.info(f"Combined audio size: {len(combined_pcm)} bytes")
    _write_wave(output_path, combined_pcm)
    logger.info(f"Audio written to {output_path}")
    
    # Calculate actual duration from combined PCM data (24kHz, 16-bit, mono)
    actual_duration = len(combined_pcm) / (24000 * 2)
    logger.info(f"Actual audio duration: {actual_duration:.2f}s ({len(combined_pcm)} bytes)")
    
    # Return duration info
    return {"duration_seconds": actual_duration}
