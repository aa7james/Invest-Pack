import { useMemo } from 'react'
import {
  ResponsiveContainer, ComposedChart, Line, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
} from 'recharts'
import { fmtNum } from '../lib/format'

// A chart drawn straight from chart.image_data (not pack_data), for series that
// are computed in a workbook / model rather than pulled per-instrument:
//   { asOf, unit, series: [ { name, color, points: [[isoDate, value], ...],
//                            type?: 'line'|'area', axis?: 'left'|'right' } ] }
// Points are merged on date onto one time axis. Each series renders as a line
// (default) or a shaded area, on the left (default) or right Y axis — so a combo
// like "two indexed lines (right) + a Diff area (left)" reproduces the pack slide.
const PALETTE = ['#4f8cff', '#35c78a', '#e0a13a', '#e5674f', '#9b8cff']

export default function JsonLinePanel({ chart, height = 420 }) {
  const t = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  const { data, series } = useMemo(() => {
    if (!t || !Array.isArray(t.series) || !t.series.length) return { data: [], series: [] }
    const byDate = new Map()
    for (const s of t.series) {
      for (const [d, v] of (s.points || [])) {
        if (v == null || v === '' || Number.isNaN(Number(v))) continue
        if (!byDate.has(d)) byDate.set(d, { date: d })
        byDate.get(d)[s.name] = Number(v)
      }
    }
    const rows = [...byDate.values()].sort((a, b) => (a.date < b.date ? -1 : 1))
    return { data: rows, series: t.series }
  }, [t])

  if (!data.length) {
    return <div className="chart-msg" style={{ height: 160 }}>No data yet — run the tracker refresh.</div>
  }
  const unit = t.unit || ''
  const yr = (d) => (typeof d === 'string' ? d.slice(0, 4) : d)
  const usesRight = series.some((s) => (s.axis || 'left') === 'right')
  // Draw areas first so the lines sit on top of them.
  const ordered = [...series].sort((a, b) =>
    (a.type === 'area' ? 0 : 1) - (b.type === 'area' ? 0 : 1))

  return (
    <div>
      {t.asOf ? <div className="ytd-asof">As at {t.asOf}{unit ? ` · ${unit}` : ''}</div> : null}
      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          <ComposedChart data={data} margin={{ top: 8, right: 16, bottom: 8, left: 4 }}>
            <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="date" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              tickFormatter={yr} minTickGap={36} />
            <YAxis yAxisId="left" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              tickFormatter={(v) => fmtNum(v)} width={56} domain={['auto', 'auto']} />
            <YAxis yAxisId="right" orientation="right" hide={!usesRight}
              tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              tickFormatter={(v) => fmtNum(v)} width={56} domain={['auto', 'auto']} />
            <Tooltip
              contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e7ecf5' }}
              formatter={(v, n) => [`${fmtNum(v)}${unit ? ` ${unit}` : ''}`, n]} />
            <Legend wrapperStyle={{ fontSize: 12, color: '#93a0bd' }} />
            {ordered.map((s, i) => {
              const color = s.color || PALETTE[i % PALETTE.length]
              const axisId = (s.axis || 'left') === 'right' ? 'right' : 'left'
              if (s.type === 'area') {
                return (
                  <Area key={s.name} type="monotone" dataKey={s.name} yAxisId={axisId}
                    isAnimationActive={false} stroke="none" fill={color} fillOpacity={0.22}
                    connectNulls />
                )
              }
              return (
                <Line key={s.name} type="monotone" dataKey={s.name} yAxisId={axisId}
                  isAnimationActive={false} stroke={color} dot={false} strokeWidth={2}
                  connectNulls />
              )
            })}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
