# R4: Instrumentation for the brand studio demo run

## What is logged today
- **`asks` table** (`quote-studio/backend/db.py`): every chat or photo ask, with brief, maker, level, text, outcome (applied / suggested / unmet / found_but_missed / photo_unread), engine and model. The local DB holds 113 asks and 286 briefs.
  - Latency and cost are not columns. `vision.py` computes `ms`, tokens and `inr`, but they sit only inside the `result` JSON.
  - Text asks that go to the LLM keep no timing or tokens. `llm.LAST` holds the usage, but `ask.py` never stores it.
- **`briefs.data.fields[k]`**: holds `{value, source, at}`. The source is one of user, chat, rules, image, photo, preset or suggested.
  - This is only the final state. Each change overwrites the last, so the sequence of choices and the "recommended, then changed" history are lost.
- **`briefs.session`**: a new random string on every page load (`newBrief()` in `web/brand/brand.js`).
  - There is no persistent anonymous id and no UTM, referrer or landing path.
  - Every reload creates a new brief.
- **What is not logged at all:** step views, time on step, tab views (3D, Dieline, Spec, Quotes), price shown, errors and exit.
- **Gap at Send:** the brand flow has no contact field (only artwork, sample, date and pincode in `look.js`). "Quote sent with contact captured" cannot be measured until a phone or email field exists.
- **Website** (`website/`):
  - Only the Google Ads gtag (`AW-18547475916`) is loaded, in `src/routes/__root.tsx`. The code has no GA4 property and no GTM container (CONTEXT.md mentions GTM; I did not verify whether it is set up outside the code).
  - The site has its own first-party tracking into Supabase: `src/lib/visitor-tracking.ts` calls the RPCs `save_visitor_behaviour` and `save_visitor_attribution` (`drizzle/migrations/0003`, `0005`, `0008`), which are SECURITY DEFINER, insert-only for anon and readable by admins.
  - First-touch attribution is stored in localStorage under `snaplogo.attribution`: gclid, utm_*, keyword, landing, referrer.
  - A `dataLayer` event `sourcing_lead_submitted` exists.
  - **Reuse this pattern.**

## 1. Event list
**Envelope on every event:**
- `event_id` (uuid, used for dedupe), `anon_id`, `session_id`, `brief_id`, `maker_id`
- `path` (box or product), `step` (L1, L2, L3, L4, P or review), `seq`, `client_ts`, `server_ts`, `device`
- `internal`: set by `?qa=1`, which is sticky in localStorage, so team testing can be excluded.

**Session**
- `session_start` (first load): utm_source, utm_medium, utm_campaign, utm_content, utm_term; gclid; referrer; landing_path; `maker` param; `via` (a new param saying who shared the link, for brand-to-client sharing); `brief` (reopened brief); `d` (design deep link); returning (bool); viewport.

**Steps**
- `step_view` (a section opens or is scrolled to; `go()` and `S.reached`): step, index, via (next_button / stepper / chat_jump / review_value / deeplink).
- `step_complete` (a `secFoot` button, i.e. `confirmAndGo` / `confirmDesignAndGo`): step, button (next / continue / looks_right), keys_accepted (recommended values confirmed), keys_changed, ms_on_step.
- `path_switch`: to (product or box), trigger (text / photo / "Pick a box type instead" / undo).

**Choices and chat**
- `choice` (every `ctx.set`, family, preset or design pick, product POST, filter): field, value, prev_value, prev_source, source (tap / chat / photo / recommended_accepted / filter), price_before, price_after.
- `ask` (logged on the server in `ask.py` / `vision.py`, or as new columns in `asks`): outcome, engine, model, ms, tokens_in, tokens_out, inr, unmet_tag, n_suggestions.
- `ask_suggestion_tap`.
- `ask_undo` (log it in `h_undo`).

**Photos and price**
- `photo_upload`: kind_read (product / box / listing / logo / nothing), ok, why (no_key / timeout / junk), ms, inr.
- `logo_upload`.
- `price_shown` (in `renderEstimate`, only when the value changes): kind (range or single), low, high, unit, total, qty, can_make, picks_left.
- `cant_make`: reasons.

**Views**
- `view`: tab (preview / dieline / spec / quotes), art_open, design_drawer, breakdown_open, back_to_review.
- `factory_switch`: from, to.

**Errors and exit**
- `error`: endpoint, status, message (first 120 characters); also `window.onerror`.
- `idle`: after 60 s with no input; the next input sends `active`.
- `page_hidden`: last_step, max_step_index, ms_on_step, active_ms.

**Send**
- `send_click` (client).
- `quote_sent` (server, in `h_brief_submit`): unit, total, qty, die_plates, days, quote status, unmet_count, brief_version (a resend), contact_captured.

## 2. Where to record
- **Primary: our own events table, written by the server.**
  - Now: a SQLite `events` table plus `POST /api/events`. On Lovable: a Supabase table `studio_events` written through a SECURITY DEFINER RPC, copying `save_visitor_behaviour`.
  - Why:
    - Ad blockers don't drop first-party calls. PostHog says a proxy alone recovers 10–30% of events ([posthog.com/docs/advanced/proxy](https://posthog.com/docs/advanced/proxy)).
    - The table joins with SQL to briefs, asks and quotes.
    - We own the raw data, with no retention cliff.
  - Cost: about 100 events a session, so 1,000 demo sessions is about 100k rows. That is negligible (guess: well within the Supabase free tier).
