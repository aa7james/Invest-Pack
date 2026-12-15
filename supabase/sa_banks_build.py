"""
Equities section -> SA Banks sub-section.

Seeds the SA bank Bloomberg series (P/B, BEst P/E, Cumulative Total Return,
BEst Dividend Yield for 6 banks, plus SA 10Y & Prime) into pack.pack_data from
the research "Data Dump - HP.xlsx" workbook, then (re)creates the 6 SA Banks
charts in pack.charts.

Publishable key only (no secret). Idempotent: re-clears each series and deletes
the existing SA Banks charts before rebuilding.

Run AFTER sa_banks_migration.sql has created the instruments:
    py supabase/sa_banks_build.py ["C:\\path\\to\\Data Dump - HP.xlsx"]

The instruments carry real Bloomberg tickers, so once seeded the normal
"Refresh from Bloomberg" keeps them live via the watcher. Re-run this only to
re-seed full history from a freshly Bloomberg-refreshed workbook.
"""
import os, sys, json, urllib.request, urllib.error, urllib.parse

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

# Fast .xlsx reader (openpyxl is pathologically slow on this 7 MB workbook).
try:
    from python_calamine import CalamineWorkbook
except ImportError:
    import subprocess
    print('Installing python-calamine (one-time)...')
    subprocess.run([sys.executable, '-m', 'pip', 'install', '--quiet', 'python-calamine'], check=True)
    from python_calamine import CalamineWorkbook

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'

DEFAULT_XLSX = (
    r"C:\Users\JamesWhitaker\Aylett & Co\Research - Documents"
    r"\Process\New order\3. Equities\Data Dump - HP.xlsx"
)
SHEET_TS = '3. Setting the Scene SA Banks'
SHEET_STATIC = '3. SA Banks - static data'

# House colours (match build_sa_banks_report.py).
BANK_COLOR = {
    'Capitec': '#FF8C00', 'FirstRand': '#FFFF00', 'Standard Bank': '#3399FF',
    'Investec': '#AAAAAA', 'Absa': '#FF3333', 'Nedbank': '#33CC33',
}
# Column layout of SHEET_TS (0-based): date=0, then 6 banks x 4 metrics, then
# indices (25-48, handled by the Bank Indices build), then sa10y=49, prime=50.
BANKS = ['FirstRand', 'Standard Bank', 'Absa', 'Nedbank', 'Investec', 'Capitec']
# (suffix, first 0-based column). Total Return is stored as Bloomberg's raw
# cumulative-% (same as the watcher writes); the 'total_return' chart geometrically
# re-bases it at render time.
METRICS = [('P/B', 1), ('P/E', 7), ('Total Return', 13), ('Div Yield', 19)]
# Display order top-to-bottom in legends (Capitec, FirstRand, SBK, Investec, Absa, Nedbank)
LEGEND_ORDER = ['Capitec', 'FirstRand', 'Standard Bank', 'Investec', 'Absa', 'Nedbank']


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
    r = api('GET', '/rest/v1/instruments?select=id,source&category=eq.SA%20Banks&name=eq.'
            + urllib.parse.quote(name))
    return (r[0]['id'], r[0].get('source')) if r else (None, None)


def iso(d):
    return '%04d-%02d-%02d' % (d.year, d.month, d.day)


def seed(name, pairs):
    """pairs: list of (date, value). Clears the series, then inserts."""
    i, src = iid(name)
    if i is None:
        print('  SKIP (instrument missing, run the SQL first): %s' % name); return False
    if src != 'manual':
        print('  SKIP (%s-sourced, watcher fills it): %s' % (src, name)); return False
    rows = {}
    for d, v in pairs:
        if d is None or v is None or v == '' or (isinstance(v, str) and 'N/A' in v):
            continue
        try:
            rows[iso(d)] = float(v)
        except (TypeError, ValueError):
            continue
    api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
    payload = [{'instrument_id': i, 'obs_date': k, 'value': v} for k, v in rows.items()]
    for k in range(0, len(payload), 1000):
        api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
            body=payload[k:k + 1000], prefer='resolution=merge-duplicates,return=minimal')
    print('  %-28s %6d days  (%s -> %s)' % (
        name, len(payload), payload[0]['obs_date'] if payload else '-',
        payload[-1]['obs_date'] if payload else '-'))
    return True


def _clean_pairs(pairs):
    clean = []
    for d, v in pairs:
        if d is None or v is None or v == '' or (isinstance(v, str) and 'N/A' in v):
            continue
        try:
            clean.append((d, float(v)))
        except (TypeError, ValueError):
            continue
    clean.sort(key=lambda x: iso(x[0]))
    return clean


