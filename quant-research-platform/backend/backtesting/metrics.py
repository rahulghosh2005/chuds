"""
Backtesting performance metrics calculation.
"""
import logging
from typing import Dict, List, Any
import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


def calculate_sharpe_ratio(returns: np.ndarray, risk_free_rate: float = 0.0, periods_per_year: int = 252) -> float:
    """
    Calculate annualized Sharpe ratio.
    
    Sharpe Ratio = (Mean Return - Risk Free Rate) / (Std Dev of Returns) * sqrt(periods_per_year)
    
    Args:
        returns: Array of period returns
        risk_free_rate: Annual risk-free rate (default: 0.0)
        periods_per_year: Number of periods per year for annualization (default: 252 trading days)
        
    Returns:
        Annualized Sharpe ratio
    """
    if len(returns) == 0:
        return 0.0
    
    if np.std(returns) == 0:
        return 0.0
    
    mean_return = np.mean(returns)
    std_return = np.std(returns)
    
    # Annualize
    sharpe = (mean_return - risk_free_rate / periods_per_year) / std_return * np.sqrt(periods_per_year)
    
    return float(sharpe)


def calculate_max_drawdown(equity_curve: List[float] | np.ndarray) -> Dict[str, float]:
    """
    Calculate maximum drawdown.
    
    Drawdown = (Peak Equity - Current Equity) / Peak Equity
    
    Args:
        equity_curve: Array or list of equity values over time
        
    Returns:
        Dictionary with 'max_drawdown', 'max_drawdown_period', 'peak_equity', 'trough_equity'
    """
    if len(equity_curve) == 0:
        return {
            'max_drawdown': 0.0,
            'max_drawdown_period': 0,
            'peak_equity': 0.0,
            'trough_equity': 0.0
        }
    
    equity_array = np.array(equity_curve)
    
    # Calculate running maximum (peak)
    running_max = np.maximum.accumulate(equity_array)
    
    # Calculate drawdown
    drawdown = (running_max - equity_array) / running_max
    
    # Find maximum drawdown
    max_dd_idx = np.argmax(drawdown)
    max_drawdown = float(drawdown[max_dd_idx])
    
    # Find peak before drawdown
    peak_idx = np.argmax(equity_array[:max_dd_idx + 1])
    
    return {
        'max_drawdown': max_drawdown,
        'max_drawdown_period': int(max_dd_idx),
        'peak_equity': float(running_max[max_dd_idx]),
        'trough_equity': float(equity_array[max_dd_idx])
    }


def calculate_win_rate(trades: List[Dict[str, Any]]) -> Dict[str, float]:
    """
    Calculate win rate and trade statistics.
    
    Args:
        trades: List of trade dictionaries with 'pnl' or calculate from price/quantity
        
    Returns:
        Dictionary with win_rate, num_wins, num_losses, num_trades
    """
    if not trades:
        return {
            'win_rate': 0.0,
            'num_wins': 0,
            'num_losses': 0,
            'num_trades': 0
        }
    
    # Calculate PnL for each trade if not present
    wins = 0
    losses = 0
    
    for i, trade in enumerate(trades):
        if 'pnl' in trade:
            pnl = trade['pnl']
        else:
            # Estimate PnL from trade data (simplified)
            # This would need position tracking in real implementation
            pnl = 0.0
        
        if pnl > 0:
            wins += 1
        elif pnl < 0:
            losses += 1
    
    num_trades = len(trades)
    win_rate = wins / num_trades if num_trades > 0 else 0.0
    
    return {
        'win_rate': float(win_rate),
        'num_wins': wins,
        'num_losses': losses,
        'num_trades': num_trades
    }


def calculate_profit_factor(trades: List[Dict[str, Any]]) -> float:
    """
    Calculate profit factor.
    
    Profit Factor = Total Gross Profit / Total Gross Loss
    
    Args:
        trades: List of trade dictionaries with 'pnl'
        
    Returns:
        Profit factor (returns 0 if no losses)
    """
    if not trades:
        return 0.0
    
    gross_profit = 0.0
    gross_loss = 0.0
    
    for trade in trades:
        pnl = trade.get('pnl', 0.0)
        if pnl > 0:
            gross_profit += pnl
        elif pnl < 0:
            gross_loss += abs(pnl)
    
    if gross_loss == 0:
        return float('inf') if gross_profit > 0 else 0.0
    
    return float(gross_profit / gross_loss)


def calculate_all_metrics(
    equity_curve: List[Dict[str, Any]] | List[float],
    trades: List[Dict[str, Any]],
    initial_capital: float,
    risk_free_rate: float = 0.0,
    periods_per_year: int = 252
) -> Dict[str, Any]:
    """
    Calculate all performance metrics for a backtest.
    
    Args:
        equity_curve: List of equity snapshots (dicts with 'equity' key) or list of equity values
        trades: List of trade dictionaries
        initial_capital: Starting capital
        risk_free_rate: Annual risk-free rate (default: 0.0)
        periods_per_year: Number of periods per year (default: 252)
        
    Returns:
        Dictionary with all calculated metrics
    """
    # Extract equity values
    if equity_curve and isinstance(equity_curve[0], dict):
        equity_values = [snapshot['equity'] for snapshot in equity_curve]
    else:
        equity_values = list(equity_curve)
    
    if len(equity_values) < 2:
        logger.warning("Insufficient equity curve data for metrics calculation")
        return {
            'total_return': 0.0,
            'annualized_return': 0.0,
            'sharpe_ratio': 0.0,
            'max_drawdown': 0.0,
            'win_rate': 0.0,
            'profit_factor': 0.0,
            'num_trades': 0
        }
    
    equity_array = np.array(equity_values)
    
    # Calculate returns
    returns = np.diff(equity_array) / equity_array[:-1]
    
    # Total return
    total_return = (equity_array[-1] - initial_capital) / initial_capital
    
    # Annualized return
    num_periods = len(returns)
    if num_periods > 0:
        annualized_return = (1 + total_return) ** (periods_per_year / num_periods) - 1
    else:
        annualized_return = 0.0
    
    # Sharpe ratio
    sharpe = calculate_sharpe_ratio(returns, risk_free_rate, periods_per_year)
    
    # Max drawdown
    drawdown_metrics = calculate_max_drawdown(equity_array)
    
    # Win rate
    win_rate_metrics = calculate_win_rate(trades)
    
    # Profit factor
    profit_factor = calculate_profit_factor(trades)
    
    # Compile all metrics
    metrics = {
        'total_return': float(total_return),
        'annualized_return': float(annualized_return),
        'sharpe_ratio': float(sharpe),
        'max_drawdown': drawdown_metrics['max_drawdown'],
        'max_drawdown_period': drawdown_metrics['max_drawdown_period'],
        'win_rate': win_rate_metrics['win_rate'],
        'num_wins': win_rate_metrics['num_wins'],
        'num_losses': win_rate_metrics['num_losses'],
        'profit_factor': float(profit_factor) if profit_factor != float('inf') else None,
        'num_trades': win_rate_metrics['num_trades'],
        'final_equity': float(equity_array[-1]),
        'initial_capital': float(initial_capital)
    }
    
    return metrics
