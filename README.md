# Gemini Podcast Studio 🎙️✨

Gemini Podcast Studio is a modern, production-ready, session-scoped web application that transforms uploaded source materials (documents, text, and images) into a highly engaging, two-host podcast script. Users can edit speaker turns in real time and generate professional-grade, multi-host audio (WAV) using state-of-the-art Gemini LLM and Text-To-Speech (TTS) models.

---

## 🚀 Key Features

- **Multi-Source Ingestion:** Upload up to 5 source files per session including PDFs, Word Documents (`.docx`), plain text (`.txt`), and images (`.png`, `.jpg`, `.jpeg`, `.webp`).
- **Dynamic Script Generation:** Generates a highly conversational podcast script for two hosts (Host A & Host B) tailored to custom settings (audience, goal, tone, pacing, and detailed host personas).
- **Interactive Script Editor:** A single-pane transcript editor that allows real-time modifications before triggering audio generation.
- **Advanced multi-voice TTS:** Synthesizes realistic audio with separate voice profiles for Host A and Host B using Gemini's audio-native capabilities. Supports a large catalog of 30 voice presets.
- **Session Isolation & Cleanup:** Fully containerized and session-scoped data architecture with automatic periodic removal of old sessions to optimize server storage.
- **Dockerized Deployment:** Simplified container orchestration with Docker and Docker Compose.

---

## 🛠️ Tech Stack

### Backend
- **FastAPI:** High-performance, async-first Python web framework.
- **Pydantic v2 & Pydantic Settings:** Strict type safety, input validation, and secure configuration.
- **Google GenAI SDK:** Direct API integration for advanced content generation and text-to-speech services.
- **Uvicorn:** Production-grade ASGI server implementation.

### Frontend
- **React & TypeScript:** Type-safe, component-driven user interface.
- **Vite:** Next-generation frontend build tooling.
- **Tailwind CSS & Lucide Icons:** Clean, modern, and highly responsive user interface styling.

---

## 📂 Project Structure

```text
├── backend/                   # FastAPI Backend
│   ├── cleanup_sessions.py    # Background/cron utility to purge expired sessions
│   ├── config.py              # Application settings and environment validation
│   ├── gemini_service.py      # Core wrappers for Gemini LLM script and TTS audio models
│   ├── main.py                # FastAPI routes, CORS configuration, and security middleware
│   └── models.py              # Pydantic schemas for structured requests/responses
├── frontend/                  # React + TypeScript Frontend
│   ├── src/
│   │   ├── lib/
│   │   │   └── api.ts         # Axios/Fetch integration client for the backend API
│   │   ├── main.tsx           # Single-page application mounting point and UI logic
│   │   └── styles.css         # Styling directives and interactive component skins
│   └── package.json           # Frontend dependencies and development scripts
├── docker-compose.yml         # Container configuration file
├── Dockerfile                 # Multi-stage release builder for backend and frontend asset compilation
├── requirements.txt           # Python backend dependencies
└── .env.example               # Configurable environment templates
```

---

## ⚙️ Configuration & Environment Variables

Create a `.env` file in the root directory. Below are the supported environment variables:

| Variable Name | Required | Default Value | Description |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | **Yes** | *None* | Google Gemini API credentials. |
| `API_TOKEN` | **Yes** | *None* | Secure bearer token to authenticate client requests. |
| `FRONTEND_ORIGIN` | No | `http://localhost:5173` | Allowed origin for frontend-to-backend CORS configurations. |
| `CORS_PORTS` | No | `5173,5174,5176` | Comma-separated list of local dev ports allowed by CORS. |
| `SESSION_ROOT` | No | `./sessions` | Local directory path on disk where active sessions are stored. |
| `MAX_UPLOAD_SIZE_MB` | No | `25` | Maximum single-file upload limit (in Megabytes). |
| `MAX_SOURCES` | No | `5` | Maximum number of active source files allowed per session folder. |

---

## 📡 API Specifications

The backend secures endpoints under `/api/*` using Bearer authentication (with exceptions for health, cleanup, and file downloads).

### Authentication
Requests to protected endpoints must include the following header:
```http
Authorization: Bearer <your_api_token_here>
```

---

### Endpoint Catalog

#### 1. System Health
- **Endpoint:** `GET /api/health`
- **Authentication:** None (Public)
- **Response:**
  ```json
  {
    "status": "ok"
  }
  ```

#### 2. Get Available Voices
- **Endpoint:** `GET /api/voices`
- **Response:**
  ```json
  {
    "voices": ["Zephyr", "Puck", "Charon", "Kore", "Fenrir", ...]
  }
  ```

#### 3. Upload Source Materials
- **Endpoint:** `POST /api/upload`
- **Content-Type:** `multipart/form-data`
- **Body parameters:**
  - `files`: File payload list (maximum 5 files, <= 25MB each).
  - `session_id`: (Optional) Existing 32-character hexadecimal UUID string. If empty, a new session id is created and returned.
