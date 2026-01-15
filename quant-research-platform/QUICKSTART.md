# Quick Start Guide

Get the Quant Research Platform up and running in minutes!

## Prerequisites

- Docker and Docker Compose installed
- Git (for cloning)

## Step 1: Navigate to Project Directory

```bash
cd "quant-research-platform"
```

## Step 2: Create Environment File

```bash
# Copy example environment file
cp .env.example .env

# Edit .env with your configuration (or use defaults for development)
nano .env  # or use your preferred editor
```

**Minimum required variables in `.env`:**
```env
# Database
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password
POSTGRES_DB=quant_research

# Redis
REDIS_PASSWORD=your_redis_password

# Backend
SECRET_KEY=your_secret_key_min_32_chars_for_production
DATABASE_URL=postgresql://postgres:your_secure_password@postgres:5432/quant_research
REDIS_URL=redis://:your_redis_password@redis:6379/0

# S3/MinIO
MINIO_ROOT_USER=minioadmin
MINIO_ROOT_PASSWORD=your_minio_password
S3_BUCKET_NAME=quant-platform

# Celery
CELERY_BROKER_URL=redis://:your_redis_password@redis:6379/0
CELERY_RESULT_BACKEND=redis://:your_redis_password@redis:6379/0
```

## Step 3: Start Services

```bash
# Start all services in the background
docker-compose up -d

# Or start with logs visible
docker-compose up
```

## Step 4: Run Database Migrations

```bash
# Wait a few seconds for PostgreSQL to be ready, then run:
docker-compose exec backend alembic upgrade head
```

## Step 5: Access the Application

Once services are up (check with `docker-compose ps`):

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Flower (Celery Monitor)**: http://localhost:5555
- **MinIO Console**: http://localhost:9001

## Step 6: Create Your First Account

1. Open http://localhost:3000 in your browser
2. Click "Register"
3. Create an account with your email and password
4. Log in

## Step 7: Verify Everything Works

### Check Services Status

```bash
docker-compose ps
```

All services should show "Up" status.

### Check Logs

```bash
# View all logs
docker-compose logs -f

# View specific service logs
docker-compose logs -f backend
docker-compose logs -f frontend
```

### Test API Health

```bash
curl http://localhost:8000/health
```

Should return: `{"status":"healthy"}`

## Common Commands

### Stop Services
```bash
docker-compose down
```

### Stop and Remove Volumes (⚠️ Deletes Data)
```bash
docker-compose down -v
```

### Restart a Service
```bash
docker-compose restart backend
```

### View Logs
```bash
docker-compose logs -f [service-name]
```

### Execute Commands in Container
```bash
# Backend shell
docker-compose exec backend bash

# Run Python commands
docker-compose exec backend python -c "from app.config import settings; print(settings.environment)"

# Run database migration
docker-compose exec backend alembic upgrade head
```

### Run Tests

```bash
# Backend tests
docker-compose exec backend pytest tests/ -v

# Frontend tests
docker-compose exec frontend npm test

# End-to-end tests
./scripts/e2e_test.sh
```

## Troubleshooting

### Services Won't Start

1. **Check if ports are in use:**
   ```bash
   # Check port 8000
   lsof -i :8000  # macOS/Linux
   netstat -ano | findstr :8000  # Windows
   ```

2. **Check Docker is running:**
   ```bash
   docker info
   ```

3. **View error logs:**
   ```bash
   docker-compose logs [service-name]
   ```

### Database Connection Issues

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check PostgreSQL logs
docker-compose logs postgres

# Test connection
docker-compose exec postgres psql -U postgres -d quant_research -c "SELECT 1;"
```

### Migration Issues

```bash
# Reset migrations (⚠️ Use with caution)
docker-compose exec backend alembic downgrade base
docker-compose exec backend alembic upgrade head
```

### Frontend Not Loading

1. Check frontend logs: `docker-compose logs frontend`
2. Verify environment variables: `docker-compose exec frontend env | grep NEXT_PUBLIC`
3. Rebuild frontend: `docker-compose up -d --build frontend`

## Next Steps

1. **Read the User Guide**: [docs/USER_GUIDE.md](docs/USER_GUIDE.md)
2. **Create Your First Strategy**: Navigate to Strategies → New Strategy
3. **Ingest Market Data**: Go to Data → Ingest Data
4. **Train a Model**: Navigate to Models → Train Model
5. **Run a Backtest**: Go to Backtests → New Backtest

## Production Deployment

For production, use the production Docker Compose file:

```bash
docker-compose -f docker-compose.prod.yml up -d
```

See [README.md](README.md) for more details.

## Getting Help

- Check [README.md](README.md) for overview
- See [docs/USER_GUIDE.md](docs/USER_GUIDE.md) for usage
- Review [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for development
- Open an issue on GitHub for bugs

---

Happy Trading! 📈
