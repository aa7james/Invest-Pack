-- Wire the fast-moving World Indicators to the live Bloomberg watcher.
-- These 8 series were previously loaded from the 6.1 workbook as pasted values
-- (source='manual', no ticker). Giving each a bloomberg_ticker + bloomberg_field
-- makes watch_and_run.py/historical_pull.py pull them on every "Refresh from
-- Bloomberg", so they update daily without the workbook step.
--
-- Tickers: SPX / X7 / UBXXMAG7 are taken straight from the workbook's
-- "6.1Data Dump Single Data Points" sheet; the rest are the standard Bloomberg
-- tickers and were magnitude-checked against the existing stored values
-- (e.g. S&P 500 = 7376.86 = SPX Index exactly) so the live line continues
-- seamlessly. source stays 'manual' (harmless) — the watcher pulls any active
-- instrument that has a ticker + field; the app only hides the ✎ editor now that
-- a ticker is present. currency stays NULL so values come through natively (USD /
-- %), not ZAR-converted.
--
-- Run ONCE in the Supabase SQL editor (pack schema), then click
-- "Refresh from Bloomberg" on the dashboard.

update pack.instruments set bloomberg_ticker = 'SPX Index',      bloomberg_field = 'PX_LAST', is_active = true where id = 171;  -- S&P 500 Index
update pack.instruments set bloomberg_ticker = 'VIX Index',      bloomberg_field = 'PX_LAST', is_active = true where id = 179;  -- VIX Index
update pack.instruments set bloomberg_ticker = 'USGG10YR Index', bloomberg_field = 'PX_LAST', is_active = true where id = 167;  -- US 10Y Yield
update pack.instruments set bloomberg_ticker = 'USGGT10Y Index', bloomberg_field = 'PX_LAST', is_active = true where id = 169;  -- US 10Y Real Yield (TIPS)
update pack.instruments set bloomberg_ticker = 'SPGSCITR Index', bloomberg_field = 'PX_LAST', is_active = true where id = 170;  -- GS Commodity Index (TR)
update pack.instruments set bloomberg_ticker = 'PRIME Index',    bloomberg_field = 'PX_LAST', is_active = true where id = 166;  -- US Prime Rate
update pack.instruments set bloomberg_ticker = 'X7 Index',       bloomberg_field = 'PX_LAST', is_active = true where id = 173;  -- S&P 500 ex-Mag 7
update pack.instruments set bloomberg_ticker = 'UBXXMAG7 Index', bloomberg_field = 'PX_LAST', is_active = true where id = 174;  -- Mag 7 Index

-- Verify: these 8 should now show their tickers.
select id, name, bloomberg_ticker, bloomberg_field, is_active, source
from pack.instruments
where id in (166,167,169,170,171,173,174,179)
order by id;
