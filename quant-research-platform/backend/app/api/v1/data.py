from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import distinct

from app.database import get_db
from app.models.user import User
from app.models.ohlcv import OHLCVData
from app.services.data_service import DataService
from app.auth.routes import get_current_user

router = APIRouter(prefix="/data", tags=["data"])


@router.get("/symbols")
def get_symbols(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db)
):
    """
    Get list of distinct symbols from ohlcv_data table.
    
    Args:
        current_user: Authenticated user (required)
        db: Database session
        
    Returns:
        Dictionary with list of symbols
    """
    try:
        # Query distinct symbols
        symbols_query = db.query(distinct(OHLCVData.symbol)).order_by(OHLCVData.symbol)
        symbols = [row[0] for row in symbols_query.all()]
        
        return {"symbols": symbols}
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve symbols: {str(e)}"
        )


@router.post("/ingest")
def ingest_data(
    current_user: Annotated[User, Depends(get_current_user)],
    symbol: str = Query(..., description="Stock symbol to ingest"),
    start_date: str = Query(..., description="Start date in YYYY-MM-DD format"),
    end_date: str = Query(..., description="End date in YYYY-MM-DD format"),
    interval: str = Query(default="1d", description="Data interval (1d, 1h, 5m, etc.)"),
    db: Session = Depends(get_db)
):
    """
    Trigger data ingestion task.
    
    Args:
        symbol: Stock symbol to ingest
        start_date: Start date in YYYY-MM-DD format
        end_date: End date in YYYY-MM-DD format
        interval: Data interval
        current_user: Authenticated user (required)
        db: Database session
        
    Returns:
        Job ID and status
        
    TODO: Replace with actual Celery task when workers are set up
    """
    # Placeholder for Celery task
    # In the future, this will trigger: task = ingest_data_task.delay(symbol, start_date, end_date, interval)
    job_id = str(uuid.uuid4())
    
    # For now, just return a job ID
    # TODO: Replace with actual Celery task invocation
    # task = ingest_data_task.delay(symbol, start_date, end_date, interval)
    # return {"job_id": task.id, "status": "queued"}
    
    return {"job_id": job_id, "status": "queued"}


@router.get("/ohlcv/{symbol}")
def get_ohlcv_data(
    symbol: str,
    current_user: Annotated[User, Depends(get_current_user)],
    start: str = Query(..., alias="start_date", description="Start date in YYYY-MM-DD format"),
    end: str = Query(..., alias="end_date", description="End date in YYYY-MM-DD format"),
    interval: str = Query(default="1d", description="Data interval (1d, 1h, 5m, etc.)"),
    db: Session = Depends(get_db)
):
    """
    Get OHLCV data for a specific symbol.
    
    Args:
        symbol: Stock symbol
        start: Start date (query param alias: start_date)
        end: End date (query param alias: end_date)
        interval: Data interval
        current_user: Authenticated user (required)
        db: Database session
        
    Returns:
        Dictionary with OHLCV data list
    """
    try:
        # Use DataService to retrieve data
        data = DataService.get_ohlcv(
            db=db,
            symbol=symbol,
            start_date=start,
            end_date=end,
            interval=interval
        )
        
        return {"data": data}
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve OHLCV data: {str(e)}"
        )
