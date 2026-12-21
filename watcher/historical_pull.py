#!/usr/bin/env python3
"""historical_pull.py (Invest-Pack) — Bloomberg pull into the pack schema.
Backfills last 3 days + any gap through today (HistoricalDataRequest, DAILY),
weekends dropped, currency override per instrument ("FX=ZAR" equivalent).
Writes to pack.pack_data (instrument_id, obs_date, value)."""
from __future__ import annotations

import argparse
import logging
import os
import sys
from collections import defaultdict
from datetime import date, timedelta

from dotenv import load_dotenv

try:
    import blpapi
except ImportError:
    print("ERROR: blpapi not installed.", file=sys.stderr)
    raise

from supabase import create_client

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
SUPABASE_URL = os.environ.get("SUPABASE_URL")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
BLP_HOST, BLP_PORT = "localhost", 8194

# A few Bloomberg generic tickers come back in a different unit than the pack's
# history. e.g. CBOT Soybean "S 1 Comdty" now returns dollars/bushel (~12) while
# the pack has always tracked US cents/bushel (~1200). Multiply those back onto
# the pack's unit so new data lines up with the chart history. Key = ticker.
TICKER_SCALE = {
    "S 1 Comdty": 100.0,   # CBOT Soybean: $/bushel -> cents/bushel
}

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)-7s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger("historical_pull")


def sb_client():
    return create_client(SUPABASE_URL, SUPABASE_KEY).schema("pack")


def load_active_instruments(sb):
    rows = (sb.table("instruments")
            .select("id, name, bloomberg_ticker, bloomberg_field, currency")
            .eq("is_active", True).execute()).data or []
    out = []
    for r in rows:
        if r.get("bloomberg_ticker") and r.get("bloomberg_field"):
            out.append({"id": r["id"], "name": r["name"], "ticker": r["bloomberg_ticker"],
                        "field": r["bloomberg_field"], "currency": r.get("currency")})
    return out


def find_last_date(sb):
    # Latest ACTUAL data point. Ignore future-dated rows: some Economy series
    # carry Treasury forecasts out to 2031, which would otherwise make the
    # "last date" sit years in the future and collapse the backfill window after
    # a long outage (min(last+1, today-45) would always clamp to today-45).
    today = date.today().isoformat()
    rows = (sb.table("pack_data").select("obs_date").lte("obs_date", today)
            .order("obs_date", desc=True).limit(1).execute()).data or []
    return date.fromisoformat(rows[0]["obs_date"]) if rows else None


def start_session():
    log.info("Connecting to Bloomberg at %s:%s ...", BLP_HOST, BLP_PORT)
    opts = blpapi.SessionOptions()
    opts.setServerHost(BLP_HOST)
    opts.setServerPort(BLP_PORT)
    session = blpapi.Session(opts)
    if not session.start():
        raise RuntimeError("Failed to start Bloomberg session.")
    if not session.openService("//blp/refdata"):
        session.stop()
        raise RuntimeError("Failed to open //blp/refdata service.")
    log.info("Bloomberg session ready.")
    return session, session.getService("//blp/refdata")


def _groups(instruments):
    g = defaultdict(list)
    for i in instruments:
        g[(i["field"], i["currency"])].append(i)
    return g


