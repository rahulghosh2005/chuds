"""initial schema

Revision ID: 001
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create users table
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('email', sa.String(), nullable=False),
        sa.Column('hashed_password', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('last_login', sa.DateTime(), nullable=True),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # Create ohlcv_data table
    op.create_table(
        'ohlcv_data',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('interval', sa.String(), nullable=False),
        sa.Column('open', sa.Numeric(12, 4), nullable=False),
        sa.Column('high', sa.Numeric(12, 4), nullable=False),
        sa.Column('low', sa.Numeric(12, 4), nullable=False),
        sa.Column('close', sa.Numeric(12, 4), nullable=False),
        sa.Column('volume', sa.BigInteger(), nullable=False),
        sa.Column('adjusted_close', sa.Numeric(12, 4), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('symbol', 'timestamp', 'interval', name='uq_ohlcv_symbol_timestamp_interval')
    )
    op.create_index('ix_ohlcv_data_symbol', 'ohlcv_data', ['symbol'])
    op.create_index('ix_ohlcv_data_timestamp', 'ohlcv_data', ['timestamp'])
    op.create_index('idx_symbol_timestamp_desc', 'ohlcv_data', ['symbol', 'timestamp'], postgresql_ops={'timestamp': 'DESC'})
    op.create_index('idx_symbol_interval_timestamp_desc', 'ohlcv_data', ['symbol', 'interval', 'timestamp'], postgresql_ops={'timestamp': 'DESC'})

    # Create strategies table
    op.create_table(
        'strategies',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('config', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_strategies_user_id', 'strategies', ['user_id'])

    # Create models table
    op.create_table(
        'models',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('strategy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('architecture', sa.String(), nullable=False),
        sa.Column('hyperparameters', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('training_config', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('train_start_date', sa.DateTime(), nullable=False),
        sa.Column('train_end_date', sa.DateTime(), nullable=False),
        sa.Column('val_metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('artifact_path', sa.String(), nullable=False),
        sa.Column('status', sa.String(), nullable=False, server_default='training'),
        sa.Column('trained_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('strategy_id', 'version', name='uq_model_strategy_version')
    )
    op.create_index('ix_models_strategy_id', 'models', ['strategy_id'])

    # Create backtests table
    op.create_table(
        'backtests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('strategy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('model_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('config', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column('start_date', sa.DateTime(), nullable=False),
        sa.Column('end_date', sa.DateTime(), nullable=False),
        sa.Column('initial_capital', sa.Numeric(15, 2), nullable=False),
        sa.Column('final_equity', sa.Numeric(15, 2), nullable=True),
        sa.Column('metrics', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='queued'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_backtests_strategy_id', 'backtests', ['strategy_id'])
    op.create_index('ix_backtests_model_id', 'backtests', ['model_id'])
    op.create_index('ix_backtests_status', 'backtests', ['status'])
    op.create_index('ix_backtests_created_at', 'backtests', ['created_at'])
    op.create_index('idx_backtest_strategy_created_desc', 'backtests', ['strategy_id', 'created_at'], postgresql_ops={'created_at': 'DESC'})

    # Create backtest_trades table
    op.create_table(
        'backtest_trades',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('backtest_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('side', sa.String(), nullable=False),
        sa.Column('quantity', sa.Numeric(15, 6), nullable=False),
        sa.Column('price', sa.Numeric(12, 4), nullable=False),
        sa.Column('commission', sa.Numeric(12, 4), nullable=False),
        sa.Column('slippage', sa.Numeric(12, 4), nullable=False),
        sa.Column('pnl', sa.Numeric(15, 2), nullable=True),
        sa.Column('position_before', sa.Numeric(15, 6), nullable=False),
        sa.Column('position_after', sa.Numeric(15, 6), nullable=False),
        sa.ForeignKeyConstraint(['backtest_id'], ['backtests.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_backtest_trades_backtest_id', 'backtest_trades', ['backtest_id'])
    op.create_index('ix_backtest_trades_timestamp', 'backtest_trades', ['timestamp'])
    op.create_index('idx_backtest_trade_backtest_timestamp', 'backtest_trades', ['backtest_id', 'timestamp'])

    # Create equity_snapshots table
    op.create_table(
        'equity_snapshots',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('backtest_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('timestamp', sa.DateTime(), nullable=False),
        sa.Column('equity', sa.Numeric(15, 2), nullable=False),
        sa.Column('positions', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.ForeignKeyConstraint(['backtest_id'], ['backtests.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_equity_snapshots_backtest_id', 'equity_snapshots', ['backtest_id'])
    op.create_index('ix_equity_snapshots_timestamp', 'equity_snapshots', ['timestamp'])
    op.create_index('idx_equity_snapshot_backtest_timestamp', 'equity_snapshots', ['backtest_id', 'timestamp'])

    # Create paper_sessions table
    op.create_table(
        'paper_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('strategy_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('model_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('initial_capital', sa.Numeric(15, 2), nullable=False),
        sa.Column('current_equity', sa.Numeric(15, 2), nullable=False),
        sa.Column('status', sa.String(), nullable=False, server_default='active'),
        sa.Column('started_at', sa.DateTime(), nullable=False),
        sa.Column('stopped_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['strategy_id'], ['strategies.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['model_id'], ['models.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_paper_sessions_user_id', 'paper_sessions', ['user_id'])
    op.create_index('ix_paper_sessions_strategy_id', 'paper_sessions', ['strategy_id'])
    op.create_index('ix_paper_sessions_model_id', 'paper_sessions', ['model_id'])
    op.create_index('ix_paper_sessions_status', 'paper_sessions', ['status'])
    op.create_index('idx_paper_session_user_status', 'paper_sessions', ['user_id', 'status'])

    # Create paper_orders table
    op.create_table(
        'paper_orders',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('side', sa.String(), nullable=False),
        sa.Column('quantity', sa.Numeric(15, 6), nullable=False),
        sa.Column('order_type', sa.String(), nullable=False, server_default='market'),
        sa.Column('limit_price', sa.Numeric(12, 4), nullable=True),
        sa.Column('status', sa.String(), nullable=False, server_default='pending'),
        sa.Column('filled_price', sa.Numeric(12, 4), nullable=True),
        sa.Column('filled_at', sa.DateTime(), nullable=True),
        sa.Column('commission', sa.Numeric(12, 4), nullable=False),
        sa.Column('slippage', sa.Numeric(12, 4), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['paper_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_paper_orders_session_id', 'paper_orders', ['session_id'])
    op.create_index('ix_paper_orders_created_at', 'paper_orders', ['created_at'])
    op.create_index('idx_paper_order_session_created_desc', 'paper_orders', ['session_id', 'created_at'], postgresql_ops={'created_at': 'DESC'})

    # Create paper_positions table
    op.create_table(
        'paper_positions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('symbol', sa.String(), nullable=False),
        sa.Column('quantity', sa.Numeric(15, 6), nullable=False),
        sa.Column('avg_entry_price', sa.Numeric(12, 4), nullable=False),
        sa.Column('current_price', sa.Numeric(12, 4), nullable=True),
        sa.Column('unrealized_pnl', sa.Numeric(15, 2), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['paper_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('session_id', 'symbol', name='uq_paper_position_session_symbol')
    )
    op.create_index('ix_paper_positions_session_id', 'paper_positions', ['session_id'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_index('ix_paper_positions_session_id', table_name='paper_positions')
    op.drop_table('paper_positions')

    op.drop_index('idx_paper_order_session_created_desc', table_name='paper_orders')
    op.drop_index('ix_paper_orders_created_at', table_name='paper_orders')
    op.drop_index('ix_paper_orders_session_id', table_name='paper_orders')
    op.drop_table('paper_orders')

    op.drop_index('idx_paper_session_user_status', table_name='paper_sessions')
    op.drop_index('ix_paper_sessions_status', table_name='paper_sessions')
    op.drop_index('ix_paper_sessions_model_id', table_name='paper_sessions')
    op.drop_index('ix_paper_sessions_strategy_id', table_name='paper_sessions')
    op.drop_index('ix_paper_sessions_user_id', table_name='paper_sessions')
    op.drop_table('paper_sessions')

    op.drop_index('idx_equity_snapshot_backtest_timestamp', table_name='equity_snapshots')
    op.drop_index('ix_equity_snapshots_timestamp', table_name='equity_snapshots')
    op.drop_index('ix_equity_snapshots_backtest_id', table_name='equity_snapshots')
    op.drop_table('equity_snapshots')

    op.drop_index('idx_backtest_trade_backtest_timestamp', table_name='backtest_trades')
    op.drop_index('ix_backtest_trades_timestamp', table_name='backtest_trades')
    op.drop_index('ix_backtest_trades_backtest_id', table_name='backtest_trades')
    op.drop_table('backtest_trades')

    op.drop_index('idx_backtest_strategy_created_desc', table_name='backtests')
    op.drop_index('ix_backtests_created_at', table_name='backtests')
    op.drop_index('ix_backtests_status', table_name='backtests')
    op.drop_index('ix_backtests_model_id', table_name='backtests')
    op.drop_index('ix_backtests_strategy_id', table_name='backtests')
    op.drop_table('backtests')

    op.drop_index('ix_models_strategy_id', table_name='models')
    op.drop_table('models')

    op.drop_index('ix_strategies_user_id', table_name='strategies')
    op.drop_table('strategies')

    op.drop_index('idx_symbol_interval_timestamp_desc', table_name='ohlcv_data')
    op.drop_index('idx_symbol_timestamp_desc', table_name='ohlcv_data')
    op.drop_index('ix_ohlcv_data_timestamp', table_name='ohlcv_data')
    op.drop_index('ix_ohlcv_data_symbol', table_name='ohlcv_data')
    op.drop_table('ohlcv_data')

    op.drop_index('ix_users_email', table_name='users')
    op.drop_table('users')
