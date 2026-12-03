# Bloomberg watcher (runs on the Terminal PC)

This is the bridge between Supabase and the Bloomberg Terminal. It is what makes
the dashboard's **"Refresh from Bloomberg"** button actually do something.

## How it works

1. The dashboard button only **queues** a row in `pack.data_update_requests`
   (status `pending`). That's all the website can do.
2. On the Bloomberg PC, a **Windows scheduled task (`InvestPackWatcher`)** runs
   `watch_and_run.py` **every minute**. It looks for a `pending` request; if it
   finds one it marks it `running`, runs `historical_pull.py` (pulls every active
   ticker from the last stored date up to today, merges into `pack_data`), then
   marks it `done` (or `error`).
3. The dashboard polls the request and shows the result.

**If the scheduled task isn't running, nothing happens** — requests pile up as
`pending` forever and the data silently goes stale. The dashboard header now
shows **"Bloomberg watcher: last ran …"** and turns red when it looks offline.

## Restart it (the usual fix)

On the **Bloomberg PC**, with the Terminal open and logged in, double-click:

```
watcher\restart_watcher.bat
```

It re-registers the every-minute task and does one pull immediately so you can
see it work. Then go to the dashboard and click **Reload view**.

## Check it's alive

```
schtasks /Query /TN InvestPackWatcher /V /FO LIST
```

Look at `Last Run Time` and `Last Result` (0 = OK).

## Secret key

`watch_and_run.py` / `historical_pull.py` authenticate to Supabase with the
**secret key**, which lives only in a local `.env` here on the Bloomberg PC
(copy `.env.example` -> `.env` and paste the key). `.env` is git-ignored. The
secret key must never appear in the dashboard, the frontend, or the repo.

## Files

- `watch_and_run.py` - the once-per-run queue checker (the scheduled task).
- `historical_pull.py` - the actual Bloomberg -> Supabase pull.
- `register_watcher.ps1` - registers the scheduled task (called by the .bat).
- `restart_watcher.bat` - **double-click this to (re)start the watcher.**
