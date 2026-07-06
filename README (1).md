# Quotex OTC Tick Proxy

Streams live 1-minute OTC ticks from Quotex → your Lovable app's
`/api/public/tick` endpoint. Runs anywhere with Python 3.11+ that stays
awake (Replit, Railway, Fly.io, a VPS…). Lovable's serverless routes
cannot hold a WebSocket open, which is why this companion exists.

Uses **[pyquotex](https://github.com/cleitonleonel/pyquotex)** — the
community-maintained reverse-engineered Quotex client. Do NOT try to
hand-roll the Socket.IO framing; Quotex changes it silently.

## One-click on Replit

1. Push the `/services/quotex-proxy` folder to your own GitHub repo.
2. Open `https://replit.com/github/<your-user>/<your-repo>`.
3. In **Tools → Secrets**, add:
   | Key                | Value                                                        |
   | ------------------ | ------------------------------------------------------------ |
   | `QX_EMAIL`         | your Quotex login email                                      |
   | `QX_PASSWORD`      | your Quotex password                                         |
   | `LOVABLE_TICK_URL` | copy from the app's **Settings → Tick Endpoint** field       |
4. Click **Run**. First boot installs deps (~60s). Ticks then flow live.
5. Keep the tab open, or enable **Always-On** so Replit doesn't sleep the
   process. The dashboard's LIVE/OFFLINE indicator confirms the feed.

## Local run

```bash
pip install -r requirements.txt
export QX_EMAIL="…" QX_PASSWORD="…" LOVABLE_TICK_URL="https://<your-app>/api/public/tick"
python proxy.py
```

## Assets

Subscribes to the 6 OTC pairs the dashboard tracks:
EURUSD-OTC, GBPUSD-OTC, USDJPY-OTC, AUDUSD-OTC, EURGBP-OTC, USDCAD-OTC.

## Troubleshooting

- **`login failed: 2FA required`** — disable 2FA on the Quotex account
  (broker does not expose a 2FA API), or use a dedicated sub-account.
- **`login failed: cloudflare`** — Replit's Cloudflare fingerprint got
  blocked. Restart the repl; if it persists, run from Railway/Fly/VPS.
- **No ticks in the dashboard** — verify `LOVABLE_TICK_URL` is exactly
  what Settings → Tick Endpoint shows, including `https://` and the
  `/api/public/tick` suffix. Watch the Replit console — every batch is
  logged as `[forward] ok xN`.
