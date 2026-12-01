-- Economy -> Bloomberg-pulled. Run ONCE in the Supabase SQL editor.
-- The watcher (historical_pull.py) pulls any active instrument that has a
-- bloomberg_ticker + bloomberg_field (DAILY, weekday forward-filled).

-- 1) World Indicators: point the existing instruments at Bloomberg.
update pack.instruments set bloomberg_ticker='CPI YOY Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=164;
update pack.instruments set bloomberg_ticker='Sabror Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=165;
update pack.instruments set bloomberg_ticker='Primbb Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=166;
update pack.instruments set bloomberg_ticker='GT10 Govt', bloomberg_field='EARN_YLD', source='bloomberg', is_active=true where id=167;
update pack.instruments set bloomberg_ticker='SPX Index', bloomberg_field='EARN_YLD', source='bloomberg', is_active=true where id=168;
update pack.instruments set bloomberg_ticker='GTII10 Govt', bloomberg_field='EARN_YLD', source='bloomberg', is_active=true where id=169;
update pack.instruments set bloomberg_ticker='SPGSCITR Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=170;
update pack.instruments set bloomberg_ticker='SPX Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=171;
update pack.instruments set bloomberg_ticker='MXWO Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=172;
update pack.instruments set bloomberg_ticker='X7 Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=173;
update pack.instruments set bloomberg_ticker='UBXXMAG7 Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=174;
update pack.instruments set bloomberg_ticker='GDP CURY Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=175;
update pack.instruments set bloomberg_ticker='LUACTRUU Index', bloomberg_field='INDEX_YIELD_TO_MATURITY', source='bloomberg', is_active=true where id=176;
update pack.instruments set bloomberg_ticker='LF98TRUU Index', bloomberg_field='INDEX_YIELD_TO_MATURITY', source='bloomberg', is_active=true where id=177;
update pack.instruments set bloomberg_ticker='EHBBUS Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=178;
update pack.instruments set bloomberg_ticker='VIX Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=179;
update pack.instruments set bloomberg_ticker='DEBPTOTL Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=180;
update pack.instruments set bloomberg_ticker='GDP CUR$ Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=181;
update pack.instruments set bloomberg_ticker='M2% YOY Index', bloomberg_field='LAST_PRICE', source='bloomberg', is_active=true where id=183;
update pack.instruments set bloomberg_ticker='SPX Index', bloomberg_field='OPER_MARGIN', source='bloomberg', is_active=true where id=184;
update pack.instruments set bloomberg_ticker='SPX Index', bloomberg_field='PROF_MARGIN', source='bloomberg', is_active=true where id=185;
update pack.instruments set bloomberg_ticker='JALSH Index', bloomberg_field='OPER_MARGIN', source='bloomberg', is_active=true where id=186;
update pack.instruments set bloomberg_ticker='JALSH Index', bloomberg_field='PROF_MARGIN', source='bloomberg', is_active=true where id=187;

-- 2) SA Indicators + SA Health Monitor: create as Bloomberg-pulled instruments.
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  ('SA Indicators', 'JSE VIX (SAVIT40)', 'SAVIT40 Index', 'LAST_PRICE', null, true, 'bloomberg', 'idx'),
  ('SA Indicators', 'SA CDS 10Y', 'REPSOU CDS USD SR 10Y D14 Corp', 'LAST_PRICE', null, true, 'bloomberg', 'bps'),
  ('SA Indicators', 'SA CDS 5Y', 'CSOAF1U5 Curncy', 'LAST_PRICE', null, true, 'bloomberg', 'bps'),
  ('SA Indicators', 'JSE Industrials (JASIN)', 'JASIN Index', 'LAST_PRICE', null, true, 'bloomberg', 'idx'),
  ('SA Indicators', 'JSE Financials (JFINX)', 'JFINX Index', 'LAST_PRICE', null, true, 'bloomberg', 'idx'),
  ('SA Indicators', 'JSE Resources (JSARE)', 'JSARE Index', 'LAST_PRICE', null, true, 'bloomberg', 'idx'),
  ('SA Indicators', 'JSE Forward P/E', 'JALSH Index', 'BEST_PE_RATIO', null, true, 'bloomberg', 'x'),
  ('SA Indicators', 'S&P 500 Forward P/E', 'SPX Index', 'BEST_PE_RATIO', null, true, 'bloomberg', 'x'),
  ('SA Indicators', 'JSE Price/Book', 'JALSH Index', 'PX_TO_BOOK_RATIO', null, true, 'bloomberg', 'x'),
  ('SA Indicators', 'S&P 500 Price/Book', 'SPX Index', 'PX_TO_BOOK_RATIO', null, true, 'bloomberg', 'x'),
  ('SA Indicators', 'Nikkei Price/Book', 'NKY Index', 'PX_TO_BOOK_RATIO', null, true, 'bloomberg', 'x'),
  ('SA Indicators', 'USDZAR', 'ZAR Curncy', 'PX_LAST', null, true, 'bloomberg', 'ZAR'),
  ('SA Indicators', 'ZAR Trade-Weighted Index', 'MSCEZATW Index', 'PX_LAST', null, true, 'bloomberg', 'idx'),
  ('SA Health Monitor', 'SA Real GDP (YoY %)', 'ZARSGDPY Index', 'LAST_PRICE', null, true, 'bloomberg', '%'),
  ('SA Health Monitor', 'SA Nominal GDP (YoY %)', 'ZANSGDPY Index', 'LAST_PRICE', null, true, 'bloomberg', '%'),
  ('SA Health Monitor', 'SA Budget Balance (% GDP)', 'EHBBZA Index', 'LAST_PRICE', null, true, 'bloomberg', '%'),
  ('SA Health Monitor', 'SA Nominal Government Debt', 'SANDTGLD Index', 'LAST_PRICE', null, true, 'bloomberg', 'ZARm'),
  ('SA Health Monitor', 'SA Nominal GDP (ZANSDEX)', 'ZANSDEX Index', 'LAST_PRICE', null, true, 'bloomberg', 'ZARm'),
  ('SA Health Monitor', 'SA Primary Balance (% GDP)', 'GAPBZA Index', 'LAST_PRICE', null, true, 'bloomberg', '%')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set bloomberg_ticker=excluded.bloomberg_ticker, bloomberg_field=excluded.bloomberg_field, source='bloomberg', is_active=true, unit=excluded.unit;
