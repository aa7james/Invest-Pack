import { supabase } from '../supabaseClient'

// Time-range keys -> number of months back (null = all history).
const RANGE_MONTHS = {
  '1M': 1, '3M': 3, '6M': 6, '1Y': 12, '2Y': 24, '5Y': 60, '10Y': 120, 'ALL': null,
}

export const RANGES = ['1M', '3M', '6M', '1Y', '2Y', '5Y', '10Y', 'ALL']

// Given an anchor date (the latest data date) and a range key, return the ISO
// start date to filter from (or null for ALL).
export function rangeStart(anchorISO, range) {
  // A chart can store an explicit start date (YYYY-MM-DD) instead of a preset,
  // e.g. an index chart rebased from a specific date.
  if (/^\d{4}-\d{2}-\d{2}$/.test(range)) return range
  const months = RANGE_MONTHS[range]
  if (!months || !anchorISO) return null
  const d = new Date(anchorISO + 'T00:00:00')
  d.setMonth(d.getMonth() - months)
  return d.toISOString().slice(0, 10)
}

// Session cache: each instrument's history is downloaded at most once (keyed by
// instrument id + from-date), so charts that share instruments don't refetch.
const _obsCache = new Map()
export function clearObsCache() { _obsCache.clear() }

// One page of a series, retried a few times on transient errors (Supabase free
// tier can 500/timeout while it wakes from idle). Without this, a single
// momentary blip leaves one chart broken while the rest load fine.
async function fetchPage(id, fromISO, offset, PAGE) {
  for (let attempt = 0; ; attempt++) {
    let q = supabase
      .from('pack_data')
      .select('obs_date, value')
      .eq('instrument_id', id)
      .order('obs_date', { ascending: true })
      .range(offset, offset + PAGE - 1)
    if (fromISO) q = q.gte('obs_date', fromISO)
    const { data, error } = await q
    if (!error) return data
    const msg = error.message || String(error)
    const transient = /timeout|fetch|network|load failed|50[0234]|rate/i.test(msg)
    if (attempt >= 3 || !transient) throw error
    await new Promise((r) => setTimeout(r, 400 * (attempt + 1)))
  }
}

async function fetchOneInstrument(id, fromISO) {
  const key = `${id}|${fromISO || 'all'}`
  if (_obsCache.has(key)) return _obsCache.get(key)
  const pts = []
  const PAGE = 1000
  let offset = 0
  while (true) {
    const data = await fetchPage(id, fromISO, offset, PAGE)
    if (!data || data.length === 0) break
    for (const row of data) pts.push({ date: row.obs_date, value: row.value })
    if (data.length < PAGE) break
    offset += PAGE
  }
  _obsCache.set(key, pts)
  return pts
}

// Fetch all observations for the given instrument ids from `fromISO` onward.
// Returns Map<instrument_id, [{date,value}]>. Uses the session cache above.
export async function fetchObservations(instrumentIds, fromISO) {
  const out = new Map()
  if (!instrumentIds.length) return out
  const results = await Promise.all(instrumentIds.map((id) => fetchOneInstrument(id, fromISO)))
  instrumentIds.forEach((id, i) => out.set(id, results[i]))
  return out
}

// Decimate a sorted array to at most `max` points (keeps first & last). Used by
// SeriesChart for DISPLAY only — applied AFTER the date window is chosen, so a
// short window keeps every point and only a long one is thinned.
export function decimate(points, max = 1500) {
  if (points.length <= max) return points
  const step = points.length / max
  const out = []
  for (let i = 0; i < max; i++) out.push(points[Math.floor(i * step)])
  const last = points[points.length - 1]
  if (out[out.length - 1] !== last) out.push(last)
  return out
}

// Builders used to decimate their output here, over the FULL history. That
// starved short windows: zooming to 3 months just clipped an already-thinned
// line down to a couple of points. They now return full detail and SeriesChart
// thins after the window is applied. This stays an identity pass-through so all
// existing call sites keep working without change.
function downsample(points) { return points }

// Build a Recharts-ready dataset.
//   series: [{ key, instrumentId }]  (for 'value' mode)
//   For 'spread' mode: seriesA/seriesB are single {key,instrumentId}, result key 'spread'.
// Returns { data: [{date, key1, key2, ...}], keys: [key,...] }
export async function buildValueSeries(series, anchorISO, range) {
  const from = rangeStart(anchorISO, range)
  const ids = series.map((s) => s.instrumentId)
  const obs = await fetchObservations(ids, from)

  // union of dates
  const dateSet = new Set()
  const perKey = {}
  for (const s of series) {
    const pts = downsample(obs.get(s.instrumentId) || [])
    perKey[s.key] = new Map(pts.map((p) => [p.date, p.value]))
    for (const p of pts) dateSet.add(p.date)
  }
  const dates = Array.from(dateSet).sort()

  // Carry the last known value forward across gaps, but only within each series'
  // own span (its first→last actual observation). A weekly/monthly series then
  // reads as one continuous line on a daily axis instead of dropping out on the
  // days it has no print. We never invent data before a series starts or after
  // it ends — those stay blank.
  for (const s of series) {
    const m = perKey[s.key]
    let firstIdx = -1
    let lastIdx = -1
    for (let i = 0; i < dates.length; i++) {
      if (m.has(dates[i])) { if (firstIdx < 0) firstIdx = i; lastIdx = i }
    }
    if (firstIdx < 0) continue
    let carried = null
    for (let i = firstIdx; i <= lastIdx; i++) {
      if (m.has(dates[i])) carried = m.get(dates[i])
      else m.set(dates[i], carried)
    }
  }

  const data = dates.map((date) => {
    const row = { date }
    for (const s of series) row[s.key] = perKey[s.key].get(date) ?? null
    return row
  })
  return { data, keys: series.map((s) => s.key) }
}

