-- Optimized schema for high-volume trading, audit compliance, and async reporting
DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS market_data;
DROP TABLE IF EXISTS trades;
DROP TABLE IF EXISTS portfolios;

CREATE TABLE portfolios (
    id BIGSERIAL PRIMARY KEY,
    owner VARCHAR(100) NOT NULL,
    name VARCHAR(100) NOT NULL,
    CONSTRAINT uq_portfolios_owner_name UNIQUE (owner, name)
);

CREATE TABLE trades (
    id BIGSERIAL PRIMARY KEY,
    portfolio_id BIGINT NOT NULL REFERENCES portfolios(id) ON DELETE CASCADE,
    ticker VARCHAR(16) NOT NULL,
    side VARCHAR(8) NOT NULL,
    amount FLOAT8 NOT NULL,
    price FLOAT8 NOT NULL,
    trade_time TIMESTAMP NOT NULL,
    status VARCHAR(16) NOT NULL
);

CREATE TABLE market_data (
    id BIGSERIAL PRIMARY KEY,
    ticker VARCHAR(16) NOT NULL,
    trade_time TIMESTAMP NOT NULL,
    price FLOAT8 NOT NULL,
    volume FLOAT8 NOT NULL,
    extra_json JSON
);

CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    trade_id BIGINT REFERENCES trades(id) ON DELETE SET NULL,
    event_type VARCHAR(32) NOT NULL,
    event_data JSON NOT NULL,
    log_timestamp TIMESTAMP NOT NULL
);

CREATE INDEX ix_portfolios_owner ON portfolios(owner);
CREATE INDEX ix_trades_portfolio_id_trade_time ON trades(portfolio_id, trade_time);
CREATE INDEX ix_trades_ticker_trade_time ON trades(ticker, trade_time);
CREATE INDEX ix_trades_portfolio_id_ticker ON trades(portfolio_id, ticker);
CREATE INDEX ix_market_data_ticker_trade_time ON market_data(ticker, trade_time);
CREATE INDEX ix_market_data_trade_time ON market_data(trade_time);
CREATE INDEX ix_audit_logs_trade_id_log_timestamp ON audit_logs(trade_id, log_timestamp DESC);
CREATE INDEX ix_audit_logs_event_type ON audit_logs(event_type);
CREATE INDEX ix_audit_logs_log_timestamp ON audit_logs(log_timestamp DESC);

-- Seed portfolios
INSERT INTO portfolios (owner, name) VALUES ('alice', 'growth'), ('bob', 'value'), ('carol', 'daytrade');

-- Seed trades and market_data
DO $$
DECLARE
  i int;
  p int;
  t text;
BEGIN
  FOR i IN 1..5000 LOOP
    p := (i % 3) + 1;
    t := CASE WHEN (i % 2) = 0 THEN 'AAPL' ELSE 'GOOG' END;
    INSERT INTO trades (portfolio_id, ticker, side, amount, price, trade_time, status)
      VALUES (p, t, 'buy', RANDOM() * 100, RANDOM() * 1000 + 100, NOW() - (i || ' minutes')::interval, 'executed');
    INSERT INTO market_data (ticker, trade_time, price, volume, extra_json)
      VALUES (t, NOW() - (i || ' minutes')::interval, RANDOM() * 1000 + 100, RANDOM() * 1000, '{"vol": "test"}');
  END LOOP;
END$$;

-- Seed audit logs
DO $$
DECLARE
  i int;
  e text;
BEGIN
  FOR i IN 1..2000 LOOP
    e := CASE WHEN (i % 2) = 0 THEN 'TRADE_EXECUTED' ELSE 'TRADE_CANCEL' END;
    INSERT INTO audit_logs (trade_id, event_type, event_data, log_timestamp)
      VALUES (i, e, '{"msg": "Test log"}', NOW() - (i || ' seconds')::interval);
  END LOOP;
END$$;
