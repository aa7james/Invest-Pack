import { useMemo } from 'react'

// A small data table rendered from chart.image_data:
//   { columns, rows, pct, highlight, bars, barFrom }
// - First cell of each row is its label.
// - pct: numeric cells coloured green (positive) / red (negative).
// - highlight: rows whose label is in the list are emphasised.
// - bars: draw an in-cell data bar for columns at index >= barFrom (centre zero,
//   green right / red left), scaled per column — the Currencies table style.
function fmtCell(v, pct) {
  if (v == null || v === '') return ''
  if (typeof v === 'number') return pct ? `${Math.round(v)}%` : String(v)
  return String(v)
}
function num(v) {
  const n = typeof v === 'number' ? v : parseFloat(String(v).replace('%', ''))
  return Number.isNaN(n) ? null : n
}

export default function TablePanel({ chart }) {
  const t = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  // Per-column max |value| for scaling the data bars.
  const colMax = useMemo(() => {
    if (!t || !t.bars) return {}
    const m = {}
    const from = t.barFrom || 1
    for (let c = from; c < (t.columns || []).length; c++) {
      let mx = 0
      for (const row of t.rows) { const n = num(row[c]); if (n != null) mx = Math.max(mx, Math.abs(n)) }
      m[c] = mx || 1
    }
    return m
  }, [t])

  if (!t || !Array.isArray(t.rows) || !t.rows.length) {
    return <div className="chart-msg" style={{ height: 120 }}>No data yet — run the Economy loader.</div>
  }
  const cols = t.columns || []
  const hi = new Set(t.highlight || [])
  const barFrom = t.barFrom || 1

  const BarCell = ({ v, max }) => {
    const n = num(v)
    if (n == null) return <td className="barcell" />
    const pos = n >= 0
    const w = (Math.abs(n) / max) * 50
    return (
      <td className="barcell">
        <span className="bc">
          <span className="bar-track">
            <span className="bar-zero" />
            <span className={`bar ${pos ? 'pos' : 'neg'}`}
              style={pos ? { left: '50%', width: `${w}%` } : { right: '50%', width: `${w}%` }} />
          </span>
          <span className={`cell-val ${pos ? 'pos' : 'neg'}`}>{pos ? '+' : '−'}{Math.abs(Math.round(n))}%</span>
        </span>
      </td>
    )
  }

  return (
    <div className="data-table-wrap">
      <table className="data-table">
        {cols.length > 0 && (
          <thead><tr>{cols.map((c, i) => <th key={i} className={i === 0 ? 'lbl' : ''}>{c}</th>)}</tr></thead>
        )}
        <tbody>
          {t.rows.map((row, ri) => (
            <tr key={ri} className={hi.has(row[0]) ? 'hi' : ''}>
              {row.map((cell, ci) => {
                if (t.bars && ci >= barFrom) return <BarCell key={ci} v={cell} max={colMax[ci]} />
                // pct colouring only on pure-percentage tables (no data bars)
                const usePct = t.pct && !t.bars
                const isNum = ci > 0
                const s = (usePct && isNum) ? (num(cell) > 0 ? 1 : num(cell) < 0 ? -1 : 0) : 0
                const cls = ci === 0 ? 'lbl' : (s > 0 ? 'pos' : s < 0 ? 'neg' : '')
                return <td key={ci} className={cls}>{fmtCell(cell, usePct)}</td>
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
