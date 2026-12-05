# R3: Quote Studio database audit and gaps

## 1. Current schema in plain words
`quote-studio/backend/db.py`, SQLite file `quote-studio/data/quote_studio.db` (1.3 MB). Every module goes through `db.py` (`H.db` in the `level_*`, `ask`, `vision` and `maker_api` modules), so there is one access layer to swap.
- **makers** (8 rows, all demo, marked by `_demo_version` inside the JSON): id like `MK-KAVERI`, `data` JSON (profile, capability, materials, printing, finishing, commercial, board_rates, calibration, files, dies), `active`, `created`/`updated`. There is no slug, owner or login.
- **briefs** (286: 278 draft, 8 submitted): id `BR-XXXXXX`, `session`, `status` (draft or submitted only), `data` JSON (fields, assets.logo/images, maker_id, pending_slot, submitted_spec, unmet, usecase, version…). `session` is a new random string per brief (`web/brand/brand.js` `newBrief()`), so it is not a visitor id.
- **messages** (536): the chat turns, `data` JSON (text, options, findings, `llm` flag, error).
- **quotes** (1): `brief_id`, `maker_id`, `status` (estimate, needs_review, confirmed, adjusted, declined, superseded), `data` JSON (price breaks, brief_snapshot, responded_at, superseded_at). Each status change overwrites the last one, so there is no history.
- **asks** (113): the "Describe it" gap log. It is the only flat, analytics-friendly table (level, focus, engine rules/llm, model, outcome, unmet_kind, status).
- Indexes exist only on brief_id and maker_id. There are no foreign keys, and times are int epoch seconds.
- **Files** are on local disk in `data/uploads/` (776 KB), named `<brief>-IMG|ASK-xxxx.png` and served without auth at `/uploads/<name>`.
- **Funnel signal today:** 247 of 286 briefs have one message or fewer, because a draft is created on page load. The level reached (L1, L2…) lives only in the browser (`S.reached`).

## 2. Gaps
**Needed for the demo launch**
- **Persistence.** The database is a file plus an uploads folder. A serverless or ephemeral host would wipe both, so the demo needs one instance with a persistent disk. Lovable cannot run Python (guess: the backend gets hosted separately).
- **Visitor identity.** The brand page needs a persistent anonymous id in localStorage (`visitor_id`), sent with every request and stored on each brief.
- **Attribution.** Nothing is captured today. Store first-touch UTMs, gclid, referrer, landing URL and device, using the same keys as `website/src/lib/attribution.ts` so the two datasets join. Also record which link and maker it was (`?maker=` today).
- **Events table.** Needed for funnel and drop-off: page_open, level_viewed L1–Lx, field_set, design_chosen, ask_sent, chat_sent, quote_requested, quote_shown, contact_submitted, heartbeat/page_hidden. Every event carries brief_id, visitor_id, maker_id and a timestamp.
- **Brief lifecycle columns.** Add `first_interaction_at`, `max_level`, `submitted_at`, `contact_at` and `last_seen_at`. "Abandoned" is then computed (no activity for 30 minutes and not submitted), not stored.
- **Contact capture** at "send quote": name, phone, email, company, plus a consent flag. No table holds this today.
- **Demo flags.** Add `is_demo` on makers and `internal` on briefs and visitors, so our own testing (all 286 current briefs) stays out of the funnel. Use `?internal=1` or a cookie, as the website's `visitor_behaviour.internal` does.
- **Lock down the public surface.** Today `PUT /api/makers/<id>`, `/api/console`, `/api/asks`, `/maker/` and full rate cards (`GET /api/makers/<id>`) are open to anyone, with no auth. The demo should expose only the brand routes, and gate maker, console and admin behind a shared secret or basic auth.
- **Rate limiting.** OpenAI calls (`llm.py`, gpt-4.1-mini) can be triggered from `/chat` and `/ask`. Cap per visitor and IP (for example 30 LLM calls a day) and set a global daily budget, using a counter table or in-memory store. The body limit is 25 MB (`MAX_BODY`); cap images at about 5 MB.
- **ID collisions.** `new_id` gives 6 hex characters (16.7M ids), and `brief_put`/`quote_put` upsert. A colliding id silently overwrites an existing brief, and the ids double as bearer links (`?brief=`). Switch to UUIDs or 12+ random characters, and insert-only on create.
- **Backups.** Run a nightly `sqlite3 .backup` and copy uploads off the box.

**Later (multi-manufacturer)**
- Maker `slug` (unique) for `/b/<slug>` brand links and `/m/<slug>` maker pages. Add `share_links` (code, maker, channel, created_by) so each shared link is attributable.
- Maker auth: Supabase auth users linked to a maker through `maker_members` (the `manufacturer` role already exists in `app_role`). Per-maker RLS on quotes, briefs and asks.
- `quote_events` for status history (who, from, to, price, note, at), instead of overwriting.
- Files in Supabase Storage buckets (`qs-brief-uploads` private with signed URLs, `qs-maker-files`), using the `<owner>/<file>` folder-RLS pattern already used for `catalogue-pdfs`.
- Retention and PII: purge drafts with no contact after 90 days, uploads after 180, and keep contacts in their own table so they can be deleted.
- Concurrency: brief JSON is read-modify-write with no version check (`h_brief_chat` merges by diffing). Add a `revision` column with compare-and-set, the same pattern as the website's `save_sourcing_chat`.
- Versioned migrations: `db.py` has only `create table if not exists`, with no version table.

