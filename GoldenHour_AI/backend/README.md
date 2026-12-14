# GoldenHour AI — Backend

Centralized FastAPI backend for the GoldenHour AI emergency coordination platform.

## Local Setup

1. Create and activate a virtual environment:
   ```powershell
   cd GoldenHour_AI/backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
2. Install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```
3. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Update `DATABASE_URL` in `.env` with your Render PostgreSQL **External Database URL**.
4. Run the server:
   ```powershell
   uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```
5. Open Swagger UI at `http://localhost:8000/docs`.

## Render Deployment

- **Root Directory:** `GoldenHour_AI/backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
- **Environment Variables:** Set `DATABASE_URL` to your Render PostgreSQL **Internal Database URL**.