- **Response:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "sources": ["source_doc.pdf", "data_sheet.png"]
  }
  ```

#### 4. Delete Source File
- **Endpoint:** `POST /api/delete-source`
- **Content-Type:** `application/json`
- **Body:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "filename": "source_doc.pdf"
  }
  ```
- **Response:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "sources": ["data_sheet.png"],
    "deleted": "source_doc.pdf"
  }
  ```

#### 5. Generate Script
- **Endpoint:** `POST /api/script`
- **Content-Type:** `application/json`
- **Body:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "style": {
      "preset": "Friendly",
      "target_minutes": 5,
      "audience": "curious general audience",
      "goal": "explain the key concepts clearly",
      "tone": "warm, energetic, and clear",
      "pacing": "conversational with room for emphasis",
      "host_a_personality": "curious, witty, and good at framing the big picture",
      "host_b_personality": "practical, playful, and good at examples"
    }
  }
  ```
- **Response:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "title": "Unlocking the Future of AI",
    "summary": "An insightful look into generative tools.",
    "turns": [
      { "speaker": "Host A", "text": "Welcome to our podcast! Today we are discussing..." },
      { "speaker": "Host B", "text": "That's right! It's amazing how fast this is moving." }
    ]
  }
  ```

#### 6. Generate Podcast Audio
- **Endpoint:** `POST /api/audio`
- **Content-Type:** `application/json`
- **Body:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "turns": [
      { "speaker": "Host A", "text": "Welcome to our podcast!" },
      { "speaker": "Host B", "text": "Glad to be here!" }
    ],
    "voice_a": "Aoede",
    "voice_b": "Puck",
    "style": { ... }
  }
  ```
- **Response:**
  ```json
  {
    "session_id": "89f381283a04e8d3b841a0e8d0e...",
    "audio_url": "/api/audio/89f381283a04e8d3b841a0e8d0e.../podcast.wav",
    "filename": "podcast.wav",
    "duration_seconds": 124.5
  }
  ```

#### 7. Download Audio File
- **Endpoint:** `GET /api/audio/{session_id}/{filename}`
- **Authentication:** None (Public - browser direct playback compatible)
- **Response:** `audio/wav` binary stream.

#### 8. Direct Voice Preview
- **Endpoint:** `POST /api/preview`
- **Authentication:** None (Public)
- **Query parameters:**
  - `voice`: Name of the voice to preview (e.g. `Aoede`).
  - `text`: Preview text string (Defaults to `Hello`).
- **Response:** Direct `audio/wav` file stream preview.

#### 9. Clear Outdated Sessions
- **Endpoint:** `POST /api/cleanup`
- **Authentication:** None (Public)
- **Response:**
  ```json
  {
    "cleaned": 3,
    "remaining": 1
  }
  ```

---

## 💻 Local Installation & Setup

### Prerequisites
- **Python:** 3.11 or higher
- **Node.js:** 18.x or higher with `npm`
- A valid **Google Gemini API Key**

---

### Step 1: Environment Setup
Clone this repository and create a `.env` file in the root directory:
```bash
cp .env.example .env
```
Fill in your configuration:
```env
GEMINI_API_KEY=AIzaSyYourActualKeyHere...
API_TOKEN=your_secure_api_bearer_token
```

### Step 2: Running the Backend
1. Create a Python virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
2. Install dependency requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Boot up the FastAPI Uvicorn server:
   ```bash
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```
The backend API documentation is available at `http://127.0.0.1:8000/docs`.

### Step 3: Running the Frontend
1. Navigate to the frontend workspace directory:
   ```bash
   cd frontend
   ```
2. Install Node.js dependencies:
   ```bash
   npm install
   ```
3. Run the Vite local development server:
   ```bash
   npm run dev
   ```
4. Access the frontend app at `http://localhost:5173`.

---

## 🐳 Running with Docker

Run both backend and compiled static frontend assets inside a lightweight unified container.

### Step 1: Build the Docker Image
```bash
docker build -t podcast-studio .
```

### Step 2: Run the Container
```bash
docker run -d \
  -p 8000:8000 \
  -e GEMINI_API_KEY="your_api_key_here" \
  -e API_TOKEN="your_secure_api_bearer_token" \
  -v $(pwd)/sessions:/app/sessions \
  --name podcast-studio-app \
  podcast-studio
```

### Step 3: Orchestrate with Docker Compose
To manage storage mounts and environment variables seamlessly:
```bash
docker-compose up --build -d
```
Access the application on `http://localhost:8000`.

---

## 🧹 Housekeeping & Session Cleanup

To prevent sessions from taking up endless disk space, run the periodic script utility using standard cron configurations or manual system triggers:

```bash
# Delete all inactive folders older than 24 hours under the sessions directory
python -m backend.cleanup_sessions
```
