-- Quote Studio funnel analytics (SQLite). GET /api/admin/funnel runs exactly these queries: backend/analytics.py
-- splits this file on the "-- name:" lines, so edit here and the endpoint follows.
--
-- Parameters (named):
--   :since, :until   epoch seconds, the window (events by ts, briefs by created, asks by created)
--   :internal        1 includes our own testing (internal = 1 rows), 0 leaves it out
-- Tables: events(id, visitor_id, session_id, brief_id, name, step, path, props JSON, ts, source, internal),
--         visitors, briefs (+ visitor_id, session_id, maker_slug, step_reached, sent_at, internal, first_action_at),
--         asks (+ latency_ms, cost_inr), contacts, quotes.
-- Bots (visitors.ua_class = 'bot') are left out of the visitor counts.
-- Client events (step_view, choice, price_shown, page_hidden ...) arrive with the Phase 2 tracker; until then the
-- server-side questions (totals, steps_reached, chat, photos, links, errors) already have data.
-- Run by hand: sqlite3 data/quote_studio.db, then e.g.  .param set :since 0  .param set :until 9999999999
--   .param set :internal 0  and paste one query.

-- name: totals
-- The headline numbers for the window: who came, how many briefs had a real action, how many were sent,
-- contacts captured, asks and what the AI cost.
select
  (select count(*) from visitors v where v.first_seen between :since and :until
      and (v.internal = 0 or :internal = 1) and coalesce(v.ua_class, '') != 'bot')                 as visitors,
  (select count(distinct session_id) from events e where e.ts between :since and :until
      and e.session_id is not null and coalesce(e.path, '') != 'find' and (e.internal = 0 or :internal = 1))  as sessions,
  (select count(*) from events e where e.ts between :since and :until
      and coalesce(e.path, '') != 'find' and (e.internal = 0 or :internal = 1))                    as events,
  (select count(*) from briefs b where b.created between :since and :until
      and (b.internal = 0 or :internal = 1))                                                       as briefs,
  (select count(*) from briefs b where b.created between :since and :until
      and (b.internal = 0 or :internal = 1) and b.first_action_at is not null)                    as briefs_active,
  (select count(*) from briefs b where b.sent_at between :since and :until
      and (b.internal = 0 or :internal = 1))                                                       as briefs_sent,
  (select count(*) from contacts k join briefs b on b.id = k.brief_id where k.created between :since and :until
      and (b.internal = 0 or :internal = 1))                                                       as contacts,
  (select count(*) from asks a join briefs b on b.id = a.brief_id where a.created between :since and :until
      and (b.internal = 0 or :internal = 1))                                                       as asks,
  (select round(coalesce(sum(a.cost_inr), 0), 2) from asks a join briefs b on b.id = a.brief_id
      where a.created between :since and :until and (b.internal = 0 or :internal = 1))            as ai_cost_inr,
  (select count(*) from events e where e.name = 'ai_capped' and e.ts between :since and :until
      and (e.internal = 0 or :internal = 1))                                                       as ai_capped,
  (select count(*) from events e where e.name = 'link_open' and e.ts between :since and :until
      and (e.internal = 0 or :internal = 1) and coalesce(json_extract(e.props, '$.ua_class'), '') != 'bot')
                                                                                                   as link_opens;

-- name: q1_funnel
-- Q1. Funnel by path: how many sessions reach each step (client step_view events).
select coalesce(path, 'box') as path, step, count(distinct session_id) as sessions
from events
where name = 'step_view' and ts between :since and :until and (internal = 0 or :internal = 1)
group by 1, 2
order by 1, sessions desc;

-- name: steps_reached
-- Q1 (server side, works before the tracker): furthest step each brief with a real action reached, plus sent.
select coalesce(step_reached, 'none') as step, count(*) as briefs, sum(sent_at is not null) as sent
from briefs
where created between :since and :until and (internal = 0 or :internal = 1) and first_action_at is not null
group by 1
order by briefs desc;

-- name: q2_drop_off
-- Q2. Drop-off: for sessions that never sent a quote, the last step they viewed.
with last as (
  select session_id, step,
         row_number() over (partition by session_id order by ts desc) as rn
  from events
  where name = 'step_view' and ts between :since and :until and (internal = 0 or :internal = 1)
    and session_id is not null
)
select step, count(*) as sessions
from last
where rn = 1 and session_id not in (select session_id from events where name = 'quote_sent'
                                    and session_id is not null)
group by step
order by sessions desc;

-- name: q3_time_on_step
-- Q3. Time on step: raw ms_on_step from step_complete and page_hidden; the endpoint turns these into the
-- median and 75th percentile per step (SQLite has no percentile function).
select step, cast(json_extract(props, '$.ms_on_step') as integer) as ms
from events
where name in ('step_complete', 'page_hidden') and ts between :since and :until
  and (internal = 0 or :internal = 1) and json_extract(props, '$.ms_on_step') is not null and step is not null;

-- name: q4_choices
-- Q4. Recommended accepted vs changed, per field: each choice with what the value was before (prev_source:
-- suggested/preset = our pick) and how the brand set it (tap, chat, photo, recommended_accepted ...).
select json_extract(props, '$.field') as field, json_extract(props, '$.prev_source') as prev_source,
       json_extract(props, '$.source') as source, count(*) as n
from events
where name = 'choice' and ts between :since and :until and (internal = 0 or :internal = 1)
group by 1, 2, 3
order by field, n desc;

-- name: q5_chat_outcomes
-- Q5a. Chat: the outcome mix by engine (rules or AI), with the average wait and the AI cost.
select a.outcome, a.engine, count(*) as n, round(avg(a.latency_ms)) as avg_ms,
       round(coalesce(sum(a.cost_inr), 0), 2) as cost_inr