- **Secondary: PostHog Cloud**, mainly for session replay and quick funnels.
  - Free tier: 1M events and 5,000 recordings a month, 1 year retention, 1 project, US or EU hosting ([posthog.com/pricing](https://posthog.com/pricing)).
  - Replay is the most valuable thing on a small demo sample: we can watch where people hesitate.
  - Use the free managed reverse proxy (same docs page).
- **GA4 or GTM: not used for analysis.**
  - Limits: 25 parameters per event, 100-character values, 50 event-scoped custom dimensions ([support.google.com/analytics/answer/9267744](https://support.google.com/analytics/answer/9267744), [answer/10075209](https://support.google.com/analytics/answer/10075209)). Explorations and funnels keep only 2 or 14 months of data ([answer/7667196](https://support.google.com/analytics/answer/7667196)).
  - Only push `dataLayer {event:'studio_quote_sent'}` as a Google Ads conversion if the demo gets ad traffic. That is the user's decision (CONTEXT.md).
- **Privacy:**
  - No PII in events. Chat text and photos stay in `asks` and never go to PostHog.
  - In PostHog, set `maskAllInputs` and mask the chat bar.
  - Don't store raw IPs.
  - The DPDP Rules' notice and consent duties apply from about May 2027 ([Bar & Bench](https://www.barandbench.com/view-point/meity-notifies-final-digital-personal-data-protection-rules-2025)). Add a one-line notice now anyway.

## 3. Questions the demo must answer, and the SQL
Schema: `events(event_id unique, anon_id, session_id, brief_id, maker_id, name, step, path, props json, ts, internal)`. Queries are written for SQLite; on Postgres use `props->>'x'`.

**Q1. Funnel by path:** how many sessions reach each step?
```sql
select path, step, count(distinct session_id) n from events
where name='step_view' and internal=0 group by path, step order by path, n desc;
```

**Q2. Drop-off:** where do sessions that never sent stop?
```sql
select step, count(*) from (select session_id, step, max(ts) from events e
 where internal=0 and session_id not in (select session_id from events where name='quote_sent')
 group by session_id) group by step;
```

**Q3. Median time on step:** take `props.ms_on_step` from `step_complete` and `page_hidden`, compute percentiles in Python, or use `percentile_cont` in Postgres.

**Q4. Recommended accepted vs changed, per field:**
```sql
select json_extract(props,'$.field') f, json_extract(props,'$.prev_source') prev,
 json_extract(props,'$.source') src, count(*) from events where name='choice' group by 1,2,3;
```

**Q5. Chat:** asks per session, outcome mix, top unmet tags, ₹ AI cost per session and per sent quote. Group `ask` events by outcome and engine; sum `inr`.

**Q6. Photo success:** count of `photo_upload` by `kind_read` and `ok`.

**Q7. Price at exit:** take the last `price_shown` before `page_hidden` for non-senders (was it a range or a single price, and what value?), and compare with senders.

**Q8. Attribution:** send rate by utm_campaign, `via` and maker link.
```sql
select json_extract(s.props,'$.utm_campaign') c, count(distinct s.session_id) sessions,
 count(distinct q.session_id) sent from events s left join events q
 on q.session_id=s.session_id and q.name='quote_sent' where s.name='session_start' group by c;
```

**Q9. Errors:** sessions with an error, and how many of them dropped within 60 s.

**Q10. Path conversion:** product path vs box path, and whether `path_switch` helps or hurts.

## 4. Client snippet and endpoint
- **`web/shared/track.js`:** `track(name, props)` pushes `{event_id: crypto.randomUUID(), seq, client_ts, step, path}` onto a queue.
- **Ids:**
  - `anon_id` lives in localStorage `snaplogo.anon`.
  - `session_id` lives in sessionStorage and rolls after 30 minutes idle, the same rule as the website.
  - Wrap every storage read and write in try/catch and fall back to memory.
- **Flushing:**
  - Every 5 s, or at 20 events, send with `fetch(..., {keepalive: true})`.
  - On `visibilitychange` to hidden (MDN prefers this over `pagehide`), send with `navigator.sendBeacon('/api/events', Blob)`. The payload must stay under 64 KiB ([MDN](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)), so split it into chunks.
  - Same origin, so no CORS preflight.
  - No sampling.
- **API headers:** `api.js` adds `X-Anon-Id` and `X-Session-Id` to every API call. The server stamps those ids on its own events (`ask`, `photo_upload`, `quote_sent`) and on `briefs.session`, replacing the random string.
- **Attribution:** read `snaplogo.attribution` when the studio runs on the snaplogo.in origin; otherwise parse the URL the same way `attribution.ts` does.
- **Endpoint:**
  - Request: `POST /api/events {anon_id, session_id, events:[{event_id, name, ts, brief_id, step, path, props}]}`.
  - Validation: names from an allowlist; at most 100 events; props at most 2 KB each.
  - Insert with `insert or ignore` on `event_id`, so retries are safe.
  - Return 204.
  - On Supabase: an RPC `save_studio_events(_events jsonb)` with an anon grant for EXECUTE only, and admin-read RLS.

## 5. Launch vs later
**Launch (before the demo):**
- The events table and endpoint.
- Persistent anon and session ids, and attribution.
- step_view, step_complete, choice (with source), price_shown, page_hidden, error.
- `ask` with ms and ₹ (new columns), `photo_upload`.
- `quote_sent` plus a contact field.
- The `internal` flag.
- PostHog replay with masking.
- The Q1–Q10 queries as one notebook or a console page.

**Later:**
- Maker-side events.
- Per-maker brand links and attribution for links brands share with their clients.
- Dashboards.
- A Google Ads conversion on Send.
- A/B tests.
- A retention or revisit view.
