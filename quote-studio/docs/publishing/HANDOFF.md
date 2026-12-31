# Quote Studio: handoff to take it live

Goal: put the brand box studio live for one demo factory (Kaveri Litho Cartons) on Railway, with funnel tracking. Then share `snaplogo.in/lp/studio/kaveri` and read the drop-off from the demo run.

Kasif's Mac can't finish this. Meesho's Netskope proxy intercepts Railway traffic and blocked the code upload with a 403. GitHub pushes work. So the remaining work is done from Aniket's machine and his Railway dashboard.

## Where things are
- **Code:** branch `quote-studio` of `niket512/layer-packaging-platform`.
  - Folder `quote-studio/`: the Python standard-library server, the pricing engine, the brand and factory UIs, tests and docs.
  - `src/routes/lp.studio.$maker.tsx`: the `/lp` landing page that frames the studio. It is registered in `src/routeTree.gen.ts`.
  - `main` is untouched.
- **Read first:** `quote-studio/README.md` covers how to run it, every environment variable, the admin key, `/b/<slug>`, events and the funnel endpoint.
- **Decisions and research:** in `quote-studio/docs/publishing/`.
  - `PLAN.md`: the phases.
  - `r1_website.md` … `r4_instrumentation.md`: the website repo, hosting, database and tracking research.
  - `STATUS.md`: what is done.
  - `REVIEW_DECISION.md` and `IMAGE_DECISION.md`: recent UX decisions.
- **Run it locally:** `cd quote-studio && python3 backend/server.py`, then open http://localhost:8787/b/kaveri.
  - Tests: `cd quote-studio/backend && python3 -m unittest discover -s tests -q`. 304 should pass.
  - Locally the admin key is optional.

## Railway (project "hospitable-harmony")
- Your service `layer-packaging-platform` builds `main`. Leave it as it is.
- Kasif created a second service, `quote-studio`. It has variables `HOST=0.0.0.0`, `DATA_DIR=/data`, `ADMIN_KEY` and `OPENAI_API_KEY`, and an empty volume `quote-studio-volume` at `/data`, in US East.
- **Replace both keys.** Their values passed through Meesho's proxy when they were set.

## Step 1: Aniket, in the Railway dashboard (about 5 minutes)
1. **quote-studio → Settings → Source:** connect repo `niket512/layer-packaging-platform`, branch `quote-studio`, Root Directory `quote-studio`.
   - The build uses `quote-studio/Dockerfile` (python:3.14-slim, no installs) through `quote-studio/railway.json`, which also has the health check `/api/health`.
   - Every push to the branch redeploys.
2. **Region Singapore (recommended for Indian brands).** Delete the empty `quote-studio-volume`, set the service region to Singapore, then add a volume mounted at `/data`.
3. **Variables:**
   - `OPENAI_API_KEY`: a new key with a monthly budget, for example $10.
   - `ADMIN_KEY`: a new long random string. It guards the factory workspace, the console and analytics. Keep it private.
   - Leave `HOST=0.0.0.0` and `DATA_DIR=/data`. Railway sets `PORT`.
   - Optional: `AI_CAP_VISITOR_DAY` (1000), `AI_CAP_VISITOR_PHOTOS_DAY` (10), `AI_CAP_GLOBAL_DAY` (1500).
   - Add `REQUIRE_CONTACT=1` only after Step 3 has shipped the form.
4. **Settings → Networking → Generate Domain.** Note the `https://….up.railway.app` URL.
5. **Optional:** a custom domain `studio.snaplogo.in`. Add it in Railway, then the CNAME it shows at GoDaddy.
6. **Optional:** a usage limit on the Railway account.

## Step 2: Claude, verify the deploy
- The build log is green, and `GET <url>/api/health` returns `{"ok": true, …}`.
- `<url>/b/kaveri` loads the studio on Kaveri Litho Cartons.
  - Product path: type "candles in glass jars", go to Review, then Send.
  - Box path: pick a box type, a design, "Looks right" twice, then Send.
  - A photo in the chat works.
  - Use `?internal=1` on the link so test sessions stay out of the numbers.
