import {
  ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis,
  CartesianGrid, Tooltip, LabelList,
} from 'recharts'

// ROE (y) vs 1-year EPS growth g (x), bubble size = P/B. Point-in-time snapshot
// stored on the chart as image_data JSON: [{ name, roe, g, pb, color }].
// Faithful rebuild of the pack's "SA BANKS" bubble (build_sa_banks_report.py).
export default function BubblePanel({ chart, height = 460 }) {
  let pts = []
  try {
    pts = JSON.parse(chart.image_data || '[]')
  } catch { pts = [] }

  if (!pts.length) {
    return <div className="chart-msg" style={{ height }}>No bubble data yet — run the SA Banks loader.</div>
  }

  const label = (p) => `${p.name}, ${Number(p.pb).toFixed(1)}`

  return (
    <div>
      <div style={{ width: '100%', height }}>
        <ResponsiveContainer>
          <ScatterChart margin={{ top: 16, right: 28, bottom: 28, left: 8 }}>
            <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
            <XAxis type="number" dataKey="g" name="g" domain={[0, 40]}
              tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              tickFormatter={(v) => `${v}%`}
              label={{ value: 'g  (1-yr est EPS growth)', position: 'bottom', fill: '#93a0bd', fontSize: 12 }} />
            <YAxis type="number" dataKey="roe" name="ROE" domain={[0, 40]}
              tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550"
              label={{ value: 'ROE', angle: -90, position: 'insideLeft', fill: '#93a0bd', fontSize: 12 }} />
            <ZAxis type="number" dataKey="pb" range={[220, 3200]} name="P/B" />
            <Tooltip cursor={{ strokeDasharray: '3 3' }}
              contentStyle={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, fontSize: 12 }}
              labelStyle={{ color: '#e7ecf5' }}
              formatter={(v, n) => [n === 'g' ? `${v}%` : v, n]} />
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
            {p.name}: ROE <strong>{Number(p.roe).toFixed(1)}</strong> · g <strong>{Number(p.g).toFixed(1)}%</strong> · P/B <strong>{Number(p.pb).toFixed(1)}</strong>
          </span>
        ))}
      </div>
      <div className="muted" style={{ fontSize: 12, marginTop: 6 }}>
        Bubble size = P/B (also shown next to each bank). g = Bloomberg est. 1-year EPS growth.
      </div>
    </div>
  )
}
