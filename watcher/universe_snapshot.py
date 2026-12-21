#!/usr/bin/env python3
"""
universe_snapshot.py (Invest-Pack) — refresh the "Universe Check" table live.

Rebuilds the Aylett Universe Performance table exactly the way the pack workbook
does ("Universe Performance" / "JSE In Universe" sheets of
3.1 Setting the Scene SA Equities.xlsx): for every company it pulls, from
Bloomberg, total returns over MTD / YTD / 1Y (cumulative) and 3Y / 5Y
(annualised) in ZAR via the CUST_TRR custom-total-return fields, plus the
month-end price and the 52-week high/low dates for the Hi/Lo flag. It then writes
the whole table as a JSON snapshot into the universe_table chart's image_data,
which the dashboard renders.

Run it ON THE BLOOMBERG PC (next to the watcher .env, which holds the SECRET
key + has blpapi). Idempotent — just overwrites the snapshot. The daily watcher
can call it too so the table stays current.

CUST_TRR uses field-level OVERRIDES on a ReferenceDataRequest (start/end date +
currency) — allowed, unlike the request-level `currency` element the historical
pull avoids.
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
log = logging.getLogger("universe_snapshot")

CATEGORY = "Universe Check"
CHART_TYPE = "universe_table"

# [ticker, industry, name, type]  type: company | benchmark | fund | composite
LAYOUT = json.loads(r"""[[".","A","Domestic Equity Composite","composite"],["AYLBPRA SJ Equity","A","Ayl Balanced A1","fund"],["AYLEQF1 SJ Equity","A","Ayl Equity A1","fund"],["JALSHTR Index","A","All Share","benchmark"],["CPI SJ Equity","Banks","CAPITEC LIMITED","company"],["INP SJ Equity","Banks","INVESTEC PLC","company"],["NED SJ Equity","Banks","NEDBANK GROUP","company"],["INL SJ Equity","Banks","INVESTEC LTD","company"],["SBK SJ Equity","Banks","STANDARD BANK GR","company"],["FSR SJ Equity","Banks","FIRSTRAND LTD","company"],["ABG SJ Equity","Banks","ABSA GROUP LTD","company"],["JALSHTR Index","Banks","All Share","benchmark"],["JALSHTR Index","Construction","All Share","benchmark"],["SDO SJ Equity","Consumer Services","STADIO HOLDINGS","company"],["AEL Sj Equity","Diversified","ALTRON LTD-A","company"],["BID SJ Equity","Diversified","BID CORP LTD","company"],["BVT SJ Equity","Diversified","BIDVEST GROUP","company"],["CMH SJ Equity","Diversified","COMBINED MOTOR","company"],["JALSHTR Index","Diversified","All Share","benchmark"],["RLO SJ Equity","Diversified","REUNERT LTD","company"],["SOL SJ Equity","Energy","SASOL LTD","company"],["JALSHTR Index","Energy","All Share","benchmark"],["KST SJ Equity","Financial","PSG FINANCIAL SE","company"],["JSE SJ Equity","Financial","JSE LTD","company"],["QLT SJ Equity","Financial","QUILTER PLC","company"],["OMU SJ Equity","Financial","OLD MUTUAL LTD","company"],["JALSHTR Index","Financial","All Share","benchmark"],["NTU SJ Equity","Financial","NUTUN LTD","company"],["CML SJ Equity","Financial","CORONAT","company"],["GRSP SJ Equity","Financial","GOLDRUSH HOLDING","company"],["N91 SJ Equity","Financial","NINETY ONE PLC","company"],["NY1 SJ Equity","Financial","NINETY ONE LTD","company"],["OPA SJ Equity","Financial","OPTASIA LTD","company"],["RBO SJ Equity","Food Producers","RAINBOW","company"],["OCE SJ Equity","Food Producers","OCEANA GROUP LTD","company"],["PMR SJ Equity","Food Producers","PREMIER GROUP","company"],["SHG SJ Equity","Food Producers","SEA HARVEST GROU","company"],["JALSHTR Index","Food Producers","All Share","benchmark"],["TBS SJ Equity","Food Producers","TIGER BRANDS LTD","company"],["QFH SJ Equity","Food Producers","QUANTUM FOODS HO","company"],["AVI SJ Equity","Food Producers","AVI LTD","company"],["LBR SJ Equity","Food Producers","LIBSTAR HOLDINGS","company"],["ARL SJ Equity","Food Producers","ASTRAL FOODS LTD","company"],["RCL SJ Equity","Food Producers","RCL FOODS LTD/SO","company"],["DNB SJ Equity","HoldCos","DENEB INVESTMENT","company"],["REM SJ Equity","HoldCos","REMGRO LTD","company"],["RMH SJ Equity","HoldCos","RMB HOLDINGS LTD","company"],["GPL SJ Equity","HoldCos","GRAND PARADE INV","company"],["JALSHTR Index","HoldCos","All Share","benchmark"],["RNI SJ Equity","HoldCos","REINET INVESTMEN","company"],["IVT SJ Equity","HoldCos","INVICTA HLDGS","company"],["ACT SJ Equity","HoldCos","AFROCENTRIC INVE","company"],["APN SJ Equity","Hosp & Pharm","ASPEN PHARMACARE","company"],["NTC SJ Equity","Hosp & Pharm","NETCARE LTD","company"],["LHC SJ Equity","Hosp & Pharm","LIFE HEALTHCARE","company"],["JALSHTR Index","Hosp & Pharm","All Share","benchmark"],["GND SJ Equity","Industrial","GRINDROD LTD","company"],["OMN SJ Equity","Industrial","OMNIA HOLDINGS","company"],["AFE SJ Equity","Industrial","AECI LTD","company"],["FTH SJ Equity","Industrial","FRONTIER TRANSPO","company"],["ADR SJ Equity","Industrial","ADCORP HOLDINGS","company"],["JALSHTR Index","Industrial","All Share","benchmark"],["HDC SJ Equity","Industrial","HUDACO INDS LTD","company"],["SPG SJ Equity","Industrial","SUPER GROUP LTD","company"],["TRL SJ Equity","Industrial","TRELLIDOR HOLDIN","company"],["OUT SJ Equity","Insurers","OUTSURANCE GROUP","company"],["DSY SJ Equity","Insurers","DISCOVERY LTD","company"],["SNT SJ Equity","Insurers","SANTAM LTD","company"],["MTM SJ Equity","Insurers","MOMENTUM GROUP L","company"],["JALSHTR Index","Insurers","All Share","benchmark"],["SLM SJ Equity","Insurers","SANLAM LTD","company"],["SUR SJ Equity","Leisure","SPUR CORP LTD","company"],["SSU SJ Equity","Leisure","SOUTHERN SUN LTD","company"],["TSG SJ Equity","Leisure","TSOGO SUN LIMITE","company"],["JALSHTR Index","Leisure","All Share","benchmark"],["FBR SJ Equity","Leisure","FAMOUS BRANDS LT","company"],["CLH SJ Equity","Leisure","CITY LODGE HOTEL","company"],["CFR SJ Equity","Luxury Goods","CIE FINANCI-REG","company"],["JALSHTR Index","Luxury Goods","All Share","benchmark"],["MTN SJ Equity","Media","MTN GROUP LTD","company"],["VOD SJ Equity","Media","VODACOM GROUP","company"],["TKG SJ Equity","Media","TELKOM SA SOC LT","company"],["JALSHTR Index","Media","All Share","benchmark"],["CAT SJ Equity","Media","CAXTON AND CTP P","company"],["EMH SJ Equity","Media","E MEDIA HOLDINGS","company"],["BLU SJ Equity","Media","BLU LABEL UNLIMI","company"],["EMN SJ Equity","Media","E MEDIA HOLDINGS","company"],["NPN SJ Equity","Media","NASPERS LTD-N","company"],["PRX SJ Equity","Media","PROSUS NV","company"],["PPC SJ Equity","Packaging","PPC LTD","company"],["TPC SJ Equity","Packaging","TRANSPACO LTD","company"],["BCF SJ Equity","Packaging","BOWLER METCALF","company"],["JALSHTR Index","Packaging","All Share","benchmark"],["SRI SJ Equity","Real Estate","SUPERMARKET INCO","company"],["RDF SJ Equity","Real Estate","REDEFINE PROPERT","company"],["VKE SJ Equity","Real Estate","VUKILE PROPERTY","company"],["GRT SJ Equity","Real Estate","GROWTHPOINT PROP","company"],["SSS SJ Equity","Real Estate","STOR-AGE PROPERT","company"],["SOLBE1 SJ Equity","Resources","SASOL LTD - BEE","company"],["TGA SJ Equity","Resources","THUNGELA RESOURC","company"],["BHG SJ Equity","Resources","BHP GROUP LTD","company"],["S32 SJ Equity","Resources","SOUTH32 LTD","company"],["GLN SJ Equity","Resources","GLENCORE PLC","company"],["AGL SJ Equity","Resources","ANGLO AMER PLC","company"],["JALSHTR Index","Resources","All Share","benchmark"],["MNP SJ Equity","Resources","MONDI PLC","company"],["VAL SJ Equity","Resources","VALTERRA PLATINU","company"],["AFT SJ Equity","Resources","AFRIMAT LTD","company"],["ARI SJ Equity","Resources","AFRICAN RAINBOW","company"],["NPH SJ Equity","Resources","NORTHAM PLATINUM","company"],["MPT SJ Equity","Resources","MPACT LTD","company"],["IMP SJ Equity","Resources","IMPALA PLATINUM","company"],["SSW SJ Equity","Resources","SIBANYE STILLWAT","company"],["ADH SJ Equity","Retail","ADVTECH LTD","company"],["SHP SJ Equity","Retail","SHOPRITE HLDGS","company"],["BOX SJ Equity","Retail","BOXER RETAIL LTD","company"],["PIK SJ Equity","Retail","PICK'N PAY STORE","company"],["MRP SJ Equity","Retail","MR PRICE GROUP","company"],["JALSHTR Index","Retail","All Share","benchmark"],["ITE SJ Equity","Retail","ITALTILE LTD","company"],["MTH SJ Equity","Retail","MOTUS HOLDINGS L","company"],["TRU SJ Equity","Retail","TRUWORTHS INTL","company"],["CSB SJ Equity","Retail","CASHBUILD LTD","company"],["PPH SJ Equity","Retail","PEPKOR HOLDINGS","company"],["WHL SJ Equity","Retail","WOOLWORTHS HLDGS","company"],["DCP SJ Equity","Retail","DIS-CHEM PHARMAC","company"],["CLS SJ Equity","Retail","CLICKS GROUP LTD","company"],["SPP SJ Equity","Retail","SPAR GRP LTD/THE","company"],["TFG SJ Equity","Retail","TFG","company"],["WBC SJ Equity","Retail","WE BUY CARS","company"],["SUI SJ Equity","Sins","SUN INTERNATIONA","company"],["ANH Sj Equity","Sins","ANHEUSER-BUSCH I","company"],["BTI SJ Equity","Sins","BRIT AMER TOBACC","company"],["HCI SJ Equity","Sins","HOSKEN CONS INV","company"],["JALSHTR Index","Sins","All Share","benchmark"],["BYI SJ Equity","Software","BYTES TECHNOLOGY","company"]]""")


# ----------------------------------------------------------------------------- dates
def last_weekday(d: date) -> date:
    while d.weekday() >= 5:  # Sat=5, Sun=6
        d -= timedelta(days=1)
    return d

def eomonth(d: date, months: int) -> date:
    """Last calendar day of the month `months` away from d (Excel EOMONTH)."""
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, calendar.monthrange(y, m)[1])

def years_before(d: date, n: int) -> date:
    try:
        return d.replace(year=d.year - n)
    except ValueError:        # 29 Feb
        return d.replace(year=d.year - n, day=28)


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

def get_chart():
    rows = _req("GET", f"charts?category=eq.{urllib.parse.quote(CATEGORY)}"
                        f"&chart_type=eq.{CHART_TYPE}&select=id,image_data&limit=1")
    return rows[0] if rows else None

def patch_chart(cid, image_data):
    _req("PATCH", f"charts?id=eq.{cid}", {"image_data": image_data})

def create_chart():
    rows = _req("POST", "charts", {
        "category": CATEGORY, "title": "Universe Check", "chart_type": CHART_TYPE,
        "in_pack": True, "pack_order": 20, "image_data": "{}"})
    return rows[0] if rows else None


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

def norm(ticker: str) -> str:
    return ticker.replace(" Sj ", " SJ ").strip()

def _drain(session, parse):
    while True:
        ev = session.nextEvent(500)
        for msg in ev:
            if msg.hasElement("responseError"):
                log.warning("responseError: %s", msg.getElement("responseError"))
                continue
            if msg.hasElement("securityData"):
                parse(msg.getElement("securityData"))
        if ev.eventType() in (blpapi.Event.RESPONSE, blpapi.Event.TIMEOUT):
            break

def fetch_trr(session, service, tickers, field, start, end, ccy="ZAR"):
    """ReferenceDataRequest for one CUST_TRR field with date/ccy overrides."""
    req = service.createRequest("ReferenceDataRequest")
    for t in tickers:
        req.getElement("securities").appendValue(t)
    req.getElement("fields").appendValue(field)
    ov = req.getElement("overrides")
    for fid, val in (("CUST_TRR_START_DT", start.strftime("%Y%m%d")),
                     ("CUST_TRR_END_DT", end.strftime("%Y%m%d")),
                     ("CUST_TRR_CRNCY", ccy)):
        e = ov.appendElement()
        e.setElement("fieldId", fid)
        e.setElement("value", val)
    session.sendRequest(req)
    out = {}
    def parse(secArr):
        for i in range(secArr.numValues()):
            sd = secArr.getValueAsElement(i)
            tk = sd.getElementAsString("security")
            fd = sd.getElement("fieldData")
            if fd.hasElement(field):
                try: out[tk] = fd.getElementAsFloat(field)
                except Exception: pass
    _drain(session, parse)
    return out

def fetch_px_hilo(session, service, tickers, cutoff):
    """PX_LAST + 52-week high/low dates -> {ticker: (price, 'H'|'L'|'')}."""
    req = service.createRequest("ReferenceDataRequest")
    for t in tickers:
        req.getElement("securities").appendValue(t)
    for f in ("PX_LAST", "HIGH_DT_52WEEK", "LOW_DT_52WEEK"):
        req.getElement("fields").appendValue(f)
    session.sendRequest(req)
    out = {}
    def asdate(fd, name):
        if not fd.hasElement(name):
            return None
        try:
            v = fd.getElementAsDatetime(name)
            return date(v.year, v.month, v.day)
        except Exception:
            return None
    def parse(secArr):
        for i in range(secArr.numValues()):
            sd = secArr.getValueAsElement(i)
            tk = sd.getElementAsString("security")
            fd = sd.getElement("fieldData")
            px = fd.getElementAsFloat("PX_LAST") if fd.hasElement("PX_LAST") else None
            hd, ld = asdate(fd, "HIGH_DT_52WEEK"), asdate(fd, "LOW_DT_52WEEK")
            flag = "H" if (hd and hd > cutoff) else ("L" if (ld and ld > cutoff) else "")
            out[tk] = (px, flag)
    _drain(session, parse)
    return out


def rnd(v, n=2):
    return round(v, n) if isinstance(v, (int, float)) else None


def main():
    if not SUPABASE_URL or not SUPABASE_KEY:
        log.error("SUPABASE_URL / SUPABASE_KEY missing from .env"); sys.exit(1)
    asof = date.today()
    if len(sys.argv) > 1:
        asof = datetime.strptime(sys.argv[1], "%Y-%m-%d").date()
    end = last_weekday(asof)
    cutoff = eomonth(end, -1)                    # prior month-end (Hi/Lo + MTD base)
    windows = [
        ("mtd",  eomonth(end, -1),             "CUST_TRR_RETURN_HOLDING_PER"),
        ("ytd",  date(end.year - 1, 12, 31),   "CUST_TRR_RETURN_HOLDING_PER"),
        ("y1",   years_before(end, 1),         "CUST_TRR_RETURN_HOLDING_PER"),
        ("y3pa", years_before(end, 3),         "CUST_TRR_RETURN_ANNUALIZED"),
        ("y5pa", years_before(end, 5),         "CUST_TRR_RETURN_ANNUALIZED"),
    ]
    # unique Bloomberg tickers (skip composite "." which has no ticker)
    tickers = sorted({norm(t) for t, ind, nm, ty in LAYOUT if ty != "composite"})
    log.info("Universe snapshot as at %s  (%d tickers)", end, len(tickers))

    session, service = start_session()
    try:
        trr = {}
        for key, start, field in windows:
            log.info("  %-4s  %s -> %s  [%s]", key, start, end, field)
            trr[key] = fetch_trr(session, service, tickers, field, start, end)
        pxh = fetch_px_hilo(session, service, tickers, cutoff)
    finally:
        session.stop()

    # carry forward the existing chart (stats + composite row values)
    chart = get_chart()
    if not chart:
        log.info("No %s chart yet — creating it in category '%s'.", CHART_TYPE, CATEGORY)
        chart = create_chart()
        if not chart:
            log.error("Could not create the Universe Check chart."); sys.exit(1)
    try:
        prev = json.loads(chart.get("image_data") or "{}")
    except Exception:
        prev = {}
    stats = prev.get("stats", {"shares_jse": 292, "aylett_universe": 117, "companies_listed": 115})
    prev_rows = {(r.get("name"), r.get("industry")): r for r in prev.get("rows", [])}

    rows = []
    for t, ind, nm, ty in LAYOUT:
        if ty == "composite":                    # internal Aylett figure — keep seeded
            old = prev_rows.get((nm, ind), {})
            rows.append({"ticker": t, "industry": ind, "name": nm, "hilo": "",
                         "price": old.get("price"), "mtd": old.get("mtd"), "ytd": old.get("ytd"),
                         "y1": old.get("y1"), "y3pa": old.get("y3pa"), "y5pa": old.get("y5pa"),
                         "type": ty})
            continue
        tk = norm(t)
        px, flag = pxh.get(tk, (None, ""))
        if ty == "fund":                         # funds show no Hi/Lo flag in the pack
            flag = ""
        rows.append({"ticker": t, "industry": ind, "name": nm, "hilo": flag,
                     "price": rnd(px), "mtd": rnd(trr["mtd"].get(tk)), "ytd": rnd(trr["ytd"].get(tk)),
                     "y1": rnd(trr["y1"].get(tk)), "y3pa": rnd(trr["y3pa"].get(tk)),
                     "y5pa": rnd(trr["y5pa"].get(tk)), "type": ty})

    snap = {"asof": end.isoformat(),
            "title": f"Aylett Universe Performance to {end.strftime('%d %b %Y')}",
            "stats": stats, "rows": rows}
    filled = sum(1 for r in rows if r["mtd"] is not None)
    log.info("Built %d rows (%d with returns). Writing to chart %s ...", len(rows), filled, chart["id"])
    patch_chart(chart["id"], json.dumps(snap, separators=(",", ":")))
    log.info("Done. Universe Check updated to %s.", end)


if __name__ == "__main__":
    main()
