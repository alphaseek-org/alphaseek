# Quant Portfolio Management Enhancement

Enhance the existing quant role to manage a simulated investment portfolio alongside its daily strategy reports.

## 1. Motivation

**Background:**
The quant role (`alphaseek/data/team/roles/quant/SPEC.md`) currently:
- Reads macro, AI industry, and vendor briefs
- Produces daily `quant_strategy.md` with investment suggestions
- Assigns conviction levels (1-5) and position sizing guidance (1-10%)

However, the quant cannot:
- Track whether its suggestions were acted upon
- Manage an actual portfolio based on its recommendations
- Learn from the performance of past decisions

**Target:**
Extend the quant role with portfolio management functions so it can:
1. Manage a simulated portfolio starting with 100,000 RMB
2. Execute daily buy/sell decisions based on its own strategy reports
3. Track investment history and current holdings
4. Reference past decisions when making new recommendations

**Success Criteria:**
- Quant can query portfolio state before writing daily strategy
- Quant can execute trades after completing strategy analysis
- All transactions are persisted and auditable in Redis
- Portfolio constraints are enforced (no overspending, no overselling)

**Design Principles:**
- Positions tracked with **price and shares** for accurate P&L calculation
- Use `+/-` for shares: positive = buy, negative = sell
- **Self-managed execution**: Quant checks and executes pending transactions at the start of each daily run
- Functions follow existing `AgentSessionContext` pattern
- Redis keys namespaced under `alphaseek:quant:*`
- Idempotent daily operations (no double-execution)

## 2. Function Specification

### New Functions for Quant Role

Five functions for the quant's portfolio management. Positions are tracked with **price and shares** for accurate cost basis and P&L calculation.

#### `investment_history()`

Returns the investment history of the quant (applied, skipped, and pending transactions).

**Parameters:** None

**Returns:**
```json
{
  "history": [
    {
      "date": "2026-06-21",
      "transactions": [
        {"stock_id": "688256", "shares": 40, "target_price": 125.00, "status": "pending"}
      ]
    },
    {
      "date": "2026-06-20",
      "transactions": [
        {"stock_id": "300308", "price": 45.00, "shares": 110, "status": "applied",
         "target_price": 45.00, "price_data": {"close": 45.50, "high": 46.20, "low": 44.80}},
        {"stock_id": "688256", "shares": 40, "status": "skipped", 
         "reason": "买入目标价 118.0 低于当日最低价 120.5", 
         "target_price": 118.00, "price_data": {"close": 125.30, "high": 126.00, "low": 120.50}}
      ]
    },
    {
      "date": "2026-06-19", 
      "transactions": [
        {"stock_id": "300308", "price": 44.80, "shares": 100, "status": "applied"}
      ]
    }
  ]
}
```

**Transaction Status:**
- `pending` - Transaction recorded, waiting to be applied tomorrow
- `applied` - Transaction completed at target price
- `skipped` - Transaction skipped because price didn't meet target

**Redis Storage:** 
- `alphaseek:quant:history:YYYY-MM-DD` → Hash `{stock_id: JSON transaction}`
  - Transactions with `status: "pending"` are waiting to be applied
  - After `apply_investment()`, status changes to `"applied"` or `"skipped"`

#### `invest(transactions)`

Record pending transactions for execution the next trading day. Called by quant at night when generating strategy report. **Idempotent**: if called multiple times on the same day, overwrites previous pending.

**Parameters:**
```json
{
  "transactions": [
    {"stock_id": "300308", "shares": 110, "target_price": 48.00},   // Buy at ≤48.00
    {"stock_id": "688256", "shares": -20, "target_price": 120.00}   // Sell at ≥120.00
  ]
}
```

**Price Target Logic:**
- **Buy (shares > 0)**: Apply if target_price ≥ day's low
- **Sell (shares < 0)**: Apply if target_price ≤ day's high
- **No target**: If `target_price` is null/omitted, apply at closing price

**Returns (success):**
```json
{
  "success": true,
  "date": "2026-06-20",
  "transactions": [
    {"stock_id": "300308", "shares": 110, "target_price": 48.00, "status": "pending"},
    {"stock_id": "688256", "shares": -20, "target_price": 120.00, "status": "pending"}
  ]
}
```

**Validation Rules:**
1. **Invalid shares**: `shares == 0` → reject
2. **Empty transactions**: `len(transactions) == 0` → reject
3. **Duplicate stocks**: Same stock_id appears twice → reject
4. **Invalid stock_id**: Must match pattern `^\d{6}$` (6-digit A-share code) → reject
5. **Insufficient shares (sell)**: `shares < 0 and abs(shares) > holdings[stock].shares` → reject (pre-check)
6. **Invalid target_price**: `target_price <= 0` (if provided) → reject
7. **Position limit (buy)**: `target_price * shares > initial_capital * 10%` → reject
8. **Already recorded today**: If today's history already has pending transactions → overwrite

**Note:** Funds check is deferred to apply time since actual execution price depends on market data.

**Redis Updates:**
- `alphaseek:quant:history:YYYY-MM-DD` → Hash with transactions (status: "pending")

#### `apply_investment()`

Apply yesterday's pending transactions using actual price data from akshare. Called by quant at the start of each daily run. Validates target prices against the day's high/low range.

