# Deployment Guide — ClauseGuard AI

## Docker Compose (Recommended)

### Prerequisites
- Docker 24+
- Docker Compose v2

### Steps

1. **Copy environment files**
   ```bash
   cp backend/.env.example backend/.env
   # Edit backend/.env with production values
   ```

2. **Build and start**
   ```bash
   docker compose up --build -d
   ```

3. **Seed initial data**
   ```bash
   docker compose exec backend python -c "from app.database import Base, engine; Base.metadata.create_all(engine)"
   ```

App available at: http://localhost:4200  
API docs at: http://localhost:8002/docs

## Manual Deployment

### Backend (Production)
```bash
cd backend
pip install -r requirements.txt
export SECRET_KEY="<strong-random-key>"
export DATABASE_URL="postgresql+asyncpg://user:pass@host:5432/clauseguard"
export OPENAI_API_KEY="sk-..."
export AZURE_DOC_INTELLIGENCE_ENDPOINT="https://..."
export AZURE_DOC_INTELLIGENCE_KEY="..."
alembic upgrade head
gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8002
```

### Celery Worker (separate process)
```bash
celery -A app.core.celery_app worker --loglevel=info -Q ocr,analysis,embedding,redline,notification,default -c 6
```

### Frontend (Production Build)
```bash
cd frontend
npm install
ng build --configuration=production
# Serve dist/ with nginx or a static file server
```

## Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| SECRET_KEY | Yes | JWT signing key — use 64+ random hex chars |
| DATABASE_URL | Yes | PostgreSQL async connection string |
| CORS_ORIGINS | Yes | Allowed CORS origins (comma-separated) |
| OPENAI_API_KEY | Yes | OpenAI API key for compliance analysis |
| AZURE_DOC_INTELLIGENCE_ENDPOINT | Yes | Azure DI endpoint URL |
| AZURE_DOC_INTELLIGENCE_KEY | Yes | Azure DI API key |
| REDIS_URL | Yes | Redis connection URL |
| DEEPINFRA_API_KEY | If voice enabled | DeepInfra Whisper key |
| STRIPE_SECRET_KEY | If billing enabled | Stripe secret key |
| QDRANT_URL | If vector search enabled | Qdrant server URL |
| ACCESS_TOKEN_EXPIRE_MINUTES | No | JWT TTL (default: 15) |

## Security Checklist
- [ ] Change default admin password after first login
- [ ] Use a strong, unique SECRET_KEY (64+ hex chars)
- [ ] Set CORS_ORIGINS to your actual domain only
- [ ] Never commit `.env` to version control
- [ ] Enable HTTPS in production
- [ ] Rotate all API keys before going live
- [ ] Move secrets to Azure Key Vault or AWS Secrets Manager
