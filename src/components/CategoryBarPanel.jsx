import { useMemo } from 'react'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Cell,
} from 'recharts'
import { fmtNum } from '../lib/format'

// Vertical category bars from chart.image_data:
//   { asOf, unit, rows: [{ label, value }] }
// Order is preserved (e.g. the government debt profile by maturity year), unlike the
// YTD-bar panel which sorts by value. One colour; negatives render red.
export default function CategoryBarPanel({ chart, height = 420, yMin, yMax }) {
  const t = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  if (!t || !Array.isArray(t.rows) || !t.rows.length) {
    return <div className="chart-msg" style={{ height: 160 }}>No data yet — run the Economy loader.</div>
  }
  const unit = t.unit || ''
  const data = t.rows.map((r) => ({ label: r.label, value: r.value }))
  const nOr = (v) => (v === '' || v == null || Number.isNaN(Number(v)) ? null : Number(v))
  const yLo = nOr(yMin)
  const yHi = nOr(yMax)
  const yDomain = [yLo == null ? 'auto' : yLo, yHi == null ? 'auto' : yHi]

  return (
    <div>
      {t.asOf ? <div className="ytd-asof">As at {t.asOf}{unit ? ` · ${unit}` : ''}</div> : null}
      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          <BarChart data={data} margin={{ top: 8, right: 12, bottom: 28, left: 4 }}>
            <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" vertical={false} />
            <XAxis dataKey="label" tick={{ fill: '#93a0bd', fontSize: 10 }} stroke="#2a3550"
              angle={-45} textAnchor="end" interval={0} height={48} />
            <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              domain={yDomain} allowDataOverflow={yLo != null || yHi != null}
              tickFormatter={(v) => fmtNum(v)} width={70} />
            <Tooltip
              contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e7ecf5' }}
              formatter={(v) => [`${fmtNum(v)}${unit ? ` ${unit}` : ''}`, chart.title]} />
            <Bar dataKey="value" isAnimationActive={false} radius={[2, 2, 0, 0]}>
              {data.map((d, i) => (
                <Cell key={i} fill={d.value < 0 ? '#e5674f' : '#4f8cff'} />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  )
}
