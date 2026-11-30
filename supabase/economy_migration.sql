-- Economy section — World Indicators instruments.
-- Workbook-sourced series (loaded from "1. Economy.xlsm" by economy_load.py). source='manual'
-- so the app key may write their data (RLS) and the watcher ignores them.
-- Run ONCE in the Supabase SQL editor (project knciqlbngtmsgmhnbfce); the
-- frontend key cannot create instruments, so this needs the SQL editor.
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  ('Economy', 'US CPI (YoY %)',                 null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'SA Prime Rate',                  null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US Prime Rate',                  null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US 10Y Yield',                   null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'S&P 500 Earnings Yield',         null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US 10Y Real Yield (TIPS)',       null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'GS Commodity Index (TR)',        null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'S&P 500 Index',                  null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'World Stock Market Index',       null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'S&P 500 ex-Mag 7',               null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'Mag 7 Index',                    null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'US GDP (YoY %)',                 null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US Corporate Bond Yield',        null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US Junk Bond Yield',             null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US Budget Deficit (% GDP)',      null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'VIX Index',                      null, 'PX_LAST', null, true, 'manual', 'idx'),
  ('Economy', 'US Total Public Debt ($m)',      null, 'PX_LAST', null, true, 'manual', '$m'),
  ('Economy', 'US Nominal GDP ($bn)',           null, 'PX_LAST', null, true, 'manual', '$bn'),
  ('Economy', 'US Debt to GDP (%)',             null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'US Money Supply Growth (YoY %)', null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'S&P 500 Operating Margin (%)',   null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'S&P 500 Profit Margin (%)',      null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'JALSH Operating Margin (%)',     null, 'PX_LAST', null, true, 'manual', '%'),
  ('Economy', 'JALSH Profit Margin (%)',        null, 'PX_LAST', null, true, 'manual', '%')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set source = 'manual', unit = excluded.unit, is_active = true;
