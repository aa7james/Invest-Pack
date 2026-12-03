import { useMemo, useRef, useState } from 'react'
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
} from 'recharts'
import * as XLSX from 'xlsx'
import { updateChart } from '../lib/charts'
import { fmtNum } from '../lib/format'

// Golden-angle hue stepping so adjacent stacked segments look distinct (not
// two reds in a row), with alternating lightness for extra separation.
function color(i) {
  const h = Math.round((i * 137.508) % 360)
  const l = 42 + (i % 3) * 9
  return `hsl(${h}, 65%, ${l}%)`
}

// Round a number up to a tidy 1 / 2 / 2.5 / 5 / 10 × 10^n value, so an
// auto-chosen axis top still lands on a clean number.
function niceCeil(x) {
  if (!(x > 0)) return x || 0
  const e = Math.pow(10, Math.floor(Math.log10(x)))
  const f = x / e
  const n = f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10
  return n * e
}

// Pull a clean year label (e.g. "2025A", "2027E") out of a header cell — even
// when it carries extra words like "2025A CAPEX" or "2027E Consensus Capex".
// Returns null for non-year columns (e.g. "Name", "Market Cap ($'Mn)").
const yearLabel = (v) => {
  if (typeof v === 'number' && v >= 1990 && v <= 2100) return String(Math.round(v))
  if (typeof v !== 'string') return null
  if (/market cap|^\s*name\s*$/i.test(v)) return null
  const m = /(\d{4})\s*([AEae])?/.exec(v)
  if (!m) return null
  const yr = Number(m[1])
  if (yr < 1990 || yr > 2100) return null
  return m[1] + (m[2] ? m[2].toUpperCase() : '')
}

// Parse a company x year table from a dropped .xlsx (first sheet).
function parseWorkbook(arrayBuffer) {
  const wb = XLSX.read(arrayBuffer, { type: 'array' })
  const ws = wb.Sheets[wb.SheetNames[0]]
  const rows = XLSX.utils.sheet_to_json(ws, { header: 1, blankrows: false })
  let hi = rows.findIndex((r) => r.filter((c) => yearLabel(c)).length >= 3)
  if (hi < 0) hi = 0
  const header = rows[hi]
  const yearCols = []
  for (let c = 1; c < header.length; c++) {
    const lbl = yearLabel(header[c])
    if (lbl) yearCols.push({ c, label: lbl })
  }
  const years = yearCols.map((y) => y.label)
  const series = []
  for (let r = hi + 1; r < rows.length; r++) {
    const name = rows[r][0]
    if (name == null || String(name).trim() === '') continue
    const values = yearCols.map(({ c }) => {
      const v = rows[r][c]
      if (v === '' || v == null) return null
      const n = typeof v === 'number' ? v : Number(String(v).replace(/[, ]/g, ''))
      return Number.isNaN(n) ? null : Math.abs(n)
    })
    if (values.some((v) => v != null)) series.push({ name: String(name).trim(), values })
  }
  return { years, series }
}

