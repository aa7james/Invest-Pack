import { useState, useMemo } from 'react'
import {
  ResponsiveContainer, ScatterChart, Scatter, XAxis, YAxis, ZAxis,
  CartesianGrid, Tooltip, LabelList,
} from 'recharts'
import { updateChart } from '../lib/charts'

// ROE (y) vs growth g (x), bubble size = P/B. Point-in-time snapshot stored on
// the chart as image_data JSON: [{ name, roe, g, pb, color }].
// ROE, P/B and g are all pulled from the workbook (g = forward EPS growth:
// next-year EPS / this-year EPS - 1, as a percent); g stays editable here as a
// manual override. Faithful rebuild of the pack's "SA BANKS" bubble.
export default function BubblePanel({ chart, height = 460 }) {
  const initial = useMemo(() => {
    try { return JSON.parse(chart.image_data || '[]') } catch { return [] }
  }, [chart.image_data])

  const [pts, setPts] = useState(initial)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState({})      // name -> g string while editing
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState('')

  if (!pts.length) {
    return <div className="chart-msg" style={{ height }}>No bubble data yet — run the SA Banks loader.</div>
  }

  // x-axis auto-fits the g values the user has entered, with a little padding.
  const gs = pts.map((p) => Number(p.g) || 0)
  const gMin = Math.min(...gs), gMax = Math.max(...gs)
  const pad = Math.max((gMax - gMin) * 0.15, 2)
  const xDomain = [Math.floor(gMin - pad), Math.ceil(gMax + pad)]

  function startEdit() {
    const d = {}
    pts.forEach((p) => { d[p.name] = String(p.g ?? 0) })
    setDraft(d); setEditing(true); setMsg('')
  }

  async function save() {
    setSaving(true); setMsg('')
    const next = pts.map((p) => {
      const v = parseFloat(draft[p.name])
      return { ...p, g: Number.isFinite(v) ? v : (Number(p.g) || 0) }
    })
    try {
      await updateChart(chart.id, { image_data: JSON.stringify(next) })
      setPts(next); setEditing(false); setMsg('Saved.')
    } catch (e) {
      setMsg('Could not save: ' + (e.message || e))
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 4 }}>
        {editing ? (
          <>
            <button className="btn small" onClick={save} disabled={saving}>
              {saving ? 'Saving…' : 'Save g'}
            </button>
            <button className="btn ghost small" onClick={() => setEditing(false)} disabled={saving}
              style={{ marginLeft: 6 }}>Cancel</button>
          </>
        ) : (
          <button className="btn ghost small" onClick={startEdit}>Edit growth (g)</button>
        )}
      </div>

      {editing && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10, margin: '6px 0 12px' }}>
          {pts.map((p) => (
            <label key={p.name} style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 12, color: '#e7ecf5' }}>
              <i style={{ width: 10, height: 10, borderRadius: '50%', background: p.color, display: 'inline-block' }} />
              {p.name}
              <input type="number" step="0.1" value={draft[p.name] ?? ''}
                onChange={(e) => setDraft({ ...draft, [p.name]: e.target.value })}
                style={{ width: 72, padding: '3px 6px', background: '#0f1526',
                  border: '1px solid #2a3550', borderRadius: 6, color: '#e7ecf5' }} />
            </label>
          ))}
        </div>
      )}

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
        Bubble size = P/B (also shown next to each bank). ROE, P/B and g (forward EPS growth: next yr ÷ this yr) are pulled from Bloomberg; you can override g with “Edit growth (g)”.
        {msg && <span style={{ marginLeft: 8, color: msg.startsWith('Could') ? '#ff6b6b' : '#5fd08a' }}>{msg}</span>}
      </div>
    </div>
  )
}
