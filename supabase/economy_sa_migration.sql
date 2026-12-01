-- Economy -> SA Indicators instruments (section 6.2).
-- Bloomberg codes from "Data Dump - HP.xlsx" sheet "6.2 SA Market Indicators"
-- (row4 = ticker, row5 = field). Created source='manual' so the app-key loader
-- (economy_load.py) can seed daily history now; the watcher also pulls them live
-- because it keys off bloomberg_ticker + bloomberg_field regardless of source.
-- Run ONCE in the Supabase SQL editor (project knciqlbngtmsgmhnbfce).
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  ('SA Indicators', 'JSE VIX Index',             'SAVIT40 Index',                  'LAST_PRICE',       null, true, 'manual', 'idx'),
  ('SA Indicators', 'SA CDS 10Y',                'REPSOU CDS USD SR 10Y D14 Corp', 'LAST_PRICE',       null, true, 'manual', 'bps'),
  ('SA Indicators', 'SA CDS 5Y',                 'CSOAF1U5 Curncy',                'LAST_PRICE',       null, true, 'manual', 'bps'),
  ('SA Indicators', 'JSE Industrials',           'JASIN Index',                    'LAST_PRICE',       null, true, 'manual', 'idx'),
  ('SA Indicators', 'JSE Financials',            'JFINX Index',                    'LAST_PRICE',       null, true, 'manual', 'idx'),
  ('SA Indicators', 'JSE Resources',             'JSARE Index',                    'LAST_PRICE',       null, true, 'manual', 'idx'),
  ('SA Indicators', 'JSE PE',                    'JALSH Index',                    'BEST_PE_RATIO',    null, true, 'manual', 'x'),
  ('SA Indicators', 'S&P 500 PE',                'SPX Index',                      'BEST_PE_RATIO',    null, true, 'manual', 'x'),
  ('SA Indicators', 'JSE P/B',                   'JALSH Index',                    'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Indicators', 'S&P 500 P/B',               'SPX Index',                      'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Indicators', 'Nikkei P/B',                'NKY Index',                      'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Indicators', 'USDZAR',                    'ZAR Curncy',                     'PX_LAST',          null, true, 'manual', 'ZAR'),
  ('SA Indicators', 'ZAR Trade-Weighted Index',  'MSCEZATW Index',                 'PX_LAST',          null, true, 'manual', 'idx')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set bloomberg_ticker = excluded.bloomberg_ticker, bloomberg_field = excluded.bloomberg_field,
              source = 'manual', is_active = true, unit = excluded.unit;
