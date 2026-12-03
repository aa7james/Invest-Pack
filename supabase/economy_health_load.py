"""
Economy -> SA Health Monitor (section 6.3): seed the data and build all six charts.

Reads 1. Economy.xlsm ("6.3 Data" + "6.3 Non BB Data ") and loads:
  1. Real vs Nominal GDP            (value, 2 lines)   - 6.3 Data B/C, quarterly %
  2. SA Budget Balance % GDP        (bar)              - 6.3 Data F, quarterly %
  3. The Primary Balance (% GDP)    (value line)       - 6.3 Data N, annual %
  4. Outstanding Debt to GDP Ratio  (bar)              - 6.3 Data K x100, quarterly %
  5. Public Sector Debt Profile     (cat_bar snapshot) - 6.3 Non BB A/I, Rbn by maturity
  6. Historical Govt Bond Ownership (value, 6 lines)   - 6.3 Non BB Z/AA..AF, monthly %

The four macro series are also Bloomberg-wired (watcher refreshes them); Debt-to-GDP
and the ownership shares are loader-filled. Run economy_health_migration.sql ONCE first.
Run:  py supabase/economy_health_load.py  [optional path to the .xlsm]
Idempotent: re-seeds data and rebuilds the six charts.
"""
import sys, json, datetime, urllib.request, urllib.error, urllib.parse
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
import openpyxl

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'
XLSM = sys.argv[1] if len(sys.argv) > 1 else \
    r'C:/Users/JamesWhitaker/Aylett & Co/Research - Documents/Process/New order/6. Economy/1. Economy.xlsm'
CAT = 'SA Health Monitor'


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
        print('ERROR: instrument "%s" missing - run economy_health_migration.sql first.' % name)
        sys.exit(1)
    return r[0]['id'], r[0].get('source')


