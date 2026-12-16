# GoldenHour AI

**AI-Powered Emergency Coordination Platform** connecting **Bystanders**, **Emergency Dispatchers**, **Ambulance Drivers**, and **Hospitals** in real time to reduce post-crash response delays during the critical Golden Hour.

---

## Key Features

- **Multilingual Bystander App (Flutter — Android & Web):**
  - Voice & text emergency reporting in **Tamil (`ta`)**, **Telugu (`te`)**, **Hindi (`hi`)**, and **English (`en`)** with automatic GPS capture.
  - AI triage extraction using **Gemini** (with OpenAI Whisper + Gemini Audio Transcription fallback) to structure emergency type, patient condition, injuries, and severity.
  - **Safety-First Illustrated First Aid:** Retrieves step-by-step instructions strictly from a curated, validated first-aid knowledge base (never hallucinated medical advice) with custom medical illustrations and native regional **Read Aloud** voice output.
  - Real-time dispatch status tracker (`reported` → `dispatched` → `en_route` → `on_scene` → `transporting` → `arrived`).

- **Unified Command Web Portal (React + Vite + Leaflet):**
  - Single web portal (`GoldenHour_AI/web_portal/`) with role selection for:
    - **Dispatcher Command:** Live emergency queue, interactive Leaflet map, capability-aware **Hospital Recommendation Engine** (10 simulated Chennai hospitals + live registered hospitals, scoring ICU beds, specialists, equipment, and ETA), **Ambulance Assignment**, human-in-the-loop approval, and printable **Dispatch Summary Reports**.
    - **Ambulance Driver:** Register with Ambulance Name, Van ID, and live GPS; view patient pickup & hospital route; launch Google Maps navigation; update live mission status; and trigger `<= 1 km` hospital approach alerts.
    - **Hospital Staff:** Register hospital location via interactive map picker or GPS, manage live ICU/general bed and doctor availability, monitor incoming patients, and receive automatic **`<= 1 km` Pre-Arrival Alerts**.

- **Centralized Backend (Python FastAPI + SQLAlchemy + Render PostgreSQL):**
  - Single source of truth for `emergencies`, `ambulances`, and `hospitals`.
  - Clearly distinguishes simulated prototype inventory (`is_simulated: true`) from live registered units (`is_simulated: false`).

---

## Project Structure

```text
GoldenHour_AI/
├── backend/                  # FastAPI + SQLAlchemy + Render PostgreSQL API
│   ├── main.py
│   ├── database.py
│   ├── models.py
│   ├── schemas.py
│   ├── routes/
│   │   ├── emergency.py      # Core CRUD & status updates
│   │   ├── bystander.py      # Voice/text AI triage, validated first aid, TTS
│   │   ├── dispatcher.py     # Hospital/ambulance matching & dispatch reports
│   │   ├── ambulance.py      # Driver login, GPS updates & active assignments
│   │   └── hospital.py       # Hospital registration, beds & <= 1 km alerts
│   └── services/
│       ├── ai_service.py
│       ├── first_aid_service.py
│       ├── hospital_service.py
│       └── ambulance_service.py
├── bystander_app/            # Flutter mobile & web app for bystanders
├── web_portal/               # Unified React portal (Dispatcher, Driver, Hospital)
└── render.yaml               # Render Web Service deployment blueprint
```

---

## Local Quick Start (Windows PowerShell)

### 1. FastAPI Backend (`http://localhost:8010/docs`)
```powershell
cd "GoldenHour_AI\backend"
.\.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8010 --reload
```
*(Requires `GoldenHour_AI/backend/.env` with `DATABASE_URL`, `GEMINI_API_KEY`, and optional `OPENAI_API_KEY` — see `.env.example`.)*

### 2. Unified Web Portal (`http://localhost:5175`)
```powershell
cd "GoldenHour_AI\web_portal"
npm install
npm run dev
```

### 3. Flutter Bystander App (USB Android Phone or Chrome)
**On USB Android Phone:**
```powershell
adb reverse tcp:8010 tcp:8010
cd "GoldenHour_AI\bystander_app"
flutter run --no-pub --dart-define=API_BASE_URL=http://127.0.0.1:8010
```

**On Chrome:**
```powershell
cd "GoldenHour_AI\bystander_app"
flutter run --no-pub -d chrome
```

---

## Deployment

- **Backend & Database (Render):** Use `GoldenHour_AI/render.yaml` (`rootDir: GoldenHour_AI/backend`, `uvicorn main:app --host 0.0.0.0 --port $PORT`). Set `DATABASE_URL`, `GEMINI_API_KEY`, and `CORS_ORIGINS` in Render Environment Variables.
- **Unified Web Portal (Vercel):** Deploy `GoldenHour_AI/web_portal` with `VITE_API_BASE_URL` pointing to your Render backend URL.
