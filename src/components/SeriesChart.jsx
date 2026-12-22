import { useEffect, useState } from 'react'
import {
  ResponsiveContainer, ComposedChart, LineChart, AreaChart, Area, Line, Bar,
  XAxis, YAxis, CartesianGrid, Tooltip, ReferenceLine,
} from 'recharts'
import {
  buildValueSeries, buildSpreadSeries, buildIndexedSeries, buildNitrogenSpread,
  buildRatioSeries, buildNavDiscount, buildCorrelation, buildSpongePremium, buildCornCompare, buildSeasonal,
  buildCropProgress, buildIqfRatio, buildProxyFeed, buildRolling12,
  buildOemShare, buildHireRolling, buildDailyAvg, buildPerVisitor, buildMacauYtd,
  buildVisitorsStack, buildFeedSellingYoY, buildCorpJunk, buildIndexCommon,
  buildPeRatio, buildZarTwi, buildRelativeStrength, relStrengthTransform, decimate,
  buildYieldPrime, buildTotalReturn, rangeStart,
} from '../lib/series'
import { fmtNum } from '../lib/format'
import { loadCPI, inflationRate } from '../lib/inflation'

export const CHART_COLORS = [
  '#4f8cff', '#35c78a', '#e0a13a', '#e5674f', '#b06fe0',
  '#3ec9c9', '#e56fae', '#8fb03a', '#ff8c42', '#6c8cff',
]

// Distinct colour per series; golden-angle hues when there are many (e.g. seasons).
function lineColor(i, n) {
  if (n > CHART_COLORS.length) return `hsl(${Math.round((i * 137.508) % 360)}, 65%, 55%)`
  return CHART_COLORS[i % CHART_COLORS.length]
}

function axisDate(iso) {
  // Data spans many years, so label the axis by year only.
  return String(iso).slice(0, 4)
}

// Compound annual growth rate of one series over the rows currently shown:
// (last / first) ^ (1/years) − 1. Only meaningful for positive level/index
// series over a real time span, so we bail out otherwise (returns null).
function cagrFor(data, key) {
  let first = null, firstDate = null, last = null, lastDate = null
  for (const r of data) { if (r[key] != null) { first = r[key]; firstDate = r.date; break } }
  for (let i = data.length - 1; i >= 0; i--) {
    if (data[i][key] != null) { last = data[i][key]; lastDate = data[i].date; break }
  }
  if (first == null || last == null || first <= 0 || last <= 0 || !firstDate || !lastDate) return null
  const years = (new Date(lastDate) - new Date(firstDate)) / (365.25 * 24 * 3600 * 1000)
  if (years < 0.5) return null
  return { rate: Math.pow(last / first, 1 / years) - 1, from: firstDate, to: lastDate }
}

// "+12.6%" / "−3.1%" from a decimal rate.
function fmtPct(rate) {
  const p = rate * 100
  return `${p >= 0 ? '+' : '−'}${Math.abs(p).toFixed(1)}%`
}

// Build unique, human-readable keys for a chart's series.
function keysFor(series, instrumentsById) {
  const seen = new Map()
  return series.map((s) => {
    const inst = instrumentsById.get(s.instrument_id)
    let label = inst ? inst.name : `#${s.instrument_id}`
    if (inst && inst.currency) label += ` (${inst.currency})`
    const n = (seen.get(label) || 0) + 1
    seen.set(label, n)
    if (n > 1) label += ` #${n}`
    return { ...s, key: label }
  })
}

