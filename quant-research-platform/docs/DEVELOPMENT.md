# Development Guide

This guide covers development environment setup, testing, and contributing to the Quant Research Platform.

## Development Environment Setup

### Prerequisites

- Python 3.11+
- Node.js 20+
- Docker and Docker Compose
- PostgreSQL 15+ (for local development)
- Redis 7+ (for local development)

### Backend Setup

1. **Create virtual environment**
   ```bash
   cd backend
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   ```bash
   cp .env.example .env
   # Edit .env with your local configuration
   ```

4. **Set up database**
   ```bash
   # Start PostgreSQL (or use Docker)
   docker-compose up postgres -d
   
   # Run migrations
   alembic upgrade head
   ```

5. **Run development server**
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

### Frontend Setup

1. **Install dependencies**
   ```bash
   cd frontend
   npm install
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env.local
   # Edit .env.local with your configuration
   ```

3. **Run development server**
   ```bash
   npm run dev
   ```

The frontend will be available at http://localhost:3000

### Using Docker Compose (Recommended)

1. **Start all services**
   ```bash
   docker-compose up -d
   ```

2. **Run migrations**
   ```bash
   docker-compose exec backend alembic upgrade head
   ```

3. **View logs**
   ```bash
   docker-compose logs -f backend
   ```

## Branch Strategy

We use Git Flow:

- `main`: Production-ready code
- `develop`: Integration branch for features
- `feature/*`: Feature branches
- `bugfix/*`: Bug fix branches
- `hotfix/*`: Critical production fixes

### Creating a Feature Branch

```bash
git checkout develop
git pull origin develop
git checkout -b feature/your-feature-name
```

## Commit Message Format

We follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>(<scope>): <subject>

<body>

<footer>
```

### Types

- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, etc.)
- `refactor`: Code refactoring
- `test`: Adding or updating tests
- `chore`: Maintenance tasks

### Examples

```
feat(backtest): add walk-forward optimization

Implemented walk-forward backtesting with configurable windows
and step sizes for more robust strategy evaluation.

Closes #123
```

```
fix(auth): resolve JWT token expiration issue

Fixed issue where tokens were expiring too early in production.
Added proper timezone handling for token expiration.

Fixes #456
```

## Running Tests

### Backend Tests

```bash
cd backend
pytest

# With coverage
pytest --cov=app --cov-report=html

# Specific test file
pytest tests/test_api.py

# Specific test
pytest tests/test_api.py::test_login
```

### Frontend Tests

```bash
cd frontend
npm test

# Watch mode
npm test -- --watch

# Coverage
npm test -- --coverage
```

### End-to-End Tests

```bash
./scripts/e2e_test.sh
```

### Type Checking

**Backend (mypy)**
```bash
cd backend
mypy app/
```

**Frontend (TypeScript)**
```bash
cd frontend
npm run type-check  # If configured
# Or use IDE TypeScript checker
```

## Code Quality

### Pre-commit Hooks

Install pre-commit hooks:
```bash
pip install pre-commit
pre-commit install
```

Hooks will run automatically on commit:
- Black (Python formatting)
- Flake8 (Python linting)
- MyPy (Python type checking)
- Prettier (JavaScript/TypeScript formatting)
- ESLint (JavaScript/TypeScript linting)

### Manual Code Formatting

**Python**
```bash
cd backend
black app/
flake8 app/
mypy app/
```

**TypeScript/JavaScript**
```bash
cd frontend
npm run format
npm run lint
```

## Database Migrations

### Creating a Migration

```bash
cd backend
alembic revision --autogenerate -m "Description of changes"
```

### Applying Migrations

```bash
alembic upgrade head
```

### Rolling Back

```bash
alembic downgrade -1  # Roll back one migration
alembic downgrade base  # Roll back all migrations
```

## API Development

### Adding a New Endpoint

1. Create route in `app/api/v1/`
2. Define Pydantic schemas in `app/schemas/`
3. Add business logic in `app/services/`
4. Update OpenAPI documentation

### Testing API Endpoints

```bash
# Start backend
docker-compose up backend -d

# Test endpoint
curl http://localhost:8000/api/v1/health
```

Use the interactive docs at http://localhost:8000/docs

## Frontend Development

### Adding a New Component

1. Create component in `components/`
2. Add TypeScript types in `types/`
3. Write tests in `__tests__/`
4. Use shadcn/ui for base components

### State Management

- Use React Context for global state (auth)
- Use Zustand for complex state management
- Use React Hook Form for forms

## Pull Request Process

1. **Create feature branch** from `develop`
2. **Make changes** following code style
3. **Write tests** for new functionality
4. **Update documentation** if needed
5. **Run tests** and ensure they pass
6. **Commit** with conventional commit format
7. **Push** to your fork
8. **Create Pull Request** to `develop`
9. **Address review comments**
10. **Merge** after approval

### PR Checklist

- [ ] Code follows style guidelines
- [ ] Tests pass locally
- [ ] New tests added for changes
- [ ] Documentation updated
- [ ] No merge conflicts
- [ ] Commit messages follow convention

## Debugging

### Backend Debugging

**VS Code**
```json
{
  "type": "python",
  "request": "launch",
  "name": "FastAPI",
  "module": "uvicorn",
  "args": ["app.main:app", "--reload"],
  "jinja": true,
  "justMyCode": true
}
```

**Python Debugger**
```python
import pdb; pdb.set_trace()
```

### Frontend Debugging

**Browser DevTools**
- React Developer Tools
- Redux DevTools (if using)
- Network tab for API calls

**Next.js Debugging**
```bash
NODE_OPTIONS='--inspect' npm run dev
```

## Performance Optimization

### Backend

- Use database query optimization
- Add appropriate indexes
- Use caching (Redis) for expensive operations
- Profile with cProfile

### Frontend

- Use Next.js Image component
- Implement code splitting
- Optimize bundle size
- Use React.memo for expensive components

## Security Considerations

1. **Never commit secrets** to version control
2. **Use environment variables** for sensitive data
3. **Validate all inputs** (Pydantic schemas)
4. **Use parameterized queries** (SQLAlchemy ORM)
5. **Implement rate limiting** (Nginx)
6. **Keep dependencies updated** (`npm audit`, `pip-audit`)

## Troubleshooting

### Database Connection Issues

```bash
# Check PostgreSQL is running
docker-compose ps postgres

# Check connection
psql -h localhost -U postgres -d quant_research
```

### Redis Connection Issues

```bash
# Check Redis is running
docker-compose ps redis

# Test connection
redis-cli ping
```

### Port Already in Use

```bash
# Find process using port
lsof -i :8000  # macOS/Linux
netstat -ano | findstr :8000  # Windows

# Kill process
kill -9 <PID>
```

## Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Next.js Documentation](https://nextjs.org/docs)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
- [React Documentation](https://react.dev/)

## Getting Help

- Check existing issues on GitHub
- Ask in discussions
- Review code examples in the repository
- Read API documentation at `/docs`
