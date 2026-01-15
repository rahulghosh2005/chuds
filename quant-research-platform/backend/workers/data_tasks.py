"""
Celery tasks for data ingestion.
"""
import logging
from typing import Dict, Any

from sqlalchemy.orm import Session
from celery import Task

from workers.celery_app import celery_app
from app.database import SessionLocal
from app.services.data_service import DataService

logger = logging.getLogger(__name__)


class DataIngestionTask(Task):
    """Custom task class for data ingestion with database session management."""
    
    _db: Session = None
    
    @property
    def db(self):
        """Get or create database session."""
        if self._db is None:
            self._db = SessionLocal()
        return self._db
    
    def after_return(self, *args, **kwargs):
        """Clean up database session after task completion."""
        if self._db is not None:
            self._db.close()
            self._db = None


@celery_app.task(
    bind=True,
    base=DataIngestionTask,
    name='data.ingest_market_data',
    max_retries=3,
    default_retry_delay=60  # Retry after 60 seconds
)
def ingest_market_data(
    self,
    symbol: str,
    start: str,
    end: str,
    interval: str = "1d"
) -> Dict[str, Any]:
    """
    Ingest market data for a symbol and store in database.
    
    Args:
        self: Task instance (bound task)
        symbol: Stock symbol to ingest
        start: Start date in YYYY-MM-DD format
        end: End date in YYYY-MM-DD format
        interval: Data interval (1d, 1h, 5m, etc.)
        
    Returns:
        Dictionary with ingestion results (symbol, records_inserted, status)
        
    Raises:
        Exception: If ingestion fails (will trigger retry)
    """
    task_id = self.request.id
    db = None
    
    try:
        logger.info(f"[Task {task_id}] Starting data ingestion for {symbol} from {start} to {end}")
        
        # Update task state to PROGRESS
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 0,
                'total': 100,
                'status': f'Fetching data for {symbol}...'
            }
        )
        
        # Step 1: Fetch data from yfinance
        logger.info(f"[Task {task_id}] Fetching OHLCV data from yfinance")
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 25,
                'total': 100,
                'status': f'Fetching market data for {symbol}...'
            }
        )
        
        data = DataService.fetch_ohlcv(
            symbol=symbol,
            start_date=start,
            end_date=end,
            interval=interval
        )
        
        if not data:
            logger.warning(f"[Task {task_id}] No data fetched for {symbol}")
            return {
                'symbol': symbol,
                'records_inserted': 0,
                'status': 'no_data',
                'message': f'No data available for {symbol} between {start} and {end}'
            }
        
        logger.info(f"[Task {task_id}] Fetched {len(data)} records, storing in database")
        
        # Step 2: Store data in database
        self.update_state(
            state='PROGRESS',
            meta={
                'current': 75,
                'total': 100,
                'status': f'Storing {len(data)} records in database...'
            }
        )
        
        # Get database session from task
        db = self.db
        records_inserted = DataService.store_ohlcv(db, data)
        
        logger.info(f"[Task {task_id}] Successfully stored {records_inserted} records for {symbol}")
        
        # Final state update
        result = {
            'symbol': symbol,
            'records_fetched': len(data),
            'records_inserted': records_inserted,
            'records_skipped': len(data) - records_inserted,
            'start_date': start,
            'end_date': end,
            'interval': interval,
            'status': 'success'
        }
        
        self.update_state(
            state='SUCCESS',
            meta=result
        )
        
        return result
        
    except ValueError as e:
        # Data fetch error - don't retry
        error_msg = f"Data fetch failed for {symbol}: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}")
        self.update_state(
            state='FAILURE',
            meta={
                'symbol': symbol,
                'error': error_msg,
                'status': 'fetch_error'
            }
        )
        raise
        
    except Exception as e:
        # Unexpected error - retry
        error_msg = f"Unexpected error ingesting data for {symbol}: {str(e)}"
        logger.error(f"[Task {task_id}] {error_msg}", exc_info=True)
        
        # Rollback database transaction on error
        if db is not None:
            try:
                db.rollback()
            except Exception as rollback_error:
                logger.error(f"[Task {task_id}] Error rolling back transaction: {rollback_error}")
        
        # Update state with retry information
        retry_count = self.request.retries
        max_retries = self.max_retries
        
        self.update_state(
            state='RETRY',
            meta={
                'symbol': symbol,
                'error': error_msg,
                'retry_count': retry_count,
                'max_retries': max_retries,
                'status': 'retrying'
            }
        )
        
        # Retry the task
        raise self.retry(exc=e, countdown=60 * (retry_count + 1))
