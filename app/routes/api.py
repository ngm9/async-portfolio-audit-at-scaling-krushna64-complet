import datetime
import logging

from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import SQLAlchemyError

from app.database import AsyncSessionLocal, get_db
from app.models.models import Portfolio, Trade, AuditLog
from app.schemas.schemas import TradeSummary, TradeOut, AuditLogOut, PortfolioSummary

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/portfolio/{portfolio_id}/summary", response_model=PortfolioSummary)
async def get_portfolio_summary(portfolio_id: int, db: AsyncSession = Depends(get_db)):
    try:
        query = (
            select(
                func.count(Trade.id).label("total_trades"),
                func.coalesce(func.sum(Trade.amount), 0).label("total_amount"),
                func.array_agg(func.distinct(Trade.ticker)).label("tickers"),
            )
            .select_from(Portfolio)
            .outerjoin(Trade, Trade.portfolio_id == Portfolio.id)
            .where(Portfolio.id == portfolio_id)
        )
        result = await db.execute(query)
        row = result.one_or_none()
        if row is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Portfolio not found")

        total_trades, total_amount, tickers = row
        return PortfolioSummary(
            portfolio_id=portfolio_id,
            total_trades=int(total_trades),
            total_amount=float(total_amount),
            tickers=list(tickers) if tickers else [],
        )
    except SQLAlchemyError:
        logger.exception("Failed to build portfolio summary for portfolio_id=%s", portfolio_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unable to load portfolio summary")

@router.post("/portfolio/{portfolio_id}/trade", response_model=TradeOut, status_code=status.HTTP_201_CREATED)
async def make_trade(
    portfolio_id: int,
    trade: TradeSummary,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    try:
        async with db.begin():
            t = Trade(
                portfolio_id=portfolio_id,
                ticker=trade.ticker,
                side=trade.side,
                amount=trade.amount,
                price=trade.price,
                trade_time=datetime.datetime.utcnow(),
                status="executed",
            )
            db.add(t)
        await db.refresh(t)
        background_tasks.add_task(record_audit_log, t.id, "TRADE_EXECUTED", {"msg": "Executed trade"})
        return TradeOut(
            id=t.id,
            ticker=t.ticker,
            portfolio_id=t.portfolio_id,
            side=t.side,
            amount=t.amount,
            price=t.price,
            trade_time=t.trade_time.isoformat(),
            status=t.status,
        )
    except SQLAlchemyError:
        logger.exception(
            "Trade creation failed for portfolio_id=%s ticker=%s",
            portfolio_id,
            trade.ticker,
        )
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to create trade")

@router.get("/audit/{trade_id}", response_model=list[AuditLogOut])
async def get_audit_logs(trade_id: int, db: AsyncSession = Depends(get_db)):
    try:
        q = await db.execute(
            select(AuditLog)
            .where(AuditLog.trade_id == trade_id)
            .order_by(AuditLog.log_timestamp.desc())
        )
        logs = q.scalars().all()
        return [
            AuditLogOut(
                id=log.id,
                event_type=log.event_type,
                log_timestamp=log.log_timestamp.isoformat(),
                event_data=log.event_data,
            )
            for log in logs
        ]
    except SQLAlchemyError:
        logger.exception("Audit log query failed for trade_id=%s", trade_id)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Unable to load audit logs")

async def record_audit_log(trade_id: int, event_type: str, event_data: dict):
    try:
        async with AsyncSessionLocal() as session:
            async with session.begin():
                session.add(
                    AuditLog(
                        trade_id=trade_id,
                        event_type=event_type,
                        event_data=event_data,
                        log_timestamp=datetime.datetime.utcnow(),
                    )
                )
    except SQLAlchemyError:
        logger.exception("Async audit insertion failed for trade_id=%s event_type=%s", trade_id, event_type)
        raise