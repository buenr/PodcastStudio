# Quickstart Guide: Gemini Podcast Studio

Welcome! This guide will walk you through setting up and running the Podcast Studio locally. The application allows developers to upload up to 5 source materials, generate a two-host podcast script using `gemini-3.5-flash`, and synthesize WAV audio using `gemini-3.1-flash-tts-preview`.

---

## 🛠️ Prerequisites

Before you begin, make sure you have the following installed on your system:
- **Python 3.10 or higher**
- **Node.js 18 or higher** (with `npm`)

---

## 🚀 Setup & Execution

### 1. Clone & Configure Environment

Create a `.env` file in the root of the project to configure your Gemini API Key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

> [!IMPORTANT]
> You must get an API key from [Google AI Studio](https://aistudio.google.com/) and paste it in the `.env` file for the app to function.

---

### 2. Run the Backend (FastAPI)

1. Open a terminal in the project root directory.
2. Install Python dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
3. Start the FastAPI development server:
   ```powershell
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```
The backend API will run at `http://127.0.0.1:8000`.

---

### 3. Run the Frontend (React + Vite)

1. Open a second terminal window and navigate to the `frontend/` directory:
   ```powershell
   cd frontend
   ```
2. Install Node dependencies:
   ```powershell
   npm install
   ```
3. Start the Vite development server:
   ```powershell
   npm run dev
   ```
The frontend application will be hosted at `http://127.0.0.1:5173`.

---

## 🎙️ Application Workflow

Once both servers are running, navigate to `http://127.0.0.1:5173` in your browser:

1. **Upload Sources**: 
   - Drag/upload up to 5 source files (PDF, DOCX, TXT, PNG, JPG, or WEBP) in the left panel.
   - You can remove uploaded sources using the trash icon next to each file.
2. **Generate Script**:
   - Fill in your target audience, pacing, goal, and tone.
   - Click **Generate Script** to create the two-host podcast transcript.
3. **Edit Transcript**:
   - Review and manually edit the generated host turns directly inside the center editor.
4. **Generate Audio**:
   - Choose voices for Host A and Host B from the right-hand panel, then click **Generate Audio** to produce the WAV output.
   - Listen to or download the generated WAV file directly.
