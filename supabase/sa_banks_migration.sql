-- ============================================================================
-- Equities section · SA Banks sub-section — instruments + schema bits.
-- Run ONCE in the Supabase SQL editor (project knciqlbngtmsgmhnbfce).
-- The frontend publishable key cannot create instruments, so this needs the
-- SQL editor; data + charts are then loaded by supabase/sa_banks_build.py.
--
-- These carry REAL Bloomberg tickers + fields so the watcher keeps them live,
-- but source='manual' so the publishable key may seed their history from the
-- workbook (RLS allows app writes only for source='manual' rows). Because they
-- have a ticker, the app shows them as plain live charts (no manual-edit UI).
-- ============================================================================

-- Per-series colour overrides for a chart (series-key -> hex). Lets the SA bank
-- lines carry their house colours (Capitec orange, FirstRand yellow, ...).
alter table pack.charts add column if not exists colors jsonb;

insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  -- Price to Book (PX_TO_BOOK_RATIO)
  ('SA Banks', 'Capitec P/B',        'CPI SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'FirstRand P/B',      'FSR SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Standard Bank P/B',  'SBK SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Investec P/B',       'INP SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Absa P/B',           'ABG SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Nedbank P/B',        'NED SJ Equity', 'PX_TO_BOOK_RATIO', null, true, 'manual', 'x'),
  -- BEst forward P/E (BEST_PE_RATIO)
  ('SA Banks', 'Capitec P/E',        'CPI SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'FirstRand P/E',      'FSR SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Standard Bank P/E',  'SBK SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Investec P/E',       'INP SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Absa P/E',           'ABG SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  ('SA Banks', 'Nedbank P/E',        'NED SJ Equity', 'BEST_PE_RATIO', null, true, 'manual', 'x'),
  -- Cumulative total return, gross dividends (CUMULATIVE_TOT_RETURN_GROSS_DVDS)
  -- Stored as a wealth-index level (1 + cum%/100) so the app's 'index' rebase
  -- reproduces Bloomberg's geometric total-return re-anchoring.
  ('SA Banks', 'Capitec Total Return',       'CPI SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  ('SA Banks', 'FirstRand Total Return',     'FSR SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  ('SA Banks', 'Standard Bank Total Return', 'SBK SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  ('SA Banks', 'Investec Total Return',      'INP SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  ('SA Banks', 'Absa Total Return',          'ABG SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  ('SA Banks', 'Nedbank Total Return',       'NED SJ Equity', 'CUMULATIVE_TOT_RETURN_GROSS_DVDS', null, true, 'manual', 'x'),
  -- BEst dividend yield (BEST_DIV_YLD)
  ('SA Banks', 'Capitec Div Yield',       'CPI SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  ('SA Banks', 'FirstRand Div Yield',     'FSR SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  ('SA Banks', 'Standard Bank Div Yield', 'SBK SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  ('SA Banks', 'Investec Div Yield',      'INP SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  ('SA Banks', 'Absa Div Yield',          'ABG SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  ('SA Banks', 'Nedbank Div Yield',       'NED SJ Equity', 'BEST_DIV_YLD', null, true, 'manual', '%'),
  -- Rates for the SA10Y-vs-Prime chart
  ('SA Banks', 'SA 10Y Bond Yield',       'GTZAR10YR @BGN Corp', 'PX_LAST', null, true, 'manual', '%'),
  ('SA Banks', 'SA Prime Rate (SABROR)',  'SABROR Index',        'PX_LAST', null, true, 'manual', '%')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set bloomberg_field = excluded.bloomberg_field, source = 'manual',
              unit = excluded.unit, is_active = true;