## 3. Target schema (Postgres sketch)
Website conventions (`website/drizzle/migrations/0000–0010`, the newer flow, and `website/supabase/migrations`):
- uuid `gen_random_uuid()` keys, `timestamptz default now()`, the `update_updated_at_column()` trigger.
- RLS on every table, with no direct anon grants.
- Anon writes go through `SECURITY DEFINER` RPCs that check `(id, write_token, revision)`; admin reads go through `is_admin()`.

Prefix the new tables with `qs_`, because `public.quotes` already exists for RFQs.

```sql
create table qs_makers (id uuid pk default gen_random_uuid(), legacy_id text unique, slug text unique not null,
  name text not null, data jsonb not null, active bool default true, is_demo bool default false,
  created_at timestamptz default now(), updated_at timestamptz default now());
create table qs_maker_members (maker_id uuid references qs_makers, user_id uuid, role text, primary key(maker_id,user_id)); -- later
create table qs_share_links (code text pk, maker_id uuid references qs_makers, channel text, label text, created_at timestamptz default now());
create table qs_visitors (id uuid pk, write_token_hash text not null, first_link text references qs_share_links,
  attribution jsonb, device text, internal bool default false, created_at timestamptz default now(), last_seen_at timestamptz);
create table qs_briefs (id uuid pk default gen_random_uuid(), legacy_id text unique, visitor_id uuid references qs_visitors,
  maker_id uuid references qs_makers, link_code text, status text check (status in ('draft','submitted')),
  data jsonb not null, revision bigint default 0, max_level text, internal bool default false,
  first_interaction_at timestamptz, submitted_at timestamptz, contact_at timestamptz, last_seen_at timestamptz,
  created_at timestamptz default now(), updated_at timestamptz default now());
create table qs_contacts (id uuid pk default gen_random_uuid(), brief_id uuid references qs_briefs on delete cascade,
  name text, phone text, email text, company text, consent bool, created_at timestamptz default now());
create table qs_messages (id bigserial pk, brief_id uuid references qs_briefs on delete cascade, role text, data jsonb, created_at timestamptz default now());
create table qs_quotes (id uuid pk default gen_random_uuid(), brief_id uuid references qs_briefs, maker_id uuid references qs_makers,
  status text, brief_version int, data jsonb, created_at timestamptz default now(), updated_at timestamptz default now());
create table qs_quote_events (id bigserial pk, quote_id uuid references qs_quotes, from_status text, to_status text,
  actor text, note text, at timestamptz default now());                                   -- later
create table qs_asks (... same columns as today, ids uuid, images text[] of storage paths ...);
create table qs_events (id bigserial pk, at timestamptz default now(), visitor_id uuid, brief_id uuid, maker_id uuid,
  link_code text, name text not null, level text, props jsonb check (octet_length(props::text) < 2000), internal bool default false);
create index on qs_events (name, at); create index on qs_events (brief_id); create index on qs_briefs (maker_id, created_at);
create table qs_llm_usage (day date, visitor_id uuid, calls int, tokens int, primary key(day, visitor_id));
```

**RLS notes**
- All `qs_*` tables have RLS on and no anon grants. Brand writes come only from the backend, using the service role (which bypasses RLS) or `log_qs_event`/`save_qs_brief` RPCs with allow-listed event names.
- Admin: `select using (is_admin())`.
- Later, maker members: `using (maker_id in (select maker_id from qs_maker_members where user_id = auth.uid()))` on qs_quotes, qs_briefs, qs_asks and qs_events, and no access to qs_contacts until the brand sends the brief to that maker.

## 4. Migration path
- **Demo (now):** keep SQLite. Add the columns and tables above in SQLite form (`events`, `visitors`, `contacts`, brief timestamps, `is_demo`/`internal`, UUID ids) with a `schema_version` table and `alter table` steps in `db.init()`. Run it on one host with a persistent volume, plus a nightly backup. Start the demo database empty: `seed()` recreates the demo makers, and none of the 286 test briefs carry over.
- **Multi-maker:** move `db.py` behind a small adapter (psycopg, `?`→`%s`, jsonb, timestamptz). Its SQL is simple and nothing else touches SQLite directly. Write the DDL as a new migration (`website/drizzle/migrations/0011_quote_studio.sql`).
- **Data and files:** a one-off script copies SQLite to Postgres (epoch to timestamptz, text JSON to jsonb, keeping old ids in `legacy_id`) and uploads to Storage, rewriting `/uploads/` URLs.
- **Guess:** Lovable Cloud may not hand out a direct Postgres connection string for an external Python host. If it does not, either the backend calls Supabase RPCs over HTTPS, or Quote Studio uses its own Postgres.
