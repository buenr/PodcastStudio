from pydantic import BaseModel, Field


class ScriptTurn(BaseModel):
    speaker: str = Field(pattern="^(Host A|Host B)$")
    text: str = Field(min_length=1)


class StyleSettings(BaseModel):
    preset: str = Field(default="Friendly", min_length=1)
    target_minutes: int = Field(default=5, ge=1, le=20)
    audience: str = Field(default="curious general audience", min_length=1)
    goal: str = Field(default="explain the key concepts clearly", min_length=1)
    tone: str = Field(default="warm, energetic, and clear", min_length=1)
    pacing: str = Field(default="conversational with room for emphasis", min_length=1)
    host_a_personality: str = Field(default="curious, witty, and good at framing the big picture", min_length=1)
    host_b_personality: str = Field(default="practical, playful, and good at examples", min_length=1)


class UploadResponse(BaseModel):
    session_id: str
    sources: list[str]


class DeleteSourceRequest(BaseModel):
    session_id: str
    filename: str


class DeleteSourceResponse(BaseModel):
    session_id: str
    sources: list[str]
    deleted: str


class GenerateScriptRequest(BaseModel):
    session_id: str
    style: StyleSettings = Field(default_factory=StyleSettings)


class GenerateScriptResponse(BaseModel):
    session_id: str
    turns: list[ScriptTurn]
    title: str = "Untitled Episode"
    summary: str = ""


class GenerateAudioRequest(BaseModel):
    session_id: str
    turns: list[ScriptTurn]
    voice_a: str = "Kore"
    voice_b: str = "Puck"
    style: StyleSettings = Field(default_factory=StyleSettings)


class GenerateAudioResponse(BaseModel):
    session_id: str
    audio_url: str
    filename: str
    duration_seconds: float
