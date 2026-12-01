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

# year -> multiple (country Big Mac $ price / SA Big Mac $ price), mid-year reading.
MULTIPLES = {
    'Big Mac Multiple - USA vs SA': {
        2000: 1.672, 2001: 1.877, 2002: 2.641, 2003: 1.333, 2004: 1.327, 2005: 1.230,
        2006: 1.315, 2007: 1.349, 2008: 1.432, 2009: 1.582, 2010: 1.442, 2011: 1.267,
        2012: 1.681, 2013: 1.867, 2014: 1.841, 2015: 2.048, 2016: 2.141, 2017: 1.991,
        2018: 1.991, 2019: 2.154, 2020: 2.592, 2021: 2.158, 2022: 2.199, 2023: 1.989,
        2024: 1.994, 2025: 1.993,
    },
    'Big Mac Multiple - UK vs SA': {
        2000: 2.242, 2001: 2.385, 2002: 3.243, 2003: 1.704, 2004: 1.807, 2005: 1.640,
        2006: 1.725, 2007: 1.802, 2008: 2.039, 2009: 1.701, 2010: 1.423, 2011: 1.354,
        2012: 1.767, 2013: 1.795, 2014: 2.114, 2015: 2.155, 2016: 1.875, 2017: 1.819,
        2018: 1.824, 2019: 1.875, 2020: 2.300, 2021: 2.079, 2022: 1.896, 2023: 1.921,
        2024: 2.067, 2025: 2.262,
    },
    'Big Mac Multiple - EUR vs SA': {
        2000: 1.778, 2001: 1.896, 2002: 2.670, 2003: 1.616, 2004: 1.766, 2005: 1.708,
        2006: 1.781, 2007: 1.874, 2008: 2.384, 2009: 2.130, 2010: 1.770, 2011: 1.715,
        2012: 1.844, 2013: 2.081, 2014: 2.126, 2015: 1.936, 2016: 2.001, 2017: 1.975,
        2018: 2.041, 2019: 2.091, 2020: 2.574, 2021: 2.209, 2022: 2.035, 2023: 2.075,
        2024: 2.124, 2025: 2.297,
    },
    'Big Mac Multiple - AUS vs SA': {
        2000: 1.151, 2001: 1.270, 2002: 1.812, 2003: 1.010, 2004: 1.221, 2005: 1.190,
        2006: 1.153, 2007: 1.326, 2008: 1.500, 2009: 1.556, 2010: 1.567, 2011: 1.721,
        2012: 1.987, 2013: 2.063, 2014: 2.066, 2015: 1.873, 2016: 2.048, 2017: 2.003,
        2018: 1.946, 2019: 1.948, 2020: 2.462, 2021: 2.098, 2022: 1.975, 2023: 1.789,
        2024: 1.774, 2025: 1.730,
    },
}

# (chart title, instrument name)
CHARTS = [
    ('How many times more expensive a Big Mac is in USA vs SA', 'Big Mac Multiple - USA vs SA'),
    ('How many times more expensive a Big Mac is in UK vs SA',  'Big Mac Multiple - UK vs SA'),
    ('How many times more expensive a Big Mac is in EUR vs SA', 'Big Mac Multiple - EUR vs SA'),
    ('How many times more expensive a Big Mac is in AUS vs SA', 'Big Mac Multiple - AUS vs SA'),
]
ANN = 'Big Mac dollar price vs South Africa (a PPP sense-check). Source: The Economist Big Mac Index.'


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
