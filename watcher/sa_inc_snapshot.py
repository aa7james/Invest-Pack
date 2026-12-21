#!/usr/bin/env python3
"""
sa_inc_snapshot.py (Invest-Pack) — build the two SA Inc Hold Cos charts live from
Bloomberg, exactly the way 3.2 Setting the Scene SA Equities.xlsx does:

  * "SA Inc Equally-Weighted Indexed Return vs All Share"  (pack p27)
        For every SA Inc name it pulls the DAILY cumulative total return (ZAR,
        gross dividends) from a fixed start date. The equal-weight average of those
        cumulative returns, indexed to 100, is the SA Inc line; the All Share
        (JALSHTR) cumulative return indexed to 100 is the benchmark line.
  * "SA Inc Drivers"  (pack p28)
        The same names ranked by their cumulative total return over the window.

One Bloomberg pull (CUMULATIVE_TOT_RETURN_GROSS_DVDS, DAILY, currency=ZAR, with the
window start as the request start) feeds both — the workbook's "Average Return /
Return Indexed / Diff" columns are just the mean and 100+mean of these.

Run it ON THE BLOOMBERG PC (next to the watcher .env — SECRET key + blpapi). It is
idempotent: it registers the two computed instruments and the two charts the first
time, then on every run recomputes the rolling window, overwrites the two indexed
series in pack_data, and rewrites the drivers table. The daily watcher calls it so
both charts roll forward on their own.
"""
from __future__ import annotations

import calendar
import json
import logging
import os
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta

from dotenv import load_dotenv

try:
    import blpapi
except ImportError:
    print("ERROR: blpapi not installed. Run on the Bloomberg PC.", file=sys.stderr)
    sys.exit(1)

HERE = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(HERE, ".env"))
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_KEY")
BLP_HOST = os.environ.get("BLP_HOST", "localhost")
BLP_PORT = int(os.environ.get("BLP_PORT", "8194"))

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s  %(levelname)-7s  %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
log = logging.getLogger("sa_inc_snapshot")

CATEGORY = "Hold Cos"
FIELD = "CUMULATIVE_TOT_RETURN_GROSS_DVDS"
BENCH = "JALSHTR Index"

# The 74 SA Inc names (3.2 workbook "Instructions" sheet). Short code -> ticker.
SHORTS = ["WHL", "AVI", "BVT", "CSB", "ITE", "GRT", "GND", "HDC", "HYP", "SNT",
          "TCP", "OMN", "RCL", "LBR", "AFH", "RDF", "CPI", "RBX", "MTH", "AIP",
          "ATT", "TRU", "AEL", "OCE", "AFE", "ABG", "SLM", "REM", "SPP", "SAP",
          "SBK", "TFG", "MCG", "HCI", "ACL", "SUI", "ARL", "OMU", "JSE", "FSR",
          "MTM", "WBO", "TBS", "PIK", "DCP", "PPC", "PPH", "RLO", "NTC", "TSG",
          "RES", "SHP", "MRP", "BLU", "CML", "CLS", "TKG", "KST", "NED", "COH",
          "EMI", "LHC", "VOD", "DSY", "BAW", "SAC", "SSU", "KAP", "DTC", "FBR",
          "EQU", "ADH", "VKE", "WBC"]
SA_TICKERS = [f"{s} SJ Equity" for s in SHORTS]

# Computed (not Bloomberg-pulled) instruments that hold the two indexed lines.
EW_TICKER = "SAINC_EW_TRIDX"      # SA Inc equal-weight, indexed
BM_TICKER = "JALSH_TRIDX"         # All Share, indexed
EW_NAME = "SA Inc (equal-weight, indexed)"
BM_NAME = "JSE All Share (indexed)"

IDX_TITLE = "SA Inc Equally-Weighted Indexed Return vs All Share"
DRV_TITLE = "SA Inc Drivers"


# ----------------------------------------------------------------------------- dates
def last_weekday(d: date) -> date:
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d

def eomonth(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, calendar.monthrange(y, m)[1])