// SA 10Y bond yield (line) vs Prime rate (filled area) on one % axis. Both
// forward-filled so the stepped policy rate reads as a continuous shaded band
// under the daily bond-yield line. Returns a `composed` spec for SeriesChart.
export async function buildYieldPrime(sa10yId, primeId, anchorISO, range) {
  const yieldKey = 'SA 10Y Bond Yield'
  const primeKey = 'SA Prime Rate (SABROR)'
  const base = await buildValueSeries(
    [{ key: yieldKey, instrumentId: sa10yId }, { key: primeKey, instrumentId: primeId }],
    anchorISO, range,
  )
  return {
    data: base.data,
    keys: [primeKey, yieldKey],
    composed: [
      { key: primeKey, kind: 'area', color: '#2f6fd0' },
      { key: yieldKey, kind: 'line', color: '#ffffff' },
    ],
    percent: true,
  }
}

// Bloomberg cumulative total return (gross dividends), in %, geometrically
// re-anchored to each series' first value in the shown range:
//   r_t = ((1 + s_t/100) / (1 + s_base/100) − 1) × 100
// A straight subtraction would be wrong — Bloomberg's cumulative field already
// compounds — so we rebase on the wealth ratio instead.
export async function buildTotalReturn(series, anchorISO, range) {
  // Always build the FULL history so the chart's date-range controls (5Y, 10Y,
  // a FROM date) can actually reach back — SeriesChart re-anchors each line to
  // 0% at the first visible date, so the shown window decides the base, not this
  // build. (`range` is intentionally ignored here for that reason.)
  const base = await buildValueSeries(series, anchorISO, 'ALL')
  const bases = {}
  for (const k of base.keys) {
    for (const row of base.data) {
      if (row[k] != null) { bases[k] = row[k]; break }
    }
  }
  const data = base.data.map((row) => {
    const r = { date: row.date }
    for (const k of base.keys) {
      r[k] = (row[k] != null && bases[k] != null)
        ? ((1 + row[k] / 100) / (1 + bases[k] / 100) - 1) * 100
        : null
    }
    return r
  })
  return { data, keys: base.keys }
}

// Like buildValueSeries but rebases each series to 100 at its first value in range.
export async function buildIndexedSeries(series, anchorISO, range) {
  const base = await buildValueSeries(series, anchorISO, range)
  const firsts = {}
  for (const k of base.keys) {
    for (const row of base.data) {
      if (row[k] != null) { firsts[k] = row[k]; break }
    }
  }
  const data = base.data.map((row) => {
    const r = { date: row.date }
    for (const k of base.keys) {
      r[k] = (row[k] != null && firsts[k]) ? (row[k] / firsts[k]) * 100 : null
    }
    return r
  })
  return { data, keys: base.keys }
}

// Common-base index: rebase every series to 100 at the first date on which they
// ALL have data (e.g. S&P 500 / ex-Mag 7 / Mag 7 from Jan 2019), and start the
// chart there — a like-for-like relative-performance comparison instead of each
// line rebasing to its own (different) start.
export async function buildIndexCommon(series) {
  const ids = series.map((s) => s.instrumentId)
  const obs = await fetchObservations(ids, null)
  const keys = series.map((s) => s.key)

  // Common start = the latest first-observation across the series (the earliest
  // date on which they all exist, e.g. 2019 for S&P / ex-Mag 7 / Mag 7).
  let commonStart = null
  for (const s of series) {
    const pts = obs.get(s.instrumentId) || []
    if (!pts.length) return { data: [], keys }
    if (commonStart === null || pts[0].date > commonStart) commonStart = pts[0].date
  }

  // Restrict each series to the shared window FIRST, then downsample — so the
  // ~800-point budget is spent on the window actually shown (full daily detail),
  // not diluted across decades of pre-window history one series happens to have.
  const perKey = {}
  const dateSet = new Set()
  for (const s of series) {
    const win = (obs.get(s.instrumentId) || []).filter((p) => p.date >= commonStart)
    const ds = downsample(win)
    perKey[s.key] = new Map(ds.map((p) => [p.date, p.value]))
    for (const p of ds) dateSet.add(p.date)
  }
  const dates = Array.from(dateSet).sort()

  // Forward-fill within each series' span so all lines share the daily axis.
  for (const k of keys) {
    const m = perKey[k]
    let firstIdx = -1, lastIdx = -1
    for (let i = 0; i < dates.length; i++) if (m.has(dates[i])) { if (firstIdx < 0) firstIdx = i; lastIdx = i }
    if (firstIdx < 0) continue
    let carried = null
    for (let i = firstIdx; i <= lastIdx; i++) {
      if (m.has(dates[i])) carried = m.get(dates[i]); else m.set(dates[i], carried)
    }
  }

  const bases = {}
  for (const k of keys) {
    for (const d of dates) { const v = perKey[k].get(d); if (v != null) { bases[k] = v; break } }
  }
  const data = dates.map((date) => {
    const r = { date }
    for (const k of keys) { const v = perKey[k].get(date); r[k] = (v != null && bases[k]) ? (v / bases[k]) * 100 : null }
    return r
  })
  return { data, keys }
}

// Computed "nitrogen margin": (A - coeffB*B) on common dates, plus its expanding
// (cumulative) average. Mirrors the Excel "Urea Price − 0.58×Ammonia" chart.
export async function buildNitrogenSpread(a, b, anchorISO, range, coeffB = 0.58, spreadLabel = 'Spread') {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([a.instrumentId, b.instrumentId], from)
  const ma = new Map((obs.get(a.instrumentId) || []).map((p) => [p.date, p.value]))
  const mb = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(ma.keys()).filter((d) => mb.has(d)).sort()

  let cum = 0
  let n = 0
  const full = dates.map((date) => {
    const v = ma.get(date) - coeffB * mb.get(date)
    cum += v
    n += 1
    return { date, [spreadLabel]: v, 'Moving average': cum / n }
  })
  const ds = downsample(full)
  return { data: ds, keys: [spreadLabel, 'Moving average'] }
}

