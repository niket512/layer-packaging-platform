# R1: Website repo audit (layer-packaging-platform)

Audited **origin/main @ 148154f** (fetched 2026-12-05), not the local checkout. Local `main` is 47 commits behind. A snapshot of origin/main is at `scratchpad/publish/website_main/`. Unless stated otherwise, paths below are relative to the repo root.

## Stack (not a plain Vite SPA)
- The site uses **TanStack Start with SSR**, deployed as a **Cloudflare Worker** through nitro (preset `cloudflare-module`). `.lovable/project.json` gives the template as `tanstack_start_ts_current`. Lovable migrated the site off the SPA, and the record is in `.lovable/migrate-to-tanstack/`.
- Versions pinned in `package.json`:
  - vite 8.1.7
  - React ^19.2 (19.3.1 is installed locally)
  - @tanstack/react-start 1.168.61, react-router 1.170.42, router-plugin 1.168.43
  - Tailwind 4, shadcn, Bun with `bunfig.toml` (24h release-age guard)
  - Vitest, Playwright
  - `ai` ^7 with `@ai-sdk/openai`
- `vite.config.ts` only calls `@lovable.dev/vite-tanstack-config` 2.28.0, which already bundles every plugin. Its header warns that adding plugins duplicates them, and that `ssr.external` and compression must not be set.
- **Routing is file-based** in `src/routes/`, and `src/routeTree.gen.ts` is generated from it. Dots in a filename are path segments: `lp.box-makers.tsx` serves `/lp/box-makers`.
  - **Where Quote Studio routes would go:** `src/routes/studio.$maker.tsx` for `/studio/:maker` and `src/routes/maker.tsx` for `/maker`. Neither path exists today.
  - Each route uses `createFileRoute("/x")({ head, component })`. A route's CSS is scoped with `?url` imports, as `lp.box-makers.tsx` does.
- **Server code:**
  - Server routes live in `src/routes/api/*`, for example `src/routes/api/directory-search.ts`, which has a POST handler.
  - Server functions are `createServerFn` in `src/lib/*.functions.ts`.
  - Both run in the Worker and read secrets with `process.env[...]`.
  - `src/start.ts` sets up CSRF protection for server functions and the Supabase auth middleware.
- SEO metadata is central: `seoHead()` in `src/lib/seo-metadata.ts`, plus `public/sitemap.xml`.

## Supabase / Lovable Cloud
- Project ref: `hzuyphifvqlvthkglwpn`.
  - On origin/main, `.env` now points `VITE_SUPABASE_URL` at a `*.lovable.cloud` proxy URL. The local `.env` still uses `supabase.co`.
  - Only publishable keys are in the repo.
- Client files:
  - `src/integrations/supabase/client.ts`, the browser client, which reads `VITE_SUPABASE_*`.
  - `client.server.ts`, which uses the service role from `SUPABASE_SERVICE_ROLE_KEY` and bypasses RLS.
  - `auth-middleware.ts`.
  - `types.ts`, which Lovable regenerates.
- **Migrations are in two folders:**
  - `supabase/migrations/`: 7 older Lovable files, the last dated 20261002.
  - `drizzle/migrations/`: 0000–0013, with `drizzle.config.ts` reading `LOVABLE_DB_MIGRATION_URL`.
  - The latest is **0013_box_makers_tracking.sql**. It is byte-identical to 0012.
- **Migrations pushed from GitHub are not applied automatically (strong evidence):**
  - Aniket pushed 0012 in PR #15 on Dec 2.
  - On Dec 5 the Lovable bot (co-author niket512) committed the same SQL again as 0013, titled "Apply box makers tracking migration", and regenerated `types.ts`.
  - So applying a migration needs an action inside Lovable. Guess: a chat prompt, which costs credits.
- **Tables (16), all with RLS:** access_requests, catalogue_uploads, market_products, po_updates, profiles, purchase_orders, **quotes**, requirement_submissions, rfq_invites, **rfqs**, shortlist_items, sourcing_chats, stores, **suppliers**, user_roles, visitor_behaviour.
  - Lead and funnel tables: `requirement_submissions` (anon INSERT, admin SELECT), `sourcing_chats` and `visitor_behaviour`. The last two are written only through SECURITY DEFINER RPCs with write tokens: `save_visitor_behaviour`, `save_lp_behaviour`, `save_sourcing_chat` and `save_visitor_attribution`.
  - Admins read through `is_admin()` and `user_roles`.
- **Edge functions: there are none.** `supabase/functions/` does not exist.
  - All four former edge functions were moved to TanStack server code: directory-search, extract-catalogue, procure-ai and reddit-capi (`.lovable/migrate-to-tanstack/edge-function-classification.json`).
  - `supabase/config.toml` still lists `[functions.directory-search]`, a leftover.

## Analytics and instrumentation
- There is **no GTM container and no GA4**. The only Google tag is the **Google Ads gtag `AW-18547475916`**, set up in `src/routes/__root.tsx` and loaded when the browser is idle.
  - The Ads conversion counts views of `/sourcing/thank-you` (`src/pages/SourcingThankYou.tsx`). It fires once per pending lead id, through `consumeConversion` in `src/lib/sourcing-conversion.ts`.
  - The LP conversion is `gtag('event','conversion',{send_to: VITE_LP_GOOGLE_ADS_SEND_TO})` in `src/components/lp/LpThanksPage.tsx`, guarded by `canFireLpConversion`.
- Reddit:
  - The Pixel is in `__root.tsx`.
  - The CAPI server function is `src/lib/reddit-capi.functions.ts`, using the custom secret `REDDIT_CAPI_TOKEN`.
