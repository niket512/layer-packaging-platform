# R2: Architecture options for publishing Quote Studio

## What has to move (measured 2026-12-05)
- **Backend:** 13,228 lines of Python. The 17 modules in `quote-studio/backend/*.py` total 9,585 lines. The largest are `ask.py` (1,334), `pricing.py` (1,284), `server.py` (1,280), `spec.py` (1,253), `vision.py` (703), `level_look.py` (601) and `dieline.py` (533). `backend/dielines/` adds 3,643 more (`trays.py` 861, `mailers.py` 797, `slotted.py` 686, `cartons.py` 605, `telescope.py` 416, `inserts.py` 276).
- **Data files:** `designs.json` and `usecases.json`.
- **Tests:** 17 files, 7,159 lines (about 280 tests).
- **Front ends:** about 4,400 lines of vanilla JS, CSS and HTML in `web/`.
- **Dependencies:** standard library only (`http.server`, `sqlite3`, `urllib`, `ssl`, `json`, `math`, `re`). Nothing to install, and Python 3.10+ runs it.
- **Routes:** about 45. `server.py` `ROUTES` covers:
  - health, catalog, designs;
  - makers (list, create, get, put, calibrate, quotes);
  - price, dieline;
  - briefs (create, get, patch, chat, submit, preview, config get and set, families, designs);
  - quotes action, console.

  The module `ROUTES` add:
  - `level_board`: GET board;
  - `level_look`: GET look, GET review;
  - `ask`: POST ask, asks undo, asks list, maker asks, PATCH ask;
  - `maker_api`: files, dies (add and delete), maker designs;
  - `level_product`: GET, POST and DELETE product.
- **Static files:** `server.py` also serves `/brand/`, `/maker/` and `/console/`, plus `/uploads/<file>` from `data/uploads/`. Photos and logos arrive as base64 data URLs inside the JSON (25 MB body cap). Today that folder holds 27 files, 776 KB.
- **Database:** SQLite in `data/quote_studio.db` (2.8 MB, 287 briefs, 8 makers) with five tables: makers, briefs, messages, quotes, asks. Most records are JSON blobs in a `data` text column.
- **SSL in `llm.py`:** the keychain certificate bundle (`certs/ca.pem`) is built only when `sys.platform == "darwin"`. On a Linux host it uses the default trust store, so no change is needed. The key comes from `.env` or the environment (`OPENAI_API_KEY`, `OPENAI_MODEL`).
- **Blockers for a public host:**
  - `main()` binds `127.0.0.1`. The host must be configurable so it can listen on `0.0.0.0`.
  - There is no login, so `/maker/`, `/console/`, `PUT /api/makers/*` and `GET /api/console` are open to anyone. A token gate is needed before anything goes public.
- **Speed:** one `pricing.quote` takes about 0.4–0.7 ms of CPU locally (mailer, 3 demo makers). The engine is cheap; cold start is the only concern.
- **The website is not a plain Vite SPA.** It is TanStack Start with server-side rendering, built by nitro to a Cloudflare Worker (see the comment in `website/vite.config.ts`). It already has a server route, `src/routes/api/directory-search.ts`. Its backend is Lovable Cloud (Supabase, project `hzuyphifvqlvthkglwpn`).
- **DNS:** snaplogo.in DNS is at GoDaddy (`ns71/72.domaincontrol.com`), and the apex points to Lovable (`185.158.133.1`). A `studio` CNAME can be added there without touching Lovable.
- **Not in git:** Quote Studio has no git repository today, and its `.gitignore` already excludes `.env`, `data/` and `certs/`.

## (A) Port to Supabase Edge Functions (Deno/TS) plus Postgres
- **Size of the port:** about 13k lines of Python to TypeScript, the 7k lines of tests, and a rewrite of `db.py` against Postgres.
- **Effort (estimate):** 15–25 working days with AI help, mostly on `pricing`, `dieline`, `dielines/*`, `spec` and `ask`.
- **Parity risks:**
  - Python's `round()` rounds halves to even, while JS `Math.round` does not.
  - Integer division and floor behave differently.
  - Dict ordering, the regex dialect and float formatting all differ.
