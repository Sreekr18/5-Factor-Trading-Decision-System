"""
Buy the calm pullback - a five-factor trading system for one stock.

Stock   : Reliance Industries (RELIANCE), NSE, India
Data    : daily bars in data/reliance_daily.csv (adjusted prices, Yahoo Finance)
Capital : Rs 1,00,000 of pretend money. No real orders are placed.

How it works, in one line:
    Every evening the system scores five checks. If the score is high
    enough it buys the next morning, and it sells on a stop-loss, a
    target, a weak score, or after 30 trading days - whichever is first.

Run it with:  py -3.11 main.py     (Windows)
              python3 main.py      (Mac / Linux)
Nothing to install. This file only uses Python's standard library.
"""

import csv
from pathlib import Path

# ---------------------------------------------------------------------------
# Settings. These are the numbers I would change first in a live demo.
# ---------------------------------------------------------------------------
START_CASH = 100000          # rupees, pretend money
BUY_SCORE = 50               # buy when the weighted score reaches this
SELL_SCORE = -20             # sell when the score falls to this or below
RISK_PER_TRADE_PCT = 1.0     # risk 1% of capital on one trade
STOP_LOSS_PCT = 5.0          # sell if price falls 5% below entry
TARGET_PCT = 10.0            # sell if price rises 10% above entry
MAX_HOLD_DAYS = 30           # trading days, then sell anyway
MAX_POSITION_PCT = 40.0      # never put more than 40% of capital in the stock

MONTHLY_TARGET_PCT = 1.0     # aim: +1% of capital in a month
MONTHLY_LOSS_LIMIT_PCT = 3.0 # stop opening trades for the month at -3%
MAX_DRAWDOWN_PCT = 10.0      # if equity falls 10% from its peak, stop for good
COOLDOWN_AFTER_STOP = 5      # trading days to wait after a stop-loss
PAUSE_AFTER_3_LOSSES = 10    # trading days to wait after 3 losses in a row

# The five factors and how much each one counts. They add up to 100.
WEIGHTS = {
    "trend": 30,       # is the stock already going up?
    "momentum": 25,    # RSI - strong, but not overdone?
    "volume": 15,      # are buyers actually showing up?
    "volatility": 15,  # is the daily movement normal, not wild or dead?
    "pullback": 15,    # my own factor, explained in score_factors()
}

# Trading costs for equity delivery in India, as a % of the trade value.
# STT is 0.1% on both sides. Stamp duty is 0.015% on the buy side.
# Exchange + SEBI + GST together are about 0.004%. I add 0.05% slippage
# on each side because the next morning's open is never the exact price
# I hoped for. Brokerage is taken as zero (delivery is free with my
# broker); the DP charge on a sale is a flat Rs 15.34.
BUY_COST_PCT = 0.1 + 0.015 + 0.004 + 0.05
SELL_COST_PCT = 0.1 + 0.004 + 0.05
DP_CHARGE = 15.34

# The rules were set using the first period. The second period was kept
# aside and only run at the end, so it is an honest test.
DEV_START, DEV_END = "2023-01-01", "2025-06-30"    # development period
TEST_START, TEST_END = "2025-07-01", "2026-12-24"  # unseen test period

HERE = Path(__file__).parent


# ---------------------------------------------------------------------------
# Loading data and working out the indicators
# ---------------------------------------------------------------------------
def load_data():
    rows = []
    with open(HERE / "data" / "reliance_daily.csv", newline="") as f:
        for row in csv.DictReader(f):
            rows.append({
                "date": row["Date"],
                "open": float(row["Open"]),
                "high": float(row["High"]),
                "low": float(row["Low"]),
                "close": float(row["Close"]),
                "volume": float(row["Volume"]),
            })
    rows.sort(key=lambda r: r["date"])
    return rows


def average(values):
    return sum(values) / len(values)


