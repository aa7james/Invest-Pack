"""
Load the Economy section (World Indicators) series from the research workbook
  "6. Economy\\1. Economy.xlsm"  ->  sheet "6.1 Data Dump"
into the Economy instruments in Supabase (pack.pack_data).

Mirrors chicken_load_data.py: publishable key, idempotent (clears each series
first), monthly-reduced (month-end last value, stamped on the 1st so that the
ratio / spread charts line up on a common monthly axis). Computed series
(US Debt to GDP) are derived here; ratios / spreads / ERP are built in the app.

Run AFTER economy_migration.sql has created the instruments:
    py supabase/economy_load.py
Optionally pass the workbook path:
    py supabase/economy_load.py "C:\\path\\to\\1. Economy.xlsm"
"""
import os, sys, json, urllib.request, urllib.error, urllib.parse
from collections import OrderedDict

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'

DEFAULT_XLSM = (
    r"C:\Users\JamesWhitaker\Aylett & Co\Research - Documents"
    r"\Process\New order\6. Economy\1. Economy.xlsm"
)

# Workbook column header  ->  Supabase instrument name.
# (column headers are matched exactly against row 1 of "6.1 Data Dump")
WORLD = [
    ('CPI YOY',                                    'US CPI (YoY %)'),
    ('SA Prime Interest Rate',                     'SA Prime Rate'),
    ('US Prime Interest Rate',                     'US Prime Rate'),
    ('US Generic 10 year Yield',                   'US 10Y Yield'),
    ('S&P 500 Index - Earnings Yield',             'S&P 500 Earnings Yield'),
    ('US Generic 10 year Inflation Protected Yield', 'US 10Y Real Yield (TIPS)'),
    ('GS TR Commodity Index',                      'GS Commodity Index (TR)'),
    ('S&P 500 Index2',                             'S&P 500 Index'),
    ('World STock Market',                         'World Stock Market Index'),
    ('S&P 500 excluding Mag 7',                    'S&P 500 ex-Mag 7'),
    ('Mag 7',                                      'Mag 7 Index'),
    ('US GDP %',                                   'US GDP (YoY %)'),
    ('US Corporate Bond Yield Index',              'US Corporate Bond Yield'),
    ('US Junk Bond Yield Index',                   'US Junk Bond Yield'),
    ('US Budget Deficit % of GDP',                 'US Budget Deficit (% GDP)'),
    ('VIX Index',                                  'VIX Index'),
    ('Total US Debt',                              'US Total Public Debt ($m)'),
    ('Nominal US GDP',                             'US Nominal GDP ($bn)'),
    ('US Money Supply Growth',                     'US Money Supply Growth (YoY %)'),
    ('S&P 500 Operating Margin',                   'S&P 500 Operating Margin (%)'),
    ('S&P 500 Profit Margin',                      'S&P 500 Profit Margin (%)'),
    ('JALSH Operating Margin',                     'JALSH Operating Margin (%)'),
    ('JALSH Profit Margin',                        'JALSH Profit Margin (%)'),
]


def api(method, path, body=None, prefer=None):
    h = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json',
         'Accept-Profile': 'pack', 'Content-Profile': 'pack'}
    if prefer:
        h['Prefer'] = prefer
    d = json.dumps(body).encode('utf-8') if body is not None else None
    r = urllib.request.Request(URL + path, data=d, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=120) as resp:
            raw = resp.read().decode('utf-8')
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        print('HTTP %d %s: %s' % (e.code, path, e.read().decode('utf-8')[:300])); raise


def iid(name):
    # returns (id, source) or (None, None); only 'manual' instruments are writable
    # by the app key — Bloomberg-pulled ones are filled by the watcher instead.
    r = api('GET', '/rest/v1/instruments?select=id,source&name=eq.' + urllib.parse.quote(name))
    return (r[0]['id'], r[0].get('source')) if r else (None, None)


def daily(pairs):
    """pairs: list of (date, value) -> OrderedDict 'YYYY-MM-DD' -> value, keeping
    the workbook's full (weekday) daily resolution so daily-native series (yields,
    indices, VIX, FX) stay daily. Monthly/quarterly series come through as daily
    forward-filled rows, exactly like the Bloomberg pull and the Excel dump."""
    out = OrderedDict()
    for d, v in pairs:
        if d is None or v is None or v == '':
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        iso = '%04d-%02d-%02d' % (d.year, d.month, d.day)
        out[iso] = fv   # last write wins on a duplicated date
    return out


