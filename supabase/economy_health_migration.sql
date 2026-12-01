-- Economy -> SA Health Monitor instruments (section 6.3).
-- Bloomberg codes from "Data Dump - HP.xlsx" sheet "6.3 SA Health Monitor"
-- (row4 = ticker, row5 = field). The four macro growth/balance series are
-- Bloomberg-wired (watcher pulls them daily by ticker+field, forward-filled from
-- the quarterly/annual prints); Debt-to-GDP is a computed ratio and the six bond-
-- ownership shares are National Treasury data, so those are manual (loader-filled).
-- bloomberg_field is NOT NULL, so manual rows carry the 'MANUAL' placeholder.
-- Run ONCE in the Supabase SQL editor (project knciqlbngtmsgmhnbfce), then run:
--   py supabase/economy_health_load.py
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  ('SA Health Monitor', 'SA Real GDP Growth',        'ZARSGDPY Index', 'LAST_PRICE', null, true, 'manual', '%'),
  ('SA Health Monitor', 'SA Nominal GDP Growth',     'ZANSGDPY Index', 'LAST_PRICE', null, true, 'manual', '%'),
  ('SA Health Monitor', 'SA Budget Balance % GDP',   'EHBBZA Index',   'LAST_PRICE', null, true, 'manual', '%'),
  ('SA Health Monitor', 'SA Primary Balance % GDP',  'GAPBZA Index',   'LAST_PRICE', null, true, 'manual', '%'),
  ('SA Health Monitor', 'SA Debt-to-GDP Ratio',      null,             'MANUAL',     null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Non-residents',          null, 'MANUAL', null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Banks',                  null, 'MANUAL', null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Insurers',               null, 'MANUAL', null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Local Pension Funds',    null, 'MANUAL', null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Unit Trusts & Hedge Funds', null, 'MANUAL', null, true, 'manual', '%'),
  ('SA Health Monitor', 'Govt Bonds: Other',                  null, 'MANUAL', null, true, 'manual', '%')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set bloomberg_ticker = excluded.bloomberg_ticker, bloomberg_field = excluded.bloomberg_field,
              source = 'manual', is_active = true, unit = excluded.unit;