def add_indicators(rows):
    """Add SMA, RSI, ATR and a few helpers to every row.

    Every value on day i uses only data up to day i, so there is no
    looking into the future. Trades happen at the next day's open.
    """
    closes = [r["close"] for r in rows]

    # RSI(14) and ATR(14), Wilder's smoothing (the standard way).
    avg_gain = avg_loss = atr = None
    for i, row in enumerate(rows):
        row["sma20"] = average(closes[i - 19:i + 1]) if i >= 19 else None
        row["sma50"] = average(closes[i - 49:i + 1]) if i >= 49 else None

        if i == 0:
            row["rsi"] = row["atr"] = None
            continue

        change = closes[i] - closes[i - 1]
        gain, loss = max(change, 0), max(-change, 0)
        true_range = max(row["high"] - row["low"],
                         abs(row["high"] - closes[i - 1]),
                         abs(row["low"] - closes[i - 1]))
        if i <= 14:
            # build up the first average over the first 14 days
            avg_gain = gain if avg_gain is None else avg_gain + gain
            avg_loss = loss if avg_loss is None else avg_loss + loss
            atr = true_range if atr is None else atr + true_range
            if i == 14:
                avg_gain, avg_loss, atr = avg_gain / 14, avg_loss / 14, atr / 14
            else:
                row["rsi"] = row["atr"] = None
                continue
        else:
            avg_gain = (avg_gain * 13 + gain) / 14
            avg_loss = (avg_loss * 13 + loss) / 14
            atr = (atr * 13 + true_range) / 14

        row["rsi"] = 100 if avg_loss == 0 else 100 - 100 / (1 + avg_gain / avg_loss)
        row["atr"] = atr

        # Volume and recent high use the previous 20 days, not today,
        # so today is compared against what came before it.
        if i >= 20:
            row["vol_avg20"] = average([r["volume"] for r in rows[i - 20:i]])
            row["high20"] = max(r["high"] for r in rows[i - 20:i])
        else:
            row["vol_avg20"] = row["high20"] = None
    return rows


# ---------------------------------------------------------------------------
# The decision engine: five checks, each scoring -1, 0 or +1
# ---------------------------------------------------------------------------
def score_factors(row, disabled=None):
    """Return {factor: (score, points, reason)} for one day.

    score is -1, 0 or +1. points = score x weight. The reasons are
    written in plain words so every trade can be explained later.
    """
    result = {}

    # 1. Trend (30). I only want to buy a stock that is already rising.
    if row["close"] > row["sma50"] and row["sma20"] > row["sma50"]:
        s, why = 1, "close and 20-day average are above the 50-day average"
    elif row["close"] < row["sma50"] and row["sma20"] < row["sma50"]:
        s, why = -1, "close and 20-day average are below the 50-day average"
    else:
        s, why = 0, "trend is mixed, no clear direction"
    result["trend"] = (s, why)

    # 2. Momentum (25). RSI between 50 and 70 means buyers are in
    #    control but the move is not stretched yet. Above 78 I am
    #    probably late. Below 40 the stock is weak.
    rsi = row["rsi"]
    if 50 <= rsi <= 70:
        s, why = 1, f"RSI {rsi:.0f} is strong but not overdone"
    elif rsi < 40 or rsi > 78:
        s, why = -1, f"RSI {rsi:.0f} is weak or overdone"
    else:
        s, why = 0, f"RSI {rsi:.0f} says nothing clear"
    result["momentum"] = (s, why)

    # 3. Volume (15). A rise on heavy volume means real buying.
    #    A fall on heavy volume means real selling. Quiet days say little.
    ratio = row["volume"] / row["vol_avg20"]
    if ratio > 1.2 and row["close"] > row["open"]:
        s, why = 1, f"up day on {ratio:.1f}x normal volume"
    elif ratio > 1.2 and row["close"] < row["open"]:
        s, why = -1, f"down day on {ratio:.1f}x normal volume"
    else:
        s, why = 0, f"volume is normal ({ratio:.1f}x)"
    result["volume"] = (s, why)

    # 4. Volatility (15). ATR as a % of price. Too wild and my 5%
    #    stop gets hit by noise. Too quiet and costs eat the move.
    atr_pct = row["atr"] / row["close"] * 100
    if 0.8 <= atr_pct <= 2.0:
        s, why = 1, f"daily movement is normal (ATR {atr_pct:.1f}% of price)"
    elif atr_pct > 3.0 or atr_pct < 0.5:
        s, why = -1, f"daily movement is wild or dead (ATR {atr_pct:.1f}%)"
    else:
        s, why = 0, f"daily movement is a bit high (ATR {atr_pct:.1f}%)"
    result["volatility"] = (s, why)

    # 5. Calm pullback (15) - my own factor.
    #    Buying right at a 20-day high felt like chasing. Buying after
    #    a huge fall felt like catching a falling knife. So this factor
    #    rewards a small dip of 1.5% to 6% from the recent high while
    #    the price is still above the 50-day average: the uptrend is
    #    alive, but I am not paying the top price.
    pullback = (row["high20"] - row["close"]) / row["high20"] * 100
    if 1.5 <= pullback <= 6.0 and row["close"] > row["sma50"]:
        s, why = 1, f"calm {pullback:.1f}% dip from the 20-day high, trend still up"
    elif pullback > 10.0:
        s, why = -1, f"price is {pullback:.1f}% below the 20-day high, falling knife"
    else:
        s, why = 0, f"only {pullback:.1f}% below the 20-day high, no real dip"
    result["pullback"] = (s, why)

    if disabled in result:      # used only for the factor-removal test
        result[disabled] = (0, "switched off for this test run")
    return {name: (s, s * WEIGHTS[name], why) for name, (s, why) in result.items()}