function pearson(x, y) {
  const n = x.length
  let sx = 0, sy = 0, sxy = 0, sxx = 0, syy = 0
  for (let i = 0; i < n; i++) { sx += x[i]; sy += y[i]; sxy += x[i] * y[i]; sxx += x[i] * x[i]; syy += y[i] * y[i] }
  const cov = n * sxy - sx * sy
  const dx = Math.sqrt(n * sxx - sx * sx)
  const dy = Math.sqrt(n * syy - sy * sy)
  return (dx && dy) ? cov / (dx * dy) : 0
}

// Rolling `window`-day correlation of the daily log returns of A vs B, with the
// small-sample bias correction used in the pack (Platinum/Gold Correlation).
export async function buildCorrelation(a, b, anchorISO, range, label, window = 252) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([a.instrumentId, b.instrumentId], from)
  const ma = new Map((obs.get(a.instrumentId) || []).map((p) => [p.date, p.value]))
  const mb = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(ma.keys()).filter((d) => mb.has(d)).sort()
  const ra = [], rb = [], rd = []
  for (let i = 1; i < dates.length; i++) {
    const a0 = ma.get(dates[i - 1]), a1 = ma.get(dates[i])
    const b0 = mb.get(dates[i - 1]), b1 = mb.get(dates[i])
    if (a0 > 0 && a1 > 0 && b0 > 0 && b1 > 0) {
      ra.push(Math.log(a1 / a0)); rb.push(Math.log(b1 / b0)); rd.push(dates[i])
    }
  }
  const out = []
  for (let i = window - 1; i < ra.length; i++) {
    const r = pearson(ra.slice(i - window + 1, i + 1), rb.slice(i - window + 1, i + 1))
    out.push({ date: rd[i], [label]: r * (1 - (1 - r * r) / (2 * (window - 1))) })
  }
  return { data: downsample(out), keys: [label] }
}

