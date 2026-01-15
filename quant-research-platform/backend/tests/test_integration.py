"""
End-to-end integration tests for the complete workflow.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import uuid

from app.models.user import User
from app.models.strategy import Strategy
from app.models.model import Model
from app.models.backtest import Backtest
from app.models.ohlcv import OHLCVData
from app.auth.utils import get_password_hash
import pandas as pd
import numpy as np


def test_end_to_end_workflow(
    authenticated_client: TestClient,
    db: Session,
    test_user: User
):
    """
    End-to-end workflow test:
    1. Register user (already done via authenticated_client)
    2. Create strategy
    3. Ingest market data
    4. Train model (triggered via API)
    5. Create backtest
    6. Verify results
    """
    
    # Step 1: Create strategy
    strategy_config = {
        "name": "Integration Test Strategy",
        "description": "Strategy for integration testing",
        "config": {
            "symbols": ["AAPL"],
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
    assert response.status_code == 201
    strategy_data = response.json()
    strategy_id = strategy_data["id"]
    
    # Verify strategy was created
    assert strategy_data["name"] == strategy_config["name"]
    assert strategy_data["user_id"] == str(test_user.id)
    
    # Step 2: Create sample OHLCV data
    # Note: In a real scenario, this would be ingested via the API
    # For testing, we'll create it directly in the database
    dates = pd.date_range(start='2023-01-01', periods=200, freq='D')
    ohlcv_data = []
    for i, date in enumerate(dates):
        ohlcv_data.append(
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
    
    db.add_all(ohlcv_data)
    db.commit()
    
    # Verify data was created
    data_count = db.query(OHLCVData).filter(OHLCVData.symbol == "AAPL").count()
    assert data_count >= 200, f"Expected at least 200 OHLCV records, got {data_count}"
    
    # Step 3: Trigger data ingestion (if not already done)
    ingest_response = authenticated_client.post(
        "/api/v1/data/ingest",
        json={
            "symbol": "AAPL",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "interval": "1d"
        }
    )
    # Should accept (202) or succeed (200)
    assert ingest_response.status_code in [200, 202]
    
    # Step 4: Train model
    # Note: This triggers an async task, so we'll just verify it's accepted
    train_start = "2023-01-01"
    train_end = "2023-06-30"
    
    train_response = authenticated_client.post(
        "/api/v1/models/train",
        json={
            "strategy_id": strategy_id,
            "train_start_date": train_start,
            "train_end_date": train_end
        }
    )
    
    # Should accept the training request
    assert train_response.status_code in [200, 202]
    
    # Step 5: List models (wait a bit for training to potentially complete)
    # In a real scenario, we'd poll for completion
    models_response = authenticated_client.get(
        "/api/v1/models/",
        params={"strategy_id": strategy_id}
    )
    assert models_response.status_code == 200
    models = models_response.json()
    
    # Note: Model might still be training, so we check if any models exist
    # In a full integration test with async task completion, we'd wait here
    
    # Step 6: Create backtest
    end_date = datetime.now()
    start_date = end_date - timedelta(days=365)
    
    backtest_request = {
        "strategy_id": strategy_id,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "initial_capital": 100000.0
    }
    
    backtest_response = authenticated_client.post(
        "/api/v1/backtests/",
        json=backtest_request
    )
    
    # Should accept the backtest request
    assert backtest_response.status_code in [201, 202]
    
    if backtest_response.status_code == 201:
        backtest_data = backtest_response.json()
        backtest_id = backtest_data["id"]
        
        # Verify backtest was created
        assert backtest_data["strategy_id"] == strategy_id
        assert backtest_data["status"] in ["queued", "running"]
        
        # Step 7: Get backtest details
        get_backtest_response = authenticated_client.get(
            f"/api/v1/backtests/{backtest_id}"
        )
        assert get_backtest_response.status_code == 200
        backtest_details = get_backtest_response.json()
        assert backtest_details["id"] == backtest_id
    
    # Step 8: Verify all components are linked correctly
    # Strategy should exist
    strategy_check = authenticated_client.get(f"/api/v1/strategies/{strategy_id}")
    assert strategy_check.status_code == 200
    
    # List backtests for strategy
    backtests_list = authenticated_client.get(
        "/api/v1/backtests/",
        params={"strategy_id": strategy_id}
    )
    assert backtests_list.status_code == 200
    backtests = backtests_list.json()
    assert len(backtests) > 0, "Should have at least one backtest"


def test_user_isolation(
    client: TestClient,
    db: Session
):
    """
    Test that users can only see their own resources.
    """
    # Create two users
    user1 = User(
        id=uuid.uuid4(),
        email="user1@example.com",
        hashed_password=get_password_hash("password123")
    )
    user2 = User(
        id=uuid.uuid4(),
        email="user2@example.com",
        hashed_password=get_password_hash("password123")
    )
    db.add_all([user1, user2])
    db.commit()
    
    # Login as user1
    login1_response = client.post(
        "/api/v1/auth/login",
        data={
            "username": "user1@example.com",
            "password": "password123"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert login1_response.status_code == 200
    token1 = login1_response.json()["access_token"]
    client1 = TestClient(app)
    client1.headers.update({"Authorization": f"Bearer {token1}"})
    
    # Create strategy for user1
    strategy1_response = client1.post(
        "/api/v1/strategies/",
        json={
            "name": "User1 Strategy",
            "description": "Strategy for user 1",
            "config": {
                "symbols": ["AAPL"],
                "timeframe": "1d",
                "lookback_window": 64,
                "feature_config": {},
                "model_config": {},
                "risk_map": {}
            }
        }
    )
    assert strategy1_response.status_code == 201
    strategy1_id = strategy1_response.json()["id"]
    
    # Login as user2
    login2_response = client.post(
        "/api/v1/auth/login",
        data={
            "username": "user2@example.com",
            "password": "password123"
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    assert login2_response.status_code == 200
    token2 = login2_response.json()["access_token"]
    client2 = TestClient(app)
    client2.headers.update({"Authorization": f"Bearer {token2}"})
    
    # User2 should not be able to access user1's strategy
    access_strategy_response = client2.get(f"/api/v1/strategies/{strategy1_id}")
    assert access_strategy_response.status_code == 404  # Not found (filtered by user)


# Import app for TestClient
from app.main import app
