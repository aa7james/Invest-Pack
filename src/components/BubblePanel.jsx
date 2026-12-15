import { useState, useEffect, useMemo } from 'react'
import {
  ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis,
  CartesianGrid, Tooltip, LabelList,
} from 'recharts'
import { buildBankBubble } from '../lib/series'

// ROE (y) vs forward EPS growth g (x), bubble size = P/B.
// Values are computed LIVE from the daily Bloomberg feed on every load (ROE =
// RETURN_COM_EQY, P/B = PX_TO_BOOK_RATIO, g = BEST_EPS_NXT_YR / EEPS_CURR_YR - 1),
// so the chart auto-updates whenever Bloomberg refreshes — no manual entry. The
// snapshot stored on the chart (image_data) is only a fallback for before those
// fields are flowing in the feed.
export default function BubblePanel({ chart, height = 460 }) {
  const snapshot = useMemo(() => {
    try { return JSON.parse(chart.image_data || '[]') } catch { return [] }
  }, [chart.image_data])

  const [pts, setPts] = useState(snapshot)

  // Recompute from the live feed; keep the snapshot if the feed doesn't yet carry
  // ROE + both EPS fields for every bank.
  useEffect(() => {
    let alive = true
    buildBankBubble()
      .then((live) => { if (alive && live && live.length) setPts(live) })
      .catch(() => { /* keep snapshot */ })
    return () => { alive = false }
  }, [])

  if (!pts.length) {
    return <div className="chart-msg" style={{ height }}>No bubble data yet — run the SA Banks loader.</div>
  }

  // x-axis auto-fits the g values, with a little padding.
  const gs = pts.map((p) => Number(p.g) || 0)
  const gMin = Math.min(...gs), gMax = Math.max(...gs)
  const pad = Math.max((gMax - gMin) * 0.15, 2)
  const xDomain = [Math.floor(gMin - pad), Math.ceil(gMax + pad)]

  return (
    <div>
      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 16, right: 28, bottom: 28, left: 8 }}>
            <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
            <XAxis type="number" dataKey="g" name="g" domain={xDomain} allowDecimals={false}
              tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              label={{ value: 'g  (growth)', position: 'bottom', fill: '#93a0bd', fontSize: 12 }} />
            <YAxis type="number" dataKey="roe" name="ROE" domain={[0, 40]}
              tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              label={{ value: 'ROE', angle: -90, position: 'insideLeft', fill: '#93a0bd', fontSize: 12 }} />
            <ZAxis type="number" dataKey="pb" range={[220, 3200]} name="P/B" />
            <Tooltip cursor={{ strokeDasharray: '3 3' }}
              contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e7ecf5' }}
              formatter={(v, n) => [Number(v).toFixed(1), n]} />
            {pts.map((p) => (
              <Scatter key={p.name} data={[p]} fill={p.color} fillOpacity={0.92}
                stroke="#0b0f17" strokeWidth={1}>
                <LabelList dataKey="name"
                  content={({ x, y }) => (
                    <text x={x} y={y - 10} fill="#e7ecf5" fontSize={11} fontWeight={600} textAnchor="middle">
                      {p.name}, {Number(p.pb).toFixed(1)}
                    </text>
                  )} />
              </Scatter>
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </div>

      <div className="chart-legend">
        {pts.map((p) => (
          <span className="leg" key={p.name}>
            <i style={{ background: p.color }} />
            {p.name}: ROE <strong>{Number(p.roe).toFixed(1)}</strong> · g <strong>{Number(p.g).toFixed(1)}</strong> · P/B <strong>{Number(p.pb).toFixed(1)}</strong>
          </span>
        ))}
      </div>
      <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
        Bubble size = P/B (also shown next to each bank). ROE, P/B and g (forward EPS growth: next yr ÷ this yr) are pulled from Bloomberg and recalculated on every refresh.
      </div>
    </div>
  )
}
