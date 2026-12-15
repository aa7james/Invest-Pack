#!/usr/bin/env python3
"""
register_bank_estimates.py (Invest-Pack) — one-off: register the extra Bloomberg
fields the SA Banks valuation bubble needs, so the daily watcher starts pulling
them and the bubble (ROE vs forward EPS growth, size = P/B) auto-updates.

Adds, for each bank, any of these that are missing in pack.instruments:
  RETURN_COM_EQY  (ROE),  PX_TO_BOOK_RATIO (P/B),
  EEPS_CURR_YR,  BEST_EPS_NXT_YR   ->  g = next/curr - 1.

Idempotent: only inserts rows that don't already exist. Run it ON THE BLOOMBERG
PC (next to the watcher .env, which holds the SECRET key). No Bloomberg needed
for this step — it only writes the instrument definitions; category_backfill.py
then pulls their history.
"""
from __future__ import annotations

import logging
import os
import sys

from dotenv import load_dotenv
from supabase import create_client

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)-7s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger("register_bank_estimates")

BANKS = {
    "ABG SJ Equity": "Absa",
    "CPI SJ Equity": "Capitec",
    "FSR SJ Equity": "FirstRand",
    "INL SJ Equity": "Investec",
    "NED SJ Equity": "Nedbank",
    "SBK SJ Equity": "Standard Bank",
}
# field -> (friendly label, unit)
FIELDS = {
    "RETURN_COM_EQY": ("ROE", "%"),
    "PX_TO_BOOK_RATIO": ("P/B", "x"),
    "EEPS_CURR_YR": ("EPS curr yr", "ZAR"),
    "BEST_EPS_NXT_YR": ("EPS next yr", "ZAR"),
}
# Every bank needs all four fields; whatever already exists is skipped below.
WANT = [(tk, f) for tk in BANKS for f in FIELDS]


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL and SUPABASE_KEY must be set in .env"); sys.exit(1)
    sb = create_client(SUPABASE_URL, SUPABASE_KEY).schema("pack")

    tickers = list(BANKS)
    existing = (sb.table("instruments")
                .select("bloomberg_ticker, bloomberg_field")
                .in_("bloomberg_ticker", tickers).execute()).data or []
    have = {(r["bloomberg_ticker"], r["bloomberg_field"]) for r in existing}

    rows = []
    for tk, f in WANT:
        if (tk, f) in have:
            continue
        label, unit = FIELDS[f]
        rows.append({
            "category": "SA Banks",
            "bloomberg_ticker": tk,
            "bloomberg_field": f,
            "currency": None,
            "is_active": True,
            "source": "bloomberg",
            "name": f"{BANKS[tk]} {label}",
            "display_label": f"{BANKS[tk]} {label}",
            "unit": unit,
        })

    if not rows:
        log.info("Nothing to do — all four fields already registered for every bank.")
        return

    log.info("Inserting %s new instrument(s):", len(rows))
    for r in rows:
        log.info("   %-16s %s", r["bloomberg_ticker"], r["bloomberg_field"])
    resp = sb.table("instruments").insert(rows).execute()
    log.info("=== registered %s instrument(s) ===", len(resp.data or rows))


if __name__ == "__main__":
    main()
