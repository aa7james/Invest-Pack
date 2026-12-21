#!/usr/bin/env python3
"""
register_sa_equities.py (Invest-Pack) — one-off: build the "SA Equities" section
of the pack (Equities tab, right after Bank Indices). It

  1. registers every company x Bloomberg field used by the section as an
     instrument, and
  2. creates the 8 charts that mirror the pack PDF (pages 14-18):
       Clothing Retailers  — Forward P/E and Trailing P/E
       Grocery Retailers   — Forward P/E and Trailing P/E
       Food Producers 1    — Forward P/E
       Food Producers 2    — Forward P/E
       Chocolate Producers — Forward P/E
       Call Centre Businesses — Cumulative Total Return (USD)

Everything auto-updates afterwards: the daily watcher pulls all active
instruments, and the charts compute from that feed. Run it ON THE BLOOMBERG PC
(next to the watcher .env, which holds the SECRET key). No Bloomberg needed here
— category_backfill.py pulls the history next. Idempotent: re-running only adds
whatever is missing.

Tickers/fields are taken verbatim from the pack's own data dump
("3.1 SettingtheSceneSA Equities" sheet of Data Dump - HP.xlsx). Forward P/E =
BEST_PE_RATIO, Trailing P/E = PE_RATIO, Total Return =
CUMULATIVE_TOT_RETURN_GROSS_DVDS (pulled in USD). RCL Foods and Rainbow Chicken
are left off Food Producers 1 (no forward P/E in Bloomberg — "n.a." in the pack).
Boxer Retail (BOX SJ) is added to the grocery forward chart (listed late 2024, so
short history).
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
log = logging.getLogger("register_sa_equities")

CATEGORY = "SA Equities"

# Each chart mirrors one pack panel. series = (display name, Bloomberg ticker,
# colour); the display name is the chart legend label. chart_type "value" is a
# plain multi-line chart (used for every P/E chart); "total_return" rebases each
# line to the start of the visible window (the Call Centre chart). unit "x" for
# P/E, "%" for total return. ccy "USD" carries a Bloomberg currency override and
# adds " (USD)" to the legend label (matching the pack).
CHARTS = [
    dict(order=12, title="SA Equities — Clothing Retailers Forward P/E",
         chart_type="value", time_range="5Y", unit="x",
         field="BEST_PE_RATIO", ccy=None, series=[
             ("Foschini",    "TFG SJ Equity", "#9B6FD6"),
             ("Truworths",   "TRU SJ Equity", "#2E5FAC"),
             ("Woolworths",  "WHL SJ Equity", "#111111"),
             ("Mr Price",    "MRP SJ Equity", "#E03131"),
             ("Pepkor",      "PPH SJ Equity", "#17BEBB"),
         ]),
    dict(order=13, title="SA Equities — Clothing Retailers Trailing P/E",
         chart_type="value", time_range="ALL", unit="x",
         field="PE_RATIO", ccy=None, series=[
             ("Foschini",    "TFG SJ Equity", "#9B6FD6"),
             ("Truworths",   "TRU SJ Equity", "#2E5FAC"),
             ("Woolworths",  "WHL SJ Equity", "#111111"),
             ("Mr Price",    "MRP SJ Equity", "#E03131"),
             ("Pepkor",      "PPH SJ Equity", "#17BEBB"),
         ]),
    dict(order=14, title="SA Equities — Grocery Retailers Forward P/E",
         chart_type="value", time_range="5Y", unit="x",
         field="BEST_PE_RATIO", ccy=None, series=[
             ("Spar",        "SPP SJ Equity", "#6B8E23"),
             ("Pick n Pay",  "PIK SJ Equity", "#2E6FD0"),
             ("Woolworths",  "WHL SJ Equity", "#111111"),
             ("Shoprite",    "SHP SJ Equity", "#E0B000"),
             ("Boxer",       "BOX SJ Equity", "#E03131"),
         ]),
    dict(order=15, title="SA Equities — Grocery Retailers Trailing P/E",
         chart_type="value", time_range="ALL", unit="x",
         field="PE_RATIO", ccy=None, series=[
             ("Spar",        "SPP SJ Equity", "#6B8E23"),
             ("Pick n Pay",  "PIK SJ Equity", "#2E6FD0"),
             ("Woolworths",  "WHL SJ Equity", "#111111"),
             ("Shoprite",    "SHP SJ Equity", "#E0B000"),
         ]),
    dict(order=16, title="SA Equities — Food Producers 1 Forward P/E",
         chart_type="value", time_range="5Y", unit="x",
         field="BEST_PE_RATIO", ccy=None, series=[
             ("Sea Harvest", "SHG SJ Equity", "#FF3B6E"),
             ("Astral Foods", "ARL SJ Equity", "#17BEBB"),
             ("Oceana",      "OCE SJ Equity", "#B8860B"),
         ]),
    dict(order=17, title="SA Equities — Food Producers 2 Forward P/E",
         chart_type="value", time_range="10Y", unit="x",
         field="BEST_PE_RATIO", ccy=None, series=[
             ("Libstar",      "LBR SJ Equity", "#4FA8E0"),
             ("RFG Holdings", "RFG SJ Equity", "#1A2B4A"),
             ("Premier",      "PMR SJ Equity", "#1BA098"),
             ("Tiger Brands", "TBS SJ Equity", "#E03131"),
             ("AVI",          "AVI SJ Equity", "#7B4F9E"),
         ]),
    dict(order=18, title="SA Equities — Chocolate Producers Forward P/E",
         chart_type="value", time_range="10Y", unit="x",
         field="BEST_PE_RATIO", ccy=None, series=[
             ("Delfi",            "P34 SP Equity",   "#FF2D6E"),
             ("Mayora",           "MYOR IJ Equity",  "#17BEBB"),
             ("Hershey",          "HSY US Equity",   "#111111"),
             ("Lindt",            "LISP SW Equity",  "#9A9A00"),
             ("Universal Robina", "URC PM Equity",   "#2E7D32"),
             ("Nestle",           "NESN SW Equity",  "#FF8C00"),
             ("Mondelez",         "MDLZ US Equity",  "#B57EDC"),
             ("Barry Callebaut",  "BARN SW Equity",  "#5CB85C"),
         ]),
    dict(order=19, title="SA Equities — Call Centre Businesses Cumulative Total Return (USD)",
         chart_type="total_return", time_range="5Y", unit="%",
         field="CUMULATIVE_TOT_RETURN_GROSS_DVDS", ccy="USD", series=[
             ("Teleperformance", "TEP FP Equity",  "#111111"),
             ("Concentrix",      "CNXC US Equity", "#2E6FD0"),
             ("TaskUS",          "TASK US Equity", "#FF8C00"),
             ("TTEC",            "TTEC US Equity", "#2E7D32"),
             ("WNS",             "WNS US Equity",  "#9B59B6"),
             ("Genpact",         "G US Equity",    "#E0B000"),
             ("Capita",          "CPI LN Equity",  "#E03131"),
         ]),
]


TRAILING_FIELD = "PE_RATIO"


def instr_name(base, field):
    # The DB's natural key is (category, name, ticker, currency) — it does NOT
    # include the Bloomberg field. A company that appears on both a forward and a
    # trailing P/E chart would otherwise map to two instruments with an identical
    # key, so the trailing one gets a "(Trailing)" suffix to stay distinct. The
    # forward / total-return instruments keep the clean company name.
    return base + (" (Trailing)" if field == TRAILING_FIELD else "")


def legend_key(name, ccy):
    # SeriesChart labels a series by instrument name + " (ccy)" when it has one.
    return name + (f" ({ccy})" if ccy else "")


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL and SUPABASE_KEY must be set in .env"); sys.exit(1)
    sb = create_client(SUPABASE_URL, SUPABASE_KEY).schema("pack")

    # One-time correction: Delfi's SGX trading code is P34. The name-form
    # "Delfi SP Equity" resolves in Excel's Bloomberg add-in but NOT in blpapi
    # (the backfill / daily pull), so it came back with no data. Move any earlier
    # Delfi instrument to the exchange-code ticker BEFORE the instrument section
    # below, so the rest of this run treats it as already-registered.
    try:
        sb.table("instruments").update({"bloomberg_ticker": "P34 SP Equity"}) \
            .eq("category", CATEGORY).eq("name", "Delfi") \
            .eq("bloomberg_ticker", "Delfi SP Equity").execute()
    except Exception as e:  # pragma: no cover
        log.warning("Delfi ticker migration skipped: %s", e)

    # One-time correction: Pepkor Holdings is JSE:PPH ("PPH SJ Equity"). An
    # earlier build used "PHP SJ Equity" — a transposition typo in the pack dump
    # that is a DIFFERENT, older company (trailing P/E back to 2002; Pepkor only
    # listed in 2017). Move any such instrument to the correct ticker AND wipe its
    # wrong data, so the backfill below re-pulls the real Pepkor cleanly.
    try:
        bad = (sb.table("instruments").select("id")
               .eq("category", CATEGORY).eq("bloomberg_ticker", "PHP SJ Equity").execute()).data or []
        for r in bad:
            sb.table("pack_data").delete().eq("instrument_id", r["id"]).execute()
            sb.table("instruments").update({"bloomberg_ticker": "PPH SJ Equity"}).eq("id", r["id"]).execute()
            log.info("Pepkor: wiped wrong PHP-SJ data and moved instrument %s to PPH SJ Equity.", r["id"])
    except Exception as e:  # pragma: no cover
        log.warning("Pepkor ticker migration skipped: %s", e)

    # ---- 1. instruments -------------------------------------------------
    # Collect the unique (ticker, field) pairs the section needs. A company that
    # appears on two charts with the same field (e.g. Woolworths on both forward
    # charts) is one instrument, reused.
    want = {}  # (ticker, field) -> {name, ccy, unit}
    for ch in CHARTS:
        for base, ticker, _ in ch["series"]:
            want.setdefault((ticker, ch["field"]),
                            {"name": instr_name(base, ch["field"]), "ccy": ch["ccy"], "unit": ch["unit"]})

    tickers = sorted({t for (t, _) in want})
    existing = (sb.table("instruments")
                .select("id, bloomberg_ticker, bloomberg_field")
                .in_("bloomberg_ticker", tickers).execute()).data or []
    have = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in existing}

    new_rows = []
    for (ticker, field), meta in want.items():
        if (ticker, field) in have:
            continue
        new_rows.append({
            "category": CATEGORY, "bloomberg_ticker": ticker, "bloomberg_field": field,
            "currency": meta["ccy"], "is_active": True, "source": "bloomberg",
            "name": meta["name"], "display_label": meta["name"], "unit": meta["unit"],
        })
    if new_rows:
        log.info("Registering %s new instrument(s):", len(new_rows))
        for r in new_rows:
            log.info("   %-16s %-34s %s", r["bloomberg_ticker"], r["bloomberg_field"], r["currency"] or "native")
        sb.table("instruments").insert(new_rows).execute()
    else:
        log.info("All SA Equities instruments already registered.")

    # refresh the (ticker, field) -> id map
    rows = (sb.table("instruments").select("id, bloomberg_ticker, bloomberg_field")
            .in_("bloomberg_ticker", tickers).execute()).data or []
    idmap = {(r["bloomberg_ticker"], r["bloomberg_field"]): r["id"] for r in rows}

    # Make sure every instrument this section uses is active, so the backfill that
    # runs next picks it up and the daily refresh keeps it current.
    need_ids = [idmap[k] for k in want if k in idmap]
    if need_ids:
        reactivated = (sb.table("instruments").update({"is_active": True})
                       .in_("id", need_ids).eq("is_active", False).execute()).data or []
        if reactivated:
            log.info("Re-activated %s previously-parked instrument(s).", len(reactivated))

    # ---- 2. charts ------------------------------------------------------
    existing_titles = {c["title"] for c in
                       (sb.table("charts").select("title").eq("category", CATEGORY).execute()).data or []}

    def make_chart(order, title, chart_type, time_range, colors, series):
        if title in existing_titles:
            log.info("Chart exists, skipping: %s", title)
            return
        chart = (sb.table("charts").insert({
            "title": title, "chart_type": chart_type, "time_range": time_range,
            "category": CATEGORY, "in_pack": True, "pack_order": order,
            "colors": colors,
        }).execute()).data[0]
        rows_ = [{"chart_id": chart["id"], "instrument_id": iid, "role": role, "sort_order": i}
                 for i, (iid, role) in enumerate(series)]
        sb.table("chart_series").insert(rows_).execute()
        log.info("Created chart %s (id %s) with %s series.", title, chart["id"], len(rows_))

    for ch in CHARTS:
        colors, series = {}, []
        for base, ticker, colour in ch["series"]:
            iid = idmap.get((ticker, ch["field"]))
            if iid is None:
                log.warning("Missing instrument for %s / %s — skipping that line.", ticker, ch["field"])
                continue
            colors[legend_key(instr_name(base, ch["field"]), ch["ccy"])] = colour
            series.append((iid, "series"))
        make_chart(ch["order"], ch["title"], ch["chart_type"], ch["time_range"], colors, series)

    log.info("=== SA Equities section ready. Run category_backfill next. ===")


if __name__ == "__main__":
    main()