def fetch_historical(session, service, instruments, from_date, to_date):
    results = {}
    for (field_name, ccy), group in _groups(instruments).items():
        ticker_to_id = {i["ticker"]: i["id"] for i in group}
        log.info("Historical %s [%s] for %s ticker(s) [%s -> %s] ...",
                 field_name, ccy or "native", len(group), from_date, to_date)
        request = service.createRequest("HistoricalDataRequest")
        for t in ticker_to_id:
            request.getElement("securities").appendValue(t)
        request.getElement("fields").appendValue(field_name)
        request.set("startDate", from_date.strftime("%Y%m%d"))
        request.set("endDate", to_date.strftime("%Y%m%d"))
        request.set("periodicitySelection", "DAILY")
        # Fill missing weekdays with the previous value, so weekly-published
        # indices (e.g. the polymer/fertiliser benchmarks) appear as daily data —
        # matching how the Bloomberg Excel dump behaves. No effect on genuinely
        # daily series.
        request.set("nonTradingDayFillOption", "NON_TRADING_WEEKDAYS")
        request.set("nonTradingDayFillMethod", "PREVIOUS_VALUE")
        if ccy:
            request.set("currency", ccy)
        session.sendRequest(request)
        waiting = True
        while waiting:
            event = session.nextEvent(timeout=30000)
            for msg in event:
                if not msg.hasElement("securityData"):
                    continue
                sec = msg.getElement("securityData")
                ticker = sec.getElementAsString("security")
                iid = ticker_to_id.get(ticker)
                if iid is None or sec.hasElement("securityError"):
                    if sec.hasElement("securityError"):
                        log.warning("Bloomberg error for %s", ticker)
                    continue
                arr = sec.getElement("fieldData")
                for i in range(arr.numValues()):
                    pt = arr.getValue(i)
                    try:
                        dt = pt.getElementAsDatetime("date")
                        iso = f"{dt.year}-{dt.month:02d}-{dt.day:02d}"
                        results[(iid, iso)] = pt.getElementAsFloat(field_name) * TICKER_SCALE.get(ticker, 1.0)
                    except Exception as ex:
                        log.debug("parse error: %s", ex)
            if event.eventType() in (blpapi.Event.RESPONSE, blpapi.Event.TIMEOUT):
                waiting = False
    log.info("Historical returned %s datapoints.", len(results))
    return results


def drop_weekends(points):
    dropped = [k for k in points if date.fromisoformat(k[1]).weekday() >= 5]
    for k in dropped:
        del points[k]
    if dropped:
        log.info("Dropped %s weekend datapoint(s).", len(dropped))


def upsert(sb, points):
    if not points:
        return 0
    rows = [{"instrument_id": iid, "obs_date": iso, "value": v} for (iid, iso), v in points.items()]
    for i in range(0, len(rows), 500):
        sb.table("pack_data").upsert(rows[i:i + 500], on_conflict="instrument_id,obs_date").execute()
        log.info("Upserted %s / %s", min(i + 500, len(rows)), len(rows))
    return len(rows)


# --- cumulative total return: chain the recent window onto stored history ------
# Bloomberg returns CUMULATIVE_TOT_RETURN relative to the request's start date, so
# an incremental window re-bases the running total to ~0 and clobbers the tail.
# On a daily (incremental) run we instead pull a recent window and graft it onto a
# known-good stored value from a few weeks back, so the total never resets and any
# already-corrupted tail is overwritten with the correct, continuous value.
CUM_TR_FIELDS = ("CUMULATIVE_TOT_RETURN_GROSS_DVDS", "CUMULATIVE_TOT_RETURN_NET_DVDS")
CHAIN_WINDOW_DAYS = 75   # calendar days of window pulled from Bloomberg
ANCHOR_BACK_DAYS = 30    # anchor this far back, stepping over any just-reset tail


def _stored_anchor(sb, iid, not_after_iso):
    """Latest stored (date, value) for this instrument on/before not_after_iso."""
    rows = (sb.table("pack_data").select("obs_date, value")
            .eq("instrument_id", iid).lte("obs_date", not_after_iso)
            .order("obs_date", desc=True).limit(1).execute()).data or []
    return (rows[0]["obs_date"], rows[0]["value"]) if rows else None


