import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  fetchInstruments, fetchLatestValues, fetchSummary, fetchLatestRequest,
  queueRefresh, fetchRequestById, fetchWatcherHealth,
} from './lib/data'
import { fetchCharts } from './lib/charts'
import { clearObsCache } from './lib/series'
import { fmtTimestamp } from './lib/format'
import { downloadDataDump } from './lib/dataDump'
import ChartBuilder from './components/ChartBuilder'
import MyCharts from './components/MyCharts'
import InvestmentPack from './components/InvestmentPack'

const POLL_MS = 3000
const POLL_TIMEOUT_MS = 240000 // 4 min — the watcher checks every ~1 min, then the pull runs

const TABS = [
  { key: 'equities', label: 'Equities' },
  { key: 'pack', label: 'Drivers' },
  { key: 'economy', label: 'Economy' },
  { key: 'fixedincome', label: 'Fixed Income' },
  { key: 'builder', label: 'Chart Builder' },
  { key: 'mycharts', label: 'My Charts' },
]

// External Fixed Income dashboard embedded in its own tab (for now just the link).
const FIXED_INCOME_URL = 'https://fixed-income-dashboard-gamma.vercel.app/?tab=Investment%20Pack'

// Economy sub-section categories — shown on their own Economy tab, not in Drivers.
const ECONOMY_CATS = ['World Indicators', 'SA Indicators', 'SA Health Monitor']

// Equities sub-section categories — shown on their own Equities tab (before
// Drivers in the pack order), and kept out of the Drivers tab.
const EQUITIES_CATS = ['SA Banks', 'Bank Indices', 'SA Equities', 'Universe Check', 'Hold Cos', 'SA Market']

