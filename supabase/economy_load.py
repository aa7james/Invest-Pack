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
    r = api('GET', '/rest/v1/instruments?select=id&name=eq.' + urllib.parse.quote(name))
    return r[0]['id'] if r else None


def monthly(pairs):
    """pairs: list of (date, value) -> OrderedDict 'YYYY-MM-01' -> last value in month."""
    out = OrderedDict()
    for d, v in pairs:
        if d is None or v is None or v == '':
            continue
        try:
            fv = float(v)
        except (TypeError, ValueError):
            continue
        ym = '%04d-%02d-01' % (d.year, d.month)
        out[ym] = fv   # later rows overwrite -> month-end last value
    return out


def seed(name, month_map):
    i = iid(name)
    if i is None:
        print('  SKIP (instrument missing): %s' % name)
        return False
    api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
    payload = [{'instrument_id': i, 'obs_date': d, 'value': v} for d, v in month_map.items()]
    for k in range(0, len(payload), 1000):
        api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
            body=payload[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
    print('  %-32s %5d months  (%s -> %s)' % (
        name, len(payload), payload[0]['obs_date'] if payload else '-',
        payload[-1]['obs_date'] if payload else '-'))
    return True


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

    print('\nSeeding World Indicators:')
    monthlies = {}
    for header_name, inst_name in WORLD:
        if header_name not in raw:
            print('  SKIP (no column): %s' % inst_name)
            continue
        m = monthly(raw[header_name])
        monthlies[inst_name] = m
        seed(inst_name, m)

    # Computed: US Debt to GDP (%) = Total Debt($m)/1000 / Nominal GDP($bn) * 100
    debt = monthlies.get('US Total Public Debt ($m)', {})
    gdp = monthlies.get('US Nominal GDP ($bn)', {})
    d2g = OrderedDict()
    for ym in sorted(set(debt) & set(gdp)):
        g = gdp[ym]
        if g:
            d2g[ym] = (debt[ym] / 1000.0) / g * 100.0
    if d2g:
        seed('US Debt to GDP (%)', d2g)

    print('\ndone - Economy World Indicators loaded')


if __name__ == '__main__':
    main()
