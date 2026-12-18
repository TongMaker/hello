# Trending Stocks Dashboard

Live page: https://huggingface.co/spaces/Tongmaker/trending-stocks-dashboard

A scheduled GitHub Action (`.github/workflows/update.yml`) runs `fetch_data.py`, which
1. gets the top trending US tickers from Yahoo Finance (falls back to a default watchlist),
2. pulls daily prices from Twelve Data (free API key),
3. renders a fresh, self-contained `index.html` (data baked in) from `templates/dashboard.html` via `render.py`,
   and uploads it together with `data.json` to the Hugging Face Space in a single commit.

To render locally: `python render.py data.json index.html`.

## Required repository secrets
- `TWELVEDATA_API_KEY` – free key from https://twelvedata.com
- `HF_TOKEN` – Hugging Face token with write access to the Space

Free-tier budget: ~12 calls per run, 8 calls/minute, 800/day. Not financial advice.
