# Podcast Studio

A session-scoped FastAPI + React app that turns uploaded source material into a two-host podcast script, lets you edit the speaker turns, and generates a WAV using Gemini TTS.

## Models

- Script generation: `gemini-3.5-flash`
- Text to speech: `gemini-3.1-flash-tts-preview`

## Local Setup

1. Create a `.env` file:

   ```env
   GEMINI_API_KEY=your_key_here
   ```

2. Install backend dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Install frontend dependencies:

   ```powershell
   cd frontend
   npm install
   ```

4. Start the backend:

   ```powershell
   uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
   ```

5. Start the frontend:

   ```powershell
   cd frontend
   npm run dev
   ```

6. Open `http://127.0.0.1:5173`.

## MVP Notes

- Supported uploads: PDF, DOCX, TXT, PNG, JPG/JPEG, and WEBP.
- Uploads are stored only inside a generated session folder under `sessions/`.
- The source file is sent inline to Gemini for script generation.
- Edited script turns are sent directly to TTS without a rewrite step.
- Audio output is WAV.
- No database or multi-user account system is included yet.
