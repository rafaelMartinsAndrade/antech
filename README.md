# antech-resale-analyzer

Python CLI app for finding small-capital tech resale opportunities on Mercado Livre Brazil.

## What this project does

The analyzer searches Mercado Livre terms focused on cheap, repairable electronics, stores raw and normalized data in SQLite, estimates resale margin, classifies repair difficulty, and exports grouped JSON recommendations:

- `compraria`
- `negociaria`
- `evitaria`

It is tuned for a small bankroll, around `R$500-700`, so the ranking prefers:

- higher ROI
- lower capital lock
- easier repairs
- faster liquidity

## Important API note

Mercado Livre public listing search often returns `403 forbidden`. Because of that, this project uses authenticated catalog fallback where possible. Coverage for broken or used items is still limited by what the official API exposes, so some terms may return zero results even when listings exist on the website.

## Requirements

- Python `3.11+`
- Docker, optional
- Mercado Livre OAuth credentials and tokens in `.env`

## Project structure

```text
main.py
config.py
analyzer.py
database.py
providers/
data/
outputs/
```

## Environment setup

Create `.env` from `.env.example` and fill:

- `MELI_APP_ID`
- `MELI_CLIENT_SECRET`
- `MELI_REDIRECT_URI`
- `MELI_ACCESS_TOKEN`
- `MELI_REFRESH_TOKEN`

Optional runtime tuning:

- `APP_RESULTS_PER_TERM`
- `APP_INITIAL_BANKROLL`
- `APP_PREFERRED_MAX_PURCHASE_PRICE`
- `APP_PREFERRED_MAX_TOTAL_INVESTMENT`
- `APP_ABSOLUTE_MAX_PURCHASE_PRICE`
- `APP_PREFERRED_MIN_ROI_PERCENT`
- `APP_PREFERRED_MIN_NET_PROFIT`

## Local run

Install dependencies:

```bash
pip install -r requirements.txt
```

Run:

```bash
python main.py
```

## Docker run

Build image:

```bash
docker build -t antech-resale-analyzer .
```

Run one-shot container:

```bash
docker run --rm --env-file .env -v ${PWD}/data:/app/data -v ${PWD}/outputs:/app/outputs antech-resale-analyzer
```

Run with Docker Compose:

```bash
docker compose up --build
```

Or one-shot compose run:

```bash
docker compose run --rm app
```

## Outputs

- SQLite DB: `data/opportunities.db`
- JSON exports: `outputs/opportunities_YYYYMMDD_HHMMSS.json`

The JSON contains:

- `generated_at`
- `provider`
- `budget_profile`
- `summary`
- `results.compraria`
- `results.negociaria`
- `results.evitaria`

## Operational notes

- Runtime can be slow because the term list is large and the provider may perform multiple API calls per term.
- Some search terms legitimately return zero results.
- The app is batch-only, it is not a web service.

## Git and GitHub commands

Initialize local Git:

```bash
git init
git branch -M main
git add .
git commit -m "Initial commit"
```

Authenticate GitHub CLI:

```bash
gh auth login
```

Create and publish private repo:

```bash
gh repo create antech-resale-analyzer --private --source . --remote origin --push
```
