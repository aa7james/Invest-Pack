import { useMemo } from 'react'

// A small data table rendered from chart.image_data:
//   { columns: [..], rows: [[cell, ...], ..], pct: bool, highlight: [rowLabel, ..] }
// First cell of each row is its label. When pct is true, numeric cells are
// coloured green (positive) / red (negative). Rows whose label is in `highlight`
// are emphasised (used for the S&P 500 summary row).
function fmtCell(v, pct) {
  if (v == null || v === '') return ''
  if (typeof v === 'number') return pct ? `${Math.round(v)}%` : String(v)
  return String(v)
}
function sign(v) {
  const n = typeof v === 'number' ? v : parseFloat(String(v).replace('%', ''))
  if (Number.isNaN(n)) return 0
  return n > 0 ? 1 : n < 0 ? -1 : 0
}

export default function TablePanel({ chart }) {
  const t = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  if (!t || !Array.isArray(t.rows) || !t.rows.length) {
    return <div className="chart-msg" style={{ height: 120 }}>No data yet — run the Economy loader.</div>
  }
  const cols = t.columns || []
  const hi = new Set(t.highlight || [])

  return (
    <div className="data-table-wrap">
      <table className="data-table">
        {cols.length > 0 && (
          <thead>
            <tr>{cols.map((c, i) => <th key={i} className={i === 0 ? 'lbl' : ''}>{c}</th>)}</tr>
          </thead>
        )}
        <tbody>
          {t.rows.map((row, ri) => {
            const emphasise = hi.has(row[0])
            return (
              <tr key={ri} className={emphasise ? 'hi' : ''}>
                {row.map((cell, ci) => {
                  const isNum = ci > 0
                  const s = (t.pct && isNum) ? sign(cell) : 0
                  const cls = ci === 0 ? 'lbl' : (s > 0 ? 'pos' : s < 0 ? 'neg' : '')
                  return <td key={ci} className={cls}>{fmtCell(cell, t.pct)}</td>
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
