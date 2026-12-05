# Publishing status: paused 2026-12-05, about 18:20 IST (founder's lid closed for 30 minutes)

## Done
- **GitHub:** the account kasifansari601-glitch has write access to niket512/layer-packaging-platform (checked with a dry-run push; nothing pushed).
- **Railway:** signed in as kasifansari601@gmail.com through the CLI at `~/.local/bin/railway`.
  - Project: "hospitable-harmony" (id 25c2bf70-…), environment production.
  - It has Aniket's service `layer-packaging-platform`, which builds the repo's `main`. Do not touch it.
- **Decisions:**
  - hosting on Railway;
  - code in a `quote-studio/` folder on branch `quote-studio`, never `main`;
  - first demo link: Kaveri (`/b/kaveri`);
  - Send asks for name and phone;
  - the landing page at `snaplogo.in/lp/studio/kaveri`, as an iframe.
- **Phase 1 backend** is done (304 tests). It covers env settings, the admin key, `/b/<slug>`, events, the funnel endpoint, AI caps, contacts and the frame-ancestors rule. The local server runs without an admin key.
- **Packaging** is in `quote-studio/`: Dockerfile (python:3.14-slim), `railway.json`, `.dockerignore`, `.gitignore`.
- **Worktree** `/Users/kasif.ansari/Desktop/snaplogo-supply-scraper/website-quote-studio` is on branch `quote-studio`, from origin/main 148154f. Not committed or pushed.
  - New file `src/routes/lp.studio.$maker.tsx` (the iframe to `VITE_STUDIO_ORIGIN`, default https://studio.snaplogo.in, which passes attribution through).
  - `src/routeTree.gen.ts` has the route registered by hand.
- **UI fix:** the change tags (`.chgtag`) float on the corner. Fresh setups are not marked.

## Update 2026-12-06
- The Review rebuild finished: 304 tests pass, checked on screen. Desktop Review is 308–336 px; phone is 392–618 px. Ready to package and push once the founder says continue.

## Running when paused (finished since)
- The Review rebuild agent (`REVIEW_DECISION.md`). It may have been interrupted by sleep. If so, resume it, or check `look.js` and `brand.css` and finish.

## Next
1. When the Review rebuild finishes: run the tests, take screenshots of every screen, and fix anything distorted.
2. Copy `quote-studio/` into the worktree. Exclude `.env`, `data/`, `certs/` and `__pycache__`.
3. Commit and push branch `quote-studio`.
4. With the founder's OK, create Railway service `quote-studio`: repo branch `quote-studio`, root dir `quote-studio`, a volume at `/data`.
   - Variables: `HOST=0.0.0.0`, `DATA_DIR=/data`, `ADMIN_KEY` (generated and given to the founder), `OPENAI_API_KEY` taken from `.env` without printing it.
   - Deploy, then a smoke test.
5. Set the Railway URL as `VITE_STUDIO_ORIGIN`, or as the default in the `/lp` route.
6. Phase 2: client tracker, contact form, picker hidden on `/b/`, postMessage.

## Update 2026-12-06: upload and Railway
- Pushed branch `quote-studio` to niket512/layer-packaging-platform (commit c964d12). Checked: no secrets, no database.
- Railway service `quote-studio` created in "hospitable-harmony" (id 7292aa98-…).
  - Variables set: HOST, DATA_DIR, ADMIN_KEY, OPENAI_API_KEY (secrets passed through stdin).
  - Volume `quote-studio-volume` mounted at /data, but in US East (iad), not Singapore.
- Blocked by Kasif's member role:
  - `railway up` returns 403;
  - deleting a volume is refused;
  - setting the source, root directory or region through `environment edit` returns "No changes to apply".
- Needs Aniket in the Railway dashboard, on the quote-studio service:
  1. Settings → Source: connect niket512/layer-packaging-platform, branch `quote-studio`, Root Directory `quote-studio`. Builds then use the Dockerfile through railway.json.
  2. Optional: region Singapore. Delete the empty `quote-studio-volume` first, then add it back at /data in Singapore.
  3. Networking: Generate Domain, so we get a *.up.railway.app URL.
  4. Or raise Kasif's role so the CLI can do all of this.
- Admin key is on this Mac only: `~/.snaplogo_quote_studio_admin_key` (chmod 600).