- dataLayer pushes:
  - `sourcing_lead_submitted` and `sourcing_funnel_step` (`src/lib/visitor-tracking.ts`).
  - These are not wired to any GTM.
- First-party funnel tracking goes to `visitor_behaviour` rows:
  - `src/lib/visitor-tracking.ts` covers a fixed list of paths (`trackedPath`).
  - `src/lib/lp-tracking.ts` writes `landing_version` a or b.
  - `src/lib/bm-tracking.ts` writes `bm`.
  - The `save_lp_behaviour` RPC accepts only versions `a`, `b` and `bm`, plus an allowlist of 18 event names (page_view, cta_click, box_selected, field_*, submit_*, whatsapp_click, heartbeat, page_error and so on).
  - Admin reports: `src/lib/lp-report.ts`, `src/lib/bm-report.ts`, and `/admin/chats` (`src/pages/AdminChats.tsx`).
  - **This is the closest template for Quote Studio funnel events.**
- `.lovable/events.json` declares Lovable product-analytics events: design_used, sourcing_request_submitted and whatsapp_group_opened.

## Static files in public/
- Vite copies `public/` to the client build, and Cloudflare serves those files from the root path ahead of the Worker. The repo already has 564 images in `public/catalogue/`.
- Vanilla JS, CSS and assets placed under `public/studio/...` would be served at `/studio/...`.
- Guess: `public/studio/index.html` would be served at `/studio/index.html`, and probably at `/studio/` too, because Cloudflare's default HTML handling usually resolves directory index pages. This is unverified, and a TanStack route on the same path would conflict.
- A static page **would not get the root head**, so no gtag or Reddit Pixel, no `seoHead`, and no visitor tracking. It would also have no server API unless it calls a new `src/routes/api/*` route.

## Lovable build and deploy
- Lovable syncs one branch, the default `main`, in both directions. Lovable's docs say it pulls a push when GitHub's webhook arrives.
  - The preview builds from `main`.
  - The live site (snaplogo.in, app., manufacturers.) changes only on Publish → Update.
  - The branch picker can switch which branch Lovable syncs. Switching changes what Lovable edits.
- Secrets:
  - Custom secrets do work: `REDDIT_CAPI_TOKEN` proves it. They are managed under More → Secrets.
  - Docs do not say whether a secret can be added there without a chat message. Guess: the UI allows it.
  - An `OPENAI_API_KEY` read in a server route would bypass the Lovable AI gateway. Existing AI code (`directory-search`, `procureAi`) uses `LOVABLE_API_KEY` against `ai.gateway.lovable.dev`, which consumes the **AI grant or credits**.
- **Credit risk:** Lovable docs say the backend (database, auth, storage, functions) runs on the monthly **Cloud grant (20 credits)** and then general credits, and that **the backend pauses** once both are gone. Daily build credits cannot pay for it. Pages still serve.
  - "AI credits exhausted" is therefore not the same as "the backend is safe". Check More → Cloud → Overview.
  - Worker compute for server routes may count as Cloud compute. This is unconfirmed.

## Branches on origin
- `main` @ 148154f, Dec 5. Its recent work:
  - Aniket's `/lp/box-makers` PRs #1–#15 (Bengaluru maker directory, `bm` tracking, Box makers admin tab), Dec 2.
  - Lovable's `/lp/a`, `/lp/b` and `/lp/thanks`, Nov 29–30.
- `claude/blissful-keller-swnquf` @ 46de2e4: stale. All of its content is already on main; it differs only by Lovable's 0013 commits.
- **`lp-versions` exists only locally and has not been pushed.** It holds 2 commits on the old base dfb0692 (fc4fb0a, 8fa45fd), which add `/lp/a`, `/lp/b`, `/lp/b/form` and `/lp/thanks`, plus CLAUDE.md and docs/handoff.
  - It is **superseded and conflicting**. A dry-run merge (`git merge-tree`) conflicts in `lp-head.ts`, `routeTree.gen.ts`, `lp.a.tsx` and `lp.thanks.tsx`.
  - **CLAUDE.md and docs/handoff are not on origin/main.** They exist only on that branch and in the working tree.

## Conflicts and risks for Quote Studio
- **Name clashes:**
  - The existing `public.quotes`, `rfqs` and `suppliers` tables (procurement at `/dashboard/procure`) collide with Quote Studio's SQLite tables `quotes`, `makers`, `briefs`, `messages` and `asks`.
  - Use prefixed names such as `qs_quotes`, or a separate schema.
- **The backend has to move off Python.** The Python server, SQLite and the OpenAI calls cannot run in the Worker, so:
  - `pricing.py`, the dieline code and `ask.py` need porting to TypeScript server routes, or must run in the browser.
  - The database needs Postgres tables with RLS and RPCs, created by a migration that **Lovable has to apply** (CLAUDE.md rule 3 says ask first).
- **Funnel tracking needs a migration too.** Reusing `save_lp_behaviour` requires a migration to add a new `landing_version` (for example `qs`) and possibly new event names, because both allowlists are hard-coded.
- **House rules:**
  - Never commit to `main`, never publish, and never submit real forms.
  - The website CLAUDE.md requires new work in new files under `src/routes`, `src/components/lp` or `src/lib`, with no edits to shared components or global styles.
  - The `AGENTS.md` architecture rules say landing pages live only under `/lp/*`. `/studio/*` would be a new top-level path, which is a deviation to agree on with Aniket.
- Build gates: `bun run build`, lint, tests and a Playwright check at 390px. A broken `main` blocks Lovable preview and publish.
- A teammate (Aniket, through Claude and Lovable) is actively pushing PRs to main. Pull before branching.
