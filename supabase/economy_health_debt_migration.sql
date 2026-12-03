-- Make SA Debt-to-GDP refresh from Bloomberg like the other macro charts.
-- Adds the two component series (government debt level + nominal GDP level) that the
-- HP sheet uses to compute the ratio; the chart then plots debt/GDP x100 as bars and
-- the watcher keeps both components current on "Refresh from Bloomberg".
-- Also retires the old hand-computed "SA Debt-to-GDP Ratio" instrument (now unused).
-- Run ONCE in the Supabase SQL editor, then run:  py supabase/economy_health_load.py
insert into pack.instruments (category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, unit)
values
  ('SA Health Monitor', 'SA Nominal Government Debt', 'SANDTGLD Index', 'LAST_PRICE', null, true, 'manual', 'Rm'),
  ('SA Health Monitor', 'SA Nominal GDP Level',       'ZANSDEX Index',  'LAST_PRICE', null, true, 'manual', 'Rm')
on conflict (category, name, coalesce(bloomberg_ticker, ''), coalesce(currency, ''))
do update set bloomberg_ticker = excluded.bloomberg_ticker, bloomberg_field = excluded.bloomberg_field,
              source = 'manual', is_active = true, unit = excluded.unit;

update pack.instruments set is_active = false
 where category = 'SA Health Monitor' and name = 'SA Debt-to-GDP Ratio';