def chain_total_return(sb, session, service, tr_instruments, today):
    """Pull a recent window of cumulative total return and graft it onto each
    series' stored history. Returns {(iid, iso): chained_value} for the refreshed
    tail (dates from the anchor forward); earlier stored history is left untouched."""
    win_start = today - timedelta(days=CHAIN_WINDOW_DAYS)
    anchor_cut = (today - timedelta(days=ANCHOR_BACK_DAYS)).isoformat()
    window = fetch_historical(session, service, tr_instruments, win_start, today)
    per = defaultdict(dict)
    for (iid, iso), v in window.items():
        per[iid][iso] = v

    out = {}
    for inst in tr_instruments:
        iid, name = inst["id"], inst["name"]
        wr = per.get(iid)
        if not wr:
            log.warning("TR chain: no Bloomberg window data for %s — skipped.", name)
            continue
        anchor = _stored_anchor(sb, iid, anchor_cut)
        if anchor is None:
            # No prior history (e.g. before the first full backfill) — write raw.
            log.info("TR chain: no stored anchor for %s — writing window as-is.", name)
            for iso, v in wr.items():
                out[(iid, iso)] = v
            continue
        a_date, s_a = anchor
        earlier = [d for d in wr if d <= a_date]
        if not earlier:
            log.warning("TR chain: anchor %s is outside the window for %s — skipped.", a_date, name)
            continue
        r_a = wr[max(earlier)]
        denom = 1.0 + r_a / 100.0
        if denom == 0:
            log.warning("TR chain: degenerate anchor return for %s — skipped.", name)
            continue
        base = (1.0 + s_a / 100.0) / denom       # stored wealth at the anchor
        for iso, r_t in wr.items():
            if iso < a_date:
                continue                          # keep the good stored history
            out[(iid, iso)] = (base * (1.0 + r_t / 100.0) - 1.0) * 100.0
        log.info("TR chain: %s grafted onto %s (= %.1f%%), %s point(s).",
                 name, a_date, s_a, sum(1 for d in wr if d >= a_date))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="from_date", default=None)
    ap.add_argument("--to", dest="to_date", default=None)
    args = ap.parse_args()
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL and SUPABASE_KEY must be set in .env"); sys.exit(1)

    sb = sb_client()
    today = date.today()
    to_date = date.fromisoformat(args.to_date) if args.to_date else today

    if args.from_date:
        from_date = date.fromisoformat(args.from_date)
    else:
        last = find_last_date(sb)
        if last is None:
            log.error("pack_data is empty and no --from given. Aborting."); sys.exit(1)
        # Always re-pull at least the last 45 days so no series can be left with a
        # gap (the "last date" is the max across ALL instruments, so a series that
        # is ahead must not shrink the window for ones that are behind). Longer
        # absences still pull from the actual last date.
        from_date = min(last + timedelta(days=1), today - timedelta(days=45))

    instruments = load_active_instruments(sb)
    if not instruments:
        log.error("No active Bloomberg instruments. Aborting."); sys.exit(1)
    log.info("%s active Bloomberg instruments.", len(instruments))

    # Cumulative total return is handled separately so a short incremental window
    # can't reset the running total (see chain_total_return). A manual full pull
    # (explicit --from) still pulls it raw, which re-establishes the base.
    explicit_from = args.from_date is not None
    tr = [i for i in instruments if i["field"] in CUM_TR_FIELDS]
    rest = [i for i in instruments if i["field"] not in CUM_TR_FIELDS]

    total = 0
    session, service = start_session()
    try:
        log.info("=== Pull %s -> %s (%s non-TR, %s total-return) ===",
                 from_date, to_date, len(rest), len(tr))
        pts = fetch_historical(session, service, rest, from_date, to_date)
        if tr:
            if explicit_from:
                pts.update(fetch_historical(session, service, tr, from_date, to_date))
            else:
                pts.update(chain_total_return(sb, session, service, tr, to_date))
        drop_weekends(pts)
        total += upsert(sb, pts)
    finally:
        try:
            session.stop(); log.info("Bloomberg session closed.")
        except Exception:
            pass
    log.info("=== historical_pull complete — %s datapoints written ===", total)


if __name__ == "__main__":
    main()