# ----------------------------------------------------------------------------- REST
def _req(method, path, body=None):
    url = f"{SUPABASE_URL}/rest/v1/{path}"
    headers = {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}",
               "Accept-Profile": "pack", "Content-Profile": "pack"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
        headers["Prefer"] = "return=representation"
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(r) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else []

def q(s):
    return urllib.parse.quote(s, safe="")


def ensure_instrument(ticker, name):
    rows = _req("GET", f"instruments?bloomberg_ticker=eq.{q(ticker)}&select=id&limit=1")
    if rows:
        return rows[0]["id"]
    made = _req("POST", "instruments", {
        "category": CATEGORY, "bloomberg_ticker": ticker, "bloomberg_field": "COMPUTED",
        "currency": None, "is_active": False, "source": "computed",
        "name": name, "display_label": name, "unit": ""})
    log.info("Registered computed instrument %s (id %s).", ticker, made[0]["id"])
    return made[0]["id"]


def retire_image(title):
    old = _req("GET", f"charts?category=eq.{q(CATEGORY)}&title=eq.{q(title)}"
                      f"&chart_type=eq.image&select=id")
    for c in old:
        _req("DELETE", f"chart_series?chart_id=eq.{c['id']}")
        _req("DELETE", f"charts?id=eq.{c['id']}")
        log.info("Removed old image panel '%s' (id %s) — replaced by the live chart.", title, c["id"])


def ensure_value_chart(ew_id, bm_id):
    rows = _req("GET", f"charts?category=eq.{q(CATEGORY)}&title=eq.{q(IDX_TITLE)}"
                       f"&chart_type=eq.value&select=id&limit=1")
    if rows:
        return rows[0]["id"]
    made = _req("POST", "charts", {
        "category": CATEGORY, "title": IDX_TITLE, "chart_type": "value", "time_range": "ALL",
        "in_pack": True, "pack_order": 27,
        "colors": {EW_NAME: "#4f8cff", BM_NAME: "#93a0bd"}})
    cid = made[0]["id"]
    _req("POST", "chart_series", [
        {"chart_id": cid, "instrument_id": ew_id, "role": None, "sort_order": 0},
        {"chart_id": cid, "instrument_id": bm_id, "role": None, "sort_order": 1}])
    log.info("Created value chart '%s' (id %s).", IDX_TITLE, cid)
    return cid


def ensure_table_chart():
    rows = _req("GET", f"charts?category=eq.{q(CATEGORY)}&title=eq.{q(DRV_TITLE)}"
                       f"&chart_type=eq.table&select=id&limit=1")
    if rows:
        return rows[0]["id"]
    made = _req("POST", "charts", {
        "category": CATEGORY, "title": DRV_TITLE, "chart_type": "table", "time_range": "ALL",
        "in_pack": True, "pack_order": 28, "image_data": "{}"})
    log.info("Created table chart '%s' (id %s).", DRV_TITLE, made[0]["id"])
    return made[0]["id"]


def write_series(instrument_id, points):
    """points: list of (iso_date, value). Replace the instrument's whole series."""
    _req("DELETE", f"pack_data?instrument_id=eq.{instrument_id}")
    rows = [{"instrument_id": instrument_id, "obs_date": d, "value": v} for d, v in points]
    for i in range(0, len(rows), 500):
        _req("POST", "pack_data", rows[i:i + 500])


# ----------------------------------------------------------------------------- Bloomberg
def start_session():
    log.info("Connecting to Bloomberg at %s:%s ...", BLP_HOST, BLP_PORT)
    opts = blpapi.SessionOptions()
    opts.setServerHost(BLP_HOST)
    opts.setServerPort(BLP_PORT)
    s = blpapi.Session(opts)
    if not s.start():
        raise RuntimeError("Failed to start Bloomberg session.")
    if not s.openService("//blp/refdata"):
        s.stop()
        raise RuntimeError("Failed to open //blp/refdata.")
    log.info("Bloomberg session ready.")
    return s, s.getService("//blp/refdata")


