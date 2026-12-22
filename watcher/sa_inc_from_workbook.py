#!/usr/bin/env python3
"""
sa_inc_from_workbook.py (Invest-Pack) — rebuild the two SA Inc charts (now in the
SA Equities pack section) straight from James's own Bloomberg workbook:

    3.2 Setting the Scene SA Equities.xlsx

read-only, from the laptop, using the PUBLIC key (no Bloomberg API, no secret key):
  * "SA Inc Equally-Weighted Indexed Return vs All Share" (chart 361) -> json_line
    combo: SA INC indexed + JALSHTR indexed as lines (right axis), Diff as a grey
    area (left axis). Source: BB DATA sheet, cols A/C/D/F from row 7.
  * "SA Inc Drivers" (chart 362) -> table with diverging bars, ranked by cumulative
    total return. Source: SA INC STOCKS sheet (left B/C/D + right F/G/H from row 6).

The workbook is Bloomberg-pulled and refreshed by James; this reads the computed
output cells (same pattern as holdco_discounts.py). Re-run after he refreshes it.
"""
import datetime, json, os, re, sys, urllib.request, urllib.parse, zipfile
import xml.etree.ElementTree as ET

WB = os.path.expanduser(
    r"~/Aylett & Co/Research - Documents/Process/New order/3. Equities/3.2 Setting the Scene SA Equities.xlsx")
SUPABASE_URL = "https://knciqlbngtmsgmhnbfce.supabase.co"
PUBLIC_KEY = "sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp"
BASE = f"{SUPABASE_URL}/rest/v1"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

IDX_TITLE = "SA Inc Equally-Weighted Indexed Return vs All Share"
DRV_TITLE = "SA Inc Drivers"


def serial_to_iso(s):
    try:
        return (datetime.date(1899, 12, 30) + datetime.timedelta(days=int(round(float(s))))).isoformat()
    except Exception:
        return None


def colof(ref):
    return re.match(r"[A-Z]+", ref).group()


def load_sheets(z):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    relmap = {r.get("Id"): r.get("Target") for r in rels}
    out = {}
    for s in wb.iter(NS + "sheet"):
        tgt = relmap.get(s.get(RID + "id"), "")
        if tgt.startswith("worksheets/"):
            out[s.get("name")] = "xl/" + tgt
    return out


def shared_strings(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    r = ET.fromstring(z.read("xl/sharedStrings.xml"))
    return ["".join(t.text or "" for t in si.iter(NS + "t")) for si in r.iter(NS + "si")]


def read_rows(z, path, sst, want_cols, first_row):
    """Return {rownum: {col: value}} for the wanted columns, rows >= first_row."""
    root = ET.fromstring(z.read(path))
    rows = {}
    for row in root.iter(NS + "row"):
        rn = int(row.get("r"))
        if rn < first_row:
            continue
        for c in row.iter(NS + "c"):
            ref = c.get("r")
            col = colof(ref)
            if col not in want_cols:
                continue
            v = c.find(NS + "v")
            if v is None:
                continue
            val = sst[int(v.text)] if c.get("t") == "s" else v.text
            rows.setdefault(rn, {})[col] = val
    return rows


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def build_indexed(z, sst, sheet_path):
    rows = read_rows(z, sheet_path, sst, {"A", "C", "D", "F"}, first_row=7)
    sa, jal, diff = [], [], []
    for rn in sorted(rows):
        r = rows[rn]
        iso = serial_to_iso(r.get("A"))
        if not iso:
            continue
        if num(r.get("C")) is not None:
            sa.append([iso, round(num(r["C"]), 4)])
        if num(r.get("F")) is not None:
            jal.append([iso, round(num(r["F"]), 4)])
        if num(r.get("D")) is not None:
            diff.append([iso, round(num(r["D"]), 4)])
    as_of = sa[-1][0] if sa else (jal[-1][0] if jal else None)
    return {
        "asOf": as_of, "unit": "",
        "series": [
            {"name": "Diff", "color": "#8893a8", "type": "area", "axis": "left", "points": diff},
            {"name": "SA INC", "color": "#1f3b73", "type": "line", "axis": "right", "points": sa},
            {"name": "JALSHTR", "color": "#c0504d", "type": "line", "axis": "right", "points": jal},
        ],
    }, len(sa)


def build_drivers(z, sst, sheet_path):
    rows = read_rows(z, sheet_path, sst, {"B", "C", "D", "F", "G", "H"}, first_row=6)
    recs = []
    for rn in sorted(rows):
        r = rows[rn]
        if r.get("B") and num(r.get("D")) is not None:
            recs.append([r["B"], r.get("C", ""), round(num(r["D"]), 1)])
        if r.get("F") and num(r.get("H")) is not None:
            recs.append([r["F"], r.get("G", ""), round(num(r["H"]), 1)])
    recs.sort(key=lambda x: x[2], reverse=True)
    return {
        "columns": ["Ticker", "Name", "Cumulative Total Return"],
        "rows": recs, "bars": True, "barFrom": 2,
    }, len(recs)


def req(method, path, body=None):
    headers = {"apikey": PUBLIC_KEY, "Content-Profile": "pack", "Accept-Profile": "pack",
               "Content-Type": "application/json", "Prefer": "return=representation"}
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(f"{BASE}/{path}", data=data, method=method, headers=headers)
    with urllib.request.urlopen(r) as resp:
        txt = resp.read().decode()
        return json.loads(txt) if txt else []


def patch_chart(title, chart_type, image_obj):
    got = req("GET", f"charts?title=eq.{urllib.parse.quote(title)}&select=id,category")
    if not got:
        print(f"  !! chart '{title}' not found — skipped."); return
    cid = got[0]["id"]
    req("PATCH", f"charts?id=eq.{cid}",
        {"chart_type": chart_type, "image_data": json.dumps(image_obj), "in_pack": True})
    print(f"  updated '{title}' (id {cid}) -> {chart_type}, category {got[0]['category']}")


def main():
    if not os.path.exists(WB):
        print("Workbook not found:", WB); sys.exit(1)
    z = zipfile.ZipFile(WB)
    sheets = load_sheets(z)
    sst = shared_strings(z)
    bb = sheets.get("BB DATA")
    stocks = sheets.get("SA INC STOCKS")
    if not bb or not stocks:
        print("Expected sheets missing. Found:", list(sheets)); sys.exit(1)

    idx_obj, n_idx = build_indexed(z, sst, bb)
    drv_obj, n_drv = build_drivers(z, sst, stocks)
    print(f"Indexed series: {n_idx} daily points (asOf {idx_obj['asOf']}). Drivers: {n_drv} names.")

    patch_chart(IDX_TITLE, "json_line", idx_obj)
    patch_chart(DRV_TITLE, "table", drv_obj)
    print("Done. Hard-reload the dashboard (Ctrl+Shift+R).")


if __name__ == "__main__":
    main()
