"""
API endpoint tests using pytest and httpx.
"""
import pytest
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.user import User
from app.models.strategy import Strategy
from app.models.ohlcv import OHLCVData
from app.auth.utils import get_password_hash, create_access_token
import uuid
from datetime import datetime, timedelta


def test_register_user(client: TestClient):
    """
    Test user registration endpoint.
    """
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@example.com",
            "password": "testpassword123",
            "full_name": "Test User"
        }
    )
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert "id" in data
    assert data["email"] == "newuser@example.com"
    assert "password" not in data  # Password should not be returned


def test_login(client: TestClient, test_user: User):
    """
    Test user login endpoint.
    """
    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": test_user.email,
            "password": "testpassword123"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_invalid_credentials(client: TestClient, test_user: User):
    """
    Test login with invalid credentials.
    """
    response = client.post(
        "/api/v1/auth/login",
        data={
            "username": test_user.email,
            "password": "wrongpassword"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_create_strategy(authenticated_client: TestClient, test_user: User):
    """
    Test strategy creation endpoint.
    """
    strategy_config = {
        "name": "Test Strategy",
        "description": "Test strategy description",
        "config": {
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
        }
    }
    
    response = authenticated_client.post("/api/v1/strategies/", json=strategy_config)
    
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["name"] == strategy_config["name"]
    assert data["version"] == 1
    assert data["user_id"] == str(test_user.id)


def test_create_strategy_unauthorized(client: TestClient):
    """
    Test strategy creation without authentication.
    """
    strategy_config = {
        "name": "Test Strategy",
        "description": "Test strategy description",
        "config": {}
    }
    
    response = client.post("/api/v1/strategies/", json=strategy_config)
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


def test_list_strategies(authenticated_client: TestClient, test_strategy: Strategy):
    """
    Test listing strategies endpoint.
    """
    response = authenticated_client.get("/api/v1/strategies/")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)
    assert len(data) > 0
    assert any(s["id"] == str(test_strategy.id) for s in data)


def test_get_strategy(authenticated_client: TestClient, test_strategy: Strategy):
    """
    Test getting a specific strategy.
    """
    response = authenticated_client.get(f"/api/v1/strategies/{test_strategy.id}")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == str(test_strategy.id)
    assert data["name"] == test_strategy.name


def test_ingest_data(authenticated_client: TestClient, db: Session):
    """
    Test data ingestion endpoint.
    """
    # Note: This would typically trigger a Celery task
    # For testing, we verify the endpoint accepts the request
    ingest_request = {
        "symbol": "AAPL",
        "start_date": "2023-01-01",
        "end_date": "2023-12-31",
        "interval": "1d"
    }
    
    response = authenticated_client.post("/api/v1/data/ingest", json=ingest_request)
    
    # Should accept the request (202 Accepted for async tasks)
    assert response.status_code in [status.HTTP_202_ACCEPTED, status.HTTP_200_OK]


def test_get_ohlcv(authenticated_client: TestClient, test_ohlcv_data: list[OHLCVData]):
    """
    Test getting OHLCV data endpoint.
    """
    response = authenticated_client.get(
        "/api/v1/data/ohlcv/AAPL",
        params={
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "interval": "1d"
        }
    )
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "data" in data
    assert isinstance(data["data"], list)


def test_get_symbols(authenticated_client: TestClient):
    """
    Test getting available symbols endpoint.
    """
    response = authenticated_client.get("/api/v1/data/symbols")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "symbols" in data
    assert isinstance(data["symbols"], list)


def test_create_backtest(authenticated_client: TestClient, test_strategy: Strategy):
    """
    Test creating a backtest.
    """
    from datetime import datetime, timedelta
    
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    backtest_request = {
        "strategy_id": str(test_strategy.id),
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "initial_capital": 100000.0
    }
    
    response = authenticated_client.post("/api/v1/backtests/", json=backtest_request)
    
    # Should accept the request (202 Accepted for async tasks)
    assert response.status_code in [status.HTTP_201_CREATED, status.HTTP_202_ACCEPTED]
    
    if response.status_code == status.HTTP_201_CREATED:
        data = response.json()
        assert data["strategy_id"] == str(test_strategy.id)
        assert data["status"] in ["queued", "running"]


def test_list_backtests(authenticated_client: TestClient, test_strategy: Strategy):
    """
    Test listing backtests.
    """
    response = authenticated_client.get("/api/v1/backtests/")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert isinstance(data, list)


def test_get_current_user(authenticated_client: TestClient, test_user: User):
    """
    Test getting current authenticated user.
    """
    response = authenticated_client.get("/api/v1/auth/me")
    
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == str(test_user.id)
    assert data["email"] == test_user.email


def test_get_current_user_unauthorized(client: TestClient):
    """
    Test getting current user without authentication.
    """
    response = client.get("/api/v1/auth/me")
    
    assert response.status_code == status.HTTP_401_UNAUTHORIZED