export default function StackedBarPanel({ chart, onSaved, xMin = null, xMax = null, yMin = null, yMax = null, height = 360 }) {
  const [table, setTable] = useState(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : null } catch { return null }
  })
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const fileRef = useRef(null)

  const { data, keys } = useMemo(() => {
    if (!table) return { data: [], keys: [] }
    const k = table.series.map((s) => s.name)
    const d = table.years.map((y, i) => {
      const row = { year: y }
      for (const s of table.series) row[s.name] = s.values[i]
      return row
    })
    // Always show years oldest→newest (left→right), whatever order the source
    // spreadsheet had its columns in.
    const yr = (v) => parseInt(String(v).match(/\d{4}/)?.[0] || '0', 10)
    d.sort((a, b) => yr(a.year) - yr(b.year))
    return { data: d, keys: k }
  }, [table])

  // Optional per-chart overrides (blank = automatic). The x-axis here is years
  // (e.g. "2025A"), so the "from/to" window filters by the 4-digit year.
  const xMinY = xMin ? parseInt(xMin, 10) : null
  const xMaxY = xMax ? parseInt(xMax, 10) : null
  const yMinV = yMin === '' || yMin == null || Number.isNaN(Number(yMin)) ? null : Number(yMin)
  const yMaxV = yMax === '' || yMax == null || Number.isNaN(Number(yMax)) ? null : Number(yMax)
  const yHasOverride = yMinV != null || yMaxV != null
  const yearOf = (v) => { const m = String(v).match(/\d{4}/); return m ? parseInt(m[0], 10) : null }
  const shown = (xMinY || xMaxY)
    ? data.filter((r) => {
      const y = yearOf(r.year)
      return y == null || ((!xMinY || y >= xMinY) && (!xMaxY || y <= xMaxY))
    })
    : data
  // Recharts drops a numeric domain bound when the other bound is the string
  // 'auto', so when only one of min/max is set, fill the other with a real
  // number: 0 at the bottom (bars start at zero) and the rounded-up tallest
  // stack at the top.
  const stackMax = shown.length
    ? Math.max(0, ...shown.map((r) => keys.reduce((s, k) => s + (r[k] || 0), 0)))
    : 0
  const yDomainOv = [
    yMinV != null ? yMinV : 0,
    yMaxV != null ? yMaxV : niceCeil(stackMax),
  ]

  async function loadFile(file) {
    if (!file) return
    setBusy(true); setMsg(null)
    try {
      const buf = await file.arrayBuffer()
      const parsed = parseWorkbook(buf)
      if (!parsed.years.length || !parsed.series.length) throw new Error('No year columns / rows found')
      await updateChart(chart.id, { image_data: JSON.stringify(parsed) })
      setTable(parsed)
      setMsg({ kind: 'good', text: `Loaded ${parsed.series.length} rows × ${parsed.years.length} years.` })
      onSaved && onSaved()
    } catch (e) {
      setMsg({ kind: 'bad', text: `Couldn't read that file: ${e.message || e}` })
    } finally {
      setBusy(false)
    }
  }

  function onDrop(e) {
    e.preventDefault()
    const f = e.dataTransfer?.files?.[0]
    if (f) loadFile(f)
  }

  const CustomTip = ({ active, label, payload }) => {
    if (!active || !payload) return null
    const total = payload.reduce((s, p) => s + (p.value || 0), 0)
    return (
      <div style={{ background: '#171e2e', border: '1px solid #2a3550', borderRadius: 8, padding: '6px 10px', fontSize: 12 }}>
        <strong>{label}</strong>: {fmtNum(total)}
      </div>
    )
  }

  return (
    <div>
      {data.length ? (
        <>
        <div style={{ width: '100%', height }}>
          <ResponsiveContainer>
            <BarChart data={shown} margin={{ top: 8, right: 16, bottom: 4, left: 0 }}>
              <CartesianGrid stroke="#2a3550" strokeDasharray="3 3" />
              <XAxis dataKey="year" tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550" />
              <YAxis tick={{ fill: '#93a0bd', fontSize: 11 }} stroke="#2a3550" width={70}
                domain={yHasOverride ? yDomainOv : ['auto', 'auto']} allowDataOverflow={yHasOverride}
                tickFormatter={(v) => fmtNum(v)} />
              <Tooltip content={<CustomTip />} />
              {keys.map((k, i) => (
                <Bar key={k} dataKey={k} stackId="a" fill={color(i)} isAnimationActive={false} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="stack-legend">
          {keys.map((k, i) => (
            <span className="leg" key={k}>
              <i style={{ background: color(i) }} />{k}
            </span>
          ))}
        </div>
        </>
      ) : (
        <div className="image-drop-empty" onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
          Drag an Excel table here (company rows × year columns) — or use Upload below.
        </div>
      )}

      <div className="image-controls no-print" onDragOver={(e) => e.preventDefault()} onDrop={onDrop}>
        <span className="manual-label">Drag an .xlsx here to rebuild — or</span>
        <div className="btn-row">
          <button className="btn small" onClick={() => fileRef.current?.click()} disabled={busy}>
            {busy ? 'Loading…' : (table ? 'Replace data' : 'Upload Excel')}
          </button>
          <input ref={fileRef} type="file" accept=".xlsx,.xls,.csv" style={{ display: 'none' }}
            onChange={(e) => loadFile(e.target.files?.[0])} />
        </div>
      </div>
      {msg && <div className={`inline-msg ${msg.kind} no-print`}>{msg.text}</div>}
    </div>
  )
}
