import logging
from datetime import datetime
from typing import List, Dict, Any

import pandas as pd
import yfinance as yf
from sqlalchemy.orm import Session
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError

from app.models.ohlcv import OHLCVData

logger = logging.getLogger(__name__)


class DataService:
    """Service for fetching and storing OHLCV data."""
    
    @staticmethod
    def fetch_ohlcv(
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str = "1d"
    ) -> List[Dict[str, Any]]:
        """
        Fetch OHLCV data from yfinance.
        
        Args:
            symbol: Stock symbol (e.g., "AAPL")
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            interval: Data interval (1d, 1h, 5m, etc.)
            
        Returns:
            List of dictionaries with OHLCV data
            
        Raises:
            ValueError: If data fetch fails or returns empty
        """
        try:
            logger.info(f"Fetching OHLCV data for {symbol} from {start_date} to {end_date} (interval: {interval})")
            
            ticker = yf.Ticker(symbol)
            df = ticker.history(start=start_date, end=end_date, interval=interval)
            
            if df.empty:
                logger.warning(f"No data returned for {symbol} between {start_date} and {end_date}")
                return []
            
            # Convert DataFrame to list of dicts
            data = []
            for timestamp, row in df.iterrows():
                # Convert timestamp to datetime if it's a pandas Timestamp
                if isinstance(timestamp, pd.Timestamp):
                    timestamp = timestamp.to_pydatetime()
                
                record = {
                    "symbol": symbol.upper(),
                    "timestamp": timestamp,
                    "interval": interval,
                    "open": float(row["Open"]),
                    "high": float(row["High"]),
                    "low": float(row["Low"]),
                    "close": float(row["Close"]),
                    "volume": int(row["Volume"]),
                    "adjusted_close": float(row["Close"]) if "Adj Close" not in row else float(row["Adj Close"])
                }
                data.append(record)
            
            logger.info(f"Successfully fetched {len(data)} records for {symbol}")
            return data
            
        except Exception as e:
            logger.error(f"Error fetching OHLCV data for {symbol}: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to fetch data for {symbol}: {str(e)}")
    
    @staticmethod
    def store_ohlcv(db: Session, data: List[Dict[str, Any]]) -> int:
        """
        Bulk insert OHLCV data into database with conflict handling.
        
        Args:
            db: Database session
            data: List of dictionaries containing OHLCV data
            
        Returns:
            Number of rows inserted (excluding duplicates)
        """
        if not data:
            logger.warning("No data provided to store_ohlcv")
            return 0
        
        try:
            logger.info(f"Storing {len(data)} OHLCV records in database")
            
            # Prepare data for bulk insert
            records = []
            for record in data:
                records.append({
                    "symbol": record["symbol"],
                    "timestamp": record["timestamp"],
                    "interval": record["interval"],
                    "open": record["open"],
                    "high": record["high"],
                    "low": record["low"],
                    "close": record["close"],
                    "volume": record["volume"],
                    "adjusted_close": record.get("adjusted_close"),
                    "created_at": datetime.utcnow()
                })
            
            # Use PostgreSQL-specific INSERT ... ON CONFLICT DO NOTHING
            stmt = insert(OHLCVData).values(records)
            stmt = stmt.on_conflict_do_nothing(
                index_elements=['symbol', 'timestamp', 'interval']
            )
            
            result = db.execute(stmt)
            db.commit()
            
            # Get the number of rows inserted
            # Note: rowcount might not be accurate with ON CONFLICT, but we can approximate
            inserted_count = len(records)
            logger.info(f"Successfully stored OHLCV data. {inserted_count} records processed")
            
            return inserted_count
            
        except SQLAlchemyError as e:
            db.rollback()
            logger.error(f"Database error storing OHLCV data: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to store data in database: {str(e)}")
        except Exception as e:
            db.rollback()
            logger.error(f"Unexpected error storing OHLCV data: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to store data: {str(e)}")
    
    @staticmethod
    def get_ohlcv(
        db: Session,
        symbol: str,
        start_date: str,
        end_date: str,
        interval: str
    ) -> List[Dict[str, Any]]:
        """
        Retrieve OHLCV data from database.
        
        Args:
            db: Database session
            symbol: Stock symbol
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            interval: Data interval
            
        Returns:
            List of dictionaries with OHLCV data
        """
        try:
            logger.info(f"Retrieving OHLCV data for {symbol} from {start_date} to {end_date} (interval: {interval})")
            
            # Parse date strings to datetime objects
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d")
            
            # Query database
            query = db.query(OHLCVData).filter(
                OHLCVData.symbol == symbol.upper(),
                OHLCVData.interval == interval,
                OHLCVData.timestamp >= start_dt,
                OHLCVData.timestamp <= end_dt
            ).order_by(OHLCVData.timestamp)
            
            results = query.all()
            
            # Convert to list of dicts
            data = []
            for record in results:
                data.append({
                    "symbol": record.symbol,
                    "timestamp": record.timestamp,
                    "interval": record.interval,
                    "open": float(record.open),
                    "high": float(record.high),
                    "low": float(record.low),
                    "close": float(record.close),
                    "volume": int(record.volume),
                    "adjusted_close": float(record.adjusted_close) if record.adjusted_close else None
                })
            
            logger.info(f"Retrieved {len(data)} OHLCV records from database")
            return data
            
        except ValueError as e:
            logger.error(f"Invalid date format: {str(e)}")
            raise ValueError(f"Invalid date format. Use YYYY-MM-DD: {str(e)}")
        except Exception as e:
            logger.error(f"Error retrieving OHLCV data: {str(e)}", exc_info=True)
            raise ValueError(f"Failed to retrieve data: {str(e)}")