def total_score(factors):
    return sum(points for _, points, _ in factors.values())


def explain(factors):
    return "; ".join(
        f"{name} {points:+d} ({why})" for name, (_, points, why) in factors.items())


# ---------------------------------------------------------------------------
# Costs
# ---------------------------------------------------------------------------
def buy_cost(value):
    return value * BUY_COST_PCT / 100


def sell_cost(value):
    return value * SELL_COST_PCT / 100 + DP_CHARGE


# ---------------------------------------------------------------------------
# The backtest
# ---------------------------------------------------------------------------
def run_backtest(rows, start, end, disabled=None):
    """Trade one period with fresh Rs 1,00,000. Returns trades + equity.

    Signals are worked out at the close and acted on at the next
    morning's open. Stop-loss and target are checked against the
    day's high and low; if both are touched on the same day I assume
    the stop was hit first, which is the pessimistic choice.
    """
    days = [r for r in rows if start <= r["date"] <= end and r["sma50"] is not None]
    # When a factor is switched off, scale the thresholds by the
    # remaining weight so the test stays fair.
    scale = (100 - WEIGHTS[disabled]) / 100 if disabled else 1.0
    buy_at, sell_at = BUY_SCORE * scale, SELL_SCORE * scale

    cash = START_CASH
    shares = 0
    entry = None              # dict with entry date/price/reason while holding
    pending_buy = None        # reason text, to act on tomorrow morning
    pending_sell = None
    wait_until = -1           # day index before which no new buys
    losses_in_a_row = 0
    peak_equity = START_CASH
    stopped_for_good = False
    month = None
    month_start_equity = START_CASH
    month_paused = False
    previous_equity = START_CASH

    trades, equity_curve = [], []

    def close_trade(day, price, reason):
        nonlocal cash, shares, entry, losses_in_a_row, wait_until
        value = shares * price
        cost = sell_cost(value)
        cash += value - cost
        net = (value - cost) - entry["total_paid"]
        trades.append({
            "entry_date": entry["date"], "exit_date": day["date"],
            "entry_price": round(entry["price"], 2), "exit_price": round(price, 2),
            "shares": shares, "net_profit": round(net, 2),
            "return_pct": round(net / entry["total_paid"] * 100, 2),
            "costs": round(entry["buy_cost"] + cost, 2),
            "exit_reason": reason, "entry_score": entry["score"],
            "entry_reason": entry["reason"],
        })
        if net < 0:
            losses_in_a_row += 1
            if reason.startswith("stop-loss"):
                wait_until = max(wait_until, day["index"] + COOLDOWN_AFTER_STOP)
            if losses_in_a_row >= 3:
                wait_until = max(wait_until, day["index"] + PAUSE_AFTER_3_LOSSES)
                losses_in_a_row = 0
        else:
            losses_in_a_row = 0
        shares, entry = 0, None

    for index, day in enumerate(days):
        day = dict(day, index=index)

        # --- morning: act on yesterday evening's decision ---
        if pending_sell and shares:
            # If the stock gapped through the stop overnight, say so:
            # the loss is bigger than planned and the cooldown applies.
            if day["open"] <= entry["stop"]:
                pending_sell = "stop-loss (gap down)"
            elif day["open"] >= entry["target"]:
                pending_sell = "target (gap up)"
            close_trade(day, day["open"], pending_sell)
            pending_sell = None
        elif pending_buy and not shares and not stopped_for_good and index > wait_until:
            price = day["open"]
            # Position size from risk: if the stop is hit I lose about
            # RISK_PER_TRADE_PCT of capital, no more.
            risk_amount = cash * RISK_PER_TRADE_PCT / 100
            qty = int(risk_amount / (price * STOP_LOSS_PCT / 100))
            qty = min(qty, int(cash * MAX_POSITION_PCT / 100 / price))
            if qty >= 1 and qty * price + buy_cost(qty * price) <= cash:
                value = qty * price
                cost = buy_cost(value)
                cash -= value + cost
                shares = qty
                entry = {"date": day["date"], "price": price, "index": index,
                         "total_paid": value + cost, "buy_cost": cost,
                         "score": pending_buy[0], "reason": pending_buy[1],
                         "stop": price * (1 - STOP_LOSS_PCT / 100),
                         "target": price * (1 + TARGET_PCT / 100)}
            pending_buy = None
        else:
            pending_buy = pending_sell = None

        # --- during the day: stop-loss first, then target ---
        if shares:
            if day["open"] <= entry["stop"]:
                close_trade(day, day["open"], "stop-loss (gap down)")
            elif day["low"] <= entry["stop"]:
                close_trade(day, entry["stop"], "stop-loss")
            elif day["open"] >= entry["target"]:
                close_trade(day, day["open"], "target (gap up)")
            elif day["high"] >= entry["target"]:
                close_trade(day, entry["target"], "target")

        # --- evening: value the account, then decide for tomorrow ---
        equity = cash + shares * day["close"]
        equity_curve.append({"date": day["date"], "equity": round(equity, 2),
                             "in_market": 1 if shares else 0})
        peak_equity = max(peak_equity, equity)
        if equity <= peak_equity * (1 - MAX_DRAWDOWN_PCT / 100):
            stopped_for_good = True

        this_month = day["date"][:7]
        if this_month != month:
            # A month starts from the previous month's closing equity.
            month, month_start_equity, month_paused = this_month, previous_equity, False
        if equity <= month_start_equity * (1 - MONTHLY_LOSS_LIMIT_PCT / 100):
            month_paused = True
        previous_equity = equity

        if index == len(days) - 1:
            break  # no tomorrow in this period

        factors = score_factors(day, disabled)
        score = total_score(factors)
        if shares:
            held = index - entry["index"] + 1
            if held >= MAX_HOLD_DAYS:
                pending_sell = "held 30 days"
            elif score <= sell_at:
                pending_sell = f"score fell to {score}"
        elif (score >= buy_at
              and (disabled == "trend" or factors["trend"][0] == 1)
              and (disabled == "volatility" or factors["volatility"][0] != -1)
              and not stopped_for_good and not month_paused
              and index >= wait_until):
            # Two hard gates on top of the score: never buy against
            # the trend, and never buy when movement is wild or dead.
            pending_buy = (score, explain(factors))

    if shares:  # close any open trade at the last close, costs included
        last = dict(days[-1], index=len(days) - 1)
        close_trade(last, last["close"], "end of period")
        equity_curve[-1]["equity"] = round(cash, 2)
        equity_curve[-1]["in_market"] = 0

    return trades, equity_curve, days


