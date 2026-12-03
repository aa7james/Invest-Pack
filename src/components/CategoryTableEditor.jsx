import { useMemo, useState } from 'react'
import { updateChart } from '../lib/charts'

// Edit the snapshot table behind a cat_bar chart (e.g. the Public Sector Debt
// Profile). The data lives in chart.image_data as { asOf, unit, rows:[{label,value}] }.
// You paste the two columns straight from Excel (label + value), set the "as at"
// date, and save — order is preserved exactly as pasted.
function parseRows(text) {
  const rows = []
  for (const line of String(text).split(/\r?\n/)) {
    const s = line.trim()
    if (!s) continue
    const parts = s.split(/\t|;|,|\s{2,}/).map((x) => x.trim()).filter((x) => x !== '')
    if (parts.length < 2) continue
    const raw = parts[parts.length - 1].replace(/[^0-9.\-]/g, '')
    const value = parseFloat(raw)
    const label = parts.slice(0, -1).join(' ')
    if (label && !Number.isNaN(value)) rows.push({ label, value })
  }
  return rows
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

  const parsed = parseRows(text)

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
          Paste the two columns from Excel — label (e.g. 2027/28) then value — one row per line.
          Order is kept exactly as pasted.
        </p>
        <textarea className="input" style={{ width: '100%', minHeight: 260, fontFamily: 'monospace' }}
          value={text} onChange={(e) => setText(e.target.value)}
          placeholder={'2026/27\t78.5\n2027/28\t220.3\n…'} />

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
