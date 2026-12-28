# Buy the calm pullback — design on one page

Reliance Industries (RELIANCE), NSE India · daily data · Rs 1,00,000 pretend capital · long only

**Idea.** Most of my bad paper trades came from buying a stock that was already falling, or chasing one at its high. So this system only buys when five checks mostly agree, sizes the trade so a stop-loss costs about 1% of capital, and otherwise sits in cash. A smaller system I fully understand beats a bigger one I cannot explain.

| Factor (weight) | Scores +1 when | Why I chose it |
|---|---|---|
| Trend (30) | Close and 20-day average above the 50-day average | Buying against the trend was my most common mistake |
| Momentum (25) | RSI(14) between 50 and 70 | Strong but not stretched; above 78 I am probably late |
| Volume (15) | Up day on volume above 1.2x the 20-day average | A rise nobody is buying is not a rise I trust |
| Volatility (15) | ATR(14) is 0.8–2.0% of price | Too wild and the stop is noise; too quiet and costs win |
| Calm pullback (15) — my own | Price 1.5–6% below the 20-day high, still above the 50-day average | A small dip in an uptrend, not the top price and not a falling knife |

Each factor scores -1, 0 or +1; points are score x weight, giving a total out of 100 with a written reason. **Buy** next morning if the score is 50+ and the trend check passes and volatility is not wild. **Sell** on a 5% stop-loss, a 10% target, a score of -20 or below, or after 30 trading days. **Size:** risk 1% of capital per trade, never more than 40% invested. **Targets and limits:** aim +1% a month (too high, see report); pause new trades at -3% in a month; stop completely at 10% drawdown; wait 5 days after a stop-loss and 10 days after three losses in a row.

## What the backtest showed

Development (Jan 2023–Jun 2025, rules set here): **Rs 3,880 (+3.88%)**, 14 trades, 57% win rate, max drawdown 4.55%. Unseen test (Jul 2025–Dec 2026): **Rs -2,912 (-2.91%)**, 6 trades, 17% win rate, max drawdown 3.55%, while the stock itself fell 17.4%. All figures are after Indian delivery costs and slippage. Switching one factor off at a time showed trend and momentum helped; volume, volatility and my pullback factor did not add profit in the development period. I reported that instead of retuning until the past looked perfect.

## What I left out, and why

**News and sentiment:** no reliable free history, and a big look-ahead risk. **Fundamentals:** quarterly and slow; they do not time a 30-day trade. **Intraday, options, shorting, leverage:** higher costs and risk than I can justify while learning. **Machine learning:** 20 trades is far too little data, and I could not explain its decisions in the final round. **More stocks:** the challenge asks for one product, and one stock keeps every trade checkable by hand.

## Limits

One stock and only 20 trades, so every statistic has wide error bars. Prices are adjusted for the 2024 bonus issue, so share quantities are simulated, not historical. Brokerage is assumed zero. A stop-loss does not protect against an overnight gap — my worst trade lost Rs 1,676 against a planned Rs 1,000 maximum. Holding cash most of the time protects capital but badly trails buy-and-hold when the stock rises. Past performance here proves nothing about the future; the test period already shows that.

## AI log

**Used AI for:** turning my five checks into exact rules, writing the first version of *main.py*, and structuring these documents. **What it got wrong:** the first version labelled a gap-down stop-loss exit as a score exit, so the 5-day cooldown never applied, and it measured the monthly loss limit from the wrong day. I found both by checking the worst trade against the price file by hand, and fixed them. **What I rejected:** adding news sentiment and an ML model (no trustworthy data, nothing I could explain live), and retuning weights after seeing the factor check. I ran every version myself and checked the trade list against the CSV before trusting any number in this submission.