**Parameters:** None (finds yesterday's pending transactions from history)

**Returns (success with partial application):**
```json
{
  "success": true,
  "execution_date": "2026-06-21",
  "applied": [
    {"stock_id": "300308", "price": 45.00, "shares": 110, "amount": 4950.0, "status": "applied",
     "target_price": 45.00, "price_data": {"close": 45.50, "high": 46.20, "low": 44.80}}
  ],
  "skipped": [
    {"stock_id": "688256", "shares": 40, "target_price": 118.00, "status": "skipped",
     "price_data": {"close": 125.30, "high": 126.00, "low": 120.50},
     "reason": "买入目标价 118.0 低于当日最低价 120.5"}
  ],
  "new_cash_balance": 95050.0,
  "new_holdings": {
    "300308": {"shares": 110, "cost_basis": 4950.0, "avg_price": 45.00}
  }
}
```

**Returns (error):**
```json
{
  "success": false,
  "error": "insufficient_funds",
  "detail": "Need 50000.0 RMB but only 30000.0 available"
}
```

**Price Validation Logic:**
- **Buy**: target_price ≥ day's low price → apply at target_price; otherwise → skip
- **Sell**: target_price ≤ day's high price → apply at target_price; otherwise → skip
- **No target**: Apply at closing price (if target_price is null)

**Why this works:**
- If target_price is within the day's trading range, the order would have been filled
- Buy orders fill if price dropped to target (target ≥ low)
- Sell orders fill if price rose to target (target ≤ high)
- Applied transactions use target_price as execution price (not closing price)

**Validation Rules:**
1. **No pending**: No pending transactions from yesterday → return `{"success": false, "error": "no_pending"}`
2. **Already applied**: Yesterday's transactions already processed → return early
3. **Price fetch failed**: akshare returned no data for stock → skip that transaction
4. **Insufficient funds**: After filtering by price, if buys exceed cash → reject all
5. **Insufficient shares**: After filtering by price, if sells exceed holdings → reject all

**Redis Updates (atomic via MULTI/EXEC):**
- `alphaseek:quant:history:YYYY-MM-DD` (update status from "pending" to "applied" or "skipped")
- `alphaseek:quant:holdings` (only for applied transactions)
- `alphaseek:quant:cash` (only for applied transactions)

#### `stock_balance()`

Returns current stock holdings with shares and cost basis.

**Parameters:** None

**Returns:**
```json
{
  "holdings": {
    "300308": {
      "shares": 110,
      "cost_basis": 5005.0,
      "avg_price": 45.50
    },
    "688256": {
      "shares": 100,
      "cost_basis": 12530.0,
      "avg_price": 125.30
    }
  },
  "total_cost_basis": 17535.0,
  "total_shares": 210
}
```

**Redis Storage:** `alphaseek:quant:holdings` → Hash `{stock_id: JSON holding}`

#### `cash_balance()`

Returns current cash balance.

**Parameters:** None

**Returns:**
```json
{
  "balance": 80000.0,
  "currency": "RMB",
  "initial_capital": 100000.0
}
```

**Redis Storage:** `alphaseek:quant:cash` → String (float value)

### Portfolio Initialization

On first call to any quant function, if `alphaseek:quant:initialized` key does not exist:
1. Set `alphaseek:quant:cash` to `initial_capital` (default: 100000.0)
2. Set `alphaseek:quant:holdings` to empty hash
3. Set `alphaseek:quant:initialized` to current timestamp

This ensures consistent initial state without manual setup.

### Dependencies

Add akshare to project dependencies:

```toml
# pyproject.toml
[project.dependencies]
akshare = ">=1.15.0"
```

**Note:** akshare is required for:
- Fetching stock prices (`ak.stock_zh_a_hist`)
- Trading calendar (`ak.tool_trade_date_hist_sina`)

### Configuration

```toml
# ~/.alphaseek/config.toml

[quant]
initial_capital = 100000.0
currency = "RMB"
```

Quant portfolio functions are enabled when `[quant]` section exists. Uses existing Redis from `[rag]` section (`redis_url`).

### CLI Commands

```bash
# Initialize portfolio (explicit, optional - auto-init on first use)
alphaseek --quant-init

# Show portfolio summary
alphaseek --quant-status

# Show investment history  
alphaseek --quant-history

# Show pending transactions
alphaseek --quant-pending

# Reset portfolio (testing)
alphaseek --quant-reset --confirm
```

**Note:** No `--quant-execute` command. The quant agent calls `apply_investment()` itself at the start of each daily run.

## 3. Quant Role Enhancement

### Execution Model: Self-Managed T+1 with Price Limits

The quant handles everything in its daily run:

```
Day T+1 (Night) - Quant's Daily Run:
├── Step 1: Check for pending transactions from Day T
├── Step 2: If pending exists, fetch Day T closing prices from akshare
├── Step 3: Apply investment - execute if price meets limit, skip otherwise
├── Step 4: Read briefs and analyze
├── Step 5: Write quant_strategy.md with new recommendations
└── Step 6: Record new pending transactions (with price limits) for Day T+2
```

**Price Limit Logic:**
- Quant specifies `target_price` when recording pending transactions
- **Buy**: Execute only if actual_price ≤ target_price (don't overpay)
- **Sell**: Execute only if actual_price ≥ target_price (don't undersell)
- Transactions that don't meet price targets are **skipped** (not applied)
- All transactions (applied + skipped) are recorded in history for learning

### Updated SPEC.md Additions

Add to the quant role spec:

```markdown
## Portfolio Management

You manage a simulated portfolio with 100,000 RMB initial capital. Positions are tracked with price and shares for accurate P&L calculation.

### Execution Model (Self-Managed T+1 with Price Limits)

Each daily run has **THREE phases**:

**Phase 0: Apply Previous Day's Investment (if any)**
1. Call `apply_investment()` to check and apply yesterday's recommendations
2. This fetches actual closing prices from akshare
3. Transactions are applied only if price meets your limit
4. Skipped transactions are recorded in history for learning

**Phase 1: Analysis & Strategy**
5. Call `cash_balance()` and `stock_balance()` to see updated portfolio
6. Call `investment_history()` to review recent decisions (including skipped ones)
7. Read all briefs (macro, AI industry, vendor)
8. Write `quant_strategy.md` with investment suggestions

**Phase 2: Record New Recommendations**
9. Based on your strategy, call `invest()` with limit prices
10. Include the pending transactions in `### 组合变动` section

**IMPORTANT**: Always start with `apply_investment()` to process yesterday's transactions before analysis.

### Daily Workflow (Updated)

Your daily task now has THREE phases:

**Phase 0: Apply Investment (new - do this FIRST)**
1. Call `apply_investment()` - applies yesterday's pending with price validation

**Phase 1: Analysis & Strategy (existing)**
2. Call `cash_balance()` and `stock_balance()` to see current portfolio
3. Call `investment_history()` to review recent decisions (applied + skipped)
4. Read all briefs (macro, AI industry, vendor)
5. Write `quant_strategy.md` with investment suggestions

**Phase 2: Record Recommendations (new)**
6. Based on your strategy, call `invest()` with limit prices
7. Include the pending transactions in `### 组合变动` section

**IMPORTANT**: The PM will assign you with: "Write today's quant strategy and manage your portfolio."

### Portfolio Rules

- **Initial Capital**: 100,000 RMB
- **Transaction Format**: Specify `stock_id`, `shares` (+buy/-sell), and `target_price`
- **Price Limits**: Buy ≤ limit, Sell ≥ limit; transactions that don't meet limits are skipped
- **Max Single Position**: 10% of initial capital (10,000 RMB)
- **One trade per day**: Pending transactions applied once per day
- **Self-managed T+1**: Quant applies previous pending at start of each run, then records new
- **Conviction → Position Size**:
  | Conviction | Max Position |
  |------------|--------------|
  | 5 (Very High) | 8-10% (8,000-10,000 RMB) |
  | 4 (High) | 5-7% (5,000-7,000 RMB) |
  | 3 (Medium) | 3-5% (3,000-5,000 RMB) |
  | 2 (Low) | 1-3% (1,000-3,000 RMB) |
  | 1 (Watch) | 0% |

### Example Workflow

```
# === Quant's Daily Run (Night) ===

# Phase 0: Apply yesterday's pending (ALWAYS do this first)
apply_investment()
→ {"success": true, "execution_date": "2026-06-21",
   "applied": [{"stock_id": "300308", "price": 45.50, "shares": 100, "amount": 4550.0, "status": "applied"}],
   "skipped": [{"stock_id": "688256", "shares": 40, "target_price": 120.00, "actual_price": 125.30, 
                "status": "skipped", "reason": "买入价格超过目标价"}],
   "new_cash_balance": 95450.0, ...}
# Or if no pending: {"success": false, "error": "no_pending", ...} - continue anyway

# Phase 1: Check updated state
cash_balance() → {"balance": 95450.0, "currency": "RMB", "initial_capital": 100000.0}
stock_balance() → {"holdings": {"300308": {"shares": 100, "cost_basis": 4550.0, "avg_price": 45.50}}, ...}
investment_history() → {"history": [...includes both applied and skipped...], "pending": null}

# Phase 1: Read briefs and write strategy
[Read all briefs...]
[Write quant_strategy.md with recommendations]

# Phase 2: Record new pending transactions WITH LIMIT PRICES
invest({
  "transactions": [
    {"stock_id": "688256", "shares": 40, "target_price": 130.00},   # Buy at ≤130
    {"stock_id": "300308", "shares": -50, "target_price": 48.00}    # Sell at ≥48
  ]
})
→ {"success": true, "pending": {"execution_date": "2026-06-23", "transactions": [...]}}

# Phase 2: Update report with pending status
[Append 组合变动 section to quant_strategy.md]
```

### Portfolio Section in Strategy Report

Your daily report MUST include TWO sections:

**1. Yesterday's Application Results** (if any):
```markdown
### 昨日执行结果

**执行日期**: 2026-06-21

| 操作 | 标的 | 限价 | 实际价 | 股数 | 金额 | 状态 |
|------|------|------|--------|------|------|------|
| 买入 | 300308 | ≤48.00 | 45.50 | +100 | 4,550 | ✅ 已执行 |
| 买入 | 688256 | ≤120.00 | 125.30 | +40 | - | ⏭️ 已跳过 (价格超限) |

**执行后持仓**: 详见下方当前持仓
```

**2. Today's Pending Transactions**:
```markdown
### 组合变动

**执行状态**: ⏳ 待执行 (次日收盘价验证)

| 操作 | 标的 | 股数 | 限价 | 预估金额 | 原因 |
|------|------|------|------|----------|------|
| 买入 | 688256 | +40 | ≤130.00 | ~5,200 | 国产替代加速 |
| 卖出 | 300308 | -50 | ≥48.00 | ~-2,400 | 获利了结 |

**当前持仓**:
| 标的 | 股数 | 成本价 | 成本金额 | 占比 |
|------|------|--------|----------|------|
| 300308 | 100 | 45.50 | 4,550 | 4.6% |
| 现金 | - | - | 95,450 | 95.4% |

**注**: 若实际价格不满足限价条件，交易将被跳过并记录
```
```

## 4. Implementation Detail

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│              Quant Agent - Daily Run (Night)                 │
│                                                              │
│  Phase 0: apply_investment() ────────────────────────┐       │
│           ↓ (fetches prices from akshare)            │       │
│           ↓ (validates against target_price)          │       │
│           ↓ (executes or skips each transaction)     │       │
│           ↓ (records all to history)                 │       │
│                                                      │       │
│  Phase 1: cash_balance() / stock_balance()           │       │
│           ↓                                          │       │
│           investment_history() ← includes skipped    │       │
│           ↓                                          │       │
│           [Read briefs, write strategy]              │       │
│                                                      │       │
│  Phase 2: invest() ─────────────┘       │
│           (with target_price for price validation)            │
└──────────────────────────────┬──────────────────────────────┘
                               │ Function Calls
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                    FunctionManager                           │
│  apply_investment() │ invest() │        │
│  investment_history() │ stock_balance() │ cash_balance()     │
│  (All receive AgentSessionContext, all async)                │
└──────────────────────────────┬──────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────┐
│                         Redis                                │
│  alphaseek:quant:initialized  → "2026-06-01T00:00:00"       │
│  alphaseek:quant:cash         → "95450.0"                   │
│  alphaseek:quant:holdings     → {300308: JSON, ...}         │
│  alphaseek:quant:history:2026-06-21 → {300308: JSON, ...}   │
│                               ↑ includes status: applied/skipped
│  alphaseek:quant:pending      → JSON (with target_price)     │
└─────────────────────────────────────────────────────────────┘
```

### File Changes

```
alphaseek/
├── functions/
│   ├── quant.py              # NEW: Portfolio functions
│   └── manager.py            # UPDATE: Register quant functions
├── data/team/roles/quant/
│   └── SPEC.md               # UPDATE: Add portfolio management section
├── config.py                 # UPDATE: Add QuantConfig dataclass
└── cli.py                    # UPDATE: Add --quant-* commands
```

### Redis Key Schema

All keys namespaced under `alphaseek:quant:*`:

```
alphaseek:quant:initialized       → "2026-06-01T00:00:00+08:00" (string, ISO timestamp)
alphaseek:quant:cash              → "80000.0" (string, float)
alphaseek:quant:holdings          → {stock_id: JSON holding, ...} (hash)
                                    e.g. "300308": '{"shares": 110, "cost_basis": 5005.0, "avg_price": 45.50}'
alphaseek:quant:history:YYYY-MM-DD → {stock_id: JSON transaction, ...} (hash)
                                    e.g. "300308": '{"shares": 110, "target_price": 45.0, "status": "pending"}'
                                    After apply: '{"shares": 110, "target_price": 45.0, "price": 45.0, 
                                                   "price_data": {...}, "status": "applied"}'
```

**Note:** No separate `pending` key. Pending transactions are stored in history with `status: "pending"` and updated to `"applied"` or `"skipped"` by `apply_investment()`.

### Function Implementation

```python
# alphaseek/functions/quant.py

from __future__ import annotations

import json
import logging
import re
from datetime import date, datetime, timezone, timedelta
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)

# Constants
QUANT_KEY_PREFIX = "alphaseek:quant"
DEFAULT_INITIAL_CAPITAL = 100_000.0
MAX_POSITION_RATIO = 0.10  # 10% max per position
STOCK_ID_PATTERN = re.compile(r"^\d{6}$")

# Trading calendar cache (refreshed daily)
_trading_dates_cache: list[str] | None = None
_trading_dates_cache_date: date | None = None


def _get_trading_dates() -> list[str]:
    """Get A-share trading dates from akshare. Cached for the day.
    
    Returns:
        List of trading dates in 'YYYY-MM-DD' format, sorted ascending.
    """
    global _trading_dates_cache, _trading_dates_cache_date
    
    today = date.today()
    if _trading_dates_cache is not None and _trading_dates_cache_date == today:
        return _trading_dates_cache
    
    try:
        import akshare as ak
        # Get trading calendar for current year and next year
        df = ak.tool_trade_date_hist_sina()
        # Column is 'trade_date' with format 'YYYYMMDD'
        dates = [
            f"{d[:4]}-{d[4:6]}-{d[6:8]}" 
            for d in df["trade_date"].astype(str).tolist()
        ]
        _trading_dates_cache = sorted(dates)
        _trading_dates_cache_date = today
        return _trading_dates_cache
    except Exception as e:
        logger.warning(f"Failed to fetch trading calendar: {e}. Using simple weekday logic.")
        return []


def _next_trading_day(from_date: date) -> date:
    """Get the next trading day after from_date.
    
    Uses akshare trading calendar if available, falls back to weekday logic.
    """
    trading_dates = _get_trading_dates()
    from_str = from_date.isoformat()
    
    if trading_dates:
        # Find first trading date after from_date
        for td in trading_dates:
            if td > from_str:
                return date.fromisoformat(td)
    
    # Fallback: skip weekends
    next_day = from_date + timedelta(days=1)
    while next_day.weekday() >= 5:  # Saturday=5, Sunday=6
        next_day += timedelta(days=1)
    return next_day


def _previous_trading_day(from_date: date) -> date:
    """Get the previous trading day before from_date.
    
    Uses akshare trading calendar if available, falls back to weekday logic.
    """
    trading_dates = _get_trading_dates()
    from_str = from_date.isoformat()
    
    if trading_dates:
        # Find last trading date before from_date
        for td in reversed(trading_dates):
            if td < from_str:
                return date.fromisoformat(td)
    
    # Fallback: skip weekends
    prev_day = from_date - timedelta(days=1)
    while prev_day.weekday() >= 5:  # Saturday=5, Sunday=6
        prev_day -= timedelta(days=1)
    return prev_day


def _get_redis(context: AgentSessionContext):
    """Get Redis client from context."""
    config = context.get_config()
    if not config or not config.rag_redis_url:
        raise RuntimeError("Redis not configured. Set [rag] redis_url in config.")
    
    import redis
    return redis.from_url(config.rag_redis_url, decode_responses=True)


def _ensure_initialized(redis_client, initial_capital: float = DEFAULT_INITIAL_CAPITAL) -> None:
    """Initialize portfolio if not already done."""
    init_key = f"{QUANT_KEY_PREFIX}:initialized"
    if not redis_client.exists(init_key):
        pipe = redis_client.pipeline()
        pipe.set(f"{QUANT_KEY_PREFIX}:cash", str(initial_capital))
        pipe.delete(f"{QUANT_KEY_PREFIX}:holdings")
        pipe.set(init_key, datetime.now(timezone.utc).isoformat())
        pipe.execute()
        logger.info(f"Initialized quant portfolio with {initial_capital} RMB")


def _fetch_stock_price(stock_id: str, trade_date: str) -> dict | None:
    """Fetch price data from akshare for a given stock and date.
    
    Returns:
        {"close": float, "high": float, "low": float} or None if failed
    """
    try:
        import akshare as ak
        # Get historical data for the stock
        df = ak.stock_zh_a_hist(symbol=stock_id, period="daily", 
                                start_date=trade_date.replace("-", ""),
                                end_date=trade_date.replace("-", ""),
                                adjust="qfq")
        if df.empty:
            return None
        row = df.iloc[0]
        return {
            "close": float(row["收盘"]),
            "high": float(row["最高"]),
            "low": float(row["最低"])
        }
    except Exception as e:
        logger.error(f"Failed to fetch price for {stock_id} on {trade_date}: {e}")
        return None


async def investment_history(context: AgentSessionContext) -> dict[str, Any]:
    """Return investment history (pending transactions identified by status)."""
    redis_client = _get_redis(context)
    _ensure_initialized(redis_client)
    
    history = []
    pattern = f"{QUANT_KEY_PREFIX}:history:*"
    for key in redis_client.scan_iter(pattern):
        date_str = key.split(":")[-1]
        raw_transactions = redis_client.hgetall(key)
        transactions = [
            {"stock_id": k, **json.loads(v)} 
            for k, v in raw_transactions.items()
        ]
        history.append({
            "date": date_str,
            "transactions": transactions
        })
    
    history.sort(key=lambda x: x["date"], reverse=True)
    
    return {"history": history}


async def invest(
    context: AgentSessionContext,
    transactions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Record pending transactions for T+1 execution.
    
    Pending transactions are stored in history with status="pending" under
    the execution date. They will be processed by apply_investment() on
    the next daily run.
    
    Args:
        context: Agent session context
        transactions: List of {"stock_id": str, "shares": int, "target_price": float|None}
                     Positive shares = buy (execute if actual ≤ limit)
                     Negative shares = sell (execute if actual ≥ limit)
    """
    redis_client = _get_redis(context)
    _ensure_initialized(redis_client)
    
    holdings_key = f"{QUANT_KEY_PREFIX}:holdings"
    
    # Validation 1: Empty transactions
    if not transactions:
        return {
            "success": False,
            "error": "empty_transactions",
            "detail": "Transaction list cannot be empty."
        }
    
    # Validation 2: Duplicate stock IDs
    stock_ids = [t["stock_id"] for t in transactions]
    if len(stock_ids) != len(set(stock_ids)):
        return {
            "success": False,
            "error": "duplicate_stock",
            "detail": "Same stock_id appears multiple times in transactions."
        }
    
    # Validation 3: Invalid stock ID format
    for t in transactions:
        if not STOCK_ID_PATTERN.match(t["stock_id"]):
            return {
                "success": False,
                "error": "invalid_stock_id",
                "detail": f"Invalid stock_id '{t['stock_id']}'. Must be 6-digit A-share code."
            }
    
    # Validation 4: Invalid shares
    for t in transactions:
        if t.get("shares", 0) == 0:
            return {
                "success": False,
                "error": "invalid_shares",
                "detail": f"Invalid shares {t.get('shares')} for {t['stock_id']}. Shares cannot be 0."
            }
    
    # Validation 5: Invalid target_price (if provided)
    for t in transactions:
        target_price = t.get("target_price")
        if target_price is not None and target_price <= 0:
            return {
                "success": False,
                "error": "invalid_target_price",
                "detail": f"Invalid target_price {target_price} for {t['stock_id']}. Must be > 0."
            }
    
    # Validation 6: Pre-check insufficient shares (for sells)
    raw_holdings = redis_client.hgetall(holdings_key)
    holdings = {k: json.loads(v) for k, v in raw_holdings.items()}
    
    for t in transactions:
        if t["shares"] < 0:  # Sell
            sell_shares = abs(t["shares"])
            current_shares = holdings.get(t["stock_id"], {}).get("shares", 0)
            if sell_shares > current_shares:
                return {
                    "success": False,
                    "error": "insufficient_shares",
                    "detail": f"Cannot sell {sell_shares} shares of {t['stock_id']}. "
                              f"Current holding: {current_shares} shares."
                }
    
    # Validation 7: Position limit check (10% max per position for buys)
    for t in transactions:
        if t["shares"] > 0:  # Buy
            target_price = t.get("target_price")
            if target_price:
                estimated_amount = target_price * t["shares"]
                max_position = DEFAULT_INITIAL_CAPITAL * MAX_POSITION_RATIO
                if estimated_amount > max_position:
                    return {
                        "success": False,
                        "error": "position_limit_exceeded",
                        "detail": f"Position for {t['stock_id']} ({estimated_amount:.0f} RMB) "
                                  f"exceeds max {MAX_POSITION_RATIO*100:.0f}% limit ({max_position:.0f} RMB)."
                    }
    
    # Calculate execution date (next trading day)
    execution_date = _next_trading_day(date.today()).isoformat()
    history_key = f"{QUANT_KEY_PREFIX}:history:{execution_date}"
    
    # Store pending transactions in history with status="pending"
    pipe = redis_client.pipeline()
    # Clear any existing pending for this date (idempotent overwrite)
    pipe.delete(history_key)
    for t in transactions:
        pending_tx = {
            "shares": t["shares"],
            "target_price": t.get("target_price"),
            "status": "pending",
            "recorded_at": datetime.now(timezone.utc).isoformat()
        }
        pipe.hset(history_key, t["stock_id"], json.dumps(pending_tx))
    pipe.execute()
    
    logger.info(f"Recorded {len(transactions)} pending transactions for {execution_date}")
    
    return {
        "success": True,
        "date": execution_date,
        "transactions": [
            {"stock_id": t["stock_id"], "shares": t["shares"], 
             "target_price": t.get("target_price"), "status": "pending"}
            for t in transactions
        ]
    }


async def apply_investment(context: AgentSessionContext) -> dict[str, Any]:
    """Apply pending transactions with actual prices from akshare.
    
    Finds pending transactions in history (status="pending") and applies them
    using the previous trading day's price data. Updates status to "applied"
    or "skipped" based on price validation.
    
    Validates each transaction against its target_price:
    - Buy: execute only if target_price >= day's low (price dropped to target)
    - Sell: execute only if target_price <= day's high (price rose to target)
    - Transactions that don't meet limits are skipped (status updated in history)
    
    Called by quant agent at the start of each daily run.
    """
    redis_client = _get_redis(context)
    _ensure_initialized(redis_client)
    
    holdings_key = f"{QUANT_KEY_PREFIX}:holdings"
    cash_key = f"{QUANT_KEY_PREFIX}:cash"
    
    # Find pending transactions by scanning history for status="pending"
    pending_date = None
    pending_transactions = []
    
    pattern = f"{QUANT_KEY_PREFIX}:history:*"
    for key in redis_client.scan_iter(pattern):
        date_str = key.split(":")[-1]
        raw_txs = redis_client.hgetall(key)
        for stock_id, tx_json in raw_txs.items():
            tx = json.loads(tx_json)
            if tx.get("status") == "pending":
                pending_date = date_str
                pending_transactions.append({"stock_id": stock_id, **tx})
    
    if not pending_transactions:
        return {
            "success": False,
            "error": "no_pending",
            "detail": "No pending transactions to apply."
        }
    
    execution_date = pending_date
    history_key = f"{QUANT_KEY_PREFIX}:history:{execution_date}"
    
    # Fetch prices from akshare and validate against day's range
    # Use previous trading day for prices (the day recommendations were made)
    price_date = _previous_trading_day(date.fromisoformat(execution_date)).isoformat()
    
    to_apply = []
    skipped = []
    
    for t in pending_transactions:
        stock_id = t["stock_id"]
        shares = t["shares"]
        target_price = t.get("target_price")
        
        price_data = _fetch_stock_price(stock_id, price_date)
        if price_data is None:
            # Price fetch failed - skip this transaction
            skipped.append({
                "stock_id": stock_id,
                "shares": shares,
                "target_price": target_price,
                "price_data": None,
                "status": "skipped",
                "reason": "无法获取价格"
            })
            continue
        
        # Validate target_price against day's high/low range
        should_apply = True
        skip_reason = None
        execution_price = price_data["close"]  # Default to closing price
        
        if target_price is not None:
            if shares > 0:  # Buy: target must be >= day's low (price dropped to target)
                if target_price >= price_data["low"]:
                    execution_price = target_price  # Filled at target price
                else:
                    should_apply = False
                    skip_reason = f"买入目标价 {target_price} 低于当日最低价 {price_data['low']}"
            else:  # Sell: target must be <= day's high (price rose to target)
                if target_price <= price_data["high"]:
                    execution_price = target_price  # Filled at target price
                else:
                    should_apply = False
                    skip_reason = f"卖出目标价 {target_price} 高于当日最高价 {price_data['high']}"
        
        if should_apply:
            to_apply.append({
                "stock_id": stock_id,
                "shares": shares,
                "price": execution_price,
                "target_price": target_price,
                "price_data": price_data
            })
        else:
            skipped.append({
                "stock_id": stock_id,
                "shares": shares,
                "target_price": target_price,
                "price_data": price_data,
                "status": "skipped",
                "reason": skip_reason
            })
    
    # Get current state
    cash = float(redis_client.get(cash_key) or DEFAULT_INITIAL_CAPITAL)
    raw_holdings = redis_client.hgetall(holdings_key)
    holdings = {k: json.loads(v) for k, v in raw_holdings.items()}
    
    # Validation: Insufficient funds (only for transactions that will apply)
    total_buy = sum(
        t["price"] * t["shares"] 
        for t in to_apply 
        if t["shares"] > 0
    )
    if total_buy > cash:
        return {
            "success": False,
            "error": "insufficient_funds",
            "detail": f"Need {total_buy:.2f} RMB but only {cash:.2f} available."
        }
    
    # Validation: Insufficient shares (re-check for transactions that will apply)
    for t in to_apply:
        if t["shares"] < 0:
            sell_shares = abs(t["shares"])
            current_shares = holdings.get(t["stock_id"], {}).get("shares", 0)
            if sell_shares > current_shares:
                return {
                    "success": False,
                    "error": "insufficient_shares",
                    "detail": f"Cannot sell {sell_shares} shares of {t['stock_id']}. "
                              f"Current holding: {current_shares} shares."
                }
    
    # Apply atomically
    pipe = redis_client.pipeline()
    
    new_holdings = {k: v.copy() for k, v in holdings.items()}
    net_cash_change = 0.0
    applied = []
    
    # Update skipped transactions in history (change status from "pending" to "skipped")
    for t in skipped:
        pipe.hset(history_key, t["stock_id"], json.dumps({
            "shares": t["shares"],
            "target_price": t["target_price"],
            "price_data": t["price_data"],
            "status": "skipped",
            "reason": t["reason"]
        }))
    
    # Apply and update applied transactions in history (change status from "pending" to "applied")
    for t in to_apply:
        stock_id = t["stock_id"]
        price = t["price"]
        shares = t["shares"]
        amount = price * shares
        
        # Update transaction in history (status: "pending" -> "applied")
        pipe.hset(history_key, stock_id, json.dumps({
            "price": price, 
            "shares": shares,
            "target_price": t.get("target_price"),
            "price_data": t.get("price_data"),
            "status": "applied"
        }))
        
        # Update holdings
        if shares > 0:  # Buy
            if stock_id in new_holdings:
                old = new_holdings[stock_id]
                new_shares = old["shares"] + shares
                new_cost_basis = old["cost_basis"] + amount
                new_avg_price = new_cost_basis / new_shares
                new_holdings[stock_id] = {
                    "shares": new_shares,
                    "cost_basis": new_cost_basis,
                    "avg_price": round(new_avg_price, 4)
                }
            else:
                new_holdings[stock_id] = {
                    "shares": shares,
                    "cost_basis": amount,
                    "avg_price": price
                }
        else:  # Sell
            old = new_holdings[stock_id]
            new_shares = old["shares"] + shares
            if new_shares <= 0:
                del new_holdings[stock_id]
                pipe.hdel(holdings_key, stock_id)
            else:
                new_cost_basis = old["avg_price"] * new_shares
                new_holdings[stock_id] = {
                    "shares": new_shares,
                    "cost_basis": new_cost_basis,
                    "avg_price": old["avg_price"]
                }
        
        net_cash_change -= amount
        applied.append({
            "stock_id": stock_id,
            "price": price,
            "shares": shares,
            "amount": amount,
            "status": "applied"
        })
    
    # Update holdings in Redis
    for stock_id, holding in new_holdings.items():
        pipe.hset(holdings_key, stock_id, json.dumps(holding))
    
    # Update cash
    new_cash = cash + net_cash_change
    pipe.set(cash_key, str(new_cash))
    
    pipe.execute()
    
    logger.info(f"Applied {len(applied)} transactions, skipped {len(skipped)}. New cash: {new_cash:.2f}")
    
    return {
        "success": True,
        "execution_date": execution_date,
        "applied": applied,
        "skipped": skipped,
        "new_cash_balance": new_cash,
        "new_holdings": new_holdings
    }


async def stock_balance(context: AgentSessionContext) -> dict[str, Any]:
    """Return current stock holdings with shares and cost basis."""
    redis_client = _get_redis(context)
    _ensure_initialized(redis_client)
    
    holdings_key = f"{QUANT_KEY_PREFIX}:holdings"
    raw_holdings = redis_client.hgetall(holdings_key)
    holdings = {k: json.loads(v) for k, v in raw_holdings.items()}
    
    total_cost_basis = sum(h["cost_basis"] for h in holdings.values())
    total_shares = sum(h["shares"] for h in holdings.values())
    
    return {
        "holdings": holdings,
        "total_cost_basis": total_cost_basis,
        "total_shares": total_shares
    }


async def cash_balance(context: AgentSessionContext) -> dict[str, Any]:
    """Return current cash balance."""
    redis_client = _get_redis(context)
    _ensure_initialized(redis_client)
    
    cash_key = f"{QUANT_KEY_PREFIX}:cash"
    cash = float(redis_client.get(cash_key) or DEFAULT_INITIAL_CAPITAL)
    
    return {
        "balance": cash,
        "currency": "RMB",
        "initial_capital": DEFAULT_INITIAL_CAPITAL
    }
```

### Function Registration

Add to `FunctionManager._register_builtin_functions()`:

```python
# In alphaseek/functions/manager.py

from alphaseek.functions.quant import (
    apply_investment,
    cash_balance,
    investment_history,
    invest,
    stock_balance,
)

# Register quant functions (if [quant] section configured)
config = self._context.get_config()
if config and config.quant:
    self.register(
        name="investment_history",
        description="Get the investment history. Pending transactions have status='pending'.",
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        implementation=investment_history,
    )
    
    self.register(
        name="invest",
        description=(
            "Record pending transactions for T+1 execution with price limits. "
            "Use positive shares to buy (execute if actual ≤ limit), "
            "negative shares to sell (execute if actual ≥ limit). "
            "Transactions that don't meet price limits will be skipped."
        ),
        parameters={
            "type": "object",
            "properties": {
                "transactions": {
                    "type": "array",
                    "description": "List of transactions to record",
                    "items": {
                        "type": "object",
                        "properties": {
                            "stock_id": {
                                "type": "string",
                                "description": "6-digit A-share stock code (e.g., '300308')",
                            },
                            "shares": {
                                "type": "integer",
                                "description": "Number of shares (positive=buy, negative=sell)",
                            },
                            "target_price": {
                                "type": "number",
                                "description": "Price limit: buy ≤ limit, sell ≥ limit. Optional.",
                            },
                        },
                        "required": ["stock_id", "shares"],
                    },
                },
            },
            "required": ["transactions"],
        },
        implementation=invest,
    )
    
    self.register(
        name="apply_investment",
        description=(
            "Apply pending transactions with actual prices from akshare. "
            "Validates each transaction against its target_price. "
            "Transactions that don't meet limits are skipped and recorded in history. "
            "Call this FIRST at the start of each daily run."
        ),
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        implementation=apply_investment,
    )
    
    self.register(
        name="stock_balance",
        description="Get current stock holdings with shares, cost basis, and average price.",
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        implementation=stock_balance,
    )
    
    self.register(
        name="cash_balance",
        description="Get current cash balance in RMB.",
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
        implementation=cash_balance,
    )
```

## 5. Use Cases

### Use Case 1: Daily Quant Workflow (Happy Path with Price Targets)

```
=== Quant's Daily Run (Night) ===

PM: "Write today's quant strategy and manage your portfolio."

Quant (Phase 0 - Apply Previous Investment):
1. apply_investment()
   → {"success": true, "execution_date": "2026-06-21",
      "applied": [
        {"stock_id": "300308", "price": 45.00, "shares": 100, "amount": 4500.0, "status": "applied",
         "target_price": 45.00, "price_data": {"close": 45.50, "high": 46.20, "low": 44.80}}
      ],
      "skipped": [
        {"stock_id": "688256", "shares": 40, "target_price": 118.00, "status": "skipped",
         "price_data": {"close": 125.30, "high": 126.00, "low": 120.50},
         "reason": "买入目标价 118.0 低于当日最低价 120.5"}
      ],
      "new_cash_balance": 95500.0, ...}

Quant (Phase 1 - Analysis):
2. cash_balance() → {"balance": 95500.0, ...}
3. stock_balance() → {"holdings": {"300308": {"shares": 100, ...}}, ...}
4. investment_history() → {"history": [...includes applied AND skipped with price_data...], "pending": null}
5. [Reads all briefs...]
6. [Writes quant_strategy.md - notes that 688256 was skipped, target was below day's low]

Quant (Phase 2 - Record New Pending with Adjusted Targets):
7. invest({"transactions": [
     {"stock_id": "688256", "shares": 40, "target_price": 122.00},   # Adjusted target above previous low
     {"stock_id": "300308", "shares": -50, "target_price": 46.00}    # Sell if price rises to 46
   ]})
   → {"success": true, "pending": {"execution_date": "2026-06-23", ...}}
8. [Appends 组合变动 section with results and new pending]
```

### Use Case 2: First Run (No Pending)

```
Quant (Phase 0):
1. apply_investment()
   → {"success": false, "error": "no_pending", ...}
   # This is fine - continue to Phase 1

Quant (Phase 1):
2. cash_balance() → {"balance": 100000.0, ...}  # Full initial capital
3. [Continue with analysis...]
```

### Use Case 3: All Transactions Skipped Due to Price Range

```
Quant (Phase 0):
1. apply_investment()
   → {"success": true, "execution_date": "2026-06-21",
      "applied": [],
      "skipped": [
        {"stock_id": "300308", "shares": 100, "target_price": 43.00, "status": "skipped",
         "price_data": {"close": 45.50, "high": 46.20, "low": 44.80},
         "reason": "买入目标价 43.0 低于当日最低价 44.8"},
        {"stock_id": "688256", "shares": -20, "target_price": 128.00, "status": "skipped",
         "price_data": {"close": 125.30, "high": 126.00, "low": 120.50},
         "reason": "卖出目标价 128.0 高于当日最高价 126.0"}
      ],
      "new_cash_balance": 100000.0, ...}  # No change - all skipped
   # Quant should analyze: buy target was too aggressive, sell target was unrealistic
```

### Use Case 4: Insufficient Funds (After Price Filtering)

```
Quant (Phase 0):
1. apply_investment()
   → {"success": false, "error": "insufficient_funds",
      "detail": "Need 50000.00 RMB but only 30000.00 available."}
   # Only transactions meeting price limits are considered
   # Pending cleared - quant must record new pending
```

### Use Case 5: Selling More Than Owned (Pre-check at Record Time)

```
Quant:
1. stock_balance() → {"holdings": {"300308": {"shares": 50, ...}}, ...}
2. invest({"transactions": [
     {"stock_id": "300308", "shares": -80, "target_price": 48.00}
   ]})
   → {"success": false, "error": "insufficient_shares",
      "detail": "Cannot sell 80 shares of 300308. Current holding: 50 shares."}
```

### Use Case 6: Price Fetch Failure (Skipped)

```
Quant (Phase 0):
1. apply_investment()
   → {"success": true, "execution_date": "2026-06-21",
      "applied": [...other transactions...],
      "skipped": [{"stock_id": "300308", "shares": 100, "target_price": 48.00, 
                   "actual_price": null, "status": "skipped", "reason": "无法获取价格"}],
      ...}
   # Stock may be suspended - transaction skipped but others proceed
```

### Use Case 7: Recording Overwrites Previous Pending

```
Quant (Phase 2):
1. invest([{"stock_id": "300308", "shares": 100, "target_price": 48.00}])
   → {"success": true, ...}
2. [Changes mind]
3. invest([{"stock_id": "688256", "shares": 50, "target_price": 130.00}])
   → {"success": true, ...}  # Overwrites, only 688256 pending now
```

## 6. Scope

**In Scope:**
- Portfolio state functions (5 functions)
- Redis persistence with `alphaseek:quant:*` namespace
- Quant role spec updates for three-phase workflow
- Price limit validation (buy ≤ limit, sell ≥ limit)
- Skipped transaction tracking in history
- Comprehensive validation (price, shares, funds, holdings, limits)
- Auto-initialization on first use
- CLI commands for status/history/reset (read-only)
- Cost basis and average price tracking

**Out of Scope:**
- Real-time price fetching (quant specifies price at execution time)
- Performance analytics (P&L, Sharpe ratio, drawdown) - future enhancement
- Multi-portfolio support
- Brokerage integration
- Intraday trading (one trade per day)
- Short selling (cannot sell more than owned)

## 7. Testing Strategy

### Unit Tests (`tests/test_quant_functions.py`)

```python
import pytest
from unittest.mock import MagicMock, patch

@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    return MagicMock()

@pytest.fixture  
def mock_context(mock_redis):
    """Mock AgentSessionContext."""
    context = MagicMock()
    context.get_config.return_value.rag_redis_url = "redis://localhost:6379"
    return context

# invest tests
async def test_record_pending_success(mock_context, mock_redis):
    """Test successful recording of pending transactions."""
    ...

async def test_record_pending_insufficient_shares(mock_context, mock_redis):
    """Test rejection when selling more shares than owned (pre-check)."""
    ...

async def test_record_pending_overwrites(mock_context, mock_redis):
    """Test that recording again overwrites previous pending."""
    ...

async def test_record_pending_invalid_stock_id(mock_context, mock_redis):
    """Test rejection for invalid stock ID format."""
    ...

async def test_record_pending_invalid_shares(mock_context, mock_redis):
    """Test rejection for shares == 0."""
    ...

# execute_pending tests
async def test_execute_pending_success(mock_context, mock_redis):
    """Test successful execution with mocked akshare prices."""
    ...

async def test_execute_pending_no_pending(mock_context, mock_redis):
    """Test rejection when no pending transactions."""
    ...

async def test_execute_pending_already_applied(mock_context, mock_redis):
    """Test rejection when already applied today."""
    ...

async def test_execute_pending_无法获取价格(mock_context, mock_redis):
    """Test rejection when akshare returns no data."""
    ...

async def test_execute_pending_insufficient_funds(mock_context, mock_redis):
    """Test rejection when insufficient funds at execution prices."""
    ...

async def test_execute_pending_cost_basis_averaging(mock_context, mock_redis):
    """Test that buying more shares correctly averages cost basis."""
    ...

async def test_execute_pending_sell_preserves_avg_price(mock_context, mock_redis):
    """Test that selling shares preserves average price for remaining."""
    ...

# Other tests
async def test_auto_initialization(mock_context, mock_redis):
    """Test portfolio auto-initializes on first call."""
    ...

async def test_investment_history_includes_pending(mock_context, mock_redis):
    """Test that investment_history returns pending transactions."""
    ...
```

### Integration Tests

- Test with real Redis instance
- Test PM → Quant workflow end-to-end (T+1 cycle)
- Test CLI commands (`--quant-pending`, `--quant-execute`)
- Test akshare price fetching with real stock codes

## 8. References

- [Quant Role Spec](../../alphaseek/data/team/roles/quant/SPEC.md)
- [Function Calling Design](features/function-calling.md)
- [HTTP Functions Pattern](../../alphaseek/functions/http.py)
- [Webhub Redis Patterns](../../webhub/models.py)

---

**Author:** AlphaSeek Team  
**Created:** 2026-06-21  
**Status:** Draft  
**Last Updated:** 2026-06-22 (trading calendar helpers; history-only pending storage; position limits; config pattern fix)
