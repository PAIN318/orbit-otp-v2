# Orbit OTP

## Run locally (from the project root)
Backend:

    python -m venv .venv && source .venv/bin/activate
    pip install -r backend/requirements.txt
    flask --app backend.app run

Frontend (second terminal, Node 18+):

    cd frontend && cp .env.example .env && npm install && npm run dev

Open http://localhost:5173. Mock mode returns OTP 739412 after about 6 seconds.

## Environment (backend)
| Name | Default | Purpose |
|---|---|---|
| MOCK_MODE | true | set `false` to buy real numbers |
| FIVESIM_API_KEY | none | required when live; backend only |
| PANEL_KEY | none | required when live; the site asks for it |
| CORS_ORIGINS | localhost:5173 | your deployed frontend URL, no trailing slash |
| SUPPLIER_TO_INR | none | required when live: INR per unit of your 5SIM currency |
| MARKUP | 1.3 | multiplier on supplier cost |
| PRICE_TTL | 60 | seconds a live price is cached |
| START_BALANCE | 2000 | wallet in INR, applied when the database is first created |
| DB_PATH | panel.db | SQLite file |

## Deploy
- Render: root = repository root; build `pip install -r backend/requirements.txt`;
  start `gunicorn backend.app:app` (enter it in the dashboard).
- Vercel / Netlify / Cloudflare Pages: root `frontend`, build `npm run build`,
  output `dist`, set `VITE_API_BASE_URL` to the Render URL.

## Limits
- One shared wallet, one operator. Add user accounts before selling to others.
- Render's free disk is temporary: SQLite resets on restart. Use a hosted database when live.
- Prices and success rates in `backend/data/countries.json` are made-up placeholders.
- Before going live, check the slugs against https://5sim.net/v1/guest/countries.
  A wrong slug shows that country as sold out.