def fetch_cum_tr(session, service, tickers, start, end, ccy="ZAR"):
    """DAILY CUMULATIVE_TOT_RETURN_GROSS_DVDS from `start`. -> {ticker: {iso: cum%}}."""
    out = {t: {} for t in tickers}
    CHUNK = 25
    for i in range(0, len(tickers), CHUNK):
        batch = tickers[i:i + CHUNK]
        req = service.createRequest("HistoricalDataRequest")
        for t in batch:
            req.getElement("securities").appendValue(t)
        req.getElement("fields").appendValue(FIELD)
        req.set("startDate", start.strftime("%Y%m%d"))
        req.set("endDate", end.strftime("%Y%m%d"))
        req.set("periodicitySelection", "DAILY")
        req.set("currency", ccy)
        session.sendRequest(req)
        while True:
            ev = session.nextEvent(500)
            for msg in ev:
                if not msg.hasElement("securityData"):
                    continue
                sd = msg.getElement("securityData")
                tk = sd.getElementAsString("security")
                arr = sd.getElement("fieldData")
                for j in range(arr.numValues()):
                    pt = arr.getValueAsElement(j)
                    if not pt.hasElement(FIELD):
                        continue
                    dt = pt.getElementAsDatetime("date")
                    iso = date(dt.year, dt.month, dt.day).isoformat()
                    out.setdefault(tk, {})[iso] = pt.getElementAsFloat(FIELD)
            if ev.eventType() in (blpapi.Event.RESPONSE, blpapi.Event.TIMEOUT):
                break
    return out


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL / SUPABASE_KEY missing from .env"); sys.exit(1)
    asof = date.today()
    if len(sys.argv) > 1:
        asof = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()
    end = last_weekday(asof)
    start = eomonth(end, -13)          # prior-year month-end, like the workbook (~12m window)
    log.info("SA Inc snapshot  %s -> %s  (%d names + All Share)", start, end, len(SA_TICKERS))

    session, service = start_session()
    try:
        data = fetch_cum_tr(session, service, SA_TICKERS + [BENCH], start, end)
    finally:
        session.stop()

    bench = data.get(BENCH, {})
    # union of trading dates across the SA Inc names (benchmark aligns to these)
    all_dates = sorted({d for t in SA_TICKERS for d in data.get(t, {})})
    if not all_dates:
        log.error("Bloomberg returned no SA Inc data — nothing written."); sys.exit(1)

    ew_points, bm_points = [], []
    for d in all_dates:
        vals = [data[t][d] for t in SA_TICKERS if d in data.get(t, {})]
        if vals:
            ew_points.append((d, round(100.0 + sum(vals) / len(vals), 3)))
        if d in bench:
            bm_points.append((d, round(100.0 + bench[d], 3)))

    # drivers: each name's cumulative total return over the window (last point)
    drivers = []
    for s, t in zip(SHORTS, SA_TICKERS):
        series = data.get(t, {})
        if series:
            last = series[max(series)]
            drivers.append([s, round(last, 1)])
    drivers.sort(key=lambda r: r[1], reverse=True)
    table = {"columns": ["", f"Total Return (ZAR, {start:%b %Y}\u2013{end:%b %Y})"],
             "rows": drivers, "bars": True, "barFrom": 1}

    # ---- write everything ----------------------------------------------------
    ew_id = ensure_instrument(EW_TICKER, EW_NAME)
    bm_id = ensure_instrument(BM_TICKER, BM_NAME)
    retire_image(IDX_TITLE)
    retire_image(DRV_TITLE)
    ensure_value_chart(ew_id, bm_id)
    tbl_id = ensure_table_chart()

    log.info("Writing indexed series: SA Inc %d pts, All Share %d pts.", len(ew_points), len(bm_points))
    write_series(ew_id, ew_points)
    write_series(bm_id, bm_points)
    _req("PATCH", f"charts?id=eq.{tbl_id}", {"image_data": json.dumps(table, separators=(",", ":"))})
    log.info("Done. SA Inc indexed chart + drivers table updated to %s (%d drivers).", end, len(drivers))


if __name__ == "__main__":
    main()
