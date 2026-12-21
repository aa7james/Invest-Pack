#!/usr/bin/env python3
"""
register_bank_indices.py (Invest-Pack) — one-off: build the "Bank Indices"
section of the pack (Equities tab). It

  1. registers the 5 global bank indices x 4 Bloomberg fields as instruments, and
  2. creates the 5 charts that mirror the pack PDF:
       P/B, Forward P/E, Cumulative Total Return (USD), Forward Dividend Yield,
       and SA 10Y Yield vs Prime (reusing the existing rate instruments).

Everything auto-updates afterwards: the daily watcher pulls all active
instruments, and the charts compute from that feed. Run it ON THE BLOOMBERG PC
(next to the watcher .env, which holds the SECRET key). No Bloomberg needed here
— category_backfill.py pulls the history next. Idempotent: re-running only adds
whatever is missing.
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
log = logging.getLogger("register_bank_indices")

CATEGORY = "Bank Indices"

# (display name, Bloomberg ticker, colour) — order is the legend order.
INDICES = [
    ("MSCI US Banks",    "MXUS0BK Index", "#FF8C00"),
    ("MSCI Europe Banks", "MXEU0BK Index", "#B8860B"),
    ("MSCI UK Banks",    "MXGB0BK Index", "#33CC33"),
    ("MSCI EM Banks",    "MXEF0BK Index", "#FF00FF"),
    ("FTSE/JSE Banks",   "JBNKS Index",   "#FF3333"),
]
# (Bloomberg field, name suffix, unit, currency override)
# Total Return is shown in USD in the pack, so it carries a USD override; the
# ratios/yields are currency-free.
FIELDS = [
    ("PX_TO_BOOK_RATIO",                "P/B",          "x", None),
    ("BEST_PE_RATIO",                   "P/E",          "x", None),
    ("CUMULATIVE_TOT_RETURN_GROSS_DVDS", "Total Return", "%", "USD"),
    ("BEST_DIV_YLD",                    "Div Yield",    "%", None),
]
# (pack_order, title, chart_type, time_range, field it draws)
CHARTS = [
    (7,  "Bank Indices — Price to Book Ratio",                      "value",        "ALL", "PX_TO_BOOK_RATIO"),
    (8,  "Bank Indices — BEst P/E Ratio",                           "value",        "ALL", "BEST_PE_RATIO"),
    (9,  "Bank Indices — Cumulative Total Return (USD, Gross Dividends)", "total_return", "ALL", "CUMULATIVE_TOT_RETURN_GROSS_DVDS"),
    (10, "Bank Indices — BEst Dividend Yield",                      "value",        "ALL", "BEST_DIV_YLD"),
]
# The rate chart reuses the existing SA 10Y + Prime instruments.
RATE_CHART = (11, "Bank Indices — SA 10Y Yield vs Prime Rate", "yield_prime", "ALL")


def instr_name(idx_name, suffix):
    return f"{idx_name} {suffix}"


def legend_key(idx_name, suffix, ccy):
    # SeriesChart labels a series by instrument name + " (ccy)" when it has one.
    return instr_name(idx_name, suffix) + (f" ({ccy})" if ccy else "")


# MXGB0BK has no GROSS cumulative total return in Bloomberg — it is blank in the
# pack's own data dump too (0 values vs 2,746 for the US index). Bloomberg does
# carry the NET-dividends version, so the UK Banks Total Return line uses net div
# (clearly labelled "(net)"); the other four indices stay on gross, like the pack.
UK_TICKER = "MXGB0BK Index"
GROSS_TR = "CUMULATIVE_TOT_RETURN_GROSS_DVDS"
NET_TR = "CUMULATIVE_TOT_RETURN_NET_DVDS"


def resolve(tk, field, suffix):
    """Per-index field/label override. Returns (actual_field, actual_suffix)."""
    if tk == UK_TICKER and field == GROSS_TR:
        return NET_TR, suffix + " (net)"
    return field, suffix


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL and SUPABASE_KEY must be set in .env"); sys.exit(1)
    sb = create_client(SUPABASE_URL, SUPABASE_KEY).schema("pack")

    # ---- 1. instruments -------------------------------------------------
    tickers = [tk for _, tk, _ in INDICES]
    existing = (sb.table("instruments")
                .select("id, bloomberg_ticker, bloomberg_field")
                .in_("bloomberg_ticker", tickers).execute()).data or []
    have = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in existing}

    new_rows = []
    for idx_name, tk, _ in INDICES:
        for field, suffix, unit, ccy in FIELDS:
            if (tk, field) in have:
                continue
            new_rows.append({
                "category": CATEGORY, "bloomberg_ticker": tk, "bloomberg_field": field,
                "currency": ccy, "is_active": True, "source": "bloomberg",
                "name": instr_name(idx_name, suffix),
                "display_label": instr_name(idx_name, suffix), "unit": unit,
            })
    if new_rows:
        log.info("Registering %s new instrument(s):", len(new_rows))
        for r in new_rows:
            log.info("   %-16s %-32s %s", r["bloomberg_ticker"], r["bloomberg_field"], r["currency"] or "native")
        sb.table("instruments").insert(new_rows).execute()
    else:
        log.info("All index instruments already registered.")

    # refresh the (ticker, field) -> id map
    rows = (sb.table("instruments").select("id, bloomberg_ticker, bloomberg_field")
            .in_("bloomberg_ticker", tickers).execute()).data or []
    idmap = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in rows}

    # Make sure every index instrument is active. An earlier build parked the
    # Total Return instruments (is_active=False), which left them frozen and out
    # of the daily feed. The watcher now keeps cumulative TR correct via chaining,
    # so nothing should be parked — reactivate any that were, so the backfill that
    # runs next picks them up and the daily refresh keeps them current.
    reactivated = (sb.table("instruments").update({"is_active": True})
                   .in_("bloomberg_ticker", tickers).eq("is_active", False).execute()).data or []
    if reactivated:
        log.info("Re-activated %s previously-parked instrument(s).", len(reactivated))
        for r in reactivated:
            log.info("   %-16s %s", r.get("bloomberg_ticker", "?"), r.get("bloomberg_field", "?"))

    # Migrate any existing GROSS UK Banks TR instrument to the net series (gross
    # is unavailable in Bloomberg for MXGB0BK), and re-key its chart colour so the
    # renamed "(net)" series keeps its green.
    uk_gross = (sb.table("instruments").select("id")
                .eq("bloomberg_ticker", UK_TICKER).eq("bloomberg_field", GROSS_TR).execute()).data or []
    if uk_gross:
        new_name = instr_name("MSCI UK Banks", "Total Return (net)")
        sb.table("instruments").update({
            "bloomberg_field": NET_TR, "name": new_name,
            "display_label": new_name, "is_active": True,
        }).eq("id", uk_gross[0]["id"]).execute()
        log.info("Migrated UK Banks TR -> net dividends (instrument %s).", uk_gross[0]["id"])
        old_key = legend_key("MSCI UK Banks", "Total Return", "USD")
        new_key = legend_key("MSCI UK Banks", "Total Return (net)", "USD")
        for ch in (sb.table("charts").select("id, colors").eq("category", CATEGORY)
                   .ilike("title", "%Total Return%").execute()).data or []:
            cols = ch.get("colors") or {}
            if old_key in cols and new_key not in cols:
                cols[new_key] = cols.pop(old_key)
                sb.table("charts").update({"colors": cols}).eq("id", ch["id"]).execute()
                log.info("Re-keyed UK Banks colour on chart %s.", ch["id"])
        # rebuild the id map so the chart section below finds the net instrument
        rows = (sb.table("instruments").select("id, bloomberg_ticker, bloomberg_field")
                .in_("bloomberg_ticker", tickers).execute()).data or []
        idmap = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in rows}

    # ---- 2. charts ------------------------------------------------------
    existing_titles = {c["title"] for c in
                       (sb.table("charts").select("title").eq("category", CATEGORY).execute()).data or []}

    def make_chart(pack_order, title, chart_type, time_range, colors, series):
        if title in existing_titles:
            log.info("Chart exists, skipping: %s", title)
            return
        chart = (sb.table("charts").insert({
            "title": title, "chart_type": chart_type, "time_range": time_range,
            "category": CATEGORY, "in_pack": True, "pack_order": pack_order,
            "colors": colors,
        }).execute()).data[0]
        rows = [{"chart_id": chart["id"], "instrument_id": iid, "role": role, "sort_order": i}
                for i, (iid, role) in enumerate(series)]
        sb.table("chart_series").insert(rows).execute()
        log.info("Created chart %s (id %s) with %s series.", title, chart["id"], len(rows))

    for pack_order, title, chart_type, time_range, field in CHARTS:
        base_suffix = next(s for f, s, _, _ in FIELDS if f == field)
        ccy = next(c for f, _, _, c in FIELDS if f == field)
        colors, series = {}, []
        for idx_name, tk, colour in INDICES:
            f, suffix = resolve(tk, field, base_suffix)
            iid = idmap.get((tk, f))
            if iid is None:
                log.warning("Missing instrument for %s / %s — skipping that line.", tk, f)
                continue
            colors[legend_key(idx_name, suffix, ccy)] = colour
            series.append((iid, "series"))
        make_chart(pack_order, title, chart_type, time_range, colors, series)

    # ---- 3. rate chart (reuse existing SA 10Y + Prime) ------------------
    po, title, chart_type, time_range = RATE_CHART
    rate = (sb.table("instruments").select("id, name, bloomberg_ticker")
            .in_("bloomberg_ticker", ["GTZAR10YR @BGN Corp", "SABROR Index"]).execute()).data or []
    sa10y = next((r["id"] for r in rate if r["bloomberg_ticker"] == "GTZAR10YR @BGN Corp"), None)
    prime = next((r["id"] for r in rate if r["bloomberg_ticker"] == "SABROR Index"), None)
    if sa10y and prime:
        make_chart(po, title, chart_type, time_range,
                   {"SA 10Y Bond Yield": "#ffffff", "SA Prime Rate (SABROR)": "#2f6fd0"},
                   [(sa10y, "sa10y"), (prime, "prime")])
    else:
        log.warning("Could not find the SA 10Y / Prime instruments — rate chart skipped.")

    log.info("=== Bank Indices section ready. Run category_backfill next. ===")


if __name__ == "__main__":
    main()
