import { useMemo } from 'react'

// Universe Check — a faithful reproduction of the pack's "Aylett Universe
// Performance" table. Reads chart.image_data JSON:
//   { asof, title, stats:{shares_jse, aylett_universe, companies_listed},
//     rows:[ {ticker, industry, name, hilo, price, mtd, ytd, y1, y3pa, y5pa, type} ] }
// type: 'company' | 'benchmark' (All Share) | 'fund' (Ayl unit trusts) | 'composite'
// Return columns get a diverging green/red heatmap; Hi/Lo shows a chip when the
// stock made a fresh 52-week high (H) or low (L) during the reporting month.

const CAP = 40 // % at which the heatmap reaches full intensity

function toNum(v) {
  if (v == null || v === '') return null
  if (typeof v === 'number') return v
  const s = String(v).replace(/[>,<%\s]/g, '')
  const n = parseFloat(s)
  return Number.isNaN(n) ? null : n
}

// Background colour for a return cell: green for gains, red for losses, alpha
// scaled by magnitude. Tuned to read on the dark theme.
function heatBg(v) {
  const n = toNum(v)
  if (n == null) return undefined
  const a = Math.min(Math.abs(n) / CAP, 1) * 0.55 + 0.06
  return n >= 0
    ? `rgba(53, 199, 138, ${a.toFixed(3)})`   // --good
    : `rgba(229, 103, 79, ${a.toFixed(3)})`    // --bad
}

function fmtPct(v) {
  if (v == null || v === '') return ''
  if (typeof v === 'string') return v           // e.g. ">75"
  return v.toFixed(1)
}
function fmtPrice(v) {
  if (v == null || v === '') return ''
  return Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

const RET_COLS = [
  ['mtd', 'MTD TR'],
  ['ytd', 'YTD TR'],
  ['y1', '1 Year TR'],
  ['y3pa', '3 Year p/a TR'],
  ['y5pa', '5 Year p/a TR'],
]

export default function UniverseTable({ chart }) {
  const data = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  }, [chart.image_data])

  if (!data || !Array.isArray(data.rows) || !data.rows.length) {
    return <div className="chart-msg" style={{ height: 120 }}>No data yet — run the Universe loader (backfill_universe.bat).</div>
  }

  const { stats = {}, rows } = data

  return (
    <div className="univ-wrap">
      <div className="univ-stats no-print-controls">
        <div className="univ-stat"><span>Shares on JSE</span><strong>{stats.shares_jse ?? '—'}</strong></div>
        <div className="univ-stat"><span>Aylett Universe</span><strong>{stats.aylett_universe ?? '—'}</strong></div>
        <div className="univ-stat"><span>Companies listed</span><strong>{stats.companies_listed ?? '—'}</strong></div>
      </div>
      {data.title && <div className="univ-title">{data.title}</div>}

      <div className="univ-table-wrap">
        <table className="univ-table">
          <thead>
            <tr>
              <th className="lbl">Industry</th>
              <th className="lbl">Name</th>
              <th className="hl">Hi/Lo</th>
              <th className="num">ME Price</th>
              {RET_COLS.map(([k, label]) => <th key={k} className="num">{label}</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((r, i) => {
              const prev = rows[i - 1]
              const newGroup = !prev || prev.industry !== r.industry
              const isBench = r.type === 'benchmark'
              const rowCls = [
                isBench ? 'bench' : '',
                r.type === 'fund' ? 'fund' : '',
                r.type === 'composite' ? 'composite' : '',
                newGroup ? 'grp-top' : '',
              ].filter(Boolean).join(' ')
              return (
                <tr key={i} className={rowCls}>
                  <td className="lbl ind">{newGroup ? r.industry : ''}</td>
                  <td className="lbl name">{r.name}</td>
                  <td className="hl">
                    {r.hilo === 'H' && <span className="chip h">H</span>}
                    {r.hilo === 'L' && <span className="chip l">L</span>}
                  </td>
                  <td className="num price">{fmtPrice(r.price)}</td>
                  {RET_COLS.map(([k]) => (
                    <td key={k} className="num ret" style={{ background: heatBg(r[k]) }}>
                      {fmtPct(r[k])}
                    </td>
                  ))}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {data.asof && <div className="univ-foot">Total returns in ZAR · Hi/Lo = fresh 52-week high/low this month · as at {data.asof}</div>}
    </div>
  )
}
