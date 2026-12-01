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

-- 2) SA Indicators + SA Health Monitor are created watcher-ready by their own
--    per-section migrations (economy_sa_migration.sql, economy_health_migration.sql)
--    as source='manual' + ticker+field, so the app-key loader can seed them while
--    the watcher still pulls them live. Not duplicated here.
