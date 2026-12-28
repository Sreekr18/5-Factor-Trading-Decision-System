# Buy the Calm Pullback — Project Proposal

THE DAILY SIGNAL  ·  PROJECT PROPOSAL

Buy the Calm Pullback

A five-factor trading decision system for Reliance Industries (NSE)

Daily data  ·  Rs 1,00,000 simulated capital  ·  Long only  ·  No real-money orders

1. ABSTRACT

Most beginner trading losses come from two habits: buying a stock that is already falling, and chasing a stock at its high. This project proposes a small, explainable decision system that checks five factors every evening — trend, momentum, volume, volatility, and an original “calm pullback” factor — and then decides to buy, sell, or stay out. A trade is taken only when the combined score is strong, the position is sized so that a stop-loss costs about 1% of capital, and every decision carries a written reason. The system is backtested on four years of daily Reliance data with Indian trading costs deducted, keeping the last eighteen months unseen until the final test. The same rules also run as a live paper-trading project, so each new day produces a fresh decision without risking real money.

2. PROBLEM STATEMENT

A new trader usually decides from one signal — a tip, a green candle, or a feeling — and has no fixed rule for how much to risk or when to exit. The result is inconsistent entries, oversized positions, and losses that are explained only after they happen. This project asks a narrower question: can five simple, pre-declared checks, combined into one score with strict risk limits, produce decisions that are consistent, checkable by hand, and honest about when to do nothing?

3. OBJECTIVES

Build a decision engine that weighs five chosen factors and outputs buy, sell, or stay out, with the reason for each factor.

Define entry, exit, position-size, profit-target, and maximum-loss rules before testing, and not change them after seeing the test period.

Backtest on at least two years of daily data including trading costs, with a separate unseen test period.

Check whether each factor actually helped by switching it off one at a time.

Run the same system live as paper trading, with a daily signal and a dashboard a non-trader can read.

4. SCOPE

Product and market: Reliance Industries (RELIANCE) on the NSE, India. One stock only, so every trade can be verified against the price file by hand. Daily candles only; no intraday trading, options, futures, shorting, or leverage.

Capital: Rs 1,00,000 of simulated money. This is a learning and testing project; no real orders are placed at any stage.

Left out on purpose: news and sentiment (no reliable free history, high look-ahead risk), fundamentals (quarterly and slow; they do not time a 30-day trade), and machine learning (about 20 trades is far too little data, and its decisions could not be explained live).

5. THE FIVE FACTORS

| Factor (weight) | Scores +1 when | Why it was chosen |
| --- | --- | --- |
| Trend (30) | Close and 20-day average above the 50-day average | Buying against the trend was the most common mistake |
| Momentum (25) | RSI(14) between 50 and 70 | Strong but not stretched; above 78 the move is probably late |
| Volume (15) | Up day on volume above 1.2x the 20-day average | A rise nobody is buying is not a rise to trust |
| Volatility (15) | ATR(14) is 0.8–2.0% of price | Too wild and the stop is noise; too quiet and costs win |
| Calm pullback (15) — original | Price 1.5–6% below the 20-day high, still above the 50-day average | A small dip in an uptrend — not the top price, not a falling knife |

Each factor scores -1, 0, or +1. Points are score x weight, giving a total between -100 and +100, always printed with a plain-language reason for every factor.

6. DECISION AND RISK RULES

Buy at the next morning’s open if the score is 50 or more, the trend check passes, and volatility is not wild.

Sell on a 5% stop-loss, a 10% target, a score of -20 or below, or after 30 trading days — whichever comes first.

Position size risks about 1% of capital per trade, and never more than 40% of capital is invested at once.

Profit target: +1% per month. Pause new trades after -3% in a month; stop completely at 10% drawdown.

Cooldowns: wait 5 trading days after a stop-loss, and 10 days after three losses in a row.

