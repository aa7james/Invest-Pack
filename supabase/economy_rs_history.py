"""
Back-fill the SA sector indices with their long monthly history (1960-2005) so the
Relative Strength of SA Indices chart runs from 1960, like the pack's Excel chart.

The pack workbook (1. Economy.xlsm, sheet "6.2 Data") carries monthly index levels
for Industrials (cols A/B), Financials (E/F) and Resources (I/J) back to Jan 1960.
Those are the SAME indices, on the SAME scale, as the Bloomberg daily series already
in Supabase (verified at 2005/2010 overlap). So we load ONLY the pre-2005-12 months
here; the Bloomberg daily data (from Dec 2005) takes over seamlessly after that, and
the watcher never touches these older rows.

Instruments 191/192/193 are source='manual', so the app key may write them.
Run: py supabase/economy_rs_history.py   (idempotent — upserts by date)
"""
import sys, json, datetime, urllib.request, urllib.error, urllib.parse
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
import openpyxl

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'
XLSM = r'C:/Users/JamesWhitaker/Aylett & Co/Research - Documents/Process/New order/6. Economy/1. Economy.xlsm'
CUTOFF = '2005-12-01'   # load Excel months strictly before this; Bloomberg owns the rest

NAMES = {'JSE Industrials': (0, 1), 'JSE Financials': (4, 5), 'JSE Resources': (8, 9)}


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
    r = api('GET', '/rest/v1/instruments?select=id,source&name=eq.' + urllib.parse.quote(name))
    if not r:
        print('ERROR: instrument "%s" missing' % name); sys.exit(1)
    return r[0]['id'], r[0].get('source')


def read_excel():
    wb = openpyxl.load_workbook(XLSM, data_only=True, read_only=True)
    ws = wb['6.2 Data']
    cols = {name: [] for name in NAMES}
    for row in ws.iter_rows(min_row=21, max_row=1004, max_col=11, values_only=True):
        for name, (dc, pc) in NAMES.items():
            d, p = row[dc], row[pc]
            if isinstance(d, (datetime.datetime, datetime.date)) and isinstance(p, (int, float)):
                iso = d.strftime('%Y-%m-%d')
                if iso < CUTOFF:
                    cols[name].append((iso, round(float(p), 4)))
    return cols


def main():
    cols = read_excel()
    for name, pairs in cols.items():
        i, src = iid(name)
        if src != 'manual':
            print('  SKIP (now %s-sourced): %s' % (src, name)); continue
        # remove any existing pre-cutoff rows, then insert the Excel history
        api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d&obs_date=lt.%s' % (i, CUTOFF),
            prefer='return=minimal')
        payload = [{'instrument_id': i, 'obs_date': d, 'value': v} for d, v in pairs]
        for k in range(0, len(payload), 1000):
            api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
                body=payload[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
        print('  %-18s %4d months  %s -> %s' % (name, len(payload),
              payload[0]['obs_date'] if payload else '-', payload[-1]['obs_date'] if payload else '-'))
    print('done - SA index history back-filled to 1960')


if __name__ == '__main__':
    main()
