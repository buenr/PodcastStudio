import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Download,
  FileAudio,
  FileUp,
  Mic2,
  RefreshCw,
  Sparkles,
  Trash2,
  Wand2,
  FileText,
  FileSpreadsheet,
  Image as ImageIcon,
  File,
} from "lucide-react";
import {
  absoluteAudioUrl,
  cleanupSessions,
  deleteSource,
  generateAudio,
  generateScript,
  getVoices,
  ScriptTurn,
  StyleSettings,
  uploadSources,
} from "./lib/api";
import "./styles.css";

const defaultStyle: StyleSettings = {
  preset: "Academic",
  target_minutes: 5,
  audience: "curious general audience",
  goal: "explain the key concepts clearly",
  tone: "warm, energetic, and clear",
  pacing: "conversational with room for emphasis",
  host_a_personality: "curious, witty, and good at framing the big picture",
  host_b_personality: "practical, playful, and good at examples",
};

const presets = ["Friendly", "News", "Funny", "Academic", "Casual"];

/* ── File Icon Helper ── */
function FileIcon({ name }: { name: string }) {
  const ext = name.split(".").pop()?.toLowerCase() ?? "";
  let icon: React.ReactNode;
  let typeClass = "";

  if (["pdf"].includes(ext)) {
    icon = <FileText size={14} />;
    typeClass = "pdf";
  } else if (["docx", "doc", "odt"].includes(ext)) {
    icon = <FileSpreadsheet size={14} />;
    typeClass = "docx";
  } else if (["png", "jpg", "jpeg", "webp", "gif", "bmp", "svg"].includes(ext)) {
    icon = <ImageIcon size={14} />;
    typeClass = "image";
  } else {
    icon = <File size={14} />;
    typeClass = "txt";
  }

  return <span className={`source-icon ${typeClass}`}>{icon}</span>;
}

