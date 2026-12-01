"""
Monthly one-click update for the two hand-maintained SA Health Monitor charts:
  - Public Sector Debt Profile  (the maturity table you refresh each month)
  - Historical Government Bond Ownership  (the new month's row you add)

Both live in 1. Economy.xlsm, sheet "6.3 Non BB Data ". You keep that workbook up to
date as usual; this reads it and pushes the two datasets to the dashboard. It copies
the workbook to a temp file first, so it works even while Excel has it open, and it
touches ONLY these two charts' data - it does not rebuild the charts, so any pack
comments stay put.

Double-click "Update SA Health Data.bat", or run:  py supabase/health_manual_update.py
"""
import sys, os, json, ctypes, tempfile, datetime, urllib.request, urllib.error, urllib.parse
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
import openpyxl

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'
XLSM = r'C:/Users/JamesWhitaker/Aylett & Co/Research - Documents/Process/New order/6. Economy/1. Economy.xlsm'
PROFILE_TITLE = 'Public Sector Debt Profile (Domestic Bonds Only)'
OWN_NAMES = {26: 'Govt Bonds: Non-residents', 27: 'Govt Bonds: Banks', 28: 'Govt Bonds: Insurers',
             29: 'Govt Bonds: Local Pension Funds', 30: 'Govt Bonds: Unit Trusts & Hedge Funds',
             31: 'Govt Bonds: Other'}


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
        print('  HTTP %d %s: %s' % (e.code, path, e.read().decode('utf-8')[:200])); raise


def iid(name):
    r = api('GET', '/rest/v1/instruments?select=id,source&name=eq.' + urllib.parse.quote(name))
    if not r:
        print('  ERROR: instrument "%s" missing - run economy_health_migration.sql first.' % name)
        sys.exit(1)
    return r[0]['id'], r[0].get('source')


def iso(d):
    return d.strftime('%Y-%m-%d') if isinstance(d, (datetime.datetime, datetime.date)) else d


def main():
    if not os.path.exists(XLSM):
        print('Could not find the workbook at:\n  %s' % XLSM); sys.exit(1)
    tmp = os.path.join(tempfile.gettempdir(), 'economy_health_tmp.xlsm')
    # Copy via the Windows API, which can read the workbook even while Excel has it
    # open (a plain Python copy is refused by Excel's lock).
    if not ctypes.windll.kernel32.CopyFileW(ctypes.c_wchar_p(XLSM), ctypes.c_wchar_p(tmp), False):
        print('Could not read the workbook (is it on a drive you can access?).'); sys.exit(1)
    wb = openpyxl.load_workbook(tmp, data_only=True, read_only=True)
    N = [list(r) for r in wb['6.3 Non BB Data '].iter_rows(min_row=1, max_row=400, max_col=33, values_only=True)]

    # --- Debt profile (maturity table): A labels / I Rbn, rows 3-30 ---
    prof = []
    for r in range(2, 30):
        lab, v = N[r][0], N[r][8]
        if lab not in (None, '') and isinstance(v, (int, float)):
            prof.append({'label': str(lab), 'value': round(v / 1e9, 1)})
    asof = iso(N[0][24]) if isinstance(N[0][24], (datetime.datetime, datetime.date)) else None
    ch = api('GET', '/rest/v1/charts?select=id&title=eq.' + urllib.parse.quote(PROFILE_TITLE))
    if ch:
        api('PATCH', '/rest/v1/charts?id=eq.%d' % ch[0]['id'],
            body={'image_data': json.dumps({'asOf': asof, 'unit': 'Rbn', 'rows': prof})},
            prefer='return=minimal')
        print('  Debt Profile: %d maturity buckets (as at %s)' % (len(prof), asof))
    else:
        print('  WARNING: "%s" chart not found - skipped.' % PROFILE_TITLE)

    # --- Ownership: Z dates / AA..AF shares, every month present ---
    for ci, name in OWN_NAMES.items():
        i, src = iid(name)
        pairs = []
        for r in range(1, len(N)):
            d, v = N[r][25], N[r][ci]
            if isinstance(d, (datetime.datetime, datetime.date)) and isinstance(v, (int, float)):
                pairs.append({'instrument_id': i, 'obs_date': iso(d), 'value': round(v * 100, 2)})
        if not pairs:
            continue
        api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
        for k in range(0, len(pairs), 1000):
            api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
                body=pairs[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
        print('  %-38s %d months (latest %s)' % (name, len(pairs), pairs[-1]['obs_date']))

    try:
        os.remove(tmp)
    except Exception:
        pass
    print('\nDone - the two SA Health Monitor charts are updated. Refresh the dashboard to see them.')


if __name__ == '__main__':
    main()
