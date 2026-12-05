# Publishing Quote Studio through the Lovable GitHub repo: research brief

## The founder's ask
> After this I would like everything published on the Lovable GitHub, such that all the instrumentation and the database that we created here will work as it is. We will need more instrumentation for sure, so let's research how we can do that, what instrumentation we need, and whether there is any gap in the database before uploading it to Lovable. We will need both UIs (the manufacturer's and the brand's) on separate paths, so the link can be shared with the respective parties. So basically we will have to create multiple brand-side UIs for multiple manufacturers, so that the brands can share the link with their clients as well, and a single manufacturer-side page should work, given all the instrumentation is in place.
>
> For now we want to test the demo manufacturers for the funnel and all. So now we should only focus on publishing the brand-side UI for one demo, and making sure all the instrumentation needed is there, so that we can analyse the funnel and drop-off from our demo run.

## What exists
- **Quote Studio**, at `/Users/kasif.ansari/Desktop/snaplogo-supply-scraper/quote-studio/`. README.md explains it.
  - **Backend:** a Python 3 standard-library HTTP server (`backend/server.py`) and SQLite (`backend/db.py`, the file `data/quote_studio.db`).
  - **Pricing engine:** `backend/pricing.py`, with dielines in `backend/dieline.py` and `backend/dielines/`.
  - **Modules:** `level_*.py`, `ask.py` (chat, rules plus OpenAI), `vision.py` (photos), `usecases.py` + `usecases.json`, `reasons.py`, `designs.json`, `catalog.py` (demo factories).
  - **Tests:** about 280 unittest tests.
  - **Front ends:** vanilla ES modules in `web/brand/` (the brand studio, at `/brand/`) and `web/maker/` (the factory workspace), plus shared `web/shared/` (box3d, boxart, dieline).
  - **OpenAI:** gpt-4.1-mini, with the key in `quote-studio/.env`. Never print it or copy it into any file.
- **The website (Lovable)**, at `/Users/kasif.ansari/Desktop/snaplogo-supply-scraper/website/`. It is a git clone of github.com/niket512/layer-packaging-platform, the snaplogo.in code.
  - The stack is React, Vite and TypeScript with a Supabase backend ("Lovable Cloud"): Postgres migrations, maybe edge functions.
  - It has its own `CLAUDE.md` and `docs/handoff/`. **Its rules:** never commit to main, never publish.
  - Lovable previews `main`; nothing is live until someone clicks Publish in Lovable.
  - Lovable AI credits are exhausted; publishing is free.
  - Google Ads and GTM are on the site. Workspace notes are in `/Users/kasif.ansari/Desktop/snaplogo-supply-scraper/CONTEXT.md`.
- **Git access:** the kasifansari601-glitch account can push branches to that repo (verified by a dry run). Nothing has been pushed.

## Rules for every agent
- Research and write only.
- Do NOT push, commit to the website repo, run migrations against a live database, or call paid APIs.
- Read-only commands only, for example `git log`, reading files, and `npm ls` if `node_modules` exists. Web research is fine.
- Write your findings to the file named in your task, in plain short sections and bullets, with exact file paths and facts.
- Mark guesses as guesses.
