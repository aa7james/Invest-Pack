"""
Big Mac Index multiples vs South Africa (Economy -> SA Indicators).

Seeds four annual "how many times more expensive a Big Mac is in <country> vs SA"
series (USD terms) and builds four value_avg charts (Multiple line + Average line),
matching the pack's Big Mac pages.

Source: The Economist's open Big Mac dataset (github.com/TheEconomist/big-mac-data),
output-data/big-mac-full-index.csv. The multiple for a given year = that country's
Big Mac dollar price / South Africa's dollar price, using the mid-year survey reading.
The Big Mac Index is NOT in 1. Economy.xlsm and is not a Bloomberg feed, so the
figures are embedded below (recomputed from the Economist file on 2026-12-01).

Run economy_bigmac_migration.sql ONCE in the Supabase SQL editor first, then:
    py supabase/economy_bigmac_load.py
Idempotent: re-running replaces the four charts and re-seeds the data.
"""
import sys, json, urllib.request, urllib.error, urllib.parse
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

URL = 'https://knciqlbngtmsgmhnbfce.supabase.co'
KEY = 'sb_publishable_YwMLfMra6vzUnfvkn9uqTw_akegqlYp'

# year -> multiple = (country Big Mac price x FX) / SA Big Mac price in ZAR.
# These are James's own figures, read straight from 1. Economy.xlsm, sheet
# "6.2 SA Market Indicators" (column AA, the "Multiple" chart series) on 2026-12-01.
MULTIPLES = {
    'Big Mac Multiple - USA vs SA': {
        2000: 2.1136, 2001: 3.1321, 2002: 2.2000, 2003: 1.2985, 2004: 1.3249, 2005: 1.3883,
        2006: 1.5569, 2007: 1.5098, 2008: 1.9632, 2009: 1.4119, 2010: 1.2680, 2011: 1.5121,
        2012: 1.6788, 2013: 1.9493, 2014: 2.0252, 2015: 2.5536, 2016: 2.0584, 2017: 1.8566,
        2018: 2.1387, 2019: 2.1271, 2020: 2.2848, 2021: 2.3455, 2022: 2.1991, 2023: 2.0533,
        2024: 2.0659, 2025: 1.8476,
    },
    'Big Mac Multiple - UK vs SA': {
        2000: 2.3886, 2001: 3.5804, 2002: 2.8268, 2003: 1.7008, 2004: 1.6438, 2005: 1.4690,
        2006: 1.9085, 2007: 1.7489, 2008: 1.8780, 2009: 1.5252, 2010: 1.2847, 2011: 1.5449,
        2012: 1.8525, 2013: 2.0771, 2014: 2.1254, 2015: 2.5348, 2016: 1.6890, 2017: 1.7786,
        2018: 1.8851, 2019: 1.9703, 2020: 2.1969, 2021: 2.2480, 2022: 1.9061, 2023: 1.9553,
        2024: 2.0834, 2025: 1.9725,
    },
    'Big Mac Multiple - EUR vs SA': {
        2000: 2.0310, 2001: 2.8279, 2002: 2.4721, 2003: 1.6354, 2004: 1.6966, 2005: 1.5743,
        2006: 1.9486, 2007: 1.9729, 2008: 2.6466, 2009: 1.9629, 2010: 1.6256, 2011: 1.8524,
        2012: 2.0021, 2013: 2.3200, 2014: 2.1024, 2015: 2.3916, 2016: 1.8406, 2017: 1.9500,
        2018: 2.1452, 2019: 2.0661, 2020: 2.4381, 2021: 2.3227, 2022: 2.1256, 2023: 2.1352,
        2024: 2.1043, 2025: 2.1251,
    },
    'Big Mac Multiple - AUS vs SA': {
        2000: 1.2186, 2001: 1.8846, 2002: 1.4862, 2003: 1.0811, 2004: 1.1555, 2005: 1.0800,
        2006: 1.2871, 2007: 1.3370, 2008: 1.3623, 2009: 1.6020, 2010: 1.5996, 2011: 1.9340,
        2012: 2.0099, 2013: 2.0951, 2014: 1.9670, 2015: 2.2981, 2016: 1.8951, 2017: 1.8992,
        2018: 1.9778, 2019: 1.9483, 2020: 2.3888, 2021: 2.2641, 2022: 1.9499, 2023: 1.8613,
        2024: 1.7405, 2025: 1.6502,
    },
}

