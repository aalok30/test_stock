# NSE bullish momentum scanner

Independent cash-market scanner for NSE stocks. It looks for bullish 15-minute momentum with EMA 9 and EMA 20, then confirms the trend on the 1-hour chart.

This project is separate from the NIFTY F&O bot. It does not place orders.

## What it checks

On each completed 15-minute candle:

- The candle is green.
- Body strength is at least 65% of the candle range.
- Upper wick is below 15% of the range.
- Volume is at least 1.5 times the previous 20-candle average.
- Close breaks the highest high of the previous 20 candles.
- 15-minute EMA 9 is above EMA 20, and the close is above both.
- 1-hour EMA 9 is above EMA 20, and the 1-hour close is above EMA 20.

A setup is scored out of 100. 75 or higher is Strong Bullish. 85 or higher is Very Strong Bullish.

Risk levels use the completed candle close as entry. The stop is the lower of the candle low and the 15-minute EMA 20. Target 1 is 1.5R. Target 2 is 2.5R.

## Data

Candles come from Yahoo Finance (`SYMBOL.NS`). No API key is required. The first universe is the Nifty 50 list in `data/nifty50.csv`.

Yahoo adds a flat 15:30 print after the cash session. The scanner drops that bar and uses only completed candles.

## Run locally

```bash
uv sync
uv run scanner ema RELIANCE
uv run scanner scan --limit 5
uv run scanner scan --output web/latest.json
```

## Market-hours scan on GitHub

The website can stay on Vercel. The scan itself runs in this public GitHub repository with GitHub Actions, so a home computer does not need to stay on.

`.github/workflows/scanner.yml` is scheduled every 30 minutes on weekdays from 08:37 to 15:07 IST, so a delayed or dropped GitHub schedule is picked up by the next one. Only one job runs at a time. It waits for the first completed candle at 09:30 IST, scans after every 15-minute candle, and finishes with the 15:30 close. A job that reaches its five-hour cap before the close starts a new job. Merging a change to the scanner code or workflow during market hours also starts a job.

To start a scan by hand, open the Bullish scanner workflow in GitHub Actions and choose Run workflow.

Each scan fetches candles in parallel and reuses candles already fetched for the same stock. During the session, a stock whose newest 15-minute candle lags the market is skipped. If more than a quarter of the stocks return no data, the previous result stays on the site.

Scheduled workflows run only from the default branch. In a public repository, GitHub turns the schedule off after 60 days with no repository activity.

## Website on Vercel

After each scan, GitHub Actions writes `web/latest.json` and commits that file to `main`. The Vercel site serves the `web` folder and reads `latest.json`, so an open page picks up the new result within about 30 seconds of the next deployment.

1. Open [https://vercel.com/new](https://vercel.com/new) and sign in with GitHub.
2. Import `aalok30/test_stock`.
3. Leave the root directory as the repository root. `vercel.json` serves the `web` folder and skips a Python build.
4. Deploy. The public page is the `*.vercel.app` URL Vercel gives you.

The site shows the last scan time, whether the market is open now, a warning when the scan is stale during market hours, and any setup with score, entry, stop, targets, and risk-reward. Each card also draws the recent 15-minute candles, EMA 9, EMA 20, the prior 20-candle high, and the entry, stop, and targets. A second section lists Nifty 200 stocks that pulled back on the upside, held EMA 20, and then broke out on the 1-hour or 15-minute chart. A third section scans NSE cash equities for a different pattern: a burst of buying, a controlled pullback that tags the 15-minute EMA 9, and renewed buying volume near that average. Price sitting near the 9 EMA is not enough. Each of those cards shows the score, the reasons, entry, stop, targets, and risk-reward. If none qualify, the page says that no valid 9 EMA pullback setup is available. Each suggestion also embeds a TradingView chart on the page, with EMA 9, EMA 20, and volume. TradingView does not allow NSE symbols in that widget, and its BSE charts are end-of-day, so the widget uses the BSE daily chart. The scanner chart on the same card keeps the NSE 15-minute or 1-hour candles and the setup levels.
