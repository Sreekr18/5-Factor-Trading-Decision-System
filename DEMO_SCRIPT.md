# Short demo — what I show and say (about 2 minutes)

**Before recording:** open a terminal in this folder and keep `results/trades_test.csv` ready to open. Nothing needs to be installed.

## 1. The idea (20 seconds)

> "My system trades one stock, Reliance on the NSE, with one lakh of pretend money. Every evening it checks five things — trend, momentum, volume, volatility, and my own factor, which I call the calm pullback. Each check scores minus one, zero or plus one, and the weights add up to a score out of 100. Fifty or more means buy tomorrow morning. A weak score, a 5 percent stop-loss, a 10 percent target, or 30 days means sell."

## 2. Run it (40 seconds)

Run `py -3.11 main.py` and point at three things on screen:

> "The first period, 2023 to mid-2025, is where I set the rules. It made about Rs 3,880 with a largest drawdown of 4.6 percent. The second period was kept aside and only run at the end. It lost about Rs 2,912 — but buy-and-hold lost 17 percent in that same period, and my largest drawdown was 3.6 percent, because the system mostly stayed in cash. Costs are already deducted in both numbers."

Then point at the factor check:

> "This part switches one factor off at a time. Trend and momentum clearly helped. Volume, volatility and my pullback factor did not add profit in the first period, and I have reported that as it came out instead of retuning everything to look good."

## 3. One decision, explained (30 seconds)

Scroll to the latest day at the bottom of the output:

> "This is the decision engine explaining itself. On 24 December 2026 the score was minus 25, so the decision is stay out. Momentum is weak, RSI is 30, and the price is 12 percent below its 20-day high, which my pullback factor reads as a falling knife, not a calm dip. Every trade in the results folder has this same explanation stored with it."

## 4. A small live change (20 seconds)

Open `main.py`, change `BUY_SCORE = 50` to `BUY_SCORE = 40`, save, and run it again:

> "All the settings are at the top of one file. If I lower the buy score to 40, the system buys more easily — development profit goes up a little, to about Rs 4,422. I kept 50 because I did not want to tune the number just to make the past look better."

Change it back to 50 before finishing.