def seed(name, month_map):
    i, src = iid(name)
    if i is None:
        print('  SKIP (instrument missing): %s' % name)
        return False
    if src != 'manual':
        print('  SKIP (now %s-sourced, watcher fills it): %s' % (src, name))
        return False
    api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
    payload = [{'instrument_id': i, 'obs_date': d, 'value': v} for d, v in month_map.items()]
    for k in range(0, len(payload), 1000):
        api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
            body=payload[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
    print('  %-32s %6d days  (%s -> %s)' % (
        name, len(payload), payload[0]['obs_date'] if payload else '-',
        payload[-1]['obs_date'] if payload else '-'))
    return True


# SA Indicators daily series — sheet "6.2 Data Dump", column index (0=Date) -> name.
SA_SHEET = '6.2 Data Dump'
SA_MAP = {
    1: 'JSE VIX Index', 2: 'SA CDS 10Y', 3: 'SA CDS 5Y',
    4: 'JSE Industrials', 5: 'JSE Financials', 6: 'JSE Resources',
    7: 'JSE PE', 8: 'S&P 500 PE', 9: 'JSE P/B', 10: 'S&P 500 P/B', 11: 'Nikkei P/B',
    12: 'USDZAR', 13: 'ZAR Trade-Weighted Index',
}


def load_sa(wb):
    if SA_SHEET not in wb.sheetnames:
        print('  SKIP SA: sheet %r not found' % SA_SHEET)
        return
    ws = wb[SA_SHEET]
    raw = {idx: [] for idx in SA_MAP}
    for row in ws.iter_rows(min_row=2, values_only=True):
        d = row[0]
        if d is None:
            continue
        for idx in SA_MAP:
            if idx < len(row):
                raw[idx].append((d, row[idx]))
    for idx, name in SA_MAP.items():
        seed(name, daily(raw[idx]))


def cid(title):
    r = api('GET', '/rest/v1/charts?select=id&title=eq.' + urllib.parse.quote(title))
    return r[0]['id'] if r else None


def set_image(title, obj):
    i = cid(title)
    if i is None:
        print('  SKIP snapshot (chart missing): %s' % title)
        return
    api('PATCH', '/rest/v1/charts?id=eq.%d' % i, body={'image_data': json.dumps(obj)}, prefer='return=minimal')
    print('  snapshot -> %s' % title)


def load_currencies(wb):
    """Currencies Performance table (vs ZAR) from "6.2 Single Data Points":
    Name + Last Price + MTD/YTD/1/3/5/10/20Y returns, sorted by MTD desc."""
    sheet = '6.2 Single Data Points'
    if sheet not in wb.sheetnames:
        print('  SKIP currencies: sheet missing'); return
    ws = wb[sheet]
    g = [list(r) for r in ws.iter_rows(min_row=1, max_row=40, max_col=18, values_only=True)]
    def pv(r, i):
        v = r[i] if len(r) > i else None
        return round(v, 1) if isinstance(v, (int, float)) else None
    rows = []
    for r in g:
        tick = r[1] if len(r) > 1 else None
        name = r[2] if len(r) > 2 else None
        if not name or not isinstance(tick, str) or 'Curncy' not in tick:
            continue
        last = r[3] if len(r) > 3 else None
        rows.append([str(name).strip(),
                     round(last, 2) if isinstance(last, (int, float)) else last,
                     pv(r, 4), pv(r, 6), pv(r, 8), pv(r, 10), pv(r, 12), pv(r, 14), pv(r, 16)])
    rows.sort(key=lambda x: (x[2] if x[2] is not None else -999), reverse=True)
    set_image('Currencies Performance', {
        'columns': ['Name', 'Last Price', 'MTD', 'YTD', '1 Year', '3 Year', '5 Year', '10 Year', '20 Year'],
        'rows': rows, 'bars': True, 'barFrom': 2, 'pct': True,
    })


def load_snapshots(wb):
    """BCOM YTD bars + Mag 7 Forward P/E + S&P 500 total-return tables, from the
    '6.1Data Dump Single Data Points' sheet (point-in-time, stored as image_data)."""
    ws = wb['6.1Data Dump Single Data Points']
    g = [list(r) for r in ws.iter_rows(min_row=1, max_row=33, max_col=33, values_only=True)]
    # "as of" date = the current (second) price column's header (row 3, col 15);
    # col 14 is the year-start price used as the YTD base.
    hdr = g[2][15] if len(g) > 2 else None
    as_of = str(hdr)[:10] if hdr else '2026-11-06'

    # 1) Bloomberg Commodity Index — YTD % per commodity (label col 12, ytd col 16).
    rows = []
    for ri in range(4, 31):
        if ri >= len(g):
            break
        label, ytd = g[ri][12], g[ri][16]
        if label and isinstance(ytd, (int, float)):
            rows.append({'label': str(label).strip(), 'value': round(ytd * 100.0, 1)})
    set_image('Bloomberg Commodity Index', {'asOf': as_of, 'rows': rows})

    # 2) Mag 7 — Forward P/E = price / forward EPS (companies cols 1..8).
    names = g[0][1:9]
    price, eps1, eps2 = g[3][1:9], g[4][1:9], g[5][1:9]
    disp = {'S&P 500 Index': 'S&P 500'}
    pe_rows = []
    for k, nm in enumerate(names):
        if nm is None:
            continue
        p, e1, e2 = price[k], eps1[k], eps2[k]
        r1 = round(p / e1) if (p and e1) else ''
        r2 = round(p / e2) if (p and e2) else ''
        pe_rows.append([disp.get(nm, nm), r1, r2])
    set_image('Mag 7 — Forward P/E', {
        'columns': ['Company', '1 Year Forward P/E', '2 Year Forward P/E'],
        'rows': pe_rows, 'highlight': ['S&P 500'],
    })

    # 3) S&P 500 Total Return by Year (label col 22, values cols 25..32).
    year_hdr = [str(g[5][c]).replace('YTD', ' YTD') for c in range(25, 33)]
    tr_labels = {'S&P500': 'S&P 500', 'Mag 7 Only': 'Mag 7 Only', 'S&P Ex Mag 7': 'S&P 500 ex-Mag 7'}
    tr_rows = []
    for ri in range(6, 9):
        lbl = g[ri][22]
        if not lbl:
            continue
        vals = [round(g[ri][c] * 100) if isinstance(g[ri][c], (int, float)) else '' for c in range(25, 33)]
        tr_rows.append([tr_labels.get(str(lbl).strip(), str(lbl).strip())] + vals)
    set_image('S&P 500 Total Return by Year', {
        'columns': ['Total Return Per Year'] + year_hdr, 'rows': tr_rows, 'pct': True,
    })


def main():
    import openpyxl
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_XLSM
    print('Reading %s' % path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb['6.1 Data Dump']

    header = [c.value for c in next(ws.iter_rows(min_row=1, max_row=1))]
    col_of = {h: idx for idx, h in enumerate(header)}
    DATE = 0

    # Collect the columns we need in one pass.
    wanted = {h: col_of[h] for h, _ in WORLD if h in col_of}
    missing = [h for h, _ in WORLD if h not in col_of]
    if missing:
        print('WARNING: columns not found in sheet: %s' % missing)
    raw = {h: [] for h in wanted}
    for row in ws.iter_rows(min_row=2, values_only=True):
        d = row[DATE]
        if d is None:
            continue
        for h, idx in wanted.items():
            raw[h].append((d, row[idx]))

    print('\nSeeding World Indicators (daily):')
    dailies = {}
    for header_name, inst_name in WORLD:
        if header_name not in raw:
            print('  SKIP (no column): %s' % inst_name)
            continue
        m = daily(raw[header_name])
        dailies[inst_name] = m
        seed(inst_name, m)

    # Computed: US Debt to GDP (%) = Total Debt($m)/1000 / Nominal GDP($bn) * 100
    debt = dailies.get('US Total Public Debt ($m)', {})
    gdp = dailies.get('US Nominal GDP ($bn)', {})
    d2g = OrderedDict()
    for ds in sorted(set(debt) & set(gdp)):
        g = gdp[ds]
        if g:
            d2g[ds] = (debt[ds] / 1000.0) / g * 100.0
    if d2g:
        seed('US Debt to GDP (%)', d2g)

    print('\nSeeding SA Indicators (daily):')
    load_sa(wb)

    print('\nSnapshots (BCOM YTD, Forward P/E, Total Return):')
    load_snapshots(wb)

    print('\nSA snapshots (Currencies Performance):')
    load_currencies(wb)

    print('\ndone - Economy World + SA loaded')


if __name__ == '__main__':
    main()