export default function App() {
  const [instruments, setInstruments] = useState([])
  const [latest, setLatest] = useState(new Map())
  const [summary, setSummary] = useState(null)
  const [lastRequest, setLastRequest] = useState(null)
  const [watcher, setWatcher] = useState(null)
  const [charts, setCharts] = useState([])

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [banner, setBanner] = useState(null)
  const [refreshing, setRefreshing] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [tab, setTab] = useState('pack')

  const pollTimer = useRef(null)

  const downloadMonth = useCallback(async () => {
    setDownloading(true)
    setBanner({ kind: 'info', text: 'Preparing your Excel (last month)…' })
    try {
      await downloadDataDump(35)
      setBanner({ kind: 'good', text: 'Downloaded — check your Downloads folder.' })
    } catch (e) {
      setBanner({ kind: 'bad', text: `Download failed: ${e.message || e}` })
    } finally {
      setDownloading(false)
    }
  }, [])

  const loadAll = useCallback(async () => {
    setError(null)
    // Supabase's free tier pauses when idle, so the first query after a break can
    // time out while it wakes up. Retry a few times before showing an error.
    const withRetry = async (fn, tries = 4) => {
      for (let i = 0; i < tries; i++) {
        try { return await fn() } catch (e) {
          const msg = e.message || String(e)
          const transient = /timeout|fetch|network|502|503|504/i.test(msg)
          if (i === tries - 1 || !transient) throw e
          await new Promise((r) => setTimeout(r, 800 * (i + 1)))
        }
      }
    }
    try {
      const [insts, lv, sum, req, health] = await Promise.all([
        withRetry(fetchInstruments), withRetry(fetchLatestValues),
        withRetry(fetchSummary), withRetry(fetchLatestRequest),
        withRetry(fetchWatcherHealth),
      ])
      setInstruments(insts)
      setLatest(lv)
      setSummary(sum)
      setLastRequest(req)
      setWatcher(health)
    } catch (e) {
      setError(e.message || String(e))
    } finally {
      setLoading(false)
    }
    // Charts tables may not exist yet — tolerate that so the rest of the app works.
    try { setCharts(await fetchCharts()) } catch { setCharts([]) }
  }, [])

  const reloadCharts = useCallback(async () => {
    // Drop the in-memory observation cache first: a chart keyed to the "ALL"
    // range caches under a null start date, so without this it would keep
    // showing pre-refresh data even after "Reload view".
    clearObsCache()
    try { setCharts(await fetchCharts()) } catch { setCharts([]) }
  }, [])

  useEffect(() => {
    loadAll()
    return () => { if (pollTimer.current) clearInterval(pollTimer.current) }
  }, [loadAll])

  // Is the watcher offline? Only if there's a request that's been waiting a while
  // AND the watcher hasn't processed anything recently. A backlog that's actively
  // draining (it ran in the last ~10 min) is NOT offline — it's catching up. We
  // judge "ran recently" by the last request it actually picked up (started_at),
  // since the scheduled task leaves no trace on the minutes the queue is empty.
  const watcherStatus = useMemo(() => {
    if (!watcher) return null
    const now = Date.now()
    const lastRun = watcher.lastRun || null
    const lastRunISO = lastRun && (lastRun.completed_at || lastRun.started_at)
    const lastStartMs = lastRun?.started_at ? new Date(lastRun.started_at).getTime() : null
    const pendingMs = watcher.oldestPending?.requested_at
      ? new Date(watcher.oldestPending.requested_at).getTime() : null
    const hasStuckWaiting = pendingMs != null && now - pendingMs > 10 * 60 * 1000
    const runStale = lastStartMs == null || now - lastStartMs > 10 * 60 * 1000
    const offline = hasStuckWaiting && runStale
    return { lastRun, lastRunISO, offline }
  }, [watcher])
  const watcherOffline = watcherStatus?.offline || false
  const watcherLastRunISO = watcherStatus?.lastRunISO || null

  const onRefresh = useCallback(async (mode) => {
    setRefreshing(true)
    setBanner({ kind: 'info', text: 'Queuing refresh request…' })
    try {
      const req = await queueRefresh(mode)
      if (watcherOffline) {
        // Be honest up front: queuing works, but nothing will process it.
        setBanner({ kind: 'bad', text: `Queued request #${req.id}, but the Bloomberg watcher looks offline${watcherLastRunISO ? ` (last ran ${fmtTimestamp(watcherLastRunISO)})` : ''}. On the Bloomberg PC, run watcher\\restart_watcher.bat, then click "Reload view".` })
      } else {
        setBanner({ kind: 'info', text: `Refresh queued (request #${req.id}). Waiting for the Bloomberg watcher…` })
      }
      const startedAt = Date.now()
      if (pollTimer.current) clearInterval(pollTimer.current)
      pollTimer.current = setInterval(async () => {
        try {
          const r = await fetchRequestById(req.id)
          setLastRequest(r)
          if (r.status === 'done') {
            clearInterval(pollTimer.current); setRefreshing(false)
            // The watcher can't always fill rows_written (it logs the count to
            // stderr), so it often comes back null and showing "0 rows" made a
            // successful refresh look like it did nothing. Pull the real count
            // out of the saved log instead, and never claim "0".
            let n = r.rows_written
            if (n == null && r.message) {
              const m = /(\d+)\s+datapoints? written/i.exec(r.message)
              if (m) n = Number(m[1])
            }
            setBanner({
              kind: 'good',
              text: n != null
                ? `Refresh complete — ${n} data point${n === 1 ? '' : 's'} updated.`
                : 'Refresh complete — data updated.',
            })
            // New data landed — drop the cached observations so every chart
            // (including "ALL"-range ones) refetches the fresh values.
            clearObsCache()
            await loadAll()
          } else if (r.status === 'error') {
            clearInterval(pollTimer.current); setRefreshing(false)
            setBanner({ kind: 'bad', text: `Refresh failed: ${r.message || 'unknown error'}` })
          } else if (Date.now() - startedAt > POLL_TIMEOUT_MS) {
            clearInterval(pollTimer.current); setRefreshing(false)
            await loadAll()
            // Distinguish "slow pull" from "nobody's home": if it was never even
            // picked up (started_at still null), the watcher isn't running.
            if (!r.started_at) {
              setBanner({ kind: 'bad', text: `Request #${req.id} was never picked up — the Bloomberg watcher isn't running on the Terminal PC. On that PC, run watcher\\restart_watcher.bat, then click "Reload view".` })
            } else {
              setBanner({ kind: 'warn', text: `Request #${req.id} is taking longer than usual. It'll finish in the background — click "Reload view" in a minute to see the latest data.` })
            }
          }
        } catch (e) {
          clearInterval(pollTimer.current); setRefreshing(false)
          setBanner({ kind: 'bad', text: `Error polling request: ${e.message || e}` })
        }
      }, POLL_MS)
    } catch (e) {
      setRefreshing(false)
      setBanner({ kind: 'bad', text: `Could not queue refresh: ${e.message || e}` })
    }
  }, [loadAll, watcherOffline, watcherLastRunISO])

  const instrumentsById = useMemo(() => {
    const m = new Map()
    for (const i of instruments) m.set(i.id, i)
    return m
  }, [instruments])

  const activeInstruments = useMemo(
    () => instruments.filter((i) => i.is_active !== false),
    [instruments],
  )

  // Anchor for date-range presets ("5Y", "10Y", …) and every chart's default
  // window. It must be the latest ACTUAL date, never a future forecast: some
  // series (e.g. SA Primary Balance % GDP) legitimately carry Treasury forecasts
  // out to 2031. If the anchor were allowed to sit in the future, "5Y" would be
  // "2031 − 5y = 2026", pushing the whole window past the real data and blanking
  // the charts out. Cap it at today; forecast points still plot (right edge open).
  const anchorISO = useMemo(() => {
    const raw = summary?.date_max || null
    if (!raw) return null
    const today = new Date().toISOString().slice(0, 10)
    return raw > today ? today : raw // ISO date strings compare lexicographically
  }, [summary])

  // A chart's category: its own, else the first series' instrument category.
  const catOf = useCallback((c) => {
    if (c.category) return c.category
    const s = (c.series || [])[0]
    const inst = s && instrumentsById.get(s.instrument_id)
    return (inst && inst.category) || 'Other'
  }, [instrumentsById])

  const inPack = charts.filter((c) => c.in_pack)
  const economyCount = inPack.filter((c) => ECONOMY_CATS.includes(catOf(c))).length
  const equitiesCount = inPack.filter((c) => EQUITIES_CATS.includes(catOf(c))).length
  const packCount = inPack.length - economyCount - equitiesCount
  const tabCount = { pack: packCount, economy: economyCount, equities: equitiesCount }

  return (
    <div className="app">
      <div className="header no-print">
        <div>
          <h1>Invest-Pack Dashboard</h1>
          <div className="sub">Bloomberg-driven commodity &amp; equity drivers · isolated <code>pack</code> schema</div>
        </div>
        <div className="updated">
          <div className="stamp">Data last updated: <strong>{fmtTimestamp(summary?.last_updated)}</strong></div>
          {watcherStatus && (
            <div className={`stamp ${watcherStatus.offline ? 'stamp-bad' : ''}`}>
              Bloomberg watcher:{' '}
              {watcherStatus.lastRunISO
                ? <>last ran <strong>{fmtTimestamp(watcherStatus.lastRunISO)}</strong></>
                : <strong>never run</strong>}
              {watcherStatus.offline && <> — looks offline, start it on the Bloomberg&nbsp;PC</>}
            </div>
          )}
          <div className="btn-row">
            <button className="btn ghost" onClick={loadAll} disabled={loading}>Reload view</button>
            <button className="btn ghost" onClick={downloadMonth} disabled={downloading}>
              {downloading ? 'Preparing…' : '⬇ Download last month'}
            </button>
            <button className="btn" onClick={() => onRefresh('snapshot')} disabled={refreshing}>
              {refreshing ? 'Refreshing…' : 'Refresh from Bloomberg'}
            </button>
          </div>
        </div>
      </div>

      <div className="tabs no-print">
        {TABS.map((t) => (
          <button key={t.key} className={`tab ${tab === t.key ? 'active' : ''}`} onClick={() => setTab(t.key)}>
            {t.label}{tabCount[t.key] ? ` (${tabCount[t.key]})` : ''}
          </button>
        ))}
      </div>

      {banner && <div className={`banner ${banner.kind} no-print`}>{banner.text}</div>}
      {error && (
        <div className="banner bad no-print">
          <strong>Couldn't load data.</strong> {error}
        </div>
      )}

      {loading ? (
        <div className="center">Loading…</div>
      ) : (
        <>
          {tab === 'builder' && (
            <ChartBuilder instruments={activeInstruments} instrumentsById={instrumentsById}
              anchorISO={anchorISO} onSaved={() => { reloadCharts(); setTab('mycharts') }} />
          )}
          {tab === 'mycharts' && (
            <MyCharts charts={charts} instrumentsById={instrumentsById}
              anchorISO={anchorISO} onChanged={reloadCharts} />
          )}
          {tab === 'equities' && (
            <InvestmentPack charts={charts} instrumentsById={instrumentsById}
              anchorISO={anchorISO} onChanged={reloadCharts} include={EQUITIES_CATS} title="Equities" />
          )}
          {tab === 'pack' && (
            <InvestmentPack charts={charts} instrumentsById={instrumentsById}
              anchorISO={anchorISO} onChanged={reloadCharts} exclude={[...ECONOMY_CATS, ...EQUITIES_CATS]} />
          )}
          {tab === 'economy' && (
            <InvestmentPack charts={charts} instrumentsById={instrumentsById}
              anchorISO={anchorISO} onChanged={reloadCharts} include={ECONOMY_CATS} title="Economy" />
          )}
          {tab === 'fixedincome' && (
            <div className="embed-tab no-print">
              <div className="embed-bar">
                <span className="muted">Fixed Income Dashboard</span>
                <a className="btn small ghost" href={FIXED_INCOME_URL} target="_blank" rel="noreferrer">Open in new tab ↗</a>
              </div>
              <iframe className="embed-frame" src={FIXED_INCOME_URL} title="Fixed Income Dashboard" />
            </div>
          )}
        </>
      )}

      <div className="footer no-print">Invest-Pack · Chart Builder + Investment Pack</div>
    </div>
  )
}
