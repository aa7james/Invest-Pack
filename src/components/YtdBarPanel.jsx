import { useMemo } from 'react'

// Horizontal YTD-performance bar chart (e.g. Bloomberg Commodity Index): one row
// per commodity, sorted best→worst, green for gains and red for losses, with a
// centre zero line. Data is a point-in-time snapshot stored in chart.image_data:
//   { asOf: 'YYYY-MM-DD', rows: [{ label, value }] }   (value in %)
export default function YtdBarPanel({ chart, height = 560 }) {
  const snap = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  if (!snap || !Array.isArray(snap.rows) || !snap.rows.length) {
    return <div className="chart-msg" style={{ height: 120 }}>No data yet — run the Economy loader.</div>
  }

  const rows = [...snap.rows].sort((a, b) => b.value - a.value)
  const maxAbs = Math.max(1, ...rows.map((r) => Math.abs(r.value)))

  return (
    <div className="ytd-bars" style={{ minHeight: height }}>
      {snap.asOf && <div className="ytd-asof">YTD performance to {snap.asOf}</div>}
      {rows.map((r) => {
        const pos = r.value >= 0
        const pctWidth = (Math.abs(r.value) / maxAbs) * 50 // half-width = 50%
        return (
          <div className="ytd-row" key={r.label}>
            <span className="ytd-label">{r.label}</span>
            <div className="ytd-track">
              <span className="ytd-zero" />
              <span
                className={`ytd-bar ${pos ? 'up' : 'down'}`}
                style={pos
                  ? { left: '50%', width: `${pctWidth}%` }
                  : { right: `${50}%`, width: `${pctWidth}%` }}
              />
            </div>
            <span className={`ytd-val ${pos ? 'up' : 'down'}`}>{pos ? '' : '−'}{Math.abs(Math.round(r.value))}%</span>
          </div>
        )
      })}
    </div>
  )
}
