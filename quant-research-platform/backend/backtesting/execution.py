"""
Order execution simulation with slippage and commission modeling.
"""
import logging
from typing import Dict, Any
from decimal import Decimal

logger = logging.getLogger(__name__)


class ExecutionSimulator:
    """
    Simulates order execution with realistic market frictions.
    """
    
    def __init__(
        self,
        commission_rate: float = 0.001,  # 0.1% commission
        slippage_rate: float = 0.0005,  # 0.05% slippage
        commission_type: str = "percentage"  # "percentage" or "fixed"
    ):
        """
        Initialize execution simulator.
        
        Args:
            commission_rate: Commission rate (default: 0.001 = 0.1%)
            slippage_rate: Slippage rate (default: 0.0005 = 0.05%)
            commission_type: "percentage" or "fixed" (default: "percentage")
        """
        self.commission_rate = commission_rate
        self.slippage_rate = slippage_rate
        self.commission_type = commission_type
        
        logger.info(f"ExecutionSimulator initialized: commission={commission_rate}, slippage={slippage_rate}")
    
    def simulate_order(
        self,
        order: Dict[str, Any],
        current_price: float,
        cash: float
    ) -> Dict[str, Any]:
        """
        Simulate order execution with slippage and commission.
        
        Args:
            order: Order dictionary with 'side' ('buy' or 'sell'), 'quantity'
            current_price: Current market price
            cash: Available cash balance
            
        Returns:
            Dictionary with execution results:
            - filled: bool
            - filled_price: float
            - filled_quantity: float
            - commission: float
            - slippage: float
            - cash_change: float
            - cost: float (total cost including commissions)
        """
        side = order.get('side', 'buy').lower()
        quantity = abs(order.get('quantity', 0))
        
        if quantity <= 0:
            return {
                'filled': False,
                'filled_price': current_price,
                'filled_quantity': 0.0,
                'commission': 0.0,
                'slippage': 0.0,
                'cash_change': 0.0,
                'cost': 0.0
            }
        
        # Calculate slippage
        # Slippage increases with order size (market impact)
        # For simplicity, use linear slippage
        slippage_multiplier = 1.0 + (self.slippage_rate * (1.0 + quantity / 1000.0))  # Larger orders = more slippage
        
        if side == 'buy':
            # Buying: slippage increases price (pay more)
            filled_price = current_price * slippage_multiplier
        else:  # sell
            # Selling: slippage decreases price (receive less)
            filled_price = current_price / slippage_multiplier
        
        # Calculate total cost
        notional_value = quantity * filled_price
        
        # Calculate commission
        if self.commission_type == "percentage":
            commission = notional_value * self.commission_rate
        else:  # fixed
            commission = self.commission_rate
        
        # Total cost (buy) or proceeds (sell)
        total_cost = notional_value + commission if side == 'buy' else notional_value - commission
        
        # Check if we have enough cash for buy orders
        if side == 'buy' and cash < total_cost:
            # Partial fill - fill as much as possible
            max_quantity = (cash - commission) / filled_price
            if max_quantity <= 0:
                return {
                    'filled': False,
                    'filled_price': current_price,
                    'filled_quantity': 0.0,
                    'commission': 0.0,
                    'slippage': 0.0,
                    'cash_change': 0.0,
                    'cost': 0.0,
                    'reason': 'insufficient_cash'
                }
            
            quantity = max_quantity
            notional_value = quantity * filled_price
            commission = notional_value * self.commission_rate if self.commission_type == "percentage" else self.commission_rate
            total_cost = notional_value + commission
        
        # Calculate actual slippage amount
        slippage_amount = abs(filled_price - current_price) * quantity
        
        # Calculate cash change
        # Buy: cash decreases (negative), Sell: cash increases (positive)
        cash_change = -total_cost if side == 'buy' else total_cost
        
        result = {
            'filled': True,
            'filled_price': float(filled_price),
            'filled_quantity': float(quantity),
            'commission': float(commission),
            'slippage': float(slippage_amount),
            'cash_change': float(cash_change),
            'cost': float(total_cost)
        }
        
        logger.debug(f"Order executed: {side} {quantity} @ {filled_price:.4f}, commission={commission:.4f}, slippage={slippage_amount:.4f}")
        
        return result