function App() {
  const [sessionId, setSessionId] = useState("");
  const [sources, setSources] = useState<string[]>([]);
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [turns, setTurns] = useState<ScriptTurn[]>([]);
  const [transcriptText, setTranscriptText] = useState("");
  const [style, setStyle] = useState<StyleSettings>(defaultStyle);
  const [voices, setVoices] = useState<string[]>(["Algenib", "Aoede"]);
  const [voiceA, setVoiceA] = useState("Aoede");
  const [voiceB, setVoiceB] = useState("Charon");
  const [audioUrl, setAudioUrl] = useState("");
  const [audioDuration, setAudioDuration] = useState(0);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const [progress, setProgress] = useState(0);
  const [isDragOver, setIsDragOver] = useState(false);

  useEffect(() => {
    cleanupSessions().catch(console.error);
    getVoices()
      .then((result) => setVoices(result.voices))
      .catch(() => setVoices(["Kore", "Puck", "Charon", "Aoede", "Sulafat"]));
  }, []);

  useEffect(() => {
    const transcript = turns.map((turn) => `${turn.speaker}: ${turn.text}`).join("\n");
    setTranscriptText(transcript);
  }, [turns]);


  const handleNewSession = () => {
    setSessionId("");
    setSources([]);
    setTitle("");
    setSummary("");
    setTurns([]);
    setAudioUrl("");
    setTranscriptText("");
    setStyle(defaultStyle);
    setProgress(0);
  };

  async function handleUpload(files: FileList | null) {
    if (!files || files.length === 0) return;
    setError("");
    setBusy("Uploading source(s)…");
    try {
      const fileArray = Array.from(files);
      const result = await uploadSources(fileArray, sessionId || undefined);
      setSessionId(result.session_id);
      setSources(result.sources);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    } finally {
      setBusy("");
      setIsDragOver(false);
    }
  }

  async function handleDeleteSource(filename: string) {
    if (!sessionId) return;
    setError("");
    setBusy("Deleting source…");
    try {
      const result = await deleteSource(sessionId, filename);
      setSources(result.sources);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Deletion failed");
    } finally {
      setBusy("");
    }
  }

  async function handleScript() {
    setError("");
    setBusy("Generating script…");
    setProgress(10);
    try {
      const result = await generateScript(sessionId, style);
      setTitle(result.title);
      setSummary(result.summary);
      setTurns(result.turns);
      setAudioUrl("");
      setProgress(100);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Script generation failed");
    } finally {
      setBusy("");
      setTimeout(() => setProgress(0), 1500);
    }
  }

  async function handleAudio() {
    setError("");
    setBusy("Generating Audio…");
    setProgress(5);
    try {
      const result = await generateAudio(sessionId, turns, voiceA, voiceB, style);
      setAudioUrl(absoluteAudioUrl(result.audio_url));
      setAudioDuration(result.duration_seconds);
      setProgress(100);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Audio generation failed");
    } finally {
      setBusy("");
      setTimeout(() => setProgress(0), 1500);
    }
  }

  const canGenerateScript = Boolean(sessionId && sources.length > 0) && !busy;
  const canGenerateAudio = Boolean(sessionId && turns.length) && !busy;
  const wordCount = useMemo(
    () => turns.reduce((sum, turn) => sum + turn.text.split(/\s+/).filter(Boolean).length, 0),
    [turns]
  );
  const hasTranscriptWarning = wordCount > 2000;

  function parseTranscript(text: string): ScriptTurn[] {
    const lines = text.split("\n").filter((line) => line.trim());
    const parsedTurns: ScriptTurn[] = [];
    for (const line of lines) {
      const match = line.match(/^(Host A|Host B):\s*(.+)$/);
      if (match) {
        parsedTurns.push({
          speaker: match[1] as ScriptTurn["speaker"],
          text: match[2],
        });
      }
    }
    return parsedTurns;
  }

  function handleTranscriptChange(value: string) {
    setTranscriptText(value);
    setTurns(parseTranscript(value));
  }

  return (
    <main className="app-shell">
      {/* ── Top Bar ── */}
      <section className="topbar">
        <div>
          <p className="eyebrow">Gemini Podcast Studio</p>
          <h1>Turn source material into a Podcast episode.</h1>
        </div>
        <button onClick={handleNewSession} type="button" className="btn-secondary">
          <RefreshCw size={16} /> New Session
        </button>
      </section>

      {/* ── Error Alert ── */}
      {error && <div className="alert">{error}</div>}

      {/* ── Busy Loader ── */}
      {busy && (
        <div className="busy">
          <div className="pulse-loader" />
          {busy}
        </div>
      )}

      {/* ── Progress Bar ── */}
      {progress > 0 && progress < 100 && (
        <div className="progress-bar">
          <div className="progress-track">
            <div className="progress-fill" style={{ width: `${progress}%` }} />
          </div>
          <span className="progress-label">{progress}%</span>
        </div>
      )}

      {/* ── Workspace ── */}
      <section className="workspace">
        {/* ── Control Panel (Sidebar) ── */}
        <aside className="control-panel">
          {/* Dropzone */}
          <label
            className={`dropzone ${isDragOver ? "drag-over" : ""}`}
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragOver(true);
            }}
            onDragLeave={() => setIsDragOver(false)}
            onDrop={(e) => {
              e.preventDefault();
              setIsDragOver(false);
              handleUpload(e.dataTransfer.files);
            }}
          >
            <FileUp size={28} className="drop-icon" />
            <span>
              {sources.length > 0
                ? `Upload more (${sources.length}/5)`
                : "Drag & drop files here"}
            </span>
            <input
              type="file"
              multiple
              accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp"
              onChange={(e) => handleUpload(e.target.files)}
            />
          </label>

          {/* Sources List */}
          {sources.length > 0 && (
            <div className="sources-list">
              <p className="eyebrow">Uploaded Sources</p>
              {sources.map((name) => (
                <div key={name} className="source-item">
                  <FileIcon name={name} />
                  <span className="source-name" title={name}>
                    {name}
                  </span>
                  <button
                    type="button"
                    className="delete-source-btn"
                    onClick={() => handleDeleteSource(name)}
                    title="Remove source"
                  >
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Style Settings */}
          <label>
            Audience
            <input
              value={style.audience}
              onChange={(e) => setStyle({ ...style, audience: e.target.value })}
              placeholder="e.g. curious general audience"
            />
          </label>

          <label>
            Goal
            <input
              value={style.goal}
              onChange={(e) => setStyle({ ...style, goal: e.target.value })}
              placeholder="e.g. explain key concepts"
            />
          </label>

          {/* Generate Script Button */}
          <button
            className="primary"
            disabled={!canGenerateScript}
            onClick={() => handleScript()}
            type="button"
          >
            <Wand2 size={18} />
            {turns.length ? "Regenerate script" : "Generate script"}
          </button>
        </aside>

        {/* ── Editor Panel (Hero Stage) ── */}
        <section className="editor-panel">
          <div className="editor-head">
            <div>
              <p className="eyebrow">
                {sources.length > 0 ? sources.join(", ") : "No source uploaded"}
              </p>
              <h2>{title || "Episode script"}</h2>
              {summary && <p className="summary">{summary}</p>}
              {hasTranscriptWarning && (
                <div className="warning">
                  ⚠️ Transcript is {wordCount} words. Audio generation may take longer.
                </div>
              )}
            </div>
            <div className="counter">
              <FileAudio size={14} />
              {wordCount} words
            </div>
          </div>

          <div className="turn-list">
            {turns.length === 0 ? (
              <div className="empty">
                <Sparkles size={40} className="empty-icon" />
                <p>
                  Upload a source and generate a script. Your episode transcript
                  will appear here.
                </p>
              </div>
            ) : (
              <textarea
                className="single-transcript"
                value={transcriptText}
                onChange={(e) => handleTranscriptChange(e.target.value)}
                placeholder="Edit transcript here…"
              />
            )}
          </div>
        </section>

        {/* ── Audio Panel ── */}
        <aside className="audio-panel">
          <button
            className="primary"
            disabled={!canGenerateAudio}
            onClick={() => handleAudio()}
            type="button"
          >
            <Mic2 size={18} />
            Generate Audio
          </button>

          {audioUrl && audioDuration > 0 && (
            <div className="audio-duration">
              <FileAudio size={14} /> {Math.floor(audioDuration / 60)}:{String(Math.floor(audioDuration % 60)).padStart(2, "0")} min
            </div>
          )}

          {audioUrl && (
            <div className="audio-output">
              <audio
                controls
                src={audioUrl}
                ref={(audio) => { if (audio) audio.playbackRate = 1; }}
              />

              <a className="download" href={audioUrl} download="podcast.wav">
                <Download size={16} />
                Download WAV
              </a>
            </div>
          )}
        </aside>
      </section>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
