#!/usr/bin/env python3
"""
naspers_tracker.py (Invest-Pack) — refresh the "Naspers / Prosus Discount to NAV"
tracker (pack p22) from the live Bloomberg NAV model.

The discount history is computed in 3.1 Setting the Scene SA Equities.xlsx, sheet
"Naspers": each row is a date (col B) with the model's NAV/price premium for
Naspers (col BE) and Prosus (col BF), both built from Bloomberg prices (Tencent
700 HK, Delivery Hero, VK/Mail, Trip.com, NPN, PRX + FX) in the "Naspers BLP Data"
sheet. The plotted discount-to-NAV is  x / (1 + x)  where x is that premium
(e.g. BE = 0.84 -> 0.84/1.84 = 46% discount). This reads the whole BE/BF series,
converts to discount %, month-end-samples it, and writes it to the dashboard's
json_line chart.

No Bloomberg API / secret key needed — just the public key + the synced workbook —
so refresh_naspers_tracker.bat runs one-click from the laptop. The series is only
as current as the last time the "Naspers" model was recalced in Excel on the
Bloomberg PC; re-open + refresh that book to extend the tracker to today.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.parse
import urllib.request
import zipfile
from datetime import date, timedelta

# Public (publishable) key — safe to embed; writes pack.charts only.
SUPABASE_URL = "https://knciqlbngtmsgmhnbfce.supabase.co"
KEY = "sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp"
CATEGORY = "Hold Cos"
TITLE = "Naspers / Prosus Discount to NAV"
PACK_ORDER = 21
RETIRE_TITLES = {"Naspers (NPN) Discount to NAV", "Prosus (PRX) Discount to NAV"}

HOME = os.path.expanduser("~")
EQ_BOOK = os.path.join(HOME, "Aylett & Co", "Research - Documents", "Process",
                       "New order", "3. Equities", "3.1 Setting the Scene SA Equities.xlsx")

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def col_of(ref):
    return re.match(r"[A-Z]+", ref).group()


def serial_to_iso(s):
    try:
        return (date(1899, 12, 30) + timedelta(days=int(float(s)))).isoformat()
    except Exception:
        return None


def read_naspers_series(path):
    """-> list of (iso_date, BE, BF) from the 'Naspers' sheet, in row order."""
    z = zipfile.ZipFile(path)
    wb = z.read("xl/workbook.xml").decode("utf-8", "ignore")
    rels = z.read("xl/_rels/workbook.xml.rels").decode("utf-8", "ignore")
    relmap = dict(re.findall(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels))
    target = None
    for nm, rid in re.findall(r'<sheet[^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        if nm == "Naspers":
            tgt = relmap[rid]
            target = tgt if tgt.startswith("xl/") else "xl/" + tgt.lstrip("/")
            break
    if not target:
        raise RuntimeError("'Naspers' sheet not found in workbook.")

    import xml.etree.ElementTree as ET
    out = []
    cur = {}
    cur_row = None
    with z.open(target) as f:
        for ev, el in ET.iterparse(f, events=("end",)):
            if el.tag == NS + "c":
                ref = el.get("r")
                if ref:
                    c = col_of(ref)
                    if c in ("B", "BE", "BF"):
                        rn = int(ref[len(c):])
                        if rn != cur_row:
                            if cur.get("B") is not None:
                                out.append(cur)
                            cur = {}
                            cur_row = rn
                        v = el.find(NS + "v")
                        # B is a date serial (not a shared string); BE/BF are numbers
                        if v is not None and el.get("t") != "s":
                            cur[c] = v.text
                el.clear()
        if cur.get("B") is not None:
            out.append(cur)

    series = []
    for r in out:
        iso = serial_to_iso(r.get("B"))
        if not iso:
            continue
        def num(x):
            try:
                return float(x)
            except Exception:
                return None
        series.append((iso, num(r.get("BE")), num(r.get("BF"))))
    return series


def discount(x):
    """x = NAV/price premium -> discount-to-NAV %, i.e. x/(1+x)*100. None if n/a."""
    if x is None or x <= -0.999:
        return None
    return round(x / (1.0 + x) * 100.0, 1)


def month_end_sample(points):
    """points: list of (iso, value). Keep the last point in each calendar month."""
    keep = {}
    for iso, v in points:
        if v is None:
            continue
        keep[iso[:7]] = [iso, v]      # later rows overwrite earlier in same month
    return [kv for _, kv in sorted(keep.items())]


def rest(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    h = {"apikey": KEY, "Authorization": f"Bearer {KEY}",
         "Accept-Profile": "pack", "Content-Profile": "pack"}
    if data is not None:
        h["Content-Type"] = "application/json"
        h["Prefer"] = "return=representation"
    r = urllib.request.Request(f"{SUPABASE_URL}/rest/v1/{path}", data=data, headers=h, method=method)
    with urllib.request.urlopen(r) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else []


def main():
    if not os.path.exists(EQ_BOOK):
        print(f"ERROR: workbook not found:\n  {EQ_BOOK}\n"
              f"Make sure the Aylett 'Research - Documents' folder is synced here.", file=sys.stderr)
        sys.exit(1)

    rows = read_naspers_series(EQ_BOOK)
    npn = month_end_sample([(iso, discount(be)) for iso, be, bf in rows])
    prx = month_end_sample([(iso, discount(bf)) for iso, be, bf in rows])
    if not npn:
        print("ERROR: no NPN discount points read — nothing written.", file=sys.stderr)
        sys.exit(1)
    asof = max(npn[-1][0], prx[-1][0] if prx else npn[-1][0])
    print(f"NPN points: {len(npn)}  (latest {npn[-1][0]} = {npn[-1][1]}%)")
    print(f"PRX points: {len(prx)}  (latest {prx[-1][0] if prx else 'n/a'}"
          f"{' = ' + str(prx[-1][1]) + '%' if prx else ''})")

    payload = {
        "asOf": asof, "unit": "%",
        "series": [
            {"name": "Naspers (NPN)", "color": "#4f8cff", "points": npn},
            {"name": "Prosus (PRX)", "color": "#35c78a", "points": prx},
        ],
    }
    img = json.dumps(payload, separators=(",", ":"))

    # retire the old pasted-image panels
    for c in rest("GET", f"charts?category=eq.{urllib.parse.quote(CATEGORY)}"
                         f"&chart_type=eq.image&select=id,title"):
        if c["title"] in RETIRE_TITLES:
            rest("DELETE", f"chart_series?chart_id=eq.{c['id']}")
            rest("DELETE", f"charts?id=eq.{c['id']}")
            print(f"retired image panel {c['id']} {c['title']}")

    found = rest("GET", f"charts?category=eq.{urllib.parse.quote(CATEGORY)}"
                        f"&chart_type=eq.json_line&title=eq.{urllib.parse.quote(TITLE)}&select=id&limit=1")
    if found:
        cid = found[0]["id"]
        rest("PATCH", f"charts?id=eq.{cid}", {"image_data": img})
        print(f"Updated tracker (chart {cid}).")
    else:
        made = rest("POST", "charts", {
            "category": CATEGORY, "title": TITLE, "chart_type": "json_line",
            "in_pack": True, "pack_order": PACK_ORDER, "image_data": img})
        print(f"Created tracker (chart {made[0]['id']}).")
    print("Done. Hard-reload the dashboard (Ctrl+Shift+R) to see it.")


if __name__ == "__main__":
    main()
