# Quant Research Platform

A comprehensive quantitative research platform for financial data analysis, algorithmic trading strategies, backtesting, and paper trading.

## 🚀 Features

- **Strategy Development**: Create and manage trading strategies with configurable features and risk parameters
- **Model Training**: Train deep learning models (TCN) on historical market data
- **Backtesting Engine**: Event-driven backtesting with walk-forward optimization
- **Paper Trading**: Simulate live trading with real-time position and order management
- **Data Management**: Ingest, store, and manage OHLCV market data
- **Real-time Updates**: WebSocket support for live backtest progress and paper trading updates
- **Anti-Leakage Guarantees**: Strict chronological data splitting to prevent lookahead bias

## 🏗️ Architecture

```
┌─────────────┐         ┌─────────────┐         ┌─────────────┐
│   Frontend  │────────▶│    Nginx    │────────▶│   Backend   │
│  (Next.js)  │◀────────│ (Reverse    │◀────────│  (FastAPI)  │
└─────────────┘         │   Proxy)    │         └─────────────┘
                              │                       │
                              │                       ├──▶ PostgreSQL
                              │                       ├──▶ Redis
                              │                       ├──▶ MinIO/S3
                              │                       └──▶ Celery Workers
                              │
                              └──▶ WebSocket (Socket.IO)
```

## 📋 Tech Stack

### Backend
- **FastAPI**: Modern Python web framework
- **SQLAlchemy**: ORM for database operations
- **PostgreSQL**: Primary database
- **Redis**: Caching and Celery broker
- **Celery**: Asynchronous task processing
- **PyTorch**: Deep learning framework
- **Pandas/NumPy**: Data processing
- **Alembic**: Database migrations
- **Socket.IO**: WebSocket for real-time updates

### Frontend
- **Next.js 14**: React framework with App Router
- **TypeScript**: Type-safe JavaScript
- **Tailwind CSS**: Utility-first CSS framework
- **shadcn/ui**: High-quality UI components
- **Recharts**: Data visualization
- **React Hook Form**: Form management
- **Zustand**: State management
- **Socket.io-client**: WebSocket client

### Infrastructure
- **Docker**: Containerization
- **Docker Compose**: Multi-container orchestration
- **Nginx**: Reverse proxy and load balancer
- **MinIO**: S3-compatible object storage

## 🚀 Quick Start

### Prerequisites

- Docker and Docker Compose
- Git
- (Optional) Python 3.11+ and Node.js 20+ for local development

### Running with Docker Compose

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd quant-research-platform
   ```

2. **Create environment file**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

3. **Start services**
   ```bash
   docker-compose up -d
   ```

4. **Run database migrations**
   ```bash
   docker-compose exec backend alembic upgrade head
   ```

5. **Access the application**
   - Frontend: http://localhost:3000
   - API Docs: http://localhost:8000/docs
   - Flower (Celery monitoring): http://localhost:5555

### Production Deployment

```bash
docker-compose -f docker-compose.prod.yml up -d
```

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for detailed setup instructions.

## 📁 Project Structure

```
quant-research-platform/
├── backend/
│   ├── app/
│   │   ├── api/v1/        # API endpoints
│   │   ├── auth/          # Authentication
│   │   ├── models/        # SQLAlchemy models
│   │   ├── schemas/       # Pydantic schemas
│   │   ├── services/      # Business logic
│   │   ├── config.py      # Configuration
│   │   ├── database.py    # Database setup
│   │   └── main.py        # FastAPI app
│   ├── backtesting/       # Backtesting engine
│   ├── ml/                # Machine learning
│   │   ├── features/      # Feature engineering
│   │   ├── models/        # Model definitions
│   │   └── training/      # Training pipeline
│   ├── workers/           # Celery workers
│   ├── tests/             # Backend tests
│   ├── alembic/           # Database migrations
│   ├── Dockerfile         # Development Dockerfile
│   ├── Dockerfile.prod    # Production Dockerfile
│   └── requirements.txt   # Python dependencies
├── frontend/
│   ├── app/               # Next.js app directory
│   ├── components/        # React components
│   ├── lib/               # Utilities and hooks
│   ├── types/             # TypeScript types
│   ├── __tests__/         # Frontend tests
│   ├── Dockerfile         # Development Dockerfile
│   ├── Dockerfile.prod    # Production Dockerfile
│   └── package.json       # Node dependencies
├── docs/                  # Documentation
├── scripts/               # Utility scripts
├── nginx.conf             # Nginx configuration
├── docker-compose.yml     # Development compose
├── docker-compose.prod.yml # Production compose
├── .gitignore
├── .pre-commit-config.yaml
└── README.md
```

## 📚 Documentation

- [User Guide](docs/USER_GUIDE.md): Getting started, creating strategies, training models, running backtests, paper trading
- [Anti-Leak Guarantees](docs/ANTI_LEAK_GUARANTEES.md): Explanation of lookahead bias prevention
- [Development Guide](docs/DEVELOPMENT.md): Development environment setup, testing, contributing

## 🔐 API Documentation

Interactive API documentation is available at `/docs` when the backend is running:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 🧪 Testing

### Backend Tests
```bash
cd backend
pytest
```

### Frontend Tests
```bash
cd frontend
npm test
```

### End-to-End Tests
```bash
./scripts/e2e_test.sh
```

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for more testing details.

## 🔒 Security

- JWT-based authentication
- Password hashing with bcrypt
- SQL injection protection via SQLAlchemy ORM
- Rate limiting via Nginx
- Security headers configured
- Input validation with Pydantic

See [docs/SECURITY_CHECKLIST.md](docs/SECURITY_CHECKLIST.md) for security audit checklist.

## 🤝 Contributing

We welcome contributions! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This software is provided for educational and research purposes only. It is not intended for use in actual trading with real money. The authors and contributors are not responsible for any financial losses incurred through the use of this software. Always test thoroughly and use at your own risk.

## 🙏 Acknowledgments

- Built with [FastAPI](https://fastapi.tiangolo.com/)
- Frontend powered by [Next.js](https://nextjs.org/)
- UI components from [shadcn/ui](https://ui.shadcn.com/)

## 📧 Contact

For questions or support, please open an issue on GitHub.

---

**Version**: 1.0.0  
**Last Updated**: 2024
