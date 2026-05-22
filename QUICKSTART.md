# Quick Start Guide — ClauseGuard AI

Get up and running in under 10 minutes.

## Prerequisites
- Python 3.11+ (`python --version`)
- Node.js 18+ (`node --version`)
- Angular CLI: `npm install -g @angular/cli`
- Git

## Steps

1. **Clone the repository**
   ```bash
   git clone <repo-url>
   cd project_02_clauseguard_ai
   ```

2. **Set up the backend**
   ```bash
   cd backend
   python -m venv venv
   venv\Scripts\activate   # Windows
   # source venv/bin/activate  # macOS/Linux
   ```

3. **Install backend dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   ```
   Open `.env` and set:
   - `SECRET_KEY` — run: `python -c "import secrets; print(secrets.token_hex(32))"`
   - `OPENAI_API_KEY` — your OpenAI key (required for compliance analysis)
   - `AZURE_DOC_INTELLIGENCE_ENDPOINT` and `AZURE_DOC_INTELLIGENCE_KEY` — required for OCR
   - `DATABASE_URL` — defaults to SQLite for local dev

5. **Run database migrations**
   ```bash
   alembic upgrade head
   # OR if using direct init:
   python -c "from app.database import Base, engine; Base.metadata.create_all(engine)"
   ```

6. **Start the backend**
   ```bash
   uvicorn app.main:app --reload --port 8002
   ```
   API available at: http://localhost:8002/docs

7. **Set up the frontend** (new terminal)
   ```bash
   cd ../frontend
   npm install
   ```

8. **Start the frontend**
   ```bash
   ng serve --port 4200
   ```
   App available at: http://localhost:4200

9. **Log in**
   - Email: `qa@clauseguard-demo.com`
   - Password: `SecurePass1`

## Troubleshooting
- **Backend won't start**: Check `.env` has all required keys; run `pip install -r requirements.txt` again
- **Angular blank page**: Make sure backend is running first; check `proxy.conf.json` points to correct backend port
- **Database errors**: Delete `*.db` and re-run migration step
- **Compliance analysis hangs**: Ensure `OPENAI_API_KEY` is valid and has quota
- **OCR fails**: Confirm Azure Document Intelligence credentials are set correctly
