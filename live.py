"""
Live paper-trading version of "Buy the calm pullback".

Run this once every trading day after the market closes (after 3:30 pm IST):

    py -3.11 live.py        (Windows)
    python3 live.py         (Mac / Linux)

What it does:
  1. Downloads fresh Reliance daily data from Yahoo Finance.
  2. Scores the five factors with exactly the same rules as main.py.
  3. Updates a pretend (paper) portfolio in paper_state.json - if the
     system said BUY yesterday, it "buys" at today's open price, and so on.
  4. Prints today's decision and writes dashboard.html, which you can
     open in any browser.

No real money and no real orders. This is the same simulated system as
the backtest, just running on new data as it arrives. Nothing to install:
this file also uses only Python's standard library. If the download
fails (no internet, Yahoo down), it falls back to the included CSV and
says so clearly.

Start again from Rs 1,00,000 with:  py -3.11 live.py --reset
"""

import csv
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import main  # the same settings, factors and costs as the backtest

HERE = Path(__file__).parent
STATE_FILE = HERE / "paper_state.json"
SIGNAL_LOG = HERE / "signal_log.csv"
PAPER_TRADES = HERE / "paper_trades.csv"
DASHBOARD = HERE / "dashboard.html"
IST = timezone(timedelta(hours=5, minutes=30))  # India has no daylight saving


# ---------------------------------------------------------------------------
# Fresh data
# ---------------------------------------------------------------------------
def fetch_live_rows():
    """Daily Reliance bars from Yahoo Finance, adjusted like the CSV.

    Yahoo's raw close is already adjusted for the 2024 bonus issue.
    Multiplying OHLC by (adjclose / close) also adjusts for dividends,
    which is exactly how data/reliance_daily.csv was made.
    """
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/RELIANCE.NS"
           "?range=5y&interval=1d&events=div%2Csplit")
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        data = json.load(response)
    result = data["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    adjclose = result["indicators"]["adjclose"][0]["adjclose"]

    rows = []
    for i, stamp in enumerate(result["timestamp"]):
        if quote["close"][i] is None or not quote["volume"][i]:
            continue
        factor = adjclose[i] / quote["close"][i]
        rows.append({
            "date": datetime.fromtimestamp(stamp, IST).strftime("%Y-%m-%d"),
            "open": round(quote["open"][i] * factor, 2),
            "high": round(quote["high"][i] * factor, 2),
            "low": round(quote["low"][i] * factor, 2),
            "close": round(adjclose[i], 2),
            "volume": float(quote["volume"][i]),
        })
    rows.sort(key=lambda r: r["date"])
    return rows


def get_rows():
    try:
        rows = fetch_live_rows()
        print(f"Fresh data downloaded: {len(rows)} trading days, "
              f"latest {rows[-1]['date']}")
        return rows, True
    except Exception as error:
        print(f"Could not download fresh data ({error}).")
        print("Using the included CSV instead - the decision may be old.")
        return main.load_data(), False


# ---------------------------------------------------------------------------
# Paper portfolio state
# ---------------------------------------------------------------------------
def new_state(last_date):
    return {
        "cash": main.START_CASH, "shares": 0,
        "entry_date": None, "entry_price": None, "stop": None,
        "target": None, "total_paid": None, "buy_cost": None,
        "entry_score": None, "entry_reason": None,
        "pending": None, "pending_score": None, "pending_reason": None,
        "wait_days": 0, "losses_in_a_row": 0,
        "peak_equity": main.START_CASH, "stopped_for_good": False,
        "last_processed": last_date, "started": last_date,
    }


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text())
    return None


def save_state(state):
    STATE_FILE.write_text(json.dumps(state, indent=2))


