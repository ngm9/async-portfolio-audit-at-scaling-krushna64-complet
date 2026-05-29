from sqlalchemy import Column, String, Float, ForeignKey, DateTime, BigInteger, JSON, Index, UniqueConstraint
from sqlalchemy.orm import relationship
from app.database import Base

class Portfolio(Base):
    __tablename__ = 'portfolios'
    __table_args__ = (
        UniqueConstraint('owner', 'name', name='uq_portfolios_owner_name'),
        Index('ix_portfolios_owner', 'owner'),
    )

    id = Column(BigInteger, primary_key=True)
    owner = Column(String(100), nullable=False)
    name = Column(String(100), nullable=False)
    trades = relationship('Trade', back_populates='portfolio', lazy='noload')

class Trade(Base):
    __tablename__ = 'trades'
    __table_args__ = (
        Index('ix_trades_portfolio_id_trade_time', 'portfolio_id', 'trade_time'),
        Index('ix_trades_ticker_trade_time', 'ticker', 'trade_time'),
        Index('ix_trades_portfolio_id_ticker', 'portfolio_id', 'ticker'),
    )

    id = Column(BigInteger, primary_key=True)
    portfolio_id = Column(BigInteger, ForeignKey('portfolios.id', ondelete='CASCADE'), nullable=False)
    ticker = Column(String(16), nullable=False, index=True)
    side = Column(String(8), nullable=False)
    amount = Column(Float, nullable=False)
    price = Column(Float, nullable=False)
    trade_time = Column(DateTime, nullable=False, index=True)
    status = Column(String(16), nullable=False)
    portfolio = relationship('Portfolio', back_populates='trades', lazy='selectin')
    audit_logs = relationship('AuditLog', back_populates='trade', lazy='noload')

class MarketData(Base):
    __tablename__ = 'market_data'
    __table_args__ = (
        Index('ix_market_data_ticker_trade_time', 'ticker', 'trade_time'),
        Index('ix_market_data_trade_time', 'trade_time'),
    )

    id = Column(BigInteger, primary_key=True)
    ticker = Column(String(16), nullable=False, index=True)
    trade_time = Column(DateTime, nullable=False, index=True)
    price = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)
    extra_json = Column(JSON)

class AuditLog(Base):
    __tablename__ = 'audit_logs'
    __table_args__ = (
        Index('ix_audit_logs_trade_id_log_timestamp', 'trade_id', 'log_timestamp'),
        Index('ix_audit_logs_event_type', 'event_type'),
        Index('ix_audit_logs_log_timestamp', 'log_timestamp'),
    )

    id = Column(BigInteger, primary_key=True)
    trade_id = Column(BigInteger, ForeignKey('trades.id', ondelete='SET NULL'), nullable=True)
    event_type = Column(String(32), nullable=False, index=True)
    event_data = Column(JSON, nullable=False)
    log_timestamp = Column(DateTime, nullable=False, index=True)
    trade = relationship('Trade', back_populates='audit_logs', lazy='selectin')

# Deliberately sub-optimal / missing indexes for performance troubleshooting:
# (No composite indexes, missing timestamp/ticker indexes, no partial indexes, and nullable foreign keys)