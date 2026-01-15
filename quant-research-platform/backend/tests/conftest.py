"""
Pytest configuration and fixtures.
"""
import pytest
import os
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from fastapi.testclient import TestClient

from app.database import Base, get_db
from app.main import app
from app.models.user import User
from app.models.strategy import Strategy
from app.models.ohlcv import OHLCVData
from app.auth.utils import get_password_hash
import uuid

# Test database URL (use in-memory SQLite or separate test database)
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "sqlite:///./test.db")

# Create test engine and session
test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="function")
def db() -> Generator[Session, None, None]:
    """
    Create a fresh database for each test.
    """
    # Create all tables
    Base.metadata.create_all(bind=test_engine)
    
    # Create session
    session = TestSessionLocal()
    
    try:
        yield session
    finally:
        session.close()
        # Drop all tables after test
        Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def client(db: Session) -> Generator[TestClient, None, None]:
    """
    Create a test client with dependency overrides.
    """
    def override_get_db():
        try:
            yield db
        finally:
            pass
    
    app.dependency_overrides[get_db] = override_get_db
    
    with TestClient(app) as test_client:
        yield test_client
    
    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db: Session) -> User:
    """
    Create a test user.
    """
    user = User(
        id=uuid.uuid4(),
        email="test@example.com",
        hashed_password=get_password_hash("testpassword123")
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def authenticated_client(client: TestClient, test_user: User) -> TestClient:
    """
    Create an authenticated test client.
    """
    # Login to get token
    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": test_user.email,
            "password": "testpassword123"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    
    # Set authorization header
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture
def test_strategy(db: Session, test_user: User) -> Strategy:
    """
    Create a test strategy.
    """
    strategy = Strategy(
        user_id=test_user.id,
        name="Test Strategy",
        description="Test strategy description",
        config={
            "symbols": ["AAPL", "MSFT"],
            "timeframe": "1d",
            "lookback_window": 64,
            "feature_config": {
                "technical_indicators": ["rsi", "macd"],
                "custom_features": []
            },
            "model_config": {
                "architecture": "tcn",
                "hidden_channels": [32, 64],
                "kernel_size": 3,
                "dropout": 0.2,
                "output_type": "distribution"
            },
            "risk_map": {
                "neutral_zone": (-0.001, 0.001),
                "position_scaler": "inverse_volatility",
                "max_exposure": 1.0
            }
        },
        version=1
    )
    db.add(strategy)
    db.commit()
    db.refresh(strategy)
    return strategy


@pytest.fixture
def test_ohlcv_data(db: Session) -> list[OHLCVData]:
    """
    Create test OHLCV data.
    """
    import pandas as pd
    from datetime import datetime, timedelta
    
    # Generate sample OHLCV data
    dates = pd.date_range(end=datetime.now(), periods=100, freq='D')
    data = []
    
    for i, date in enumerate(dates):
        data.append(
            OHLCVData(
                symbol="AAPL",
                timestamp=date,
                interval="1d",
                open=100.0 + i * 0.1,
                high=102.0 + i * 0.1,
                low=99.0 + i * 0.1,
                close=101.0 + i * 0.1,
                volume=1000000 + i * 1000,
                adjusted_close=101.0 + i * 0.1
            )
        )
    
    db.add_all(data)
    db.commit()
    
    return data
