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
    # NPN / PRX share price (ZAR cents, JSE) — drives the discount tracker.
    "Naspers (NPN)": ("NPN SJ Equity", "#4f8cff"),
    "Prosus (PRX)":  ("PRX SJ Equity", "#35c78a"),
}

# Hand-entered NAV-per-share series (no Bloomberg ticker -> editable in the
# dashboard). The discount tracker is (1 - price / NAV) x 100, so the NAV must be
# entered in the SAME units the price shows (JSE cents).
NAV_INSTR = {"Naspers NAV": "#4f8cff", "Prosus NAV": "#35c78a"}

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

    # ---- 1b. manual NAV instruments (hand-entered, no ticker) ------------
    nav_have = {r["name"]: r["id"] for r in
                (sb.table("instruments").select("id, name").in_("name", list(NAV_INSTR)).execute()).data or []}
    nav_id = {}
    for name in NAV_INSTR:
        if name in nav_have:
            nav_id[name] = nav_have[name]
            continue
        made = (sb.table("instruments").insert({
            "category": CATEGORY, "bloomberg_ticker": None, "bloomberg_field": "MANUAL",
            "currency": None, "is_active": False, "source": "manual",
            "name": name, "display_label": name, "unit": "ZAc",
        }).execute()).data[0]
        nav_id[name] = made["id"]
        log.info("Registered manual NAV instrument '%s' (id %s).", name, made["id"])

    # ---- 2. retire old panels FIRST ------------------------------------
    # Delete the stale json_line tracker and the old pasted-image panels before
    # building the new charts. The new nav_discount chart shares the json_line's
    # title, so it must be gone before we index existing charts by title.
    for c in ((sb.table("charts").select("id").eq("category", CATEGORY)
               .eq("chart_type", "json_line").execute()).data or []):
        sb.table("chart_series").delete().eq("chart_id", c["id"]).execute()
        sb.table("charts").delete().eq("id", c["id"]).execute()
        log.info("Removed stale json_line tracker (id %s) — replaced by the live price/NAV chart.", c["id"])
    for c in ((sb.table("charts").select("id, title").eq("category", CATEGORY)
               .in_("title", list(RETIRE_IMAGE_TITLES)).eq("chart_type", "image").execute()).data or []):
        sb.table("chart_series").delete().eq("chart_id", c["id"]).execute()
        sb.table("charts").delete().eq("id", c["id"]).execute()
        log.info("Removed old image panel '%s' (id %s) — replaced by the live chart.", c["title"], c["id"])

    # ---- 3. charts ------------------------------------------------------
    existing_charts = {c["title"]: c["id"] for c in
                       (sb.table("charts").select("id, title").eq("category", CATEGORY).execute()).data or []}

    def make_chart(order, title, chart_type, time_range, colors, series):
        # Idempotent: create the chart if missing, then make sure it has its
        # series (so a half-applied earlier run that left a chart with no series
        # is repaired). role is NOT NULL in chart_series -> default None to 'value'.
        cid = existing_charts.get(title)
        if cid is None:
            chart = (sb.table("charts").insert({
                "title": title, "chart_type": chart_type, "time_range": time_range,
                "category": CATEGORY, "in_pack": True, "pack_order": order, "colors": colors,
            }).execute()).data[0]
            cid = chart["id"]
            existing_charts[title] = cid
            log.info("Created chart '%s' (id %s).", title, cid)
        has_series = (sb.table("chart_series").select("id").eq("chart_id", cid).limit(1).execute()).data
        if has_series:
            log.info("Chart '%s' (id %s) already has series, leaving as-is.", title, cid)
            return
        rows_ = [{"chart_id": cid, "instrument_id": i, "role": role or "value", "sort_order": k}
                 for k, (i, role) in enumerate(series)]
        sb.table("chart_series").insert(rows_).execute()
        log.info("Added %s series to chart '%s' (id %s).", len(rows_), title, cid)

    make_chart(23, "Melco — Price", "value", "5Y",
               {"Melco Resorts (MLCO)": "#4f8cff", "Melco Int'l (200 HK)": "#e0a13a"},
               [(iid("Melco Resorts (MLCO)"), None), (iid("Melco Int'l (200 HK)"), None)])

    make_chart(24, "Melco — MLCO / Melco Int'l ratio", "ratio", "5Y",
               {"Melco Resorts (MLCO) / Melco Int'l (200 HK)": "#35c78a"},
               [(iid("Melco Resorts (MLCO)"), "spread_a"), (iid("Melco Int'l (200 HK)"), "spread_b")])

    make_chart(25, "Heineken Discount Tracker", "discount", "ALL",
               {"Discount %": "#4f8cff"},
               [(iid("Heineken Holding (HEIO)"), "spread_a"), (iid("Heineken NV (HEIA)"), "spread_b")])

    # Naspers / Prosus discount-to-NAV: live JSE price (Bloomberg) ÷ the NAV you
    # hand-enter. One line each; price paired with NAV in listed order.
    make_chart(21, "Naspers / Prosus Discount to NAV", "nav_discount", "ALL",
               {"Naspers (NPN)": "#4f8cff", "Prosus (PRX)": "#35c78a"},
               [(iid("Naspers (NPN)"), "price"), (nav_id["Naspers NAV"], "nav"),
                (iid("Prosus (PRX)"), "price"), (nav_id["Prosus NAV"], "nav")])

    log.info("Done. Run the backfill next, then hard-reload the dashboard.")


if __name__ == "__main__":
    main()