def append_csv(path, row, fields):
    exists = path.exists()
    with open(path, "a", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow(row)


def close_paper_trade(state, day, price, reason):
    value = state["shares"] * price
    cost = main.sell_cost(value)
    state["cash"] += value - cost
    net = (value - cost) - state["total_paid"]
    append_csv(PAPER_TRADES, {
        "entry_date": state["entry_date"], "exit_date": day["date"],
        "entry_price": state["entry_price"], "exit_price": round(price, 2),
        "shares": state["shares"], "net_profit": round(net, 2),
        "exit_reason": reason, "entry_score": state["entry_score"],
        "entry_reason": state["entry_reason"],
    }, ["entry_date", "exit_date", "entry_price", "exit_price", "shares",
        "net_profit", "exit_reason", "entry_score", "entry_reason"])
    print(f"  PAPER SELL {state['shares']} shares at Rs {price:,.2f} "
          f"({reason}), net Rs {net:,.2f}")

    if net < 0:
        state["losses_in_a_row"] += 1
        if reason.startswith("stop-loss"):
            state["wait_days"] = max(state["wait_days"],
                                     main.COOLDOWN_AFTER_STOP)
        if state["losses_in_a_row"] >= 3:
            state["wait_days"] = max(state["wait_days"],
                                     main.PAUSE_AFTER_3_LOSSES)
            state["losses_in_a_row"] = 0
    else:
        state["losses_in_a_row"] = 0
    state.update(shares=0, entry_date=None, entry_price=None, stop=None,
                 target=None, total_paid=None, buy_cost=None,
                 entry_score=None, entry_reason=None)


def decide(state, day):
    """Evening decision for tomorrow, same rules as the backtest."""
    factors = main.score_factors(day)
    score = main.total_score(factors)
    reason = main.explain(factors)

    if state["shares"]:
        held = (datetime.fromisoformat(day["date"])
                - datetime.fromisoformat(state["entry_date"])).days
        # 30 trading days is about 42 calendar days; the backtest counts
        # trading days exactly, this live version approximates with dates
        # so it still works if you skip running it for a few days.
        if held >= 42:
            state["pending"] = "sell"
            decision = "SELL tomorrow (held about 30 trading days)"
        elif score <= main.SELL_SCORE:
            state["pending"] = "sell"
            decision = f"SELL tomorrow (score fell to {score})"
        else:
            state["pending"] = None
            decision = "HOLD (score is still okay)"
    elif (score >= main.BUY_SCORE and factors["trend"][0] == 1
          and factors["volatility"][0] != -1
          and not state["stopped_for_good"] and state["wait_days"] == 0):
        state["pending"] = "buy"
        decision = "BUY tomorrow at the open"
    else:
        state["pending"] = None
        decision = "STAY OUT"
    state["pending_score"] = score
    state["pending_reason"] = reason
    return score, factors, decision


def process_day(state, day):
    """One new trading day: morning orders, stop/target, evening decision."""
    if state["pending"] == "sell" and state["shares"]:
        reason = "score / time exit"
        if day["open"] <= state["stop"]:
            reason = "stop-loss (gap down)"
        elif day["open"] >= state["target"]:
            reason = "target (gap up)"
        close_paper_trade(state, day, day["open"], reason)
    elif (state["pending"] == "buy" and not state["shares"]
          and not state["stopped_for_good"] and state["wait_days"] == 0):
        price = day["open"]
        risk_amount = state["cash"] * main.RISK_PER_TRADE_PCT / 100
        qty = int(risk_amount / (price * main.STOP_LOSS_PCT / 100))
        qty = min(qty, int(state["cash"] * main.MAX_POSITION_PCT / 100 / price))
        if qty >= 1 and qty * price + main.buy_cost(qty * price) <= state["cash"]:
            value, cost = qty * price, main.buy_cost(qty * price)
            state["cash"] -= value + cost
            state.update(
                shares=qty, entry_date=day["date"], entry_price=round(price, 2),
                stop=round(price * (1 - main.STOP_LOSS_PCT / 100), 2),
                target=round(price * (1 + main.TARGET_PCT / 100), 2),
                total_paid=value + cost, buy_cost=cost,
                entry_score=state["pending_score"],
                entry_reason=state["pending_reason"])
            print(f"  PAPER BUY {qty} shares at Rs {price:,.2f} "
                  f"(stop Rs {state['stop']:,.2f}, "
                  f"target Rs {state['target']:,.2f})")
    state["pending"] = None

    if state["shares"]:
        if day["open"] <= state["stop"]:
            close_paper_trade(state, day, day["open"], "stop-loss (gap down)")
        elif day["low"] <= state["stop"]:
            close_paper_trade(state, day, state["stop"], "stop-loss")
        elif day["open"] >= state["target"]:
            close_paper_trade(state, day, day["open"], "target (gap up)")
        elif day["high"] >= state["target"]:
            close_paper_trade(state, day, state["target"], "target")

    if state["wait_days"] > 0:
        state["wait_days"] -= 1

    equity = state["cash"] + state["shares"] * day["close"]
    state["peak_equity"] = max(state["peak_equity"], equity)
    if equity <= state["peak_equity"] * (1 - main.MAX_DRAWDOWN_PCT / 100):
        state["stopped_for_good"] = True

    score, factors, decision = decide(state, day)
    state["last_processed"] = day["date"]
    append_csv(SIGNAL_LOG, {
        "date": day["date"], "close": day["close"], "score": score,
        "decision": decision, "equity": round(equity, 2),
        "reason": main.explain(factors),
    }, ["date", "close", "score", "decision", "equity", "reason"])
    return score, factors, decision, equity


# ---------------------------------------------------------------------------
# Dashboard (one HTML file, no internet needed to view it)
# ---------------------------------------------------------------------------
def chart_svg(rows, width=720, height=250):
    recent = [r for r in rows if r["sma50"] is not None][-120:]
    closes = [r["close"] for r in recent]
    sma = [r["sma50"] for r in recent]
    low, high = min(closes + sma), max(closes + sma)
    pad = (high - low) * 0.08 or 1
    low, high = low - pad, high + pad
    left, right, top, bottom = 52, 8, 10, 24
    plot_w, plot_h = width - left - right, height - top - bottom

    def xy(i, v):
        return (left + i / (len(closes) - 1) * plot_w,
                top + (high - v) / (high - low) * plot_h)

    def points(values):
        return " ".join(f"{xy(i, v)[0]:.1f},{xy(i, v)[1]:.1f}"
                        for i, v in enumerate(values))

    grid = ""
    for step in range(5):
        value = low + (high - low) * step / 4
        y = top + (high - value) / (high - low) * plot_h
        grid += (f'<line x1="{left}" y1="{y:.0f}" x2="{width - right}" '
                 f'y2="{y:.0f}" stroke="#ddd3bd" stroke-width="1"/>'
                 f'<text x="{left - 6}" y="{y + 3:.0f}" text-anchor="end" '
                 f'font-family="Courier New, monospace" font-size="10" '
                 f'fill="#6b6250">{value:,.0f}</text>')

    last_x, last_y = xy(len(closes) - 1, closes[-1])
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">'
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" '
        f'fill="#fffdf6" stroke="#c9bfa5"/>'
        f'{grid}'
        f'<polyline points="{points(sma)}" fill="none" stroke="#b3541e" '
        f'stroke-width="1.4" stroke-dasharray="6 4"/>'
        f'<polyline points="{points(closes)}" fill="none" stroke="#14342b" '
        f'stroke-width="2"/>'
        f'<circle cx="{last_x:.0f}" cy="{last_y:.0f}" r="3.5" fill="#14342b"/>'
        f'<text x="{left}" y="{height - 6}" font-family="Courier New, monospace" '
        f'font-size="10" fill="#6b6250">{recent[0]["date"]}</text>'
        f'<text x="{width - right}" y="{height - 6}" text-anchor="end" '
        f'font-family="Courier New, monospace" font-size="10" '
        f'fill="#6b6250">{recent[-1]["date"]}</text>'
        f'</svg>'
        f'<p class="note">Dark line: Reliance close, last {len(recent)} trading '
        f'days. Dashed line: 50-day average. The gap between them is the '
        f'trend check, drawn.</p>')


