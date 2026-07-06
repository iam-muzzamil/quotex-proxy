"""Quotex OTC → Lovable tick proxy.

Uses `pyquotex` (https://github.com/cleitonleonel/pyquotex) — the
community-maintained reverse-engineered Quotex client that handles login,
Socket.IO framing, and tick subscriptions for you. Rolling those by hand
against Quotex's private WS is a moving target and breaks constantly.

Env (set in Replit → Tools → Secrets):
    QX_EMAIL          your Quotex login
    QX_PASSWORD       your Quotex password
    LOVABLE_TICK_URL  https://<your-app>/api/public/tick

Every incoming tick is POSTed to LOVABLE_TICK_URL as:
    {"asset": "EURUSD-OTC", "price": 1.12345, "timestamp": 1699999999.12}
Ticks are batched to ~5/sec per asset to keep the HTTP overhead low.
"""
from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import httpx

try:
    from pyquotex.stable_api import Quotex  # type: ignore
except ImportError as exc:  # pragma: no cover
    raise SystemExit(
        "Missing dependency `pyquotex`. Run: pip install -r requirements.txt"
    ) from exc


ASSETS = [
    "EURUSD_otc", "GBPUSD_otc", "USDJPY_otc",
    "AUDUSD_otc", "EURGBP_otc", "USDCAD_otc",
]
# The dashboard uses hyphenated names. Map when forwarding.
_ASSET_OUT = {a: a.replace("_otc", "-OTC") for a in ASSETS}

QX_EMAIL = os.environ["QX_EMAIL"]
QX_PASSWORD = os.environ["QX_PASSWORD"]
LOVABLE_TICK_URL = os.environ["LOVABLE_TICK_URL"]
POST_INTERVAL = float(os.environ.get("POST_INTERVAL_SEC", "0.2"))

# asset -> latest (price, timestamp)
_latest: dict[str, tuple[float, float]] = {}
_lock = asyncio.Lock()


async def _forward_loop(client: httpx.AsyncClient) -> None:
    while True:
        await asyncio.sleep(POST_INTERVAL)
        async with _lock:
            if not _latest:
                continue
            batch = [
                {"asset": _ASSET_OUT[a], "price": p, "timestamp": ts}
                for a, (p, ts) in _latest.items()
            ]
            _latest.clear()
        try:
            r = await client.post(LOVABLE_TICK_URL, json={"ticks": batch}, timeout=5)
            if r.status_code >= 300:
                print(f"[forward] {r.status_code} {r.text[:120]}")
            else:
                print(f"[forward] ok x{len(batch)}")
        except Exception as e:
            print(f"[forward] http error: {e}")


async def _subscribe_and_stream(qx: "Quotex") -> None:
    # Subscribe to realtime price stream for every asset.
    for asset in ASSETS:
        try:
            qx.start_candles_stream(asset, 60)
            print(f"[qx] subscribed {asset}")
        except Exception as e:
            print(f"[qx] subscribe {asset} failed: {e}")

    while True:
        await asyncio.sleep(0.05)
        try:
            realtime = qx.get_realtime_price(None)  # returns dict[asset] = [ {price, time}, ... ]
        except TypeError:
            # some versions require no arg
            realtime = qx.get_realtime_price()  # type: ignore[call-arg]
        except Exception:
            realtime = {}
        if not realtime:
            continue
        async with _lock:
            for asset, series in realtime.items():
                if asset not in ASSETS or not series:
                    continue
                last = series[-1]
                price = float(last.get("price") or last.get("close") or 0)
                ts = float(last.get("time") or time.time())
                if price > 0:
                    _latest[asset] = (price, ts)


async def _run_once() -> None:
    qx = Quotex(email=QX_EMAIL, password=QX_PASSWORD, lang="en")
    print("[qx] connecting…")
    ok, reason = await qx.connect()
    if not ok:
        raise RuntimeError(f"login failed: {reason}")
    print("[qx] connected, balance:", await qx.get_balance())

    async with httpx.AsyncClient() as client:
        forwarder = asyncio.create_task(_forward_loop(client))
        try:
            await _subscribe_and_stream(qx)
        finally:
            forwarder.cancel()
            try:
                qx.close()
            except Exception:
                pass


async def main() -> None:
    while True:
        try:
            await _run_once()
        except Exception as e:
            print(f"[main] loop error: {e}")
        print("[main] reconnecting in 5s…")
        await asyncio.sleep(5)


if __name__ == "__main__":
    asyncio.run(main())
