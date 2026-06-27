export type Speaker = "Host A" | "Host B";

export type ScriptTurn = {
  speaker: Speaker;
  text: string;
};

export type StyleSettings = {
  preset: string;
  target_minutes: number;
  audience: string;
  goal: string;
  tone: string;
  pacing: string;
  host_a_personality: string;
  host_b_personality: string;
};

export type ScriptResponse = {
  session_id: string;
  title: string;
  summary: string;
  turns: ScriptTurn[];
};

const API_BASE = import.meta.env.VITE_API_BASE ?? "";
const API_TOKEN = import.meta.env.VITE_API_TOKEN ?? "default_local_dev_token";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (!headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${API_TOKEN}`);
  }
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({ detail: response.statusText }));
    throw new Error(payload.detail ?? "Request failed");
  }
  return response.json() as Promise<T>;
}

export async function uploadSources(files: File[], sessionId?: string) {
  const form = new FormData();
  files.forEach((file) => form.append("files", file));
  if (sessionId) {
    form.append("session_id", sessionId);
  }
  return request<{ session_id: string; sources: string[] }>("/api/upload", {
    method: "POST",
    body: form,
  });
}

export async function deleteSource(sessionId: string, filename: string) {
  return request<{ session_id: string; sources: string[]; deleted: string }>("/api/delete-source", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, filename }),
  });
}

export async function generateScript(sessionId: string, style: StyleSettings) {
  return request<ScriptResponse>("/api/script", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, style }),
  });
}

export async function generateAudio(
  sessionId: string,
  turns: ScriptTurn[],
  voiceA: string,
  voiceB: string,
  style: StyleSettings,
) {
  return request<{ audio_url: string; filename: string; duration_seconds: number }>("/api/audio", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: sessionId,
      turns,
      voice_a: voiceA,
      voice_b: voiceB,
      style,
    }),
  });
}

export async function cleanupSessions() {
  return request<{ cleaned: number; remaining: number }>("/api/cleanup", { method: "POST" });
}

export async function getVoices() {
  return request<{ voices: string[] }>("/api/voices");
}

export function absoluteAudioUrl(audioUrl: string) {
  if (/^https?:\/\//.test(audioUrl)) return audioUrl;
  return `${API_BASE}${audioUrl}`;
}