// Sponge premium proxy: 60-day average of ((NA + EU)/2 - spot), dropping
// outliers > $30 (matches the pack's 'Combined 60dma').
export async function buildSpongePremium(na, eu, spot, anchorISO, range, label, maWin = 60) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([na.instrumentId, eu.instrumentId, spot.instrumentId], from)
  const mn = new Map((obs.get(na.instrumentId) || []).map((p) => [p.date, p.value]))
  const me = new Map((obs.get(eu.instrumentId) || []).map((p) => [p.date, p.value]))
  const ms = new Map((obs.get(spot.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(mn.keys()).filter((d) => me.has(d) && ms.has(d)).sort()
  const prem = dates.map((d) => {
    const p = (mn.get(d) + me.get(d)) / 2 - ms.get(d)
    return Math.abs(p) > 30 ? null : p
  })
  const out = []
  for (let i = 0; i < dates.length; i++) {
    if (i < maWin - 1) continue
    const win = prem.slice(i - maWin + 1, i + 1).filter((v) => v != null)
    if (!win.length) continue
    out.push({ date: dates[i], [label]: win.reduce((s, v) => s + v, 0) / win.length })
  }
  return { data: downsample(out), keys: [label] }
}

// Seasonal overlay: one line per year, x-axis = the 12 months (default calendar
// year, Jan start), plotting each month's value (NOT cumulative). Used for the
// chicken "run rate" chart. Only the most recent `maxSeasons` years are shown.
const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
export async function buildSeasonal(instrumentId, startMonth = 1, maxSeasons = 8) {
  const obs = await fetchObservations([instrumentId], null)
  const pts = obs.get(instrumentId) || []
  const MONTHS = Array.from({ length: 12 }, (_, i) => MONTH_NAMES[(startMonth - 1 + i) % 12])
  const bySeason = {}
  for (const p of pts) {
    const [y, m] = p.date.split('-').map(Number)
    const season = m >= startMonth ? y : y - 1
    const idx = (m - startMonth + 12) % 12
    if (!bySeason[season]) bySeason[season] = {}
    bySeason[season][idx] = p.value
  }
  let seasons = Object.keys(bySeason).sort()
  if (seasons.length > maxSeasons) seasons = seasons.slice(seasons.length - maxSeasons)
  const data = MONTHS.map((mon, idx) => {
    const row = { month: mon }
    for (const s of seasons) row[s] = bySeason[s][idx] ?? null
    return row
  })
  return { data, keys: seasons, xKey: 'month' }
}

// Macau daily-average GGR = monthly GGR / calendar days in that month.
export async function buildDailyAvg(ggrId, anchorISO, range) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([ggrId], from)
  const pts = obs.get(ggrId) || []
  const K = 'Daily Average GGR'
  const data = pts.map((p) => {
    const [y, m] = p.date.split('-').map(Number)
    const days = new Date(Date.UTC(y, m, 0)).getUTCDate()
    return { date: p.date, [K]: p.value / days }
  })
  return { data: downsample(data), keys: [K], xKey: 'date', bar: true }
}

// Macau GGR per visitor = monthly GGR (MOP m) / visitors (thousands) * 1000.
export async function buildPerVisitor(ggrId, visitorsId) {
  const obs = await fetchObservations([ggrId, visitorsId].filter((x) => x != null), null)
  const ggr = obs.get(ggrId) || []
  const vis = monthlyLast(obs.get(visitorsId) || [])
  const K = 'GGR per Visitor'
  const data = []
  for (const p of ggr) {
    const v = vis.get(p.date.slice(0, 7))
    if (v) data.push({ date: p.date, [K]: (p.value * 1000) / v })
  }
  // Cap the axis so the COVID-era outlier goes off-chart (like the pack).
  return { data: downsample(data), keys: [K], xKey: 'date', bar: true, domainMax: 30000 }
}

// Macau visitors as a stacked bar: Chinese visitors + the rest, so the total
// bar height is Total Visitors (matches the pack).
export async function buildVisitorsStack(chineseId, totalId) {
  const obs = await fetchObservations([chineseId, totalId].filter((x) => x != null), null)
  const chinese = monthlyLast(obs.get(chineseId) || [])
  const total = monthlyLast(obs.get(totalId) || [])
  const CH = 'Chinese Visitors'
  const OTHER = 'Other Visitors'
  const months = [...total.keys()].sort()
  const data = months.map((m) => {
    const c = chinese.get(m) ?? 0
    const t = total.get(m) ?? 0
    return { date: `${m}-01`, [CH]: c, [OTHER]: Math.max(0, t - c) }
  })
  return { data: downsample(data), keys: [CH, OTHER], xKey: 'date', stackedBar: true }
}

// Macau year-to-date growth % (line, left axis) vs monthly revenue (bars, right
// axis). YtD growth = this year's Jan..month total vs the same period last year
// — smoother than raw monthly YoY, matching the pack.
export async function buildMacauYtd(ggrId) {
  const obs = await fetchObservations([ggrId], null)
  const pts = (obs.get(ggrId) || []).slice().sort((a, b) => (a.date < b.date ? -1 : 1))
  const REV = 'Monthly Revenue'
  const YTD = 'YtD Growth %'
  const ytd = new Map()
  const runByYear = {}
  for (const p of pts) {
    const [y, m] = p.date.split('-').map(Number)
    runByYear[y] = (runByYear[y] || 0) + p.value
    ytd.set(`${y}-${String(m).padStart(2, '0')}`, runByYear[y])
  }
  const data = pts.map((p) => {
    const key = p.date.slice(0, 7)
    const prev = ytd.get(shiftMonth(key, 12))
    return { date: p.date, [REV]: p.value, [YTD]: prev ? (ytd.get(key) / prev - 1) * 100 : null }
  })
  // Growth % = bars (left), Monthly Revenue = line (right), matching the pack.
  return { data, keys: [YTD, REV], xKey: 'date', dual: { left: [YTD], right: [REV], leftBar: true } }
}

// OEM market share: each group's brand-unit sum divided by the total, monthly.
// Brands map to groups exactly as the workbook does (BYD sits in China). Input
// is the per-brand monthly units; the shares are computed here.
const OEM_GROUPS = {
  China: ['GWM/haval', 'Chery', 'Jetour', 'Omoda and Jaecoo', 'BYD'],
  India: ['Suzuki', 'Mahindra'],
  Motus: ['Hyundai', 'Kia', 'Renault'],
  Toyota: ['Toyota'],
  Germany: ['VW', 'BMW'],
  Rest: ['Nissan', 'Ford', 'Isuzu'],
}
const OEM_ORDER = ['China', 'India', 'Motus', 'Toyota', 'Germany', 'Rest']

export async function buildOemShare(brandSeries) {
  // brandSeries: [{ name, instrumentId }]
  const ids = brandSeries.map((b) => b.instrumentId)
  const obs = await fetchObservations(ids, null)
  const byBrand = {}
  const monthSet = new Set()
  for (const b of brandSeries) {
    const m = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
    byBrand[b.name] = m
    for (const d of m.keys()) monthSet.add(d)
  }
  const months = [...monthSet].sort()
  const data = months.map((d) => {
    const row = { date: d }
    const groupVal = {}
    let total = 0
    for (const g of OEM_ORDER) {
      let sum = 0
      for (const brand of OEM_GROUPS[g]) sum += byBrand[brand]?.get(d) || 0
      groupVal[g] = sum
      total += sum
    }
    for (const g of OEM_ORDER) row[g] = total ? (groupVal[g] / total) * 100 : null
    return row
  })
  return { data, keys: OEM_ORDER, xKey: 'date' }
}

// Cars sold for hire: monthly # = (% sold for hire) * (total cars), then the
// trailing 12-month rolling sum. Inputs are the % and the total.
export async function buildHireRolling(pctId, totalId, window = 12) {
  const obs = await fetchObservations([pctId, totalId].filter((x) => x != null), null)
  const pct = new Map((obs.get(pctId) || []).map((p) => [p.date, p.value]))
  const tot = new Map((obs.get(totalId) || []).map((p) => [p.date, p.value]))
  const months = [...pct.keys()].filter((d) => tot.has(d)).sort()
  const monthly = months.map((d) => ({ date: d, n: pct.get(d) * tot.get(d) }))
  const K = 'Rolling 12 Months'
  const out = []
  for (let i = window - 1; i < monthly.length; i++) {
    let sum = 0
    for (let j = i - window + 1; j <= i; j++) sum += monthly[j].n
    out.push({ date: monthly[i].date, [K]: sum })
  }
  return { data: out, keys: [K], xKey: 'date' }
}

// Trailing N-month rolling sum of a monthly series (e.g. SA vehicle volumes,
// cars sold for hire). Auto-extends as new months are added.
export async function buildRolling12(instrumentId, window = 12) {
  const obs = await fetchObservations([instrumentId], null)
  const pts = (obs.get(instrumentId) || []).slice().sort((a, b) => (a.date < b.date ? -1 : 1))
  const K = 'Rolling 12 Months'
  const out = []
  for (let i = window - 1; i < pts.length; i++) {
    let sum = 0
    let ok = true
    for (let j = i - window + 1; j <= i; j++) {
      if (pts[j].value == null) { ok = false; break }
      sum += pts[j].value
    }
    if (ok) out.push({ date: pts[i].date, [K]: sum })
  }
  return { data: downsample(out), keys: [K], xKey: 'date' }
}

// Shift a 'YYYY-MM' month key back by n months.
function shiftMonth(key, n) {
  let [y, m] = key.split('-').map(Number)
  m -= n
  while (m <= 0) { m += 12; y -= 1 }
  return `${y}-${String(m).padStart(2, '0')}`
}

// Reduce daily points to one value per calendar month (the month's last value).
function monthlyLast(pts) {
  const m = new Map()
  for (const p of pts) m.set(p.date.slice(0, 7), p.value)
  return m
}

// Proxy broiler feed price, per the Chicken Dashboard workbook:
//   Proxy Feed = 0.67 * Maize + 0.33 * Soya Meal,   Soya Meal = 0.9229 * SSPPSBID.
// SSPPSBID (the ZAR soybean index) only exists recently, so months in that era
// are computed live from Bloomberg (auto-updating); earlier months fall back to
// the stored historical values loaded from the workbook.
const PROXY_MAIZE_W = 0.67
const PROXY_SOYA_W = 0.33
const SOYA_MEAL_K = 0.9229

function computeProxyMonthly(maizeM, sspM, storedM) {
  const months = new Set([...maizeM.keys(), ...sspM.keys(), ...storedM.keys()])
  const out = new Map()
  for (const m of months) {
    if (sspM.has(m) && maizeM.has(m)) {
      out.set(m, PROXY_MAIZE_W * maizeM.get(m) + PROXY_SOYA_W * SOYA_MEAL_K * sspM.get(m))
    } else if (storedM.has(m)) {
      out.set(m, storedM.get(m))
    }
  }
  return out
}

// Computed Proxy Feed Price line (see computeProxyMonthly above).
export async function buildProxyFeed(maizeId, sspId, storedId) {
  const ids = [maizeId, sspId, storedId].filter((x) => x != null)
  const obs = await fetchObservations(ids, null)
  const proxy = computeProxyMonthly(
    monthlyLast(obs.get(maizeId) || []), monthlyLast(obs.get(sspId) || []),
    monthlyLast(obs.get(storedId) || []),
  )
  const K = 'Proxy Feed Price'
  const data = [...proxy.keys()].sort().map((m) => ({ date: `${m}-01`, [K]: proxy.get(m) }))
  return { data, keys: [K], xKey: 'date' }
}

// IQF-to-feed valuation chart: ARL share price (left axis, line) against the
// IQF / Proxy-Feed ratio (right axis, bars), monthly. IQF = the poultry price
// (c/kg) / 100, i.e. R/kg; the proxy feed is the computed series above (in
// R/ton), so ×1000 puts them on the same per-tonne basis. `lagMonths` lags the
// feed (e.g. the 6-month-lagged chart).
export async function buildIqfRatio(shareId, poultryId, maizeId, sspId, storedFeedId, lagMonths = 0) {
  const ids = [shareId, poultryId, maizeId, sspId, storedFeedId].filter((x) => x != null)
  const obs = await fetchObservations(ids, null)
  const share = monthlyLast(obs.get(shareId) || [])
  const poultry = monthlyLast(obs.get(poultryId) || [])
  const proxy = computeProxyMonthly(
    monthlyLast(obs.get(maizeId) || []), monthlyLast(obs.get(sspId) || []),
    monthlyLast(obs.get(storedFeedId) || []),
  )
  const months = Array.from(new Set([...share.keys(), ...poultry.keys()])).sort()
  const SHARE = 'ARL Share Price'
  const RATIO = lagMonths ? `IQF / ${lagMonths}m-lagged Proxy Feed` : 'IQF / Proxy Feed'
  const data = months.map((k) => {
    const f = proxy.get(shiftMonth(k, lagMonths))
    const iqf = poultry.has(k) ? poultry.get(k) / 100 : null   // c/kg -> R/kg
    return {
      date: `${k}-01`,
      [SHARE]: share.get(k) ?? null,
      [RATIO]: (iqf != null && f) ? (iqf * 1000) / f : null,
    }
  })
  return {
    data, keys: [SHARE, RATIO], xKey: 'date',
    dual: { left: [SHARE], right: [RATIO], rightBar: true },
  }
}

// Astral-style "broiler selling price vs feed price": the year-on-year (12-month)
// % change of the proxy feed price (orange area) against the YoY % change of the
// broiler selling price — the poultry/IQF price (blue bars) — monthly. Same two
// series that drive the IQF/Feed valuation charts, shown as rates of change
// rather than levels, on one shared % axis. (% change is scale-free, so the
// poultry c/kg → R/kg conversion used elsewhere is irrelevant here.)
export async function buildFeedSellingYoY(poultryId, maizeId, sspId, storedFeedId) {
  const ids = [poultryId, maizeId, sspId, storedFeedId].filter((x) => x != null)
  const obs = await fetchObservations(ids, null)
  const poultry = monthlyLast(obs.get(poultryId) || [])
  const proxy = computeProxyMonthly(
    monthlyLast(obs.get(maizeId) || []), monthlyLast(obs.get(sspId) || []),
    monthlyLast(obs.get(storedFeedId) || []),
  )
  const FEED = '% Change in broiler feed price'
  const SELL = '% Change in broiler selling price'
  const yoy = (map, m) => {
    const prev = map.get(shiftMonth(m, 12))   // same month, one year earlier
    const cur = map.get(m)
    return (cur != null && prev != null && prev !== 0) ? (cur / prev - 1) * 100 : null
  }
  const months = Array.from(new Set([...proxy.keys(), ...poultry.keys()])).sort()
  const data = months.map((m) => ({
    date: `${m}-01`,
    [FEED]: yoy(proxy, m),
    [SELL]: yoy(poultry, m),
  }))
  return {
    data, keys: [FEED, SELL], xKey: 'date',
    composed: [{ key: FEED, kind: 'area', color: '#e0a13a' }, { key: SELL, kind: 'bar', color: '#4f8cff' }],
    percent: true,
  }
}

// US Corporate vs Junk bond yields: both yields as lines, with their spread
// (junk − corporate) shaded as an area from zero on the same axis. Monthly.
export async function buildCorpJunk(corpId, junkId) {
  const obs = await fetchObservations([corpId, junkId].filter((x) => x != null), null)
  const corp = new Map((obs.get(corpId) || []).map((p) => [p.date, p.value]))
  const junk = new Map((obs.get(junkId) || []).map((p) => [p.date, p.value]))
  const CORP = 'US Corporate Bond Yield'
  const JUNK = 'US Junk Bond Yield'
  const SPREAD = 'Spread'
  const dates = Array.from(new Set([...corp.keys(), ...junk.keys()])).sort()
  const data = dates.map((d) => {
    const c = corp.has(d) ? corp.get(d) : null
    const j = junk.has(d) ? junk.get(d) : null
    return { date: d, [CORP]: c, [JUNK]: j, [SPREAD]: (c != null && j != null) ? j - c : null }
  })
  return {
    data, keys: [SPREAD, CORP, JUNK], xKey: 'date',
    composed: [
      { key: SPREAD, kind: 'area', color: '#35c78a' },
      { key: CORP, kind: 'line', color: '#e5674f' },
      { key: JUNK, kind: 'line', color: '#4f8cff' },
    ],
  }
}

// Weekly maize crop progress. Two manual series hold the raw SAGIS inputs
// (Prod deliveries + Adjustments, in tons). Per week: Week Total = deliveries +
// adjustments; within a season (May start) we cumulate to the running Prog Total
// and convert to million tons. Seasons overlay on a common week axis (1..52) so
// the current partial season simply ends at its last week (no flat carry-over),
// and only the most recent `maxSeasons` years are shown (the pack shows 11).
const CROP_MONTHS = ['May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar', 'Apr']

export async function buildCropProgress(deliveriesId, adjustmentsId, maxSeasons = 11) {
  const ids = [deliveriesId, adjustmentsId].filter((x) => x != null)
  const obs = await fetchObservations(ids, null)
  const del = obs.get(deliveriesId) || []
  const adj = new Map((obs.get(adjustmentsId) || []).map((p) => [p.date, p.value]))

  const bySeason = {}
  for (const p of del) {
    const [y, m] = p.date.split('-').map(Number)
    const season = m >= 5 ? y : y - 1
    if (!bySeason[season]) bySeason[season] = []
    bySeason[season].push({ date: p.date, total: p.value + (adj.get(p.date) || 0) })
  }
  let seasons = Object.keys(bySeason).sort()
  if (seasons.length > maxSeasons) seasons = seasons.slice(seasons.length - maxSeasons)

  const cumBySeason = {}
  let maxWeeks = 0
  for (const s of seasons) {
    const arr = bySeason[s].sort((a, b) => (a.date < b.date ? -1 : 1))
    let run = 0
    cumBySeason[s] = arr.map((x) => { run += x.total; return run / 1e6 })
    maxWeeks = Math.max(maxWeeks, cumBySeason[s].length)
  }

  const data = []
  for (let i = 0; i < maxWeeks; i++) {
    const row = { week: i + 1 }
    for (const s of seasons) row[s] = i < cumBySeason[s].length ? cumBySeason[s][i] : null
    data.push(row)
  }

  // Month tick positions: label the week where each calendar month first begins.
  const ticks = []
  const tickLabels = {}
  let lastM = -1
  for (let i = 0; i < maxWeeks; i++) {
    const d = new Date(Date.UTC(2025, 4, 1))
    d.setUTCDate(d.getUTCDate() + 7 * i)
    const mi = (d.getUTCMonth() - 4 + 12) % 12
    if (mi !== lastM) { ticks.push(i + 1); tickLabels[i + 1] = CROP_MONTHS[mi]; lastM = mi }
  }
  return { data, keys: seasons, xKey: 'week', ticks, tickLabels }
}

// SA maize (USD/t) vs world corn (CBOT cents/bushel -> $/t via x0.393683) + the
// difference, on a comparable basis. Mirrors the pack's SA Corn vs World Corn.
export async function buildCornCompare(sa, world, anchorISO, range, factor = 0.393683) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([sa.instrumentId, world.instrumentId], from)
  const msa = new Map((obs.get(sa.instrumentId) || []).map((p) => [p.date, p.value]))
  const mw = new Map((obs.get(world.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(msa.keys()).filter((d) => mw.has(d)).sort()
  let pts = dates.map((d) => {
    const s = msa.get(d)
    const w = mw.get(d) * factor
    return { date: d, 'SA Yellow Maize ($/t)': s, 'CBOT Corn ($/t)': w, 'Difference ($/t)': s - w }
  })
  pts = downsample(pts)
  return { data: pts, keys: ['SA Yellow Maize ($/t)', 'CBOT Corn ($/t)', 'Difference ($/t)'] }
}

// Ratio A / B on dates where both exist (e.g. Platinum/Gold).
export async function buildRatioSeries(a, b, anchorISO, range, label, scale = 1) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([a.instrumentId, b.instrumentId], from)
  const ma = new Map((obs.get(a.instrumentId) || []).map((p) => [p.date, p.value]))
  const mb = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(ma.keys()).filter((d) => mb.has(d) && mb.get(d)).sort()
  let pts = dates.map((date) => ({ date, [label]: (ma.get(date) / mb.get(date)) * scale }))
  pts = downsample(pts)
  return { data: pts, keys: [label] }
}

// Discount-to-NAV tracker: one line per (price, NAV) pair = (1 − price/NAV) × 100.
// The price is a live Bloomberg series (daily); the NAV is a manual series the
// user updates now and then. The NAV is carried forward from its first entry so a
// value entered occasionally applies to every trading day until the next update
// (and the latest NAV holds through today) — the price moves the discount daily.
// pairs: [{ priceId, navId, label }]. Price and NAV must share units.
export async function buildNavDiscount(pairs, anchorISO, range) {
  const from = rangeStart(anchorISO, range)
  const ids = []
  for (const p of pairs) ids.push(p.priceId, p.navId)
  const obs = await fetchObservations(ids, from)

  const dateSet = new Set()
  const perLabel = {}
  for (const p of pairs) {
    const price = downsample((obs.get(p.priceId) || []).slice().sort((x, y) => (x.date < y.date ? -1 : 1)))
    const nav = (obs.get(p.navId) || []).slice().sort((x, y) => (x.date < y.date ? -1 : 1))
    const m = new Map()
    let ni = 0
    let navNow = null
    for (const pt of price) {
      while (ni < nav.length && nav[ni].date <= pt.date) { navNow = nav[ni].value; ni += 1 }
      if (navNow && navNow !== 0 && pt.value != null) {
        m.set(pt.date, (1 - pt.value / navNow) * 100)
        dateSet.add(pt.date)
      }
    }
    perLabel[p.label] = m
  }

  const dates = Array.from(dateSet).sort()
  const keys = pairs.map((p) => p.label)
  const data = dates.map((date) => {
    const row = { date }
    for (const p of pairs) row[p.label] = perLabel[p.label].get(date) ?? null
    return row
  })
  return { data, keys }
}

// JSE PE / S&P PE ratio, with an "Equal = 1" reference and the period average.
export async function buildPeRatio(a, b) {
  const obs = await fetchObservations([a.instrumentId, b.instrumentId], null)
  const ma = new Map((obs.get(a.instrumentId) || []).map((p) => [p.date, p.value]))
  const mb = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(ma.keys()).filter((d) => mb.has(d) && mb.get(d)).sort()
  let pts = dates.map((date) => ({ date, Ratio: ma.get(date) / mb.get(date) }))
  pts = downsample(pts)
  const vals = pts.map((p) => p.Ratio).filter((v) => v != null)
  const mean = vals.length ? vals.reduce((s, v) => s + v, 0) / vals.length : null
  return {
    data: pts, keys: ['Ratio'], xKey: 'date',
    refLines: [
      { y: 1, color: '#35c78a', label: 'Equal' },
      ...(mean != null ? [{ y: mean, color: '#9fb3d8', dashed: true, label: 'Average' }] : []),
    ],
  }
}

// USDZAR and the ZAR trade-weighted index, both indexed to 100 at the common
// start; the TWI is inverted (base/value) so a weaker rand rises with USDZAR.
// The grey "Difference" (USDZAR idx − TWI idx) is shown on a second axis.
export async function buildZarTwi(usdId, twiId) {
  const obs = await fetchObservations([usdId, twiId], null)
  const mu = new Map((obs.get(usdId) || []).map((p) => [p.date, p.value]))
  const mt = new Map((obs.get(twiId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(mu.keys()).filter((d) => mt.has(d) && mu.get(d) && mt.get(d)).sort()
  if (!dates.length) return { data: [], keys: [] }
  const ub = mu.get(dates[0]); const tb = mt.get(dates[0])
  const USD = 'USDZAR Currency'; const TWI = 'ZAR Trade Weighted Index'; const DIFF = 'Difference'
  let pts = dates.map((date) => {
    const u = (mu.get(date) / ub) * 100
    const t = (tb / mt.get(date)) * 100   // inverted: weaker rand -> up
    return { date, [USD]: u, [TWI]: t, [DIFF]: u - t }
  })
  pts = downsample(pts)
  return { data: pts, keys: [USD, TWI, DIFF], xKey: 'date', zarTwi: { lines: [USD, TWI], area: DIFF } }
}

// Relative strength of the SA sector indices (replicates the pack's Excel chart,
// "6.2 Data" cols R/S/T + bands X..AC). This builder just returns the three raw index
// levels over the window; the relative-strength maths happens in `relStrengthTransform`
// at render time, so it re-indexes to whatever start date is shown. logY, because the
// bands are reciprocal (log-symmetric) about 1.
export async function buildRelativeStrength(indId, finId, resId, anchorISO, range) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([indId, finId, resId], from)
  const mi = new Map((obs.get(indId) || []).map((p) => [p.date, p.value]))
  const mf = new Map((obs.get(finId) || []).map((p) => [p.date, p.value]))
  const mr = new Map((obs.get(resId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(mi.keys()).filter((d) => mf.has(d) && mr.has(d)
    && mi.get(d) > 0 && mf.get(d) > 0 && mr.get(d) > 0).sort()
  // Resample to one point per calendar month (the last trading day of each month),
  // like the pack's Excel chart. The index axis then spaces 1960→today evenly instead
  // of letting the daily post-2005 era (thousands of points) crush the earlier monthly
  // history into a sliver on the left.
  const byMonth = new Map()
  for (const d of dates) byMonth.set(d.slice(0, 7), d)
  const monthly = Array.from(byMonth.values())
  const IND = 'Industrials', FIN = 'Financials', RES = 'Resources'
  const rows = monthly.map((date) => ({
    date, [IND]: mi.get(date), [FIN]: mf.get(date), [RES]: mr.get(date),
  }))
  return {
    data: rows, keys: [IND, FIN, RES], xKey: 'date', logY: true, relStrength: true,
    colors: { [IND]: '#e5674f', [FIN]: '#8a63d2', [RES]: '#35c78a' },
  }
}

// Turn a window of the three raw sector-index rows into the relative-strength series.
// Each index is first rebased to its first *visible* value, so the three all start at
// 1.0 on the shown start date (re-indexing when the window changes). The plotted value
// is the index ÷ geometric mean of the OTHER two (Excel cols R/S/T). Horizontal bands
// mark 1·(1±kσ) and the reciprocal 1/(1±kσ) for k = 1,2,3, where σ is the average
// standard deviation of the index-vs-geomean-of-all-three series (Excel's "Average STDEV").
export function relStrengthTransform(data, keys) {
  const [IND, FIN, RES] = keys
  const base = {}
  for (const k of keys) {
    for (const row of data) { if (row[k] > 0) { base[k] = row[k]; break } }
  }
  const rows = []
  const all3 = { [IND]: [], [FIN]: [], [RES]: [] }
  for (const row of data) {
    const i = (row[IND] > 0 && base[IND]) ? row[IND] / base[IND] : null
    const f = (row[FIN] > 0 && base[FIN]) ? row[FIN] / base[FIN] : null
    const r = (row[RES] > 0 && base[RES]) ? row[RES] / base[RES] : null
    if (i == null || f == null || r == null) { rows.push({ date: row.date }); continue }
    rows.push({
      date: row.date,
      [IND]: i / Math.sqrt(f * r),
      [FIN]: f / Math.sqrt(i * r),
      [RES]: r / Math.sqrt(i * f),
    })
    const gAll = Math.cbrt(i * f * r)
    all3[IND].push(i / gAll); all3[FIN].push(f / gAll); all3[RES].push(r / gAll)
  }
  const sd = (arr) => {
    if (arr.length < 2) return 0
    const m = arr.reduce((s, v) => s + v, 0) / arr.length
    return Math.sqrt(arr.reduce((s, v) => s + (v - m) ** 2, 0) / arr.length)
  }
  const sigma = (sd(all3[IND]) + sd(all3[FIN]) + sd(all3[RES])) / 3 || 0.0001
  // Bands are DATA, not grid — make them read clearly above the dashed CartesianGrid:
  // brighter than the gridlines, a touch thicker, nearly opaque.
  const refLines = [{ y: 1, color: '#d4ddf0', width: 1.5, opacity: 0.9, edgeLabel: '1.00' }]
  const styles = {
    1: { color: '#b2bee2', dashed: true, width: 1.5, opacity: 0.95 },
    2: { color: '#97a4cc', dotted: true, width: 1.4, opacity: 0.9 },
    3: { color: '#8190bb', dotted: true, width: 1.3, opacity: 0.85 },
  }
  for (const k of [1, 2, 3]) {
    const up = 1 * (1 + k * sigma), dn = 1 / (1 + k * sigma)
    refLines.push({ y: up, ...styles[k], edgeLabel: up.toFixed(2) })
    refLines.push({ y: dn, ...styles[k], edgeLabel: dn.toFixed(2) })
  }
  return { rows, refLines }
}

// SA Banks valuation bubble — ROE (y) vs forward EPS growth g (x), bubble size =
// P/B — computed LIVE from the daily Bloomberg feed so it auto-updates on every
// refresh (no manual entry). For each bank we read the latest value of four
// fields and derive g from the two EPS estimates:
//   ROE = RETURN_COM_EQY,  P/B = PX_TO_BOOK_RATIO,
//   g   = BEST_EPS_NXT_YR / EEPS_CURR_YR - 1   (shown as a percent).
// Instruments are resolved by (bloomberg_ticker, bloomberg_field) at runtime, so
// nothing is hard-coded to an id. Returns null if the feed does not yet carry all
// four fields for every bank, so the panel can fall back to its stored snapshot.
const BANK_BUBBLE = [
  { name: 'Absa',          ticker: 'ABG SJ Equity', color: '#FF3333' },
  { name: 'Capitec',       ticker: 'CPI SJ Equity', color: '#FF8C00' },
  { name: 'FirstRand',     ticker: 'FSR SJ Equity', color: '#FFFF00' },
  { name: 'Investec',      ticker: 'INL SJ Equity', color: '#AAAAAA' },
  { name: 'Nedbank',       ticker: 'NED SJ Equity', color: '#33CC33' },
  { name: 'Standard Bank', ticker: 'SBK SJ Equity', color: '#3399FF' },
]
const BUBBLE_FIELDS = ['RETURN_COM_EQY', 'PX_TO_BOOK_RATIO', 'EEPS_CURR_YR', 'BEST_EPS_NXT_YR']

export async function buildBankBubble() {
  const tickers = BANK_BUBBLE.map((b) => b.ticker)
  const { data: insts, error } = await supabase
    .from('instruments')
    .select('id, bloomberg_ticker, bloomberg_field')
    .in('bloomberg_ticker', tickers)
    .in('bloomberg_field', BUBBLE_FIELDS)
  if (error || !insts || !insts.length) return null

  const idOf = new Map()
  for (const r of insts) idOf.set(`${r.bloomberg_ticker}|${r.bloomberg_field}`, r.id)

  // Only the latest value of each field is needed; a ~2-year window is plenty to
  // catch the most recent print even for an infrequently-updated estimate.
  const from = new Date(); from.setFullYear(from.getFullYear() - 2)
  const ids = insts.map((r) => r.id)
  const obs = await fetchObservations(ids, from.toISOString().slice(0, 10))
  const latest = (id) => {
    const pts = obs.get(id) || []
    for (let i = pts.length - 1; i >= 0; i--) if (pts[i].value != null) return pts[i].value
    return null
  }

  const pts = []
  for (const b of BANK_BUBBLE) {
    const roe = latest(idOf.get(`${b.ticker}|RETURN_COM_EQY`))
    const pb = latest(idOf.get(`${b.ticker}|PX_TO_BOOK_RATIO`))
    const cur = latest(idOf.get(`${b.ticker}|EEPS_CURR_YR`))
    const nxt = latest(idOf.get(`${b.ticker}|BEST_EPS_NXT_YR`))
    if (roe == null || pb == null || !cur || nxt == null) return null  // incomplete -> snapshot
    pts.push({
      name: b.name, color: b.color,
      roe: Math.round(roe * 100) / 100,
      pb: Math.round(pb * 100) / 100,
      g: Math.round((nxt / cur - 1) * 10000) / 100,
    })
  }
  return pts
}

// Spread A - B on dates where both exist.
export async function buildSpreadSeries(a, b, anchorISO, range, label) {
  const from = rangeStart(anchorISO, range)
  const obs = await fetchObservations([a.instrumentId, b.instrumentId], from)
  const ma = new Map((obs.get(a.instrumentId) || []).map((p) => [p.date, p.value]))
  const mb = new Map((obs.get(b.instrumentId) || []).map((p) => [p.date, p.value]))
  const dates = Array.from(ma.keys()).filter((d) => mb.has(d)).sort()
  let pts = dates.map((date) => ({ date, value: ma.get(date) - mb.get(date) }))
  pts = downsample(pts)
  const key = label || 'spread'
  return { data: pts.map((p) => ({ date: p.date, [key]: p.value })), keys: [key] }
}