from asks a join briefs b on b.id = a.brief_id
where a.created between :since and :until and (b.internal = 0 or :internal = 1)
group by 1, 2
order by n desc;

-- name: q5_top_unmet
-- Q5b. Chat: the things brands asked for that we could not show (the catalogue gap list).
select coalesce(a.tag, 'untagged') as tag, a.unmet_kind, count(*) as n
from asks a join briefs b on b.id = a.brief_id
where a.created between :since and :until and (b.internal = 0 or :internal = 1) and a.unmet_kind is not null
group by 1, 2
order by n desc
limit 20;

-- name: q5_chat_per_session
-- Q5c. Chat per brief: briefs that asked, asks per asking brief, AI rupees per asking brief and per sent brief.
select count(distinct a.brief_id) as briefs_with_ask, count(*) as asks,
       round(count(*) * 1.0 / max(count(distinct a.brief_id), 1), 2) as asks_per_brief,
       round(coalesce(sum(a.cost_inr), 0) / max(count(distinct a.brief_id), 1), 3) as inr_per_brief,
       round(coalesce(sum(a.cost_inr), 0) / max((select count(*) from briefs s where s.sent_at between :since and :until
                                                  and (s.internal = 0 or :internal = 1)), 1), 3) as inr_per_sent
from asks a join briefs b on b.id = a.brief_id
where a.created between :since and :until and (b.internal = 0 or :internal = 1);

-- name: q6_photos
-- Q6. Photo success: what the photo read found (server photo_read events), and whether it worked.
select coalesce(json_extract(props, '$.kind'), 'nothing') as kind_read, json_extract(props, '$.ok') as ok,
       coalesce(json_extract(props, '$.why'), '') as why, count(*) as n
from events
where name = 'photo_read' and ts between :since and :until and (internal = 0 or :internal = 1)
group by 1, 2, 3
order by n desc;

-- name: q7_price_at_exit
-- Q7. Price at exit: the last price each session saw (price_shown), split by whether it sent; a range or a
-- single price, and the average low and high per box.
with last as (
  select session_id, json_extract(props, '$.kind') as kind, json_extract(props, '$.low') as low,
         json_extract(props, '$.high') as high,
         row_number() over (partition by session_id order by ts desc) as rn
  from events
  where name = 'price_shown' and ts between :since and :until and (internal = 0 or :internal = 1)
    and session_id is not null
)
select case when session_id in (select session_id from events where name = 'quote_sent' and session_id is not null)
            then 1 else 0 end as sent,
       kind, count(*) as sessions, round(avg(low), 2) as avg_low, round(avg(high), 2) as avg_high
from last where rn = 1
group by 1, 2
order by sent desc, sessions desc;

-- name: q8_attribution
-- Q8. Attribution: visitors and senders by first-touch source, campaign and link (via).
select coalesce(v.utm_source, '(none)') as utm_source, coalesce(v.utm_campaign, '(none)') as utm_campaign,
       coalesce(v.via, '(none)') as via, count(distinct v.id) as visitors,
       count(distinct case when b.sent_at is not null then v.id end) as sent
from visitors v left join briefs b on b.visitor_id = v.id
where v.first_seen between :since and :until and (v.internal = 0 or :internal = 1)
  and coalesce(v.ua_class, '') != 'bot'
group by 1, 2, 3
order by visitors desc;

-- name: q8_links
-- Q8 (by factory link): briefs, active briefs and sends per /b/<slug> link (no slug = the open /brand/ page).
select coalesce(maker_slug, '(direct)') as link, count(*) as briefs,
       sum(first_action_at is not null) as active, sum(sent_at is not null) as sent
from briefs
where created between :since and :until and (internal = 0 or :internal = 1)
group by 1
order by briefs desc;

-- name: q9_errors
-- Q9. Errors: sessions that hit an error, and how many of them left within 60 s of the first one without sending.
with errs as (
  select session_id, min(ts) as first_err
  from events
  where name in ('error', 'server_error') and ts between :since and :until and (internal = 0 or :internal = 1)
    and session_id is not null
  group by session_id
), ends as (
  select e.session_id, max(e.ts) as last_ts, max(e.name = 'quote_sent') as sent
  from events e join errs using (session_id)
  group by e.session_id
)
select count(*) as sessions_with_error,
       coalesce(sum(case when ends.sent = 0 and ends.last_ts - errs.first_err <= 60 then 1 else 0 end), 0)
         as dropped_within_60s
from errs join ends using (session_id);

-- name: q10_paths
-- Q10. Path conversion: sessions on the product path ("Your box", step P) vs the box path, whether they switched
-- paths, and how many sent.
with s as (
  select session_id,
         max(path = 'product' or step = 'P') as product,
         max(name = 'path_switch') as switched,
         max(name = 'quote_sent') as sent
  from events
  where ts between :since and :until and (internal = 0 or :internal = 1) and session_id is not null
    and coalesce(path, '') != 'find'
  group by session_id
)
select case when product then 'product' else 'box' end as path, switched, count(*) as sessions, sum(sent) as sent
from s
group by 1, 2
order by sessions desc;

-- name: q11_find_contacts
-- Q11. /find/: which box makers brands opened WhatsApp, a call or a website for. A tap, not a sent message.
select json_extract(props, '$.maker')                       as maker,
       sum(json_extract(props, '$.how') = 'whatsapp')       as whatsapp,
       sum(json_extract(props, '$.how') = 'call')           as calls,
       sum(json_extract(props, '$.how') = 'website')        as website,
       count(distinct visitor_id)                           as brands,
       max(ts)                                              as last
from events
where name = 'maker_contact' and ts between :since and :until and (internal = 0 or :internal = 1)
group by maker
order by whatsapp + calls desc, website desc, maker;