def find_reset_dates(series_list):
    """Bloomberg CUMULATIVE_TOT_RETURN_GROSS_DVDS is anchored to the query's
    start date, and the workbook's anchor jumps mid-series for ALL banks on the
    same day (e.g. 2026-06-29). Find each date where a majority of the banks
    show an impossible 1-day move -> that is an anchor reset, not real returns."""
    cnt = {}
    for clean in series_list:
        prev = None
        for d, cum in clean:
            if prev is not None:
                ratio = (1.0 + cum / 100.0) / (1.0 + prev[1] / 100.0)
                if ratio < 0.75 or ratio > 1.33:  # > ~30% in a day = not real
                    cnt[iso(d)] = cnt.get(iso(d), 0) + 1
            prev = (d, cum)
    need = max(2, len(series_list) // 2)  # majority of the group
    return {k for k, n in cnt.items() if n >= need}


def chain_total_return(clean, reset_dates):
    """Chain daily returns into a wealth index, bridging the shared reset dates
    flat, then re-express as cumulative % from the first point (so the chart's
    geometric rebase stays correct)."""
    out, wealth, prev = [], 1.0, None
    for d, cum in clean:
        if prev is not None:
            ratio = 1.0 if iso(d) in reset_dates else \
                (1.0 + cum / 100.0) / (1.0 + prev / 100.0)
            wealth *= ratio
        prev = cum
        out.append((d, (wealth - 1.0) * 100.0))
    return out


def load_timeseries(wb):
    ts = wb.get_sheet_by_name(SHEET_TS).to_python()
    rows = ts[7:]  # data starts row 8 (0-based index 7)
    for metric, base in METRICS:
        tr_clean = None
        if metric == 'Total Return':
            tr_clean = [_clean_pairs([(r[0], r[base + bi]) for r in rows
                        if base + bi < len(r)]) for bi in range(len(BANKS))]
            resets = find_reset_dates(tr_clean)
            print('  TR anchor-reset dates bridged: %s' % (sorted(resets) or 'none'))
        for bi, bank in enumerate(BANKS):
            col = base + bi
            name = '%s %s' % (bank, metric)
            if metric == 'Total Return':
                pairs = chain_total_return(tr_clean[bi], resets)
            else:
                pairs = [(r[0], r[col]) for r in rows if col < len(r)]
            seed(name, pairs)
    # SA 10Y (col 49) and Prime (col 50)
    seed('SA 10Y Bond Yield',      [(r[0], r[49]) for r in rows if len(r) > 49])
    seed('SA Prime Rate (SABROR)', [(r[0], r[50]) for r in rows if len(r) > 50])


def existing_g():
    """g is now pulled from the workbook (EPS_GROWTH, col D). This only supplies a
    fallback for any bank missing that value — any manual override typed on the
    dashboard is preserved for that case."""
    try:
        rows = api('GET', '/rest/v1/charts?select=image_data&category=eq.SA%20Banks'
                   '&chart_type=eq.bubble') or []
        for r in rows:
            if r.get('image_data'):
                return {p['name']: p.get('g', 0) for p in json.loads(r['image_data'])}
    except Exception:
        pass
    return {}


def load_bubble(wb):
    st = wb.get_sheet_by_name(SHEET_STATIC).to_python()
    disp = {'ABSA': 'Absa', 'CAPITEC': 'Capitec', 'FIRSTRAND': 'FirstRand',
            'INVESTEC': 'Investec', 'NEDBANK': 'Nedbank', 'STANDARD BANK': 'Standard Bank'}
    prior_g = existing_g()

    # g = forward EPS growth = BEST_EPS_NXT_YR / EEPS_CURR_YR - 1, shown as a
    # percent (to sit alongside ROE). Computed straight from those two Bloomberg
    # columns in the static sheet. That block lists the banks positionally (no
    # name in col A), in the same order as the first block, so capture that order.
    order = []
    for row in st:
        n = row[0]
        if isinstance(n, str) and n.strip().upper() in disp:
            lab = disp[n.strip().upper()]
            if lab not in order:
                order.append(lab)

    fwd_g = {}
    hdr = curr_col = next_col = None
    for i, row in enumerate(st):
        up = [c.strip().upper() if isinstance(c, str) else '' for c in row]
        if 'EEPS_CURR_YR' in up and 'BEST_EPS_NXT_YR' in up:
            hdr, curr_col, next_col = i, up.index('EEPS_CURR_YR'), up.index('BEST_EPS_NXT_YR')
            break
    if hdr is not None:
        eps = []
        for row in st[hdr + 1:]:
            try:
                cv, nv = float(row[curr_col]), float(row[next_col])
            except (TypeError, ValueError, IndexError):
                continue  # skip the friendly-label row and any blanks
            eps.append((cv, nv))
            if len(eps) >= len(order):
                break
        for lab, (cv, nv) in zip(order, eps):
            if cv:
                fwd_g[lab] = round((nv / cv - 1) * 100, 2)

    pts = []
    seen = set()
    for row in st:
        name = row[0]
        if not isinstance(name, str) or name.strip().upper() not in disp:
            continue
        label = disp[name.strip().upper()]
        if label in seen:
            continue
        try:
            pb, roe = float(row[2]), float(row[4])  # P/B (col C) and ROE (col E), pulled
        except (TypeError, ValueError, IndexError):
            continue
        seen.add(label)
        g = fwd_g.get(label, prior_g.get(label, 0))  # forward EPS growth %, else manual
        pts.append({'name': label, 'roe': round(roe, 2),
                    'g': g, 'pb': round(pb, 2),
                    'color': BANK_COLOR[label]})
    return pts


def colors_for(suffix):
    return {('%s %s' % (b, suffix)): BANK_COLOR[b] for b in BANKS}


def ids_for(suffix):
    out = []
    for b in LEGEND_ORDER:
        i, _ = iid('%s %s' % (b, suffix))
        if i:
            out.append(i)
    return out


def make_chart(title, typ, rng, series, order, colors=None, image_data=None):
    body = {'title': title, 'chart_type': typ, 'time_range': rng, 'category': 'SA Banks',
            'in_pack': True, 'pack_order': order}
    if colors is not None:
        body['colors'] = colors
    if image_data is not None:
        body['image_data'] = json.dumps(image_data)
    chart = api('POST', '/rest/v1/charts', prefer='return=representation', body=body)
    cid = chart[0]['id']
    if series:
        rows = [{'chart_id': cid, 'instrument_id': iid_, 'role': role, 'sort_order': i}
                for i, (iid_, role) in enumerate(series)]
        api('POST', '/rest/v1/chart_series', prefer='return=minimal', body=rows)
    print('  chart -> %s' % title)


def build_charts(bubble_pts):
    # Remove any existing SA Banks charts (and cascade their series), then rebuild.
    existing = api('GET', '/rest/v1/charts?select=id&category=eq.SA%20Banks') or []
    for c in existing:
        api('DELETE', '/rest/v1/charts?id=eq.%d' % c['id'], prefer='return=minimal')

    make_chart('SA Banks \u2014 Price to Book Ratio', 'value', 'ALL',
               [(i, 'series') for i in ids_for('P/B')], 1, colors=colors_for('P/B'))
    make_chart('SA Banks \u2014 BEst P/E Ratio (5Y)', 'value', '5Y',
               [(i, 'series') for i in ids_for('P/E')], 2, colors=colors_for('P/E'))
    make_chart('SA Banks \u2014 Cumulative Total Return (Gross Dividends)', 'total_return', '1Y',
               [(i, 'series') for i in ids_for('Total Return')], 3, colors=colors_for('Total Return'))
    make_chart('SA Banks \u2014 BEst Dividend Yield', 'value', 'ALL',
               [(i, 'series') for i in ids_for('Div Yield')], 4, colors=colors_for('Div Yield'))
    make_chart('SA Banks \u2014 ROE vs g (bubble size = P/B)', 'bubble', 'ALL',
               [], 5, image_data=bubble_pts)
    sa10y, _ = iid('SA 10Y Bond Yield')
    prime, _ = iid('SA Prime Rate (SABROR)')
    make_chart('SA Banks \u2014 SA 10Y Yield vs Prime Rate', 'yield_prime', 'ALL',
               [(sa10y, 'sa10y'), (prime, 'prime')], 6,
               colors={'SA 10Y Bond Yield': '#ffffff', 'SA Prime Rate (SABROR)': '#2f6fd0'})


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_XLSX
    if not os.path.exists(path):
        print('Workbook not found: %s' % path); sys.exit(1)
    print('Reading %s' % path)
    wb = CalamineWorkbook.from_path(path)
    print('Seeding time series...')
    load_timeseries(wb)
    print('Reading bubble snapshot...')
    pts = load_bubble(wb)
    print('  bubble banks: %s' % ', '.join(p['name'] for p in pts))
    print('Building charts...')
    build_charts(pts)
    print('\nDONE. SA Banks seeded and charts added to the Equities pack.')


if __name__ == '__main__':
    main()
