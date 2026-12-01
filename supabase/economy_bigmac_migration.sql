-- Economy -> SA Indicators: Big Mac Index multiples vs South Africa.
-- "How many times more expensive a Big Mac is in <country> vs SA", in USD terms.
-- These are NOT a Bloomberg feed (the Big Mac Index is The Economist's annual
-- survey), so they have no ticker/field — the app-key loader (economy_bigmac_load.py)
-- seeds the annual history, and nothing overwrites it. unit 'x' (a multiple) so the
-- chart suppresses CAGR. Run ONCE in the Supabase SQL editor (project knciqlbngtmsgmhnbfce),
-- then run:  py supabase/economy_bigmac_load.py
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit, source_url)
values
  ('SA Indicators', 'Big Mac Multiple - USA vs SA', null, null, null, true, 'manual', 'x', 'https://github.com/TheEconomist/big-mac-data'),
  ('SA Indicators', 'Big Mac Multiple - UK vs SA',  null, null, null, true, 'manual', 'x', 'https://github.com/TheEconomist/big-mac-data'),
  ('SA Indicators', 'Big Mac Multiple - EUR vs SA', null, null, null, true, 'manual', 'x', 'https://github.com/TheEconomist/big-mac-data'),
  ('SA Indicators', 'Big Mac Multiple - AUS vs SA', null, null, null, true, 'manual', 'x', 'https://github.com/TheEconomist/big-mac-data')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set source = 'manual', is_active = true, unit = excluded.unit, source_url = excluded.source_url;