- **Parity strategy:**
  - A Python script writes golden JSON over a grid: 8 makers × 66 designs × 4 sizes × 3 boards × 3 quantities, plus options.
  - The TS output must match each line to ₹0.01.
  - The ~287 stored briefs and their messages are replayed through both stacks and the responses diffed.
  - Python stays the reference until the diff is zero.
- **Limits:**
  - Edge functions get 256 MB, 2 s of CPU per request and 150 s wall clock on Free (https://supabase.com/docs/guides/functions/limits). The CPU budget is fine.
  - Photos would need a private bucket and signed URLs, because public buckets are blocked for this workspace (`website/AGENTS.md`).
- **Lovable Cloud risks:**
  - Its docs show no service-role key or connection string, and do not say that edge functions or migrations deploy from GitHub (https://docs.lovable.dev/features/cloud). This is unverified.
  - Lovable credits are exhausted. When Cloud credits run out, "apps that depend on the built-in backend can pause" (https://docs.lovable.dev/features/usage-and-costs.md). The free grant is 20 Cloud credits a month.
- **Variant:** port into TanStack server routes on the Worker instead. This is the same port, and the Worker's CPU limit on Lovable is unknown.
- **Cost:** about $0 extra while the grant lasts.
- **Risk:** high. It is a long rewrite and the deploy path is unverified.
- **"Works as it is":** no. It is a new codebase that has to earn parity.

## (B) Keep the Python backend and host it on a small Python host (recommended)
- **Code changes, about 0.5 day:**
  - Read the bind host from an env var.
  - Add a token gate on maker, console and admin routes, for example `?key=` or a header checked against an env secret.
  - Add a Dockerfile (or Procfile) and a `/data` volume path. `db.py` already roots everything under `data/`.
  - CORS headers are needed only if a UI on another origin calls the API.
- **Hosts:**
  - **Railway Hobby:** $5/month including $5 of usage, always on (no sleep), a Singapore region, volumes $0.15/GB (5 GB on Hobby), free automatic TLS on custom domains via CNAME and TXT records (https://railway.com/pricing, https://docs.railway.com/reference/regions, https://docs.railway.com/reference/volumes, https://docs.railway.com/guides/public-networking). A redeploy with a volume causes a brief outage. `railway up` deploys a local folder without a GitHub app.
  - **Fly.io:** shared-cpu-1x 512 MB costs $3.69/month (US price; regional prices vary), volumes $0.15/GB, the first 10 certificates are free. There is no Mumbai region; Singapore (`sin`) is the nearest (https://docs.fly.io/about/pricing, https://docs.fly.io/reference/regions). It deploys from the CLI with a Dockerfile.
  - **Render:** the free tier sleeps after 15 minutes, takes about 1 minute to wake and allows no disk, so it is unusable for a demo (https://render.com/docs/free). The paid tier is $7 (0.5 CPU, 512 MB) plus $0.25/GB of disk (https://render.com/pricing).
  - **Google Cloud Run:** a free tier of 2M requests and 180k vCPU-seconds a month, and it covers Mumbai `asia-south1` (https://cloud.google.com/run/pricing). Its filesystem is ephemeral, so SQLite would need Postgres or a Cloud Storage mount. Cold starts happen unless min-instances is set, which is billed. It needs a GCP billing account.
  - **VPS** (about $5–6/month): it works, but we would own patching, TLS and restarts.
- **Database:**
  - Keep SQLite on the volume for the demo, with a nightly `sqlite3 .backup` or the host's volume backups.
  - Swapping to Postgres breaks "standard library only", because it needs `psycopg` or a rewrite of `db.py` (209 lines) over PostgREST. Lovable Cloud does not expose a connection string anyway.
  - Move to Postgres (your own Supabase project) only when there are several instances or the Lovable team needs SQL on briefs.
- **Where the UI lives:**
  - **On the host** (`studio.snaplogo.in/brand/?maker=MK-…`): no code changes.
  - **From the website's `public/`:** this is costly. The HTML uses absolute `/brand/…`, `/shared/…` and `/uploads/…` paths, `web/shared/api.js` calls relative `/api/…`, and the copy would drift from the source.
- **Cost:** about $5–8/month. A free uptime pinger on `/api/health` covers monitoring.
- **Risk:** low.
- **"Works as it is":** yes. The same code, tests, pricing, chat, photos and SQLite run there. The OpenAI key goes in the host's secret env vars and never in git.

## (C) Hybrid
- **Iframe route:** a TanStack route on the website, `snaplogo.in/studio/$maker`, that iframes `studio.snaplogo.in/brand/?maker=…`. It is about 0.5 day plus a free Publish.
  - It gives a snaplogo.in URL, and GTM and Ads stay on the parent page.
  - The risks are mobile sticky bars and scroll inside the iframe, and partitioned storage. Test at 390 px.
  - It needs a website-repo branch and a human Publish.
- **Loading the vanilla modules from `public/`:** same issues as above. Not worth it.

## Domain, CORS, secrets, HTTPS, uptime
- **Domain and HTTPS:** add `studio` as a CNAME (plus a TXT record on Railway) at GoDaddy. TLS is automatic on Railway and Fly.
- **CORS:** not needed when the UI and API share the `studio` origin. For the website's Supabase, the REST and RPC endpoints accept browser calls with the publishable key. That is the existing pattern in `website/src/lib/visitor-tracking.ts` (`/rest/v1/rpc/save_visitor_behaviour`).
- **Secrets:** `OPENAI_API_KEY` and an `ADMIN_KEY` live in the host's env settings.
- **Uptime:** run a single always-on instance with a health check and an UptimeRobot ping on `/api/health`.

## Analytics into the website's Supabase
- **Primary record:** log funnel events server-side into a new SQLite `events` table in Quote Studio. The server already sees every step, so this is the most reliable source for the demo.
- **Mirror:** the browser, or the server over urllib, posts each event to an insert-only security-definer RPC in Lovable Cloud (for example `save_qs_event`), modelled on `save_visitor_behaviour`.
  - This needs a migration. Website rule 3 says to ask first, and it is unconfirmed whether Lovable applies migrations from GitHub. The fallback is to paste the SQL into Lovable's SQL editor (More → Database → Manage).
- **GTM:** put the same GTM container in `web/brand/index.html` so Ads and GA4 sessions join across subdomains.

## Recommendation: (B) on Railway Hobby (Singapore), SQLite on a volume, UI on studio.snaplogo.in
**Steps for the one-demo-factory launch:**
1. Put `quote-studio/` in git, either as a folder on a branch of the website repo or as its own repo, keeping `.env`, `data/` and `certs/` ignored.
2. Make the small code changes: bind host from an env var, a `QS_DATA` path for the volume, and the `ADMIN_KEY` gate on maker, console and admin routes. Run the full test suite.
3. Add the Dockerfile, create the Railway service in Singapore, mount a 1 GB volume at `/data`, and set `OPENAI_API_KEY` and `ADMIN_KEY`.
4. Deploy with `railway up`. Behind the office TLS interception the CLI may need the CA bundle (guess).
5. Add the GoDaddy CNAME and TXT records for `studio.snaplogo.in` and wait for TLS.
6. Add the events table, the GTM snippet and the backup job.
7. Share `studio.snaplogo.in/brand/?maker=<demo id>` and watch `/console/?key=…`.

**Path to the multi-manufacturer version:**
- Add a slug route, `/b/<slug>` mapped to a maker id, so each manufacturer gets one brand link.
- Give each maker a secret link to `/maker/?maker=…&key=<per-maker token>`.
- Optionally add the snaplogo.in iframe route (C).
- Move to Postgres or Supabase only when we need several instances or shared SQL. Consider porting (A) only after the product settles.
