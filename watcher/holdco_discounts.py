#!/usr/bin/env python3
"""
holdco_discounts.py (Invest-Pack) — refresh the "Hold Co Discount Tracker" bar
(pack p26) from the live Bloomberg NAV models James maintains.

The pack's discount bar is assembled in 3.1 Setting the Scene SA Equities.xlsx
("Data" sheet) from eight holdco discount-to-NAV figures, each computed from
Bloomberg in a model sheet:
    Naspers / Prosus  -> 3.1 "Data" D3 / D4   (from the Naspers NAV model)
    Melco Intl (HK200)-> 2026 - HoldCos.xlsx  'Melco Intl'!F10
    Remgro            -> 2026 - HoldCos.xlsx  'REM'!AH117
    Reinet            -> 2026 - HoldCos.xlsx  'RNI'!BI63
    HCI               -> 2026 - HoldCos.xlsx  'HCI  Copy'!L29
    GBL               -> 2026 - HoldCos.xlsx  'GBL New'!AO75
    Heineken          -> 3.1 "Data" D10       (HEIA/HEIO - 1, Bloomberg prices)

This reads those cells (the exact values the pack plots) and writes them to the
dashboard's cat_bar chart. It needs no Bloomberg API and no secret key — just the
public key and the two workbooks, which sync to this PC via SharePoint/OneDrive —
so James can double-click it from the laptop. The figures are as fresh as the last
time he refreshed the two books (the normal monthly pack workflow).
"""
from __future__ import annotations

import json
import os
import sys
import urllib.parse
import urllib.request
import warnings
from datetime import date

try:
    import openpyxl
except ImportError:
    print("ERROR: openpyxl not installed. Run:  py -3 -m pip install openpyxl", file=sys.stderr)
    sys.exit(1)
warnings.filterwarnings("ignore")

# Public (publishable) key — safe to embed; can write pack.charts only.
SUPABASE_URL = "https://knciqlbngtmsgmhnbfce.supabase.co"
KEY = "sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp"
CATEGORY = "Hold Cos"
TITLE = "Hold Co Discount Tracker"

HOME = os.path.expanduser("~")
RESEARCH = os.path.join(HOME, "Aylett & Co", "Research - Documents")
HOLDCOS_BOOK = os.path.join(RESEARCH, "Hold CO's", "2026 - HoldCos.xlsx")
EQ_BOOK = os.path.join(RESEARCH, "Process", "New order", "3. Equities",
                       "3.1 Setting the Scene SA Equities.xlsx")

# label -> (which book, sheet, cell). book 'HC' = HoldCos, 'EQ' = 3.1 Data sheet.
SOURCES = [
    ("Naspers",    "EQ", "Data", "D3"),
    ("Prosus",     "EQ", "Data", "D4"),
    ("Melco Intl", "HC", "Melco Intl", "F10"),
    ("Remgro",     "HC", "REM", "AH117"),
    ("Reinet",     "HC", "RNI", "BI63"),
    ("HCI",        "HC", "HCI  Copy", "L29"),
    ("GBL",        "HC", "GBL New", "AO75"),
    ("Heineken",   "EQ", "Data", "D10"),
]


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
    for p in (HOLDCOS_BOOK, EQ_BOOK):
        if not os.path.exists(p):
            print(f"ERROR: workbook not found:\n  {p}\n"
                  f"Make sure the Aylett 'Research - Documents' folder is synced on this PC.",
                  file=sys.stderr)
            sys.exit(1)

    hc = openpyxl.load_workbook(HOLDCOS_BOOK, read_only=True, data_only=True)
    eq = openpyxl.load_workbook(EQ_BOOK, read_only=True, data_only=True)

    rows = []
    for label, book, sheet, cell in SOURCES:
        wb = hc if book == "HC" else eq
        try:
            v = wb[sheet][cell].value
        except Exception as e:
            print(f"WARN: could not read {label} ({book} {sheet}!{cell}): {e}", file=sys.stderr)
            v = None
        if v is None:
            print(f"WARN: {label} is blank ({book} {sheet}!{cell}) — skipped.", file=sys.stderr)
            continue
        rows.append({"label": label, "value": round(float(v) * 100, 1)})
        print(f"  {label:<11} {round(float(v)*100,1):>6}%")

    if not rows:
        print("ERROR: no discount values read — nothing written.", file=sys.stderr)
        sys.exit(1)

    bar = {"asOf": date.today().isoformat(), "unit": "%", "rows": rows}
    img = json.dumps(bar, separators=(",", ":"))

    found = rest("GET", f"charts?category=eq.{urllib.parse.quote(CATEGORY)}"
                        f"&chart_type=eq.cat_bar&select=id&limit=1")
    if found:
        cid = found[0]["id"]
        rest("PATCH", f"charts?id=eq.{cid}", {"image_data": img, "title": TITLE})
        print(f"Updated discount bar (chart {cid}).")
    else:
        made = rest("POST", "charts", {
            "category": CATEGORY, "title": TITLE, "chart_type": "cat_bar",
            "in_pack": True, "pack_order": 26, "image_data": img})
        print(f"Created discount bar (chart {made[0]['id']}).")
    print("Done. Hard-reload the dashboard (Ctrl+Shift+R) to see it.")


if __name__ == "__main__":
    main()