- Admin routes return 401 without the key and 200 with `X-Admin-Key`:
  - `/api/console`;
  - `GET /api/admin/funnel?since=<today>&internal=1`, which should show the test sessions.
- `/maker/?key=<ADMIN_KEY>` opens the factory workspace. The key is saved in the browser and removed from the address.

## Step 3: Claude, front-end tracking and contact (Phase 2; must ship before sharing the link)
**Done 2026-12-06** (see `STATUS.md` and README "Events"): the tracker, name and phone on Send, the locked link and the iframe fixes. Set `REQUIRE_CONTACT=1` once this version is live.
The spec is the "Phase 2" section of `PLAN.md` and the event list in `r4_instrumentation.md`. The server side is done; see "Events" in the README for the `/api/events` contract and its allowlist.
- **A small tracker module in `web/brand/`:**
  - an anonymous id in localStorage, adopting `window.QS_LINK.visitor` when present, and a 30-minute session id;
  - `X-Anon-Id` and `X-Session-Id` headers on every API call;
  - a batch every 5 s or at 20 events, with `navigator.sendBeacon` on pagehide;
  - `?internal=1`, which sets `internal`.
- **Events:**
  - session_start (with attribution);
  - step_view and step_complete;
  - choice (field, value, source: tap, chat, photo or recommended-accepted);
  - price_shown (range or single);
  - view (3D, dieline, spec, quotes);
  - ask_sent, ask_undo, photo_upload;
  - error, idle, page_hidden, send_click.
- **Send asks for name and phone** (an Indian mobile number) and posts `{contact: {name, phone}}` to the existing `POST /api/briefs/<id>/submit`. Then set `REQUIRE_CONTACT=1` on Railway.
- **On `/b/<slug>`:** hide the factory picker in the header. The logo should not navigate away inside an iframe; make it a no-op or point it at `/b/<slug>`. Replace "New box"'s `confirm()` with an in-page confirm.
- **Optional:** `window.parent.postMessage({type: 'qs:event', name: 'quote_sent'}, '*')` on Send, for a later Ads conversion.
- Add tests for any server change. All tests must pass. Push to `quote-studio`, Railway redeploys, then re-run Step 2.

## Step 4: Claude and Aniket, the snaplogo.in landing page
- In `src/routes/lp.studio.$maker.tsx`, set the `STUDIO_ORIGIN` default to the Railway URL from Step 1.4, or to `https://studio.snaplogo.in` if that domain was added.
- Merging `quote-studio` into `main` is Aniket's call. The extra `quote-studio/` folder doesn't affect the website build. Then click Publish in Lovable.
- Check `snaplogo.in/lp/studio/kaveri` on a phone: no double scroll, studio loads, and Send works inside the iframe.
- No Supabase migration and no Lovable Cloud credits are needed: the studio keeps its own SQLite on the Railway volume.

## Step 5: the demo run and reading the funnel
- Share `snaplogo.in/lp/studio/kaveri`, or `<url>/b/kaveri`, with UTM tags so campaigns can be compared.
- Read the drop-off with `GET <url>/api/admin/funnel?since=YYYY-MM-DD` and the `X-Admin-Key` header. It covers totals, the step funnel by path, drop-off, time on step, recommended vs changed choices, chat outcomes and AI cost, photos, price at exit, attribution and errors.
- The same SQL, with a comment per question, is in `quote-studio/docs/analytics.sql`.
- Back up the volume. A nightly copy of `/data/quote_studio.db` is not set up yet.

## Rules
- Never commit `.env`, `data/` or any key. `.gitignore` and `.dockerignore` already exclude them.
- Work on the `quote-studio` branch. `main` and Publish are Aniket's call.
- The AI never prices. The pricing engine is the source of every number.
