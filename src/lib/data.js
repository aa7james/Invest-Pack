import { supabase } from '../supabaseClient'

// All queries run against the `pack` schema (pinned in supabaseClient.js).

// Every active + inactive instrument, ordered for display.
export async function fetchInstruments() {
  const { data, error } = await supabase
    .from('instruments')
    .select('id, category, name, bloomberg_ticker, bloomberg_field, currency, is_active, source, source_url, unit')
    .order('category', { ascending: true })
    .order('name', { ascending: true })
  if (error) throw error
  return data ?? []
}

// Add/update a single data point for a MANUAL series (RLS allows this only for
// instruments tagged source='manual'). Upserts on (instrument_id, obs_date).
export async function addManualDataPoint(instrumentId, obsDate, value) {
  const { error } = await supabase
    .from('pack_data')
    .upsert(
      { instrument_id: instrumentId, obs_date: obsDate, value, updated_at: new Date().toISOString() },
      { onConflict: 'instrument_id,obs_date' },
    )
  if (error) throw error
}

// All stored points for a manual series (for the editor). [{obs_date, value}]
export async function fetchManualSeries(instrumentId) {
  const out = []
  let from = 0
  while (true) {
    const { data, error } = await supabase
      .from('pack_data')
      .select('obs_date, value')
      .eq('instrument_id', instrumentId)
      .order('obs_date', { ascending: true })
      .range(from, from + 999)
    if (error) throw error
    out.push(...(data || []))
    if (!data || data.length < 1000) break
    from += 1000
  }
  return out
}

// Delete points (by date) from a manual series.
export async function deleteManualDataPoints(instrumentId, dates) {
  if (!dates.length) return
  const { error } = await supabase
    .from('pack_data')
    .delete()
    .eq('instrument_id', instrumentId)
    .in('obs_date', dates)
  if (error) throw error
}

// Bulk add/update many points for a manual series. rows = [{obs_date, value}].
export async function addManualDataPoints(instrumentId, rows) {
  if (!rows.length) return 0
  const now = new Date().toISOString()
  const payload = rows.map((r) => ({ instrument_id: instrumentId, obs_date: r.obs_date, value: r.value, updated_at: now }))
  for (let i = 0; i < payload.length; i += 500) {
    const { error } = await supabase
      .from('pack_data')
      .upsert(payload.slice(i, i + 500), { onConflict: 'instrument_id,obs_date' })
    if (error) throw error
  }
  return payload.length
}

// Latest stored value per instrument (from the v_latest_values view).
export async function fetchLatestValues() {
  const { data, error } = await supabase
    .from('v_latest_values')
    .select('instrument_id, obs_date, value, updated_at')
  if (error) throw error
  const map = new Map()
  for (const row of data ?? []) map.set(row.instrument_id, row)
  return map
}

// One-row summary powering the header.
export async function fetchSummary() {
  const { data, error } = await supabase
    .from('v_data_summary')
    .select('*')
    .single()
  if (error) throw error
  return data
}

// The most recent refresh request (to show status).
export async function fetchLatestRequest() {
  const { data, error } = await supabase
    .from('data_update_requests')
    .select('id, status, mode, requested_at, started_at, completed_at, rows_written, message')
    .order('requested_at', { ascending: false })
    .limit(1)
  if (error) throw error
  return (data && data[0]) || null
}

// Health of the Bloomberg watcher on the Terminal PC. The button only ever
// *queues* a request; the watcher (a Windows scheduled task on the Bloomberg PC)
// is what actually processes it. If that task stops, requests pile up as
// 'pending' forever and the data silently goes stale — so we surface, for the
// header, the last request the watcher actually PICKED UP (started_at set) and
// the oldest request still waiting.
export async function fetchWatcherHealth() {
  const [lastRunRes, pendingRes] = await Promise.all([
    supabase
      .from('data_update_requests')
      .select('id, status, started_at, completed_at, rows_written')
      .not('started_at', 'is', null)
      .order('started_at', { ascending: false })
      .limit(1),
    supabase
      .from('data_update_requests')
      .select('id, requested_at')
      .eq('status', 'pending')
      .order('requested_at', { ascending: true })
      .limit(1),
  ])
  if (lastRunRes.error) throw lastRunRes.error
  if (pendingRes.error) throw pendingRes.error
  return {
    lastRun: (lastRunRes.data && lastRunRes.data[0]) || null,
    oldestPending: (pendingRes.data && pendingRes.data[0]) || null,
  }
}

// Queue a refresh: insert a single 'pending' row. This is ALL the button does —
// the watcher on the Bloomberg PC does the actual pull. `mode` is 'snapshot'
// (today's values) or 'backfill' (full history).
export async function queueRefresh(mode = 'snapshot') {
  const { data, error } = await supabase
    .from('data_update_requests')
    .insert({ status: 'pending', mode })
    .select()
    .single()
  if (error) throw error
  return data
}

// Poll a single request by id.
export async function fetchRequestById(id) {
  const { data, error } = await supabase
    .from('data_update_requests')
    .select('id, status, mode, requested_at, started_at, completed_at, rows_written, message')
    .eq('id', id)
    .single()
  if (error) throw error
  return data
}
