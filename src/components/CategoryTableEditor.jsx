import { useMemo, useState } from 'react'
import { updateChart } from '../lib/charts'

// Edit the snapshot table behind a cat_bar chart (e.g. the Public Sector Debt
// Profile). The data lives in chart.image_data as { asOf, unit, rows:[{label,value}] }.
// You paste the two columns straight from Excel (label + value), set the "as at"
// date, and save — order is preserved exactly as pasted.
//
// Excel pastes columns separated by a TAB, and SA number formatting uses spaces
// or commas as thousands separators (e.g. "78,459,919,187" or "78 459 919 187").
// So we split label vs value on the tab (not on the separators inside the number)
// and strip the separators from the value. Without a tab we fall back to splitting
// the leading label from the trailing number.
function parseRows(text) {
  const rows = []
  for (const line of String(text).split(/\r?\n/)) {
    if (!line.trim()) continue
    let label, valRaw
    const tab = line.indexOf('\t')
    if (tab >= 0) {
      label = line.slice(0, tab).trim()
      valRaw = line.slice(tab + 1)
    } else {
      const m = line.trim().match(/^(.*?)\s+(-?[\d][\d.,\s]*)$/)
      if (!m) continue
      label = m[1].trim(); valRaw = m[2]
    }
    const value = parseFloat(valRaw.replace(/[^0-9.\-]/g, ''))  // drop spaces, commas, R, etc.
    if (label && !Number.isNaN(value)) rows.push({ label, value })
  }
  return rows
}

// The chart's unit may be billions/millions while the pasted figures are in full
// Rands (e.g. 78,459,919,187 for a "Rbn" chart). Detect that by magnitude and
// scale down so the stored values match the chart's unit — the same ÷1e9 the
// workbook loader does. Rbn debt values are < ~100,000, so anything far above
// that is clearly in base units.
function scaleFor(rows, unit) {
  const max = rows.reduce((m, r) => Math.max(m, Math.abs(r.value)), 0)
  const u = (unit || '').toLowerCase()
  if (/bn\b|bn$/.test(u) && max >= 1e5) return 1e9
  if (/\bm\b|m$|mn\b/.test(u) && max >= 1e5) return 1e6
  return 1
}

export default function CategoryTableEditor({ chart, onClose, onSaved, onChanged }) {
  const cur = useMemo(() => {
    try { return chart.image_data ? JSON.parse(chart.image_data) : {} } catch { return {} }
  }, [chart.image_data])
  const [asOf, setAsOf] = useState(cur.asOf || '')
  const [unit, setUnit] = useState(cur.unit || 'Rbn')
  const [text, setText] = useState((cur.rows || []).map((r) => `${r.label}\t${r.value}`).join('\n'))
  const [link, setLink] = useState(chart.source_url || '')
  const [saving, setSaving] = useState(false)
  const [msg, setMsg] = useState(null)

  const parsedRaw = parseRows(text)
  const scale = scaleFor(parsedRaw, unit)
  const parsed = scale === 1
    ? parsedRaw
    : parsedRaw.map((r) => ({ label: r.label, value: +(r.value / scale).toFixed(3) }))

  async function save() {
    if (!parsed.length) {
      setMsg({ kind: 'bad', text: 'Nothing to save — paste two columns: label then value.' }); return
    }
    setSaving(true); setMsg(null)
    try {
      await updateChart(chart.id, {
        image_data: JSON.stringify({ asOf: asOf || null, unit: unit || null, rows: parsed }),
        source_url: link.trim() || null,
      })
      setMsg({ kind: 'ok', text: `Saved ${parsed.length} rows.` })
      if (onSaved) onSaved()
      if (onChanged) onChanged()
    } catch (e) {
      setMsg({ kind: 'bad', text: e.message || String(e) })
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-panel wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3>Edit data — {chart.title}</h3>
          <button className="btn small ghost" onClick={onClose}>Close</button>
        </div>

        <div className="editor-link">
          <label className="manual-label">As at
            <input type="date" className="input" style={{ marginLeft: 8, marginBottom: 0 }}
              value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          </label>
          <label className="manual-label" style={{ marginLeft: 16 }}>Unit
            <input className="input" style={{ marginLeft: 8, marginBottom: 0, width: 80 }}
              value={unit} onChange={(e) => setUnit(e.target.value)} />
          </label>
        </div>

        <div className="editor-link">
          <span className="manual-label">Source link</span>
          <input className="input" style={{ marginBottom: 0, flex: 1, minWidth: 200 }}
            placeholder="Paste the source URL (saved when you click Save)"
            value={link} onChange={(e) => setLink(e.target.value)} />
          {link.trim() && <a className="manual-link" href={link.trim()} target="_blank" rel="noreferrer">Open ↗</a>}
        </div>

        <p className="muted small" style={{ margin: '6px 2px' }}>
          Paste the two columns straight from Excel — label (e.g. 2027/28) then value — one row per
          line. Comma/space thousands separators are fine, and full-Rand figures are converted to the
          unit above. Order is kept exactly as pasted.
        </p>
        <textarea className="input" style={{ width: '100%', minHeight: 220, fontFamily: 'monospace' }}
          value={text} onChange={(e) => setText(e.target.value)}
          placeholder={'2026/27\t78 459 919 187\n2027/28\t220,290,724,160\n…'} />

        {parsed.length > 0 && (
          <div className="muted small" style={{ margin: '6px 2px' }}>
            {scale > 1 && <span style={{ color: 'var(--warn)' }}>Converted full-Rand figures to {unit} (÷{scale.toLocaleString()}). </span>}
            Preview: {parsed.slice(0, 3).map((r) => `${r.label} → ${r.value}`).join('   ·   ')}
            {parsed.length > 3 ? '   · …' : ''}
          </div>
        )}

        <div className="modal-foot">
          {msg && <div className={`inline-msg ${msg.kind}`}>{msg.text}</div>}
          <span className="muted small">{parsed.length} rows parsed</span>
          <div className="spacer" />
          <button className="btn ghost small" onClick={onClose} disabled={saving}>Cancel</button>
          <button className="btn" onClick={save} disabled={saving || !parsed.length}>{saving ? 'Saving…' : 'Save'}</button>
        </div>
      </div>
    </div>
  )
}