export default function SeriesChart({ def, range, anchorISO, instrumentsById, height = 280, reloadKey = 0,
  xMin = null, xMax = null, yMin = null, yMax = null, showInflation = false }) {
  const [state, setState] = useState({ loading: true, data: [], keys: [], error: null, last: {}, xKey: 'date', ticks: null, tickLabels: null, dual: null, stacked: false, bar: false, stackedBar: false, domainMax: null, yTicks: null })
  // SA CPI series (year-on-year %), loaded once when a chart opts into the
  // inflation comparison. Null until it arrives; the chart renders without it.
  const [cpiSeries, setCpiSeries] = useState(null)
  useEffect(() => {
    if (!showInflation) return
    let alive = true
    loadCPI().then((s) => { if (alive) setCpiSeries(s) }).catch(() => {})
    return () => { alive = false }
  }, [showInflation])

  useEffect(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true, error: null }))
    ;(async () => {
      try {
        let res
        if (def.chart_type === 'rolling12') {
          res = await buildRolling12(def.series[0].instrument_id)
        } else if (def.chart_type === 'oem_share') {
          const brandSeries = def.series.map((s) => ({
            name: (instrumentsById.get(s.instrument_id)?.name || '').replace(/^OEM: /, ''),
            instrumentId: s.instrument_id,
          }))
          res = await buildOemShare(brandSeries)
        } else if (def.chart_type === 'hire_rolling') {
          const pct = def.series.find((s) => s.role === 'pct')
          const tot = def.series.find((s) => s.role === 'total')
          res = await buildHireRolling(pct?.instrument_id, tot?.instrument_id)
        } else if (def.chart_type === 'macau_daily_avg') {
          res = await buildDailyAvg(def.series[0].instrument_id, anchorISO, range)
        } else if (def.chart_type === 'macau_per_visitor') {
          const g = def.series.find((s) => s.role === 'ggr')
          const v = def.series.find((s) => s.role === 'visitors')
          res = await buildPerVisitor(g?.instrument_id, v?.instrument_id)
        } else if (def.chart_type === 'macau_ytd') {
          res = await buildMacauYtd(def.series[0].instrument_id)
        } else if (def.chart_type === 'stacked_area') {
          const withKeys = keysFor(def.series, instrumentsById)
          res = await buildValueSeries(withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })), anchorISO, 'ALL')
          res = { ...res, stacked: true }
        } else if (def.chart_type === 'bar') {
          const withKeys = keysFor(def.series, instrumentsById)
          res = await buildValueSeries(withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })), anchorISO, 'ALL')
          res = { ...res, bar: true }
        } else if (def.chart_type === 'ggr_stack') {
          const withKeys = keysFor(def.series, instrumentsById)
          res = await buildValueSeries(withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })), anchorISO, 'ALL')
          res = { ...res, stackedBar: true }
        } else if (def.chart_type === 'visitors_stack') {
          const ch = def.series.find((s) => s.role === 'chinese')
          const tot = def.series.find((s) => s.role === 'total')
          res = await buildVisitorsStack(ch?.instrument_id, tot?.instrument_id)
        } else if (def.chart_type === 'crop_progress') {
          const d = def.series.find((s) => s.role === 'deliveries')
          const a = def.series.find((s) => s.role === 'adjustments')
          res = await buildCropProgress(d?.instrument_id, a?.instrument_id)
        } else if (def.chart_type === 'proxy_feed') {
          const mz = def.series.find((s) => s.role === 'maize')
          const so = def.series.find((s) => s.role === 'soya')
          const st = def.series.find((s) => s.role === 'feedstore')
          res = await buildProxyFeed(mz?.instrument_id, so?.instrument_id, st?.instrument_id)
        } else if (def.chart_type === 'iqf_ratio' || def.chart_type === 'iqf_ratio_lag') {
          const sh = def.series.find((s) => s.role === 'share')
          const po = def.series.find((s) => s.role === 'poultry')
          const mz = def.series.find((s) => s.role === 'maize')
          const so = def.series.find((s) => s.role === 'soya')
          const st = def.series.find((s) => s.role === 'feedstore')
          const lag = def.chart_type === 'iqf_ratio_lag' ? 6 : 0
          res = await buildIqfRatio(sh?.instrument_id, po?.instrument_id, mz?.instrument_id,
            so?.instrument_id, st?.instrument_id, lag)
        } else if (def.chart_type === 'feed_selling_yoy') {
          const po = def.series.find((s) => s.role === 'poultry')
          const mz = def.series.find((s) => s.role === 'maize')
          const so = def.series.find((s) => s.role === 'soya')
          const st = def.series.find((s) => s.role === 'feedstore')
          res = await buildFeedSellingYoY(po?.instrument_id, mz?.instrument_id,
            so?.instrument_id, st?.instrument_id)
        } else if (def.chart_type === 'corp_junk') {
          const byRole = (r, i) => (def.series.find((s) => s.role === r) || def.series[i])
          res = await buildCorpJunk(byRole('corp', 0)?.instrument_id, byRole('junk', 1)?.instrument_id)
        } else if (def.chart_type === 'pe_ratio') {
          const a = def.series.find((s) => s.role === 'spread_a') || def.series[0]
          const b = def.series.find((s) => s.role === 'spread_b') || def.series[1]
          res = await buildPeRatio({ instrumentId: a.instrument_id }, { instrumentId: b.instrument_id })
        } else if (def.chart_type === 'total_return') {
          const withKeys = keysFor(def.series, instrumentsById)
          res = await buildTotalReturn(withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })), anchorISO, range)
        } else if (def.chart_type === 'yield_prime') {
          const y = def.series.find((s) => s.role === 'sa10y') || def.series[0]
          const p = def.series.find((s) => s.role === 'prime') || def.series[1]
          res = await buildYieldPrime(y.instrument_id, p.instrument_id, anchorISO, range)
        } else if (def.chart_type === 'zar_twi') {
          const u = def.series.find((s) => s.role === 'usd') || def.series[0]
          const t = def.series.find((s) => s.role === 'twi') || def.series[1]
          res = await buildZarTwi(u.instrument_id, t.instrument_id)
        } else if (def.chart_type === 'relative_strength') {
          const ind = def.series.find((s) => s.role === 'ind') || def.series[0]
          const fin = def.series.find((s) => s.role === 'fin') || def.series[1]
          const rsc = def.series.find((s) => s.role === 'res') || def.series[2]
          res = await buildRelativeStrength(ind.instrument_id, fin.instrument_id, rsc.instrument_id, anchorISO, range)
        } else if (def.chart_type === 'index_common') {
          const withKeys = keysFor(def.series, instrumentsById)
          res = await buildIndexCommon(withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })))
        } else if (def.chart_type === 'seasonal') {
          res = await buildSeasonal(def.series[0].instrument_id)
        } else if (def.chart_type === 'nitrogen_spread') {
          const a = def.series.find((s) => s.role === 'spread_a')
          const b = def.series.find((s) => s.role === 'spread_b')
          const an = instrumentsById.get(a?.instrument_id)
          const bn = instrumentsById.get(b?.instrument_id)
          const label = `${(an?.name || 'A').split(' ')[0]} − 0.58×${(bn?.name || 'B').split(' ')[0]}`
          res = await buildNitrogenSpread(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, 0.58, label,
          )
        } else if (def.chart_type === 'correlation') {
          const a = def.series.find((s) => s.role === 'spread_a')
          const b = def.series.find((s) => s.role === 'spread_b')
          res = await buildCorrelation(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, 'Platinum–Gold correlation (1y)',
          )
        } else if (def.chart_type === 'sponge_premium') {
          const na = def.series.find((s) => s.role === 'na')
          const eu = def.series.find((s) => s.role === 'eu')
          const spot = def.series.find((s) => s.role === 'spot')
          res = await buildSpongePremium(
            { instrumentId: na.instrument_id }, { instrumentId: eu.instrument_id },
            { instrumentId: spot.instrument_id }, anchorISO, range, 'Sponge premium (60dma, $/oz)',
          )
        } else if (def.chart_type === 'corn_compare') {
          const sa = def.series.find((s) => s.role === 'sa')
          const world = def.series.find((s) => s.role === 'world')
          res = await buildCornCompare(
            { instrumentId: sa.instrument_id }, { instrumentId: world.instrument_id },
            anchorISO, range,
          )
        } else if (def.chart_type === 'ratio_bar') {
          // a / b as a percentage, drawn as bars (e.g. Debt ÷ GDP ×100).
          const a = def.series.find((s) => s.role === 'spread_a') || def.series[0]
          const b = def.series.find((s) => s.role === 'spread_b') || def.series[1]
          res = await buildRatioSeries(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, def.ratio_label || 'Debt-to-GDP', 100,
          )
          res = { ...res, bar: true }
        } else if (def.chart_type === 'ratio') {
          const a = def.series.find((s) => s.role === 'spread_a')
          const b = def.series.find((s) => s.role === 'spread_b')
          const an = instrumentsById.get(a?.instrument_id)
          const bn = instrumentsById.get(b?.instrument_id)
          res = await buildRatioSeries(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, `${an?.name || 'A'} / ${bn?.name || 'B'}`,
          )
        } else if (def.chart_type === 'discount') {
          // Discount-to-NAV of A to B, as a percentage: (1 − A/B) × 100.
          // POSITIVE = A trades below B (a discount, e.g. Heineken Holding to NV);
          // this matches the pack's discount trackers (discount shown positive).
          const a = def.series.find((s) => s.role === 'spread_a')
          const b = def.series.find((s) => s.role === 'spread_b')
          const label = def.ratio_label || 'Discount %'
          res = await buildRatioSeries(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, label,
          )
          const k = res.keys[0]
          res = {
            ...res,
            data: res.data.map((d) => (d[k] == null ? d : { ...d, [k]: (1 - d[k]) * 100 })),
          }
        } else if (def.chart_type === 'nav_discount') {
          // One discount line per (price, NAV) pair: (1 − price/NAV) × 100.
          // Price = live Bloomberg series (role 'price'); NAV = manual series the
          // user maintains (role 'nav'). Paired in listed order.
          const prices = def.series.filter((s) => s.role === 'price')
          const navs = def.series.filter((s) => s.role === 'nav')
          const pairs = prices.map((p, i) => {
            const inst = instrumentsById.get(p.instrument_id)
            return {
              priceId: p.instrument_id,
              navId: navs[i]?.instrument_id,
              label: inst?.name || `Discount ${i + 1}`,
            }
          }).filter((p) => p.navId)
          res = await buildNavDiscount(pairs, anchorISO, range)
        } else if (def.chart_type === 'spread') {
          const a = def.series.find((s) => s.role === 'spread_a')
          const b = def.series.find((s) => s.role === 'spread_b')
          const an = instrumentsById.get(a?.instrument_id)
          const bn = instrumentsById.get(b?.instrument_id)
          const label = `${an?.name || '?'} − ${bn?.name || '?'}`
          res = await buildSpreadSeries(
            { instrumentId: a.instrument_id }, { instrumentId: b.instrument_id },
            anchorISO, range, label,
          )
        } else {
          const withKeys = keysFor(def.series, instrumentsById)
          const args = [withKeys.map((s) => ({ key: s.key, instrumentId: s.instrument_id })), anchorISO, range]
          res = def.chart_type === 'index'
            ? await buildIndexedSeries(...args)
            : await buildValueSeries(...args)
          // Capex convention: Bloomberg returns TRAIL_12M_CAP_EXPEND as a negative
          // (cash outflow). Show it positive (as the pack does) and drop glitches.
          const negKeys = new Set(withKeys
            .filter((s) => instrumentsById.get(s.instrument_id)?.bloomberg_field === 'TRAIL_12M_CAP_EXPEND')
            .map((s) => s.key))
          if (negKeys.size) {
            res = {
              ...res,
              data: res.data.map((row) => {
                const r = { ...row }
                for (const k of negKeys) {
                  if (r[k] != null) r[k] = Math.abs(r[k]) > 2000 ? null : -r[k]
                }
                return r
              }),
            }
          }
          // P/E "value" charts can carry rare extreme spikes (a stock whose
          // earnings briefly collapse sends its P/E to 100+). Like the pack, clip
          // the y-axis to the bulk of the data and let the spike run off the top,
          // so the normal band stays readable. Only when every series is a P/E
          // ("x" unit) and there is a genuine outlier above the 95th percentile.
          if (def.chart_type === 'value') {
            const us = def.series.map((s) => instrumentsById.get(s.instrument_id)?.unit)
            if (us.length && us.every((u) => u === 'x')) {
              const vals = []
              for (const row of res.data) {
                for (const k of res.keys) {
                  const v = row[k]
                  if (typeof v === 'number' && !Number.isNaN(v)) vals.push(v)
                }
              }
              if (vals.length > 20) {
                vals.sort((a, b) => a - b)
                const p95 = vals[Math.min(vals.length - 1, Math.floor(0.95 * vals.length))]
                const mx = vals[vals.length - 1]
                if (p95 > 0 && mx > p95 * 1.6) {
                  // Round the cap to a tidy axis: a "nice" step (1/2/2.5/5 x10^n)
                  // times four, so ticks come out even (0,10,20,30,40) instead of
                  // 0,8,16,31.
                  const rawStep = (p95 * 1.3) / 4
                  const pw = Math.pow(10, Math.floor(Math.log10(rawStep)))
                  const ff = rawStep / pw
                  const nf = ff <= 1 ? 1 : ff <= 2 ? 2 : ff <= 2.5 ? 2.5 : ff <= 5 ? 5 : 10
                  const step = nf * pw
                  const dmax = step * 4
                  res = { ...res, domainMax: dmax, yTicks: [0, step, step * 2, step * 3, dmax] }
                }
              }
            }
          }
        }
        if (!alive) return
        const last = {}
        for (const k of res.keys) {
          for (let i = res.data.length - 1; i >= 0; i--) {
            if (res.data[i][k] != null) { last[k] = res.data[i][k]; break }
          }
        }
        setState({ loading: false, data: res.data, keys: res.keys, error: null, last, xKey: res.xKey || 'date', ticks: res.ticks || null, tickLabels: res.tickLabels || null, dual: res.dual || null, stacked: res.stacked || false, bar: res.bar || false, stackedBar: res.stackedBar || false, domainMax: res.domainMax || null, yTicks: res.yTicks || null, composed: res.composed || null, percent: res.percent || false, refLines: res.refLines || null, logY: res.logY || false, colors: res.colors || null, zarTwi: res.zarTwi || null, relStrength: res.relStrength || false })
      } catch (e) {
        if (alive) setState({ loading: false, data: [], keys: [], error: e.message || String(e), last: {} })
      }
    })()
    return () => { alive = false }
  }, [def, range, anchorISO, instrumentsById, reloadKey])

  if (state.error) return <div className="chart-msg err">Chart error: {state.error}</div>
  if (state.loading) return <div className="chart-msg" style={{ height }}>Loading chart…</div>
  if (!state.data.length) return <div className="chart-msg" style={{ height }}>No data in this range.</div>

  // --- Per-chart axis overrides (optional; blank = automatic) ----------------
  // Date window: only meaningful on a true date x-axis (not the month/week
  // seasonal overlays), so we filter the rows shown. Y-axis: clamp the vertical
  // scale when a min and/or max is supplied.
  const xMinV = xMin || null
  const xMaxV = xMax || null
  const yMinV = yMin === '' || yMin == null || Number.isNaN(Number(yMin)) ? null : Number(yMin)
  const yMaxV = yMax === '' || yMax == null || Number.isNaN(Number(yMax)) ? null : Number(yMax)
  const yHasOverride = yMinV != null || yMaxV != null
  // total_return builds its full history; when the user hasn't set a window,
  // fall back to the chart's own configured range so the default view stays
  // readable — the 5Y/10Y/ALL buttons and a FROM date can still reach all the
  // way back, because the re-anchor below rebases each line to the first visible
  // date.
  const trDefaultMin = (def.chart_type === 'total_return' && !xMinV && !xMaxV)
    ? rangeStart(anchorISO, range) : null
  const effXMinV = xMinV || trDefaultMin
  const useXFilter = state.xKey === 'date' && (effXMinV || xMaxV)
  let data = useXFilter
    ? state.data.filter((r) => (!effXMinV || r.date >= effXMinV) && (!xMaxV || r.date <= xMaxV))
    : state.data
  if (!data.length) return <div className="chart-msg" style={{ height }}>No data in the chosen date range.</div>

  // An indexed chart rebases each series to 100 at its first data point. When the
  // user narrows the date window, re-base to the first point *inside* that window
  // so every line starts at 100 on the chosen start date — a true from-the-start
  // comparison, instead of carrying the base from years earlier.
  if (def.chart_type === 'index' && useXFilter) {
    const firsts = {}
    for (const k of state.keys) {
      for (const row of data) {
        if (row[k] != null) { firsts[k] = row[k]; break }
      }
    }
    data = data.map((row) => {
      const r = { date: row.date }
      for (const k of state.keys) {
        r[k] = (row[k] != null && firsts[k]) ? (row[k] / firsts[k]) * 100 : null
      }
      return r
    })
  }

  // Total-return chart: when the window narrows, re-anchor each series to its
  // first value inside the window, geometrically (on the wealth ratio), so the
  // lines all start at 0% on the chosen start date.
  if (def.chart_type === 'total_return' && useXFilter) {
    const firsts = {}
    for (const k of state.keys) {
      for (const row of data) { if (row[k] != null) { firsts[k] = row[k]; break } }
    }
    data = data.map((row) => {
      const r = { date: row.date }
      for (const k of state.keys) {
        r[k] = (row[k] != null && firsts[k] != null)
          ? ((1 + row[k] / 100) / (1 + firsts[k] / 100) - 1) * 100
          : null
      }
      return r
    })
  }

  // Relative-strength chart: `data` is the three raw sector indices over the window.
  // Turn them into index ÷ geomean-of-other-two, rebased to the first visible point
  // (so moving the FROM date re-indexes the story), with the ±σ bands. Then thin the
  // (possibly long, 1960-onward) window so a short span keeps full detail.
  let relRefLines = null
  if (state.relStrength) {
    const t = relStrengthTransform(data, state.keys)
    data = t.rows
    relRefLines = t.refLines
    const MAX_PTS = 900
    if (data.length > MAX_PTS) {
      const step = Math.ceil(data.length / MAX_PTS)
      const thinned = data.filter((_, i) => i % step === 0)
      if (thinned[thinned.length - 1] !== data[data.length - 1]) thinned.push(data[data.length - 1])
      data = thinned
    }
  }

  // Thin for DISPLAY only, and only now — after the date window has been applied.
  // Builders return full detail, so a short window (e.g. 3 months) keeps every
  // point instead of a straight line through two; a full-history view is capped
  // so Recharts stays smooth. (Relative-strength already thinned itself above, so
  // it's under the cap here and untouched.)
  if (state.xKey === 'date' && data.length > 1500) {
    data = decimate(data, 1500)
  }

  // Legend values should reflect what's actually plotted: the last point in the
  // shown window, and after any re-indexing above — not the overall latest value.
  const shownLast = {}
  for (const k of state.keys) {
    for (let i = data.length - 1; i >= 0; i--) {
      if (data[i][k] != null) { shownLast[k] = data[i][k]; break }
    }
  }

  // Compound annual growth rate over the shown window — the pace of change per
  // year, which the eye can't read off a slope. Only for level/index line charts
  // (value + index); spreads/ratios/seasonals aren't growth series. Also skip
  // rate/percentage series (yields, inflation, margins — unit '%'), where a CAGR
  // of an already-annualised rate is meaningless.
  // Non-growth units (rates %, spreads bps, ratios x) — a CAGR of these is
  // meaningless, so suppress it when every plotted series is one of them.
  const NO_CAGR_UNITS = new Set(['%', 'bps', 'x'])
  const seriesUnits = (def.series || []).map((s) => instrumentsById.get(s.instrument_id)?.unit)
  const seriesNames = (def.series || []).map((s) => instrumentsById.get(s.instrument_id)?.name || '')
  const isVol = seriesNames.some((n) => /\bVIX\b|volatilit/i.test(n)) || /\bVIX\b|volatilit/i.test(def.title || '')
  const noCagr = isVol || (seriesUnits.length > 0 && seriesUnits.every((u) => NO_CAGR_UNITS.has(u)))
  const showCagr = state.xKey === 'date' && !noCagr
    && (def.chart_type === 'value' || def.chart_type === 'index' || def.chart_type === 'index_common')
  const cagr = {}
  if (showCagr) {
    for (const k of state.keys) { const c = cagrFor(data, k); if (c) cagr[k] = c }
  }
  const cagrKeys = Object.keys(cagr)
  const cagrPeriod = cagrKeys.length
    ? `${cagr[cagrKeys[0]].from.slice(0, 4)}–${cagr[cagrKeys[0]].to.slice(0, 4)}`
    : ''

  // Inflation comparison (opt-in, single-series level charts only): average SA
  // inflation over the same window, and the "real" above-inflation pace.
  const singleRate = cagrKeys.length === 1 ? cagr[cagrKeys[0]].rate : null
  const infl = (showInflation && cpiSeries && cagrKeys.length === 1)
    ? inflationRate(cpiSeries, cagr[cagrKeys[0]].from, cagr[cagrKeys[0]].to)
    : null
  const realRate = (singleRate != null && infl != null) ? (1 + singleRate) / (1 + infl) - 1 : null

  const CagrRow = () => {
    if (!cagrKeys.length) return null
    if (infl != null && singleRate != null) {
      return (
        <div className="chart-cagr">
          <span className="cagr-label">CAGR {cagrPeriod}:</span>
          <span className="cagr-item">Price <strong>{fmtPct(singleRate)}</strong>/yr</span>
          <span className="cagr-item">Inflation <strong>{fmtPct(infl)}</strong>/yr</span>
          <span className="cagr-item">Real <strong>{fmtPct(realRate)}</strong>/yr</span>
        </div>
      )
    }
    return (
      <div className="chart-cagr">
        <span className="cagr-label">CAGR {cagrPeriod}:</span>
        {cagrKeys.map((k) => (
          <span className="cagr-item" key={k}>
            {cagrKeys.length > 1 ? `${k} ` : ''}<strong>{fmtPct(cagr[k].rate)}</strong>/yr
          </span>
        ))}
      </div>
    )
  }

  // Recharts drops a numeric domain bound if the other side is the string
  // 'auto', so when only one of min/max is set we fill the other from the data's
  // own extent. Stacked charts (and bars) start at 0 and top out at the stack
  // sum; line/dual charts use the actual min/max (which may be negative).
  let yDomainOv = ['auto', 'auto']
  if (yHasOverride) {
    const barLike = state.bar || state.stacked || state.stackedBar
    const summed = state.stacked || state.stackedBar
    let lo = Infinity
    let hi = -Infinity
    for (const row of data) {
      if (summed) {
        const t = state.keys.reduce((s, k) => s + (row[k] || 0), 0)
        if (t < lo) lo = t
        if (t > hi) hi = t
      } else {
        for (const k of state.keys) {
          const v = row[k]
          if (typeof v === 'number' && !Number.isNaN(v)) {
            if (v < lo) lo = v
            if (v > hi) hi = v
          }
        }
      }
    }
    if (!Number.isFinite(lo)) { lo = 0; hi = 1 }
    if (barLike && lo > 0) lo = 0
    yDomainOv = [yMinV != null ? yMinV : lo, yMaxV != null ? yMaxV : hi]
  }

  // Composed chart: each series drawn as an area, bar or line on one shared axis
  // (e.g. broiler feed-area vs selling-bars in %, or corp/junk yields as lines
  // with the spread shaded as an area). `state.composed` is [{key,kind,color}].
  if (state.composed) {
    const marks = state.composed
    const colorOf = (k) => (marks.find((m) => m.key === k)?.color) || '#4f8cff'
    const fmt = state.percent
      ? (v) => (v == null || Number.isNaN(v) ? '—' : `${v >= 0 ? '' : '−'}${Math.abs(v).toFixed(1)}%`)
      : (v) => fmtNum(v)
    const tick = state.percent ? (v) => `${Math.round(v)}%` : (v) => fmtNum(v)
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={50} stroke="#2a3550" />
              <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={tick} width={54} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={fmt} />
              <ReferenceLine y={0} stroke="#5a6a8c" strokeWidth={1} />
              {marks.filter((m) => m.kind === 'area').map((m) => (
                <Area key={m.key} type="monotone" dataKey={m.key} stroke={m.color} fill={m.color}
                  fillOpacity={0.55} strokeWidth={1.2} connectNulls isAnimationActive={false} />
              ))}
              {marks.filter((m) => m.kind === 'bar').map((m) => (
                <Bar key={m.key} dataKey={m.key} fill={m.color} isAnimationActive={false} />
              ))}
              {marks.filter((m) => m.kind === 'line').map((m) => (
                <Line key={m.key} type="monotone" dataKey={m.key} stroke={m.color} dot={false}
                  strokeWidth={1.6} connectNulls isAnimationActive={false} />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          {state.keys.map((k) => (
            <span className="leg" key={k}>
              <i style={{ background: colorOf(k) }} />
              {k}: <strong>{fmt(shownLast[k])}</strong>
            </span>
          ))}
        </div>
      </div>
    )
  }

  // Dual-axis chart (e.g. share price line + ratio bars on a second axis).
  if (state.dual) {
    const { left, right, leftBar, rightBar } = state.dual
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={60} stroke="#2a3550" />
              <YAxis yAxisId="L" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={(v) => fmtNum(v)} width={82} />
              <YAxis yAxisId="R" orientation="right" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={['auto', 'auto']} tickFormatter={(v) => fmtNum(v)} width={66} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={(v) => fmtNum(v)} />
              {left.map((k) => (leftBar
                ? <Bar key={k} yAxisId="L" dataKey={k} fill="#4f8cff" fillOpacity={0.8} isAnimationActive={false} />
                : <Line key={k} yAxisId="L" type="monotone" dataKey={k} stroke="#6c7a99" dot={false} strokeWidth={1.8} connectNulls isAnimationActive={false} />
              ))}
              {right.map((k) => (rightBar
                ? <Bar key={k} yAxisId="R" dataKey={k} fill="#e0a13a" fillOpacity={0.85} isAnimationActive={false} />
                : <Line key={k} yAxisId="R" type="monotone" dataKey={k} stroke="#e0a13a" dot={false} strokeWidth={1.8} connectNulls isAnimationActive={false} />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          {state.keys.map((k) => (
            <span className="leg" key={k}>
              <i style={{ background: left.includes(k) ? (leftBar ? '#4f8cff' : '#6c7a99') : '#e0a13a' }} />
              {k}: <strong>{fmtNum(shownLast[k])}</strong>
            </span>
          ))}
        </div>
      </div>
    )
  }

  // Stacked area chart (e.g. new + used vehicle finance applications).
  if (state.stacked) {
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <AreaChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={60} stroke="#2a3550" />
              <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={(v) => fmtNum(v)} width={94} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={(v) => fmtNum(v)} />
              {state.keys.map((k, i) => (
                <Area key={k} type="monotone" dataKey={k} stackId="1"
                  stroke={CHART_COLORS[i % CHART_COLORS.length]} fill={CHART_COLORS[i % CHART_COLORS.length]}
                  fillOpacity={0.55} isAnimationActive={false} />
              ))}
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          {state.keys.map((k, i) => (
            <span className="leg" key={k}>
              <i style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
              {k}: <strong>{fmtNum(shownLast[k])}</strong>
            </span>
          ))}
        </div>
      </div>
    )
  }

  // Bar chart (e.g. annual National Total GGR).
  if (state.bar) {
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={20} stroke="#2a3550" />
              <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : (state.domainMax ? [0, state.domainMax] : ['auto', 'auto'])}
                allowDataOverflow={yHasOverride || !!state.domainMax}
                tickFormatter={(v) => fmtNum(v)} width={94} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={(v) => fmtNum(v)} />
              {state.keys.map((k, i) => (
                <Bar key={k} dataKey={k} fill={CHART_COLORS[i % CHART_COLORS.length]} isAnimationActive={false} />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          {state.keys.map((k, i) => (
            <span className="leg" key={k}>
              <i style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
              {k}: <strong>{fmtNum(shownLast[k])}</strong>
            </span>
          ))}
        </div>
      </div>
    )
  }

  // Stacked bar chart (e.g. National GGR by mode, Macau visitors).
  if (state.stackedBar) {
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={20} stroke="#2a3550" />
              <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={(v) => fmtNum(v)} width={94} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={(v) => fmtNum(v)} />
              {state.keys.map((k, i) => (
                <Bar key={k} dataKey={k} stackId="1" fill={CHART_COLORS[i % CHART_COLORS.length]} isAnimationActive={false} />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          {state.keys.map((k, i) => (
            <span className="leg" key={k}>
              <i style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
              {k}: <strong>{fmtNum(shownLast[k])}</strong>
            </span>
          ))}
        </div>
      </div>
    )
  }

  // USDZAR vs ZAR trade-weighted (both indexed to 100): two lines on the left
  // axis and the grey "Difference" as an area on a second axis.
  if (state.zarTwi) {
    const { lines, area } = state.zarTwi
    const LC = { [lines[0]]: '#4f8cff', [lines[1]]: '#e0792e' }
    return (
      <div>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="date" tickFormatter={axisDate}
                tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={60} stroke="#2a3550" />
              <YAxis yAxisId="L" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={(v) => fmtNum(v)} width={66} />
              <YAxis yAxisId="R" orientation="right" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
                domain={['auto', 'auto']} tickFormatter={(v) => fmtNum(v)} width={56} />
              <Tooltip contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
                labelStyle={{ color: '#e7ecf5' }} labelFormatter={axisDate} formatter={(v) => fmtNum(v)} />
              <Area yAxisId="R" type="monotone" dataKey={area} stroke="#8a93a6" fill="#8a93a6"
                fillOpacity={0.35} strokeWidth={0} connectNulls isAnimationActive={false} />
              {lines.map((k) => (
                <Line key={k} yAxisId="L" type="monotone" dataKey={k} stroke={LC[k]} dot={false}
                  strokeWidth={1.6} connectNulls isAnimationActive={false} />
              ))}
            </ComposedChart>
          </ResponsiveContainer>
        </div>
        <div className="chart-legend">
          <span className="leg"><i style={{ background: '#8a93a6' }} />{area}: <strong>{fmtNum(shownLast[area])}</strong></span>
          {lines.map((k) => (
            <span className="leg" key={k}><i style={{ background: LC[k] }} />{k}: <strong>{fmtNum(shownLast[k])}</strong></span>
          ))}
        </div>
      </div>
    )
  }

  // Optional per-series average: a dashed horizontal at each series' mean over
  // the shown window (the pack's "JSE Avrg PE" / "S&P Avrg PB" style lines).
  const showAvg = def.chart_type === 'value_avg'
  const avgByKey = {}
  if (showAvg) {
    for (const k of state.keys) {
      let sum = 0, n = 0
      for (const r of data) { if (r[k] != null) { sum += r[k]; n += 1 } }
      if (n) avgByKey[k] = sum / n
    }
  }

  // On a seasonal overlay, highlight the current (latest) crop year: bright,
  // thick, and drawn on top of the faded historical years.
  const seasonal = state.xKey === 'month' || state.xKey === 'week'
  const currentKey = seasonal ? state.keys[state.keys.length - 1] : null
  const colorFor = (k, i) => (k === currentKey ? '#ffffff'
    : (state.colors && state.colors[k]) || (def.colors && def.colors[k]) || lineColor(i, state.keys.length))
  const orderedKeys = seasonal
    ? [...state.keys.filter((k) => k !== currentKey), currentKey]
    : state.keys
  const dashOf = (r) => (r.dotted ? '2 4' : r.dashed ? '6 5' : undefined)
  // Relative-strength bands are computed per-window at render time; everything else
  // carries its reference lines on state.
  const refLines = relRefLines || state.refLines

  return (
    <div>
      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          <LineChart data={data} margin={{ top: 8, right: (refLines && refLines.some((r) => r.edgeLabel)) ? 46 : 16, bottom: 4, left: 0 }}>
            <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
            <XAxis dataKey={state.xKey}
              tickFormatter={state.xKey === 'date' ? axisDate
                : state.xKey === 'week' ? (w) => (state.tickLabels && state.tickLabels[w]) || ''
                : undefined}
              ticks={state.xKey === 'week' && state.ticks ? state.ticks : undefined}
              tick={{ fill: '#93a0bd', fontSize: 11 }} minTickGap={state.xKey === 'date' ? 60 : 0} stroke="#2a3550" />
            <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              scale={state.logY ? 'log' : 'auto'}
              domain={yHasOverride ? yDomainOv : (state.domainMax ? [0, state.domainMax] : ['auto', 'auto'])}
              allowDataOverflow={yHasOverride || !!state.domainMax}
              ticks={(!yHasOverride && state.domainMax && state.yTicks) ? state.yTicks : undefined}
              tickFormatter={(v) => fmtNum(v)} width={94} />
            <Tooltip
              contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e7ecf5' }}
              labelFormatter={state.xKey === 'week'
                ? (w) => `${(state.tickLabels && state.tickLabels[w]) || 'Week'} · week ${w}`
                : undefined}
              formatter={(v) => fmtNum(v)} />
            {refLines && refLines.map((r, idx) => (
              <ReferenceLine key={`ref-${idx}`} y={r.y} stroke={r.color || '#5a6a8c'}
                strokeDasharray={dashOf(r)} strokeWidth={r.width || 1}
                strokeOpacity={r.opacity || 0.8} ifOverflow="extendDomain"
                label={r.edgeLabel ? { value: r.edgeLabel, position: 'right', fill: r.color || '#aeb9d6', fontSize: 10, offset: 6 } : undefined} />
            ))}
            {orderedKeys.map((k) => {
              const i = state.keys.indexOf(k)
              const isCurrent = k === currentKey
              // Straight segments for sparse annual series (e.g. the Big Mac charts) —
              // monotone smoothing invents curves between yearly points. Dense series
              // stay smoothed.
              const lineType = (state.xKey === 'date' && data.length <= 40) ? 'linear' : 'monotone'
              return (
                <Line key={k} type={lineType} dataKey={k} stroke={colorFor(k, i)}
                  dot={false} strokeWidth={isCurrent ? 3.4 : 1.4}
                  strokeOpacity={seasonal && !isCurrent ? 0.55 : 1}
                  connectNulls isAnimationActive={false} />
              )
            })}
            {showAvg && state.keys.map((k, i) => (avgByKey[k] != null ? (
              <ReferenceLine key={`avg-${k}`} y={avgByKey[k]} stroke={lineColor(i, state.keys.length)}
                strokeDasharray="6 5" strokeOpacity={0.75} ifOverflow="extendDomain" />
            ) : null))}
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="chart-legend">
        {state.keys.map((k, i) => {
          const isCurrent = k === currentKey
          return (
            <span className="leg" key={k}
              style={isCurrent ? { color: '#fff', fontWeight: 700 } : undefined}>
              <i style={{ background: colorFor(k, i) }} />
              {k}: <strong>{fmtNum(shownLast[k])}</strong>
              {showAvg && avgByKey[k] != null ? <span className="leg-avg"> · avg {fmtNum(avgByKey[k])}</span> : null}
            </span>
          )
        })}
        {refLines && refLines.filter((r) => r.label).map((r, idx) => (
          <span className="leg" key={`rl-${idx}`}>
            <i style={{ background: r.color || '#5a6a8c' }} />
            {r.label}: <strong>{fmtNum(r.y)}</strong>
          </span>
        ))}
      </div>
      <CagrRow />
    </div>
  )
}