# ---------------------------------------------------------------------------
# Turning trades + equity into the numbers for the report
# ---------------------------------------------------------------------------
def summarise(trades, equity_curve, days):
    final = equity_curve[-1]["equity"]
    wins = [t for t in trades if t["net_profit"] > 0]

    peak, max_drawdown = START_CASH, 0.0
    for point in equity_curve:
        peak = max(peak, point["equity"])
        max_drawdown = max(max_drawdown, (peak - point["equity"]) / peak * 100)

    # Profit by month and by year, from the equity curve.
    monthly, previous = [], START_CASH
    month_ends = {}
    for point in equity_curve:
        month_ends[point["date"][:7]] = point["equity"]
    for month in sorted(month_ends):
        change = month_ends[month] - previous
        monthly.append({"month": month, "profit": round(change, 2),
                        "return_pct": round(change / previous * 100, 2),
                        "target_hit": "yes" if change / previous * 100 >= MONTHLY_TARGET_PCT else "no"})
        previous = month_ends[month]

    yearly = {}
    for row in monthly:
        yearly[row["month"][:4]] = yearly.get(row["month"][:4], 0) + row["profit"]

    buy_hold_pct = (days[-1]["close"] / days[0]["open"] - 1) * 100
    return {
        "final_equity": final,
        "profit": round(final - START_CASH, 2),
        "return_pct": round((final / START_CASH - 1) * 100, 2),
        "trades": len(trades),
        "win_rate": round(len(wins) / len(trades) * 100, 1) if trades else 0,
        "avg_win": round(average([t["net_profit"] for t in wins]), 2) if wins else 0,
        "avg_loss": round(average([t["net_profit"] for t in trades
                                   if t["net_profit"] <= 0]), 2)
                    if len(wins) < len(trades) else 0,
        "best_trade": max((t["net_profit"] for t in trades), default=0),
        "worst_trade": min((t["net_profit"] for t in trades), default=0),
        "max_drawdown_pct": round(max_drawdown, 2),
        "total_costs": round(sum(t["costs"] for t in trades), 2),
        "days_in_market_pct": round(
            average([p["in_market"] for p in equity_curve]) * 100, 1),
        "months_target_hit": sum(1 for m in monthly if m["target_hit"] == "yes"),
        "months_total": len(monthly),
        "buy_hold_pct": round(buy_hold_pct, 2),
        "monthly": monthly,
        "yearly": {y: round(v, 2) for y, v in sorted(yearly.items())},
    }


