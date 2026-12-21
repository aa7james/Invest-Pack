#!/usr/bin/env python3
"""
register_holdcos.py (Invest-Pack) — build the Bloomberg-driven Hold Cos charts
that are a clean function of a few Bloomberg price series:

  * Melco              — Melco Resorts (MLCO US) and Melco Int'l (200 HK) prices,
                         plus the MLCO / Melco-Int'l ratio.
  * Heineken Discount  — Heineken Holding (HEIO NA) discount to Heineken NV
                         (HEIA NA), i.e. (HEIO/HEIA − 1) × 100.

Run it ON THE BLOOMBERG PC (next to the watcher .env, which holds the SECRET
key — instruments can only be written with that key). No Bloomberg needed here;
the backfill pulls the prices next. Idempotent: re-running only adds what's
missing. It also removes the old pasted-screenshot Melco / Heineken panels, which
these live charts replace.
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
log = logging.getLogger("register_holdcos")

CATEGORY = "Hold Cos"
FIELD = "PX_LAST"

# instrument name -> (ticker, legend colour)
INSTR = {
    "Melco Resorts (MLCO)":  ("MLCO US Equity", "#4f8cff"),
    "Melco Int'l (200 HK)":  ("200 HK Equity",  "#e0a13a"),
    "Heineken Holding (HEIO)": ("HEIO NA Equity", "#4f8cff"),
    "Heineken NV (HEIA)":      ("HEIA NA Equity", "#35c78a"),
}

# Old pasted-image panels these live charts replace (deleted on run).
RETIRE_IMAGE_TITLES = {"Melco", "Heineken Discount Tracker"}


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL and SUPABASE_KEY must be set in .env"); sys.exit(1)
    sb = create_client(SUPABASE_URL, SUPABASE_KEY).schema("pack")

    # ---- 1. instruments -------------------------------------------------
    tickers = [t for (t, _) in INSTR.values()]
    existing = (sb.table("instruments").select("id, bloomberg_ticker, bloomberg_field")
                .in_("bloomberg_ticker", tickers).execute()).data or []
    have = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in existing}

    new_rows = []
    for name, (ticker, _) in INSTR.items():
        if (ticker, FIELD) in have:
            continue
        new_rows.append({
            "category": CATEGORY, "bloomberg_ticker": ticker, "bloomberg_field": FIELD,
            "currency": None, "is_active": True, "source": "bloomberg",
            "name": name, "display_label": name, "unit": "",
        })
    if new_rows:
        log.info("Registering %s new instrument(s):", len(new_rows))
        for r in new_rows:
            log.info("   %-16s %s", r["bloomberg_ticker"], r["name"])
        sb.table("instruments").insert(new_rows).execute()
    else:
        log.info("All Hold Cos price instruments already registered.")

    rows = (sb.table("instruments").select("id, bloomberg_ticker")
            .in_("bloomberg_ticker", tickers).eq("bloomberg_field", FIELD).execute()).data or []
    tid = {r["bloomberg_ticker"]: r["id"] for r in rows}
    # make sure they're active for the daily feed
    sb.table("instruments").update({"is_active": True}) \
        .in_("id", list(tid.values())).eq("is_active", False).execute()

    def iid(name):
        return tid[INSTR[name][0]]

    # ---- 2. charts ------------------------------------------------------
    existing_titles = {c["title"] for c in
                       (sb.table("charts").select("title").eq("category", CATEGORY).execute()).data or []}

    def make_chart(order, title, chart_type, time_range, colors, series):
        if title in existing_titles:
            log.info("Chart exists, skipping: %s", title)
            return
        chart = (sb.table("charts").insert({
            "title": title, "chart_type": chart_type, "time_range": time_range,
            "category": CATEGORY, "in_pack": True, "pack_order": order, "colors": colors,
        }).execute()).data[0]
        rows_ = [{"chart_id": chart["id"], "instrument_id": i, "role": role, "sort_order": k}
                 for k, (i, role) in enumerate(series)]
        sb.table("chart_series").insert(rows_).execute()
        log.info("Created chart '%s' (id %s) with %s series.", title, chart["id"], len(rows_))

    make_chart(23, "Melco — Price", "value", "5Y",
               {"Melco Resorts (MLCO)": "#4f8cff", "Melco Int'l (200 HK)": "#e0a13a"},
               [(iid("Melco Resorts (MLCO)"), None), (iid("Melco Int'l (200 HK)"), None)])

    make_chart(24, "Melco — MLCO / Melco Int'l ratio", "ratio", "5Y",
               {"Melco Resorts (MLCO) / Melco Int'l (200 HK)": "#35c78a"},
               [(iid("Melco Resorts (MLCO)"), "spread_a"), (iid("Melco Int'l (200 HK)"), "spread_b")])

    make_chart(25, "Heineken Discount Tracker", "discount", "ALL",
               {"Discount %": "#4f8cff"},
               [(iid("Heineken Holding (HEIO)"), "spread_a"), (iid("Heineken NV (HEIA)"), "spread_b")])

    # ---- 3. retire the old pasted-image panels --------------------------
    old = (sb.table("charts").select("id, title").eq("category", CATEGORY)
           .in_("title", list(RETIRE_IMAGE_TITLES)).eq("chart_type", "image").execute()).data or []
    for c in old:
        sb.table("chart_series").delete().eq("chart_id", c["id"]).execute()
        sb.table("charts").delete().eq("id", c["id"]).execute()
        log.info("Removed old image panel '%s' (id %s) — replaced by the live chart.", c["title"], c["id"])

    log.info("Done. Run the backfill next, then hard-reload the dashboard.")


if __name__ == "__main__":
    main()
