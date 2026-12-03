-- World Indicators -> Bloomberg watcher, BATCH 2 (the remaining 15 series).
-- Tickers AND fields taken verbatim from "Data Dump - HP.xlsx" sheet
-- "6.1 World Market Indicators" (row 4 = ticker, row 5 = field) — the authoritative
-- source. Note the NON-price fields: margins use OPER_MARGIN / PROF_MARGIN, the
-- bond-yield indices use INDEX_YIELD_TO_MATURITY, and the S&P earnings yield uses
-- EARN_YLD. The watcher sends each field straight to Bloomberg's HistoricalDataRequest
-- (same mnemonics the workbook's BDH formulas use), so these pull daily like the rest.
-- source stays 'manual' (harmless); currency NULL = native values.
--
-- Run ONCE in the Supabase SQL editor (pack schema), then click "Refresh from Bloomberg".

update pack.instruments set bloomberg_ticker = 'CPI YOY Index',  bloomberg_field = 'LAST_PRICE',              is_active = true where id = 164;  -- US CPI (YoY %)
update pack.instruments set bloomberg_ticker = 'Sabror Index',   bloomberg_field = 'LAST_PRICE',              is_active = true where id = 165;  -- SA Prime Rate
update pack.instruments set bloomberg_ticker = 'SPX Index',      bloomberg_field = 'EARN_YLD',                is_active = true where id = 168;  -- S&P 500 Earnings Yield
update pack.instruments set bloomberg_ticker = 'MXWO Index',     bloomberg_field = 'LAST_PRICE',              is_active = true where id = 172;  -- World Stock Market Index
update pack.instruments set bloomberg_ticker = 'GDP CURY Index', bloomberg_field = 'LAST_PRICE',              is_active = true where id = 175;  -- US GDP (YoY %)
update pack.instruments set bloomberg_ticker = 'LUACTRUU Index', bloomberg_field = 'INDEX_YIELD_TO_MATURITY', is_active = true where id = 176;  -- US Corporate Bond Yield
update pack.instruments set bloomberg_ticker = 'LF98TRUU Index', bloomberg_field = 'INDEX_YIELD_TO_MATURITY', is_active = true where id = 177;  -- US Junk Bond Yield
update pack.instruments set bloomberg_ticker = 'EHBBUS Index',   bloomberg_field = 'LAST_PRICE',              is_active = true where id = 178;  -- US Budget Deficit (% GDP)
update pack.instruments set bloomberg_ticker = 'DEBPTOTL Index', bloomberg_field = 'LAST_PRICE',              is_active = true where id = 180;  -- US Total Public Debt ($m)
update pack.instruments set bloomberg_ticker = 'GDP CUR$ Index', bloomberg_field = 'LAST_PRICE',              is_active = true where id = 181;  -- US Nominal GDP ($bn)
update pack.instruments set bloomberg_ticker = 'M2% YOY Index',  bloomberg_field = 'LAST_PRICE',              is_active = true where id = 183;  -- US Money Supply Growth (YoY %)
update pack.instruments set bloomberg_ticker = 'SPX Index',      bloomberg_field = 'OPER_MARGIN',             is_active = true where id = 184;  -- S&P 500 Operating Margin (%)
update pack.instruments set bloomberg_ticker = 'SPX Index',      bloomberg_field = 'PROF_MARGIN',             is_active = true where id = 185;  -- S&P 500 Profit Margin (%)
update pack.instruments set bloomberg_ticker = 'JALSH Index',    bloomberg_field = 'OPER_MARGIN',             is_active = true where id = 186;  -- JALSH Operating Margin (%)
update pack.instruments set bloomberg_ticker = 'JALSH Index',    bloomberg_field = 'PROF_MARGIN',             is_active = true where id = 187;  -- JALSH Profit Margin (%)

-- Verify:
select id, name, bloomberg_ticker, bloomberg_field, is_active
from pack.instruments
where id in (164,165,168,172,175,176,177,178,180,181,183,184,185,186,187)
order by id;