Indian delivery costs (STT, stamp duty, DP charge) and 0.05% slippage per side are deducted from every trade; brokerage is assumed zero and stated as a limit.

7. IMPLEMENTATION

The system is written in Python using only the standard library, so there is nothing to install. main.py contains the indicators, the five-factor scoring, the backtest, and the cost model, and writes every trade, monthly profit, and equity curve to a results folder. live.py downloads fresh Reliance data after market close, scores the same five factors, updates a paper portfolio, logs each signal, and regenerates a finance-newspaper style dashboard (“The Daily Signal”) showing the score, the five checks, the price chart, and the paper money. All settings — weights, buy/sell scores, stop-loss, target, risk per trade — sit at the top of the file, so one number can be changed and the whole test rerun.

8. BACKTEST METHOD AND RESULTS

Daily adjusted Yahoo Finance data from 3 October 2022 to 24 December 2026 (1,042 rows). Prices are adjusted for the October 2024 bonus issue so the series has no fake 50% crash; the first three months are warm-up only, so the 50-day average exists when trading starts. Rules were set on the development period and then frozen for the unseen test.

| Period | Profit after costs | Trades | Win rate | Max drawdown | Buy & hold |
| --- | --- | --- | --- | --- | --- |
| Development Jan 2023 – Jun 2025 | Rs 3,880 (+3.88%) | 14 | 57% | 4.55% | +28.40% |
| Unseen test Jul 2025 – Dec 2026 | Rs -2,912 (-2.91%) | 6 | 17% | 3.55% | -17.41% |

The honest reading: the system made a small profit while rules were being set, and lost a small amount on data it had never seen, while the stock itself fell 17.4%. It stayed in cash most of the time, which protected capital in the fall but badly trailed buy-and-hold in the rise. The +1% monthly target was hit in only 5 of 48 months, so the target was too high. Switching one factor off at a time showed trend and momentum helped; volume, volatility, and the calm-pullback factor did not add profit in the development period. That is reported as found — the weights were not retuned after seeing the test.

9. LIVE PAPER-TRADING EXTENSION

The same rules now run on new data each trading day after market close. The paper account started on 24 December 2026 at Rs 1,00,000 in cash, with a score of -25 and a stay-out decision. Each run prints buy tomorrow, sell, hold, or stay out, updates the paper portfolio, and refreshes the dashboard. Running it twice in one day is safe, and skipped days are caught up one by one. This turns a one-time backtest into an ongoing, checkable record — still simulated, still no real money.

10. LIMITATIONS

One stock and only 20 trades in four years, so every statistic has wide error bars.

A stop-loss does not protect against an overnight gap; the worst trade lost Rs 1,676 against a planned maximum of about Rs 1,000.

Adjusted prices mean share quantities are simulated, not historical; brokerage is assumed zero.

Holding cash most of the time is safe but gives up most of a strong rise.

Past performance proves nothing about the future — the unseen test period already shows that.

11. EXPECTED OUTCOME AND FUTURE WORK

The expected outcome is not a profit guarantee; it is a working, explainable decision system with an honest test record and a live paper-trading log. Future work, in order: collect more live paper trades before changing any rule; test the same rules on a second stock without retuning; add a simple weekly review of every decision against what the price did next; and only then consider whether the three factors that did not help should be removed or replaced.

12. CONCLUSION

“Buy the calm pullback” is deliberately small: five checks, one score, fixed risk, and the discipline to stay out. Its backtest is mixed and is presented that way, because a smaller system that is fully understood and honestly tested is worth more than a bigger one tuned until the past looks perfect.

AI disclosure: AI tools were used to turn the five checks into exact rules, write the first version of the code, and structure these documents. Two errors were found by checking trades against the price file by hand — a gap-down stop-loss exit mislabelled as a score exit, and the monthly loss limit measured from the wrong day — and fixed. News sentiment, an ML model, and retuning weights after the factor check were considered and rejected. Every version was run and checked by the author before any number was trusted.