def write_dashboard(rows, state, day, score, factors, decision, equity, fresh):
    idx = rows.index(day) if day in rows else len(rows) - 1
    prev_close = rows[idx - 1]["close"] if idx > 0 else day["close"]
    change_pct = (day["close"] / prev_close - 1) * 100
    arrow = "▲" if change_pct >= 0 else "▼"
    change_class = "up" if change_pct >= 0 else "down"

    verdicts = {1: ("PASS", "up"), 0: ("—", "flat"), -1: ("FAIL", "down")}
    factor_rows = ""
    for name, (s, points, why) in factors.items():
        verdict, cls = verdicts[s]
        factor_rows += (
            f'<tr><td class="check">{name}</td>'
            f'<td class="{cls} verdict">{verdict}</td>'
            f'<td class="num">{points:+d}</td><td>{why}</td></tr>')

    if state["shares"]:
        position_rows = (
            f'<tr><td>Shares held</td><td class="num">{state["shares"]}</td></tr>'
            f'<tr><td>Bought</td><td class="num">{state["entry_date"]}</td></tr>'
            f'<tr><td>Entry price</td>'
            f'<td class="num">Rs {state["entry_price"]:,.2f}</td></tr>'
            f'<tr><td>Stop-loss</td>'
            f'<td class="num">Rs {state["stop"]:,.2f}</td></tr>'
            f'<tr><td>Target</td>'
            f'<td class="num">Rs {state["target"]:,.2f}</td></tr>')
    else:
        position_rows = ('<tr><td>Shares held</td><td class="num">0</td></tr>'
                         '<tr><td>Position</td><td class="num">all cash</td></tr>')

    signals = ""
    if SIGNAL_LOG.exists():
        with open(SIGNAL_LOG, newline="") as f:
            recent = list(csv.DictReader(f))[-8:]
        for row in reversed(recent):
            signals += (f'<tr><td>{row["date"]}</td>'
                        f'<td class="num">{row["score"]}</td>'
                        f'<td>{row["decision"]}</td>'
                        f'<td class="num">Rs {float(row["equity"]):,.0f}</td></tr>')

    if decision.startswith("BUY"):
        stamp_class = "stamp-buy"
    elif decision.startswith("SELL"):
        stamp_class = "stamp-sell"
    else:
        stamp_class = "stamp-wait"

    now = datetime.now(IST).strftime("%A, %d %B %Y · %I:%M %p IST")
    equity_pct = equity / main.START_CASH * 100 - 100
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The Daily Signal — Reliance paper trading</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #e9e2d0; color: #1d1a14;
         font-family: Georgia, "Times New Roman", serif; }}
  .sheet {{ max-width: 980px; margin: 0 auto; background: #faf5e9;
           padding: 26px 34px 30px; border-left: 1px solid #c9bfa5;
           border-right: 1px solid #c9bfa5; }}
  .kicker {{ font-family: "Courier New", monospace; font-size: 11px;
            letter-spacing: 3px; text-transform: uppercase; color: #6b6250;
            display: flex; justify-content: space-between; flex-wrap: wrap;
            gap: 6px; }}
  h1 {{ font-size: 44px; line-height: 1.02; margin: 8px 0 4px;
       font-weight: 700; letter-spacing: -0.5px; }}
  .standfirst {{ font-style: italic; font-size: 16px; color: #4a4436;
                margin: 0 0 14px; }}
  .rule-heavy {{ border-top: 4px solid #1d1a14; }}
  .rule-thin {{ border-top: 1px solid #1d1a14; margin-top: 3px; }}
  .ticker {{ background: #14342b; color: #f3ecd9; margin: 14px 0 20px;
            padding: 8px 12px; font-family: "Courier New", monospace;
            font-size: 13px; display: flex; flex-wrap: wrap; gap: 8px 22px; }}
  .ticker b {{ color: #ffffff; }}
  .up {{ color: #1e6b3a; }} .down {{ color: #a4261f; }} .flat {{ color: #8a7f63; }}
  .ticker .up {{ color: #7fd08f; }} .ticker .down {{ color: #ff9d8a; }}
  .columns {{ display: grid; grid-template-columns: 1.9fr 1fr; gap: 30px; }}
  @media (max-width: 760px) {{ .columns {{ grid-template-columns: 1fr; }}
    .sheet {{ padding: 18px; }} h1 {{ font-size: 34px; }} }}
  h2 {{ font-family: "Courier New", monospace; font-size: 12px;
       letter-spacing: 2.5px; text-transform: uppercase; margin: 22px 0 8px;
       border-bottom: 2px solid #1d1a14; padding-bottom: 5px; }}
  h2:first-child {{ margin-top: 0; }}
  .verdict-line {{ display: flex; align-items: center; gap: 26px;
                  flex-wrap: wrap; margin: 6px 0 4px; }}
  .score {{ font-size: 76px; font-weight: 700; line-height: 1; }}
  .score small {{ display: block; font-family: "Courier New", monospace;
                 font-size: 11px; letter-spacing: 2px; color: #6b6250;
                 text-transform: uppercase; margin-top: 6px; }}
  .stamp {{ font-family: "Courier New", monospace; font-weight: 700;
           font-size: 19px; letter-spacing: 1.5px; text-transform: uppercase;
           border: 3px double currentColor; padding: 9px 16px;
           transform: rotate(-2deg); }}
  .stamp-buy {{ color: #1e6b3a; }} .stamp-sell {{ color: #a4261f; }}
  .stamp-wait {{ color: #8a5a00; }}
  p {{ font-size: 15px; line-height: 1.55; }}
  .note {{ font-size: 13px; font-style: italic; color: #5c5544; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  td, th {{ padding: 7px 6px; border-bottom: 1px solid #d8cdb2;
           text-align: left; vertical-align: top; }}
  th {{ font-family: "Courier New", monospace; font-size: 11px;
       letter-spacing: 1.5px; text-transform: uppercase; color: #6b6250;
       border-bottom: 2px solid #1d1a14; }}
  .num {{ font-family: "Courier New", monospace; text-align: right;
         white-space: nowrap; }}
  .check {{ text-transform: capitalize; font-weight: 700; }}
  .verdict {{ font-family: "Courier New", monospace; font-size: 12px;
             letter-spacing: 1px; }}
  .ledger td:first-child {{ color: #4a4436; }}
  .big-money {{ font-size: 30px; font-weight: 700; margin: 2px 0; }}
  footer {{ margin-top: 28px; border-top: 1px solid #1d1a14; padding-top: 8px;
           font-family: "Courier New", monospace; font-size: 11px;
           color: #6b6250; display: flex; justify-content: space-between;
           flex-wrap: wrap; gap: 6px; }}
</style></head><body><div class="sheet">

  <div class="kicker"><span>Paper trading edition</span>
  <span>{now}</span><span>No real money</span></div>
  <h1>The Daily Signal</h1>
  <p class="standfirst">Buy the calm pullback: five checks on Reliance
  Industries, scored after the close, traded on paper the next morning.</p>
  <div class="rule-heavy"></div><div class="rule-thin"></div>

  <div class="ticker">
    <span>RELIANCE <b>Rs {day["close"]:,.2f}</b>
      <span class="{change_class}">{arrow} {abs(change_pct):.2f}%</span></span>
    <span>SCORE <b>{score}</b></span>
    <span>DECISION <b>{decision}</b></span>
    <span>PAPER EQUITY <b>Rs {equity:,.0f}</b> ({equity_pct:+.2f}%)</span>
  </div>

  <div class="columns">
    <div>
      <h2>Today's verdict · {day["date"]}</h2>
      <div class="verdict-line">
        <div class="score">{score}<small>score out of 100</small></div>
        <div class="stamp {stamp_class}">{decision}</div>
      </div>
      <p>Buy at 50 or more, and only when the trend check passes and the
      daily movement is not wild. Sell at &minus;20 or below, on the
      stop-loss, on the target, or after about 30 trading days. Anything
      in between is a day to sit in cash and do nothing, which is most days.</p>

      <h2>The five checks</h2>
      <table>
        <tr><th>Check</th><th>Verdict</th><th style="text-align:right">Points</th>
        <th>Reason</th></tr>
        {factor_rows}
      </table>

      <h2>Price, last six months</h2>
      {chart_svg(rows)}
    </div>

    <div>
      <h2>Paper portfolio</h2>
      <p class="big-money">Rs {equity:,.2f}</p>
      <p class="note">Started {state["started"]} with Rs {main.START_CASH:,}.
      Now {equity_pct:+.2f}%. Costs and slippage deducted, same as the
      backtest.</p>
      <table class="ledger">
        <tr><td>Cash</td><td class="num">Rs {state["cash"]:,.2f}</td></tr>
        {position_rows}
      </table>

      <h2>Signal ledger</h2>
      <table>
        <tr><th>DATE</th><th style="text-align:right">SCORE</th>
        <th>DECISION</th><th style="text-align:right">EQUITY</th></tr>
        {signals}
      </table>
      <p class="note">One line per trading day, kept in signal_log.csv.
      Run <b>py -3.11 live.py</b> after the close to print the next edition.</p>
    </div>
  </div>

  <footer>
    <span>Data: {"Yahoo Finance, downloaded fresh" if fresh else "included CSV — download failed, treat as old"}</span>
    <span>Set in Georgia &amp; Courier · Printed by live.py</span>
  </footer>
</div></body></html>"""
    DASHBOARD.write_text(html)


def main_live():
    rows, fresh = get_rows()
    rows = main.add_indicators(rows)
    latest = rows[-1]
    now = datetime.now(IST)
    today = now.strftime("%Y-%m-%d")

    # During market hours today's bar is incomplete, so only show a
    # provisional score and do not lock anything into the paper account.
    market_open = (latest["date"] == today and now.weekday() < 5
                   and (now.hour, now.minute) < (15, 30))
    state = load_state()

    if "--reset" in sys.argv and state is not None:
        backup = HERE / f"paper_state_backup_{today}.json"
        STATE_FILE.rename(backup)
        print(f"Old paper account backed up to {backup.name}")
        state = None

    if state is None:
        state = new_state(latest["date"])
        score, factors, decision = decide(state, latest)
        equity = state["cash"]
        append_csv(SIGNAL_LOG, {
            "date": latest["date"], "close": latest["close"], "score": score,
            "decision": decision, "equity": equity,
            "reason": main.explain(factors),
        }, ["date", "close", "score", "decision", "equity", "reason"])
        print(f"Paper account started today with Rs {main.START_CASH:,}.")
    elif market_open:
        score, factors, decision = decide(dict(state), latest)
        equity = state["cash"] + state["shares"] * latest["close"]
        print("Market is still open, so this score is provisional.")
        print("Run again after 3:30 pm IST to lock in today's decision.")
        decision += " (provisional)"
    else:
        new_days = [r for r in rows
                    if r["date"] > state["last_processed"] and r["sma50"]]
        if not new_days:
            score, factors, decision = decide(dict(state), latest)
            equity = state["cash"] + state["shares"] * latest["close"]
            print("No new trading day since the last run. "
                  "Showing the current decision again.")
            # keep the pending order from the last real decision
            decision = {"buy": "BUY tomorrow at the open",
                        "sell": "SELL tomorrow"}.get(state["pending"], decision)
        for day in new_days:
            print(f"Processing {day['date']}...")
            score, factors, decision, equity = process_day(state, day)

    save_state(state)
    write_dashboard(rows, state, latest, score, factors, decision, equity, fresh)

    print(f"\nLatest day: {latest['date']}, close Rs {latest['close']:,.2f}")
    print(f"Score: {score} out of 100  ->  {decision}")
    for name, (s, points, why) in factors.items():
        print(f"  {name:<11} {points:>+3}  {why}")
    print(f"\nPaper equity: Rs {equity:,.2f} "
          f"({equity / main.START_CASH * 100 - 100:+.2f}%), "
          f"cash Rs {state['cash']:,.2f}, shares {state['shares']}")
    print("Dashboard written to dashboard.html - open it in your browser.")


if __name__ == "__main__":
    main_live()