# (chart title, instrument name)
CHARTS = [
    ('How many times more expensive a Big Mac is in USA vs SA', 'Big Mac Multiple - USA vs SA'),
    ('How many times more expensive a Big Mac is in UK vs SA',  'Big Mac Multiple - UK vs SA'),
    ('How many times more expensive a Big Mac is in EUR vs SA', 'Big Mac Multiple - EUR vs SA'),
    ('How many times more expensive a Big Mac is in AUS vs SA', 'Big Mac Multiple - AUS vs SA'),
]
ANN = 'How many times more expensive a Big Mac is abroad vs SA (a PPP sense-check). Source: Aylett pack (Big Mac Index).'


def api(method, path, body=None, prefer=None):
    h = {'apikey': KEY, 'Authorization': 'Bearer ' + KEY, 'Content-Type': 'application/json',
         'Accept-Profile': 'pack', 'Content-Profile': 'pack'}
    if prefer:
        h['Prefer'] = prefer
    d = json.dumps(body).encode('utf-8') if body is not None else None
    r = urllib.request.Request(URL + path, data=d, method=method, headers=h)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            raw = resp.read().decode('utf-8')
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        print('HTTP %d %s: %s' % (e.code, path, e.read().decode('utf-8')[:400])); raise


def iid(name):
    r = api('GET', '/rest/v1/instruments?select=id,source&name=eq.' + urllib.parse.quote(name))
    if not r:
        print('ERROR: instrument "%s" missing - run economy_bigmac_migration.sql first.' % name)
        sys.exit(1)
    return r[0]['id'], r[0].get('source')


def seed(name):
    i, src = iid(name)
    if src != 'manual':
        print('  SKIP (now %s-sourced): %s' % (src, name)); return
    api('DELETE', '/rest/v1/pack_data?instrument_id=eq.%d' % i, prefer='return=minimal')
    payload = [{'instrument_id': i, 'obs_date': '%d-12-31' % y, 'value': v}
               for y, v in sorted(MULTIPLES[name].items())]
    api('POST', '/rest/v1/pack_data?on_conflict=instrument_id,obs_date',
        body=payload, prefer='resolution=merge-duplicates,return=minimal')
    print('  %-32s %3d years (%d-%d)' % (name, len(payload),
          min(MULTIPLES[name]), max(MULTIPLES[name])))


def main():
    # 1) seed the four annual series
    for _, nm in CHARTS:
        seed(nm)

    # 2) (re)build the four value_avg charts
    existing = api('GET', '/rest/v1/charts?select=id,title,pack_order')
    titles = {t for t, _ in CHARTS}
    for c in [c for c in existing if c['title'] in titles]:
        api('DELETE', '/rest/v1/charts?id=eq.%d' % c['id'], prefer='return=minimal')
    order = max([c['pack_order'] for c in existing], default=0)
    for title, nm in CHARTS:
        order += 1
        ins = api('POST', '/rest/v1/charts', prefer='return=representation', body={
            'title': title, 'chart_type': 'value_avg', 'category': 'SA Indicators',
            'time_range': 'ALL', 'in_pack': True, 'pack_order': order, 'annotation': ANN,
        })
        cid = ins[0]['id']
        api('POST', '/rest/v1/chart_series', prefer='return=minimal',
            body=[{'chart_id': cid, 'instrument_id': iid(nm)[0], 'role': 'series', 'sort_order': 0}])
        print('  built chart:', title)
    print('done - 4 Big Mac charts')


if __name__ == '__main__':
    main()
