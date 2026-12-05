# Publishing plan: the decisions and the build

## Decisions (founder, 2026-12-05)
- **Hosting:** Railway, about $5/month, Singapore region. The Python server runs as it is, with SQLite on a Railway volume.
- **Code home:** a `quote-studio/` folder in github.com/niket512/layer-packaging-platform, on its own branch `quote-studio`, never `main`. It deploys to Railway from the CLI.
- **First shareable brand link:** the demo factory Kaveri Litho Cartons (`MK-KAVERI`).
- **Contact on Send:** name and phone, both required.

The research is in this folder: `r1_website.md`, `r2_architecture.md`, `r3_database.md` and `r4_instrumentation.md`.

## Phase 1: backend production readiness (local)
- **Server settings:**
  - Host and port come from the environment (`HOST` defaults to 127.0.0.1 and `PORT` to 8787; on Railway, `HOST=0.0.0.0`).
  - `DATA_DIR` sets where the database and uploads live (default `quote-studio/data`).
- **Admin key:** set from the `ADMIN_KEY` environment variable. It guards:
  - every maker write and maker-only route;
  - the console;
  - the global asks list;
  - the funnel analytics endpoint.
  - The maker workspace UI asks for the key once and keeps it in localStorage.
  - Brand routes stay public.
- **Shareable brand link:** `/b/<slug>`. Each maker gets a `slug` (`kaveri` for `MK-KAVERI`). The link serves the brand studio locked to that factory and records `via` (the link) for attribution.
- **IDs:** longer random ids (12+ hex). Inserts never overwrite an existing id.
- **AI cost caps:** per visitor per day (for example 40 asks, of which 10 with photos) and globally per day (for example 1,500), set from the environment. Over the cap, the chat answers with rules only and logs it.
- **Database migrations,** versioned in `db.init()`, all additive:
  - `visitors`: anonymous id, first-touch attribution (utm source, medium, campaign, term and content, gclid, referrer, landing path, via, user agent class), first and last seen, and an `internal` flag.
  - `events`: id, visitor, session, brief, name, step, props JSON, time, `internal` flag.
  - `contacts`: brief, name, phone, created.
  - On briefs: `visitor_id`, `session_id`, `maker_slug`, `step_reached`, `sent_at`, `internal`.
  - On asks: `latency_ms`, `cost_inr`, `model`.
  - No brief is created on page load; it is created on the brand's first real action. If that is too big a change, mark empty briefs and exclude them from analysis.
- **Events endpoint:** `POST /api/events` takes a batch, checks names against an allowlist, ignores duplicate ids, and returns 204. The server also logs events it knows about itself: ask, photo read, quote sent, and errors.
- **Funnel analytics:** `GET /api/admin/funnel?since=…`, behind the admin key. It returns the agreed questions as JSON, and the same SQL is saved in `docs/analytics.sql`.
- **Fresh database:** a start-up switch (`SEED_ONLY_DEMO=1`, or a fresh `DATA_DIR`) gives an empty database with only the demo factories.
- **Tests** for all of it.

## Phase 2: front-end instrumentation and contact (after the Review rebuild lands)
- **Client tracker:**
  - an anonymous id in localStorage and a 30-minute session id;
  - batches every 5 s or at 20 events, with sendBeacon on pagehide;
  - ids sent as headers on every API call;
  - `?internal=1` sets the internal flag for our own testing.
- **Events:** session_start (with attribution), step view and complete, every choice with its source, price shown, tab views, chat asks, photo uploads, errors, idle and page hidden, and the Send click.
- **Send:** requires name and phone, which are stored in `contacts`.
- **Locked link:** `/b/kaveri` hides the factory picker.

## Phase 3: packaging and push
- A Dockerfile (python:3.12-slim, standard library only), `railway.json`, a `.gitignore` that keeps `.env` and `data/` out, and a README deploy section.
- Copy `quote-studio/` into a branch `quote-studio` made from the latest `origin/main` of the Lovable repo, commit, and push the branch only.

## Phase 4: deploy (needs the founder)
- **Founder:** creates the Railway account with billing and runs `railway login` on this Mac (browser sign-in).
- **Claude:** runs `railway init`, adds the volume at `/data`, sets the variables (`OPENAI_API_KEY` from `.env` without printing it, `ADMIN_KEY`, `HOST`, `DATA_DIR`) and runs `railway up`.
- **Smoke test:** the brand link `/b/kaveri`, one product path, one box path, one photo and one Send. Then check the events and the funnel endpoint.
- **Optional:** a `studio.snaplogo.in` CNAME at GoDaddy (founder or Aniket), and later a snaplogo.in/studio route in Lovable (needs Aniket's agreement).

## Phase 5: the landing page in Lovable, under `/lp` (founder, 2026-12-05)
- **The route:** one file in the website repo, `src/routes/lp.studio.$maker.tsx` (TanStack file routes, so `/lp/studio/kaveri`).
  - It renders the hosted studio full screen in an iframe at `<railway-url>/b/<maker>`.
  - It sizes to 100dvh with no double scroll on phone.
  - The page title and meta come from the parent page.
- **Attribution:** the parent passes the visit's UTM, gclid, referrer and landing path into the iframe URL, with `via=lp`. It reads the site's first-touch store `snaplogo.attribution` too, so the studio's visitor record matches the website's.
- **The iframe:** the studio allows being framed by snaplogo.in (a CSP frame-ancestors rule for snaplogo.in and the Lovable preview domains). Its tracker works inside the iframe, using the partitioned localStorage.
- **postMessage from the studio to the parent:** `{type: 'qs:event', name: 'quote_sent' | 'step' …}`. The parent can use it later for an Ads conversion, which is the founder's call.
- **Branch:** this route goes on the `quote-studio` branch with the `quote-studio/` folder.
  - Getting it onto `main`, and so into the Lovable preview and Publish, is the founder's or Aniket's call.
  - The landing page sits under `/lp`, as the repo's rule requires.
- **No Cloud credits** are involved: the page calls only the Railway host.