def seed(name, pairs):
    i, src = iid(name)
    if src != 'manual':
        print('  SKIP (now %s-sourced): %s' % (src, name)); return
    api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
    payload = [{'instrument_id': i, 'obs_date': d, 'value': v} for d, v in pairs]
    for k in range(0, len(payload), 1000):
        api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
            body=payload[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
    print('  %-34s %4d pts  (%s -> %s)' % (name, len(payload),
          payload[0]['obs_date'] if payload else '-', payload[-1]['obs_date'] if payload else '-'))


# ---------- read the workbook ----------
def iso(d):
    return d.strftime('%Y-%m-%d') if isinstance(d, (datetime.datetime, datetime.date)) else d


def read_data():
    wb = openpyxl.load_workbook(XLSM, data_only=True, read_only=True)
    ws = wb['6.3 Data']
    G = [list(r) for r in ws.iter_rows(min_row=1, max_row=140, max_col=14, values_only=True)]

    def col(dc, vc, scale=1.0):
        out = []
        for r in range(1, len(G)):
            d, v = G[r][dc], G[r][vc]
            if isinstance(d, (datetime.datetime, datetime.date)) and isinstance(v, (int, float)):
                out.append((iso(d), round(v * scale, 4)))
        return out

    data = {
        'SA Real GDP Growth': col(0, 1),
        'SA Nominal GDP Growth': col(0, 2),
        'SA Budget Balance % GDP': col(4, 5),
        'SA Nominal Government Debt': col(7, 8),      # I: debt level (Rm)
        'SA Nominal GDP Level': col(7, 9),            # J: nominal GDP level (Rm)
        'SA Primary Balance % GDP': col(12, 13),
    }

    ws2 = wb['6.3 Non BB Data ']
    N = [list(r) for r in ws2.iter_rows(min_row=1, max_row=190, max_col=33, values_only=True)]
    # debt profile: A labels / I Rbn (rows 3-30)
    prof = []
    for r in range(2, 30):
        lab, val = N[r][0], N[r][8]
        if lab not in (None, '') and isinstance(val, (int, float)):
            prof.append({'label': str(lab), 'value': round(val / 1e9, 1)})
    prof_asof = iso(N[0][24]) if isinstance(N[0][24], (datetime.datetime, datetime.date)) else None
    # ownership: Z dates / AA..AF shares (cols 26-31), rows 2-187
    own_names = {26: 'Govt Bonds: Non-residents', 27: 'Govt Bonds: Banks', 28: 'Govt Bonds: Insurers',
                 29: 'Govt Bonds: Local Pension Funds', 30: 'Govt Bonds: Unit Trusts & Hedge Funds',
                 31: 'Govt Bonds: Other'}
    own = {nm: [] for nm in own_names.values()}
    for r in range(1, 187):
        d = N[r][25]
        if not isinstance(d, (datetime.datetime, datetime.date)):
            continue
        for ci, nm in own_names.items():
            v = N[r][ci]
            if isinstance(v, (int, float)):
                own[nm].append((iso(d), round(v * 100, 2)))
    return data, prof, prof_asof, own


# ---------- chart building ----------
def rebuild_charts(prof, prof_asof):
    PROFILE_TITLE = 'Public Sector Debt Profile (Domestic Bonds Only)'
    # Display order matches the pack sheet top-to-bottom (chart anchors in
    # "6.3 SA Health Monitor"): GDP, Budget, Debt/GDP, Primary Balance, Debt Profile,
    # Ownership. cat_bar carries image_data and has no series (roles = None).
    CHARTS = [
        ('Real vs Nominal GDP', 'value', [
            ('series', 'SA Real GDP Growth'), ('series', 'SA Nominal GDP Growth')]),
        ('SA Budget Balance % GDP', 'bar', [('series', 'SA Budget Balance % GDP')]),
        ('Outstanding Debt to GDP Ratio', 'ratio_bar', [
            ('spread_a', 'SA Nominal Government Debt'), ('spread_b', 'SA Nominal GDP Level')]),
        ('The Primary Balance (% GDP)', 'value', [('series', 'SA Primary Balance % GDP')]),
        (PROFILE_TITLE, 'cat_bar', None),
        ('Historical Government Bond Ownership', 'value', [
            ('series', 'Govt Bonds: Non-residents'), ('series', 'Govt Bonds: Banks'),
            ('series', 'Govt Bonds: Insurers'), ('series', 'Govt Bonds: Local Pension Funds'),
            ('series', 'Govt Bonds: Unit Trusts & Hedge Funds'), ('series', 'Govt Bonds: Other')]),
    ]
    titles = {t for t, _, _ in CHARTS}
    existing = api('GET', '/rest/v1/charts?select=id,title,pack_order')
    for c in [c for c in existing if c['title'] in titles]:
        api('DELETE', '/rest/v1/charts?id=eq.%d' % c['id'], prefer='return=minimal')
    order = max([c['pack_order'] for c in existing], default=0)
    img = json.dumps({'asOf': prof_asof, 'unit': 'Rbn', 'rows': prof})

    for title, ctype, roles in CHARTS:
        order += 1
        body = {'title': title, 'chart_type': ctype, 'category': CAT, 'time_range': 'ALL',
                'in_pack': True, 'pack_order': order}
        if ctype == 'cat_bar':
            body['image_data'] = img
        ins = api('POST', '/rest/v1/charts', prefer='return=representation', body=body)
        cid = ins[0]['id']
        if roles:
            api('POST', '/rest/v1/chart_series', prefer='return=minimal',
                body=[{'chart_id': cid, 'instrument_id': iid(nm)[0], 'role': role, 'sort_order': i}
                      for i, (role, nm) in enumerate(roles)])
        print('  built chart:', title)


def main():
    print('reading', XLSM)
    data, prof, prof_asof, own = read_data()
    for name, pairs in data.items():
        seed(name, pairs)
    for name, pairs in own.items():
        seed(name, pairs)
    rebuild_charts(prof, prof_asof)
    print('done - SA Health Monitor: 6 charts')


if __name__ == '__main__':
    main()