def print_summary(name, start, end, s):
    lines = [
        f"\n{name}: {start} to {end}",
        f"  Final equity      Rs {s['final_equity']:,.2f}  "
        f"(profit Rs {s['profit']:,.2f}, {s['return_pct']:+.2f}%)",
        f"  Trades            {s['trades']}   win rate {s['win_rate']}%",
        f"  Average win/loss  Rs {s['avg_win']:,.2f} / Rs {s['avg_loss']:,.2f}",
        f"  Best/worst trade  Rs {s['best_trade']:,.2f} / Rs {s['worst_trade']:,.2f}",
        f"  Largest drawdown  {s['max_drawdown_pct']:.2f}%",
        f"  Trading costs     Rs {s['total_costs']:,.2f} (already deducted)",
        f"  Time in market    {s['days_in_market_pct']}% of days",
        f"  Monthly target    +{MONTHLY_TARGET_PCT}% hit in "
        f"{s['months_target_hit']} of {s['months_total']} months",
        f"  Buy and hold      {s['buy_hold_pct']:+.2f}% over the same period "
        f"(fully invested, before costs)",
        "  Profit by year    " + ", ".join(
            f"{y}: Rs {v:,.0f}" for y, v in s["yearly"].items()),
    ]
    print("\n".join(lines))
    return lines


def save_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in fields})


def main():
    rows = add_indicators(load_data())
    results = HERE / "results"
    results.mkdir(exist_ok=True)
    report_lines = ["Buy the calm pullback - backtest summary",
                    f"Reliance Industries (NSE), daily data, Rs {START_CASH:,} start"]

    for label, start, end in [("dev", DEV_START, DEV_END),
                              ("test", TEST_START, TEST_END)]:
        trades, equity, days = run_backtest(rows, start, end)
        summary = summarise(trades, equity, days)
        name = "Development period" if label == "dev" else "Unseen test period"
        report_lines += print_summary(name, start, end, summary)
        save_csv(results / f"trades_{label}.csv", trades,
                 ["entry_date", "exit_date", "entry_price", "exit_price", "shares",
                  "net_profit", "return_pct", "costs", "exit_reason",
                  "entry_score", "entry_reason"])
        save_csv(results / f"monthly_{label}.csv", summary["monthly"],
                 ["month", "profit", "return_pct", "target_hit"])
        save_csv(results / f"equity_{label}.csv", equity,
                 ["date", "equity", "in_market"])

    # Did each factor actually help? Switch one off at a time and rerun
    # the development period with everything else unchanged.
    print("\nFactor check (development period, one factor switched off):")
    report_lines.append("\nFactor check (development period, one factor off):")
    ablation = []
    for disabled in [None] + list(WEIGHTS):
        trades, equity, days = run_backtest(rows, DEV_START, DEV_END, disabled)
        s = summarise(trades, equity, days)
        label = disabled or "none (full system)"
        line = (f"  {label:<20} profit Rs {s['profit']:>10,.2f}   "
                f"trades {s['trades']:>3}   win rate {s['win_rate']:>5}%   "
                f"max drawdown {s['max_drawdown_pct']:.2f}%")
        print(line)
        report_lines.append(line)
        ablation.append({"factor_off": label, "profit": s["profit"],
                         "return_pct": s["return_pct"], "trades": s["trades"],
                         "win_rate": s["win_rate"],
                         "max_drawdown_pct": s["max_drawdown_pct"]})
    save_csv(results / "factor_check.csv", ablation,
             ["factor_off", "profit", "return_pct", "trades", "win_rate",
              "max_drawdown_pct"])

    # Today's decision, explained - this is the demo.
    last = rows[-1]
    factors = score_factors(last)
    score = total_score(factors)
    if score >= BUY_SCORE and factors["trend"][0] == 1:
        decision = "BUY tomorrow at the open"
    elif score <= SELL_SCORE:
        decision = "SELL / stay out (score too weak)"
    else:
        decision = "STAY OUT (score is not strong enough)"
    lines = [f"\nLatest day in the data: {last['date']}, "
             f"close Rs {last['close']:,.2f}",
             f"Score: {score} out of 100  ->  {decision}"]
    for name, (s, points, why) in factors.items():
        lines.append(f"  {name:<11} {points:>+3}  {why}")
    print("\n".join(lines))
    report_lines += lines

    (results / "summary.txt").write_text("\n".join(report_lines) + "\n")
    print("\nTrade lists, monthly profit and equity curves are in results/")


if __name__ == "__main__":
    main()
