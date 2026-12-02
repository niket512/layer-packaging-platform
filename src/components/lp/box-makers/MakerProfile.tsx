import type { ReactNode } from "react";
import { FIN, PRINT, TNAME, areaName, gapList, plyLabel, scoreOf, telHref, type FinishId, type Filters, type Maker } from "./makers";
import { priceRange, type PriceInput } from "./price-model";
import { CloseIcon, Est, Metric, Ph, PhoneIcon, ReviewChip, Tags, TermsChip, WaIcon, WarnChip, fmt, inr, inrT, leadValue, monthYear, moqValue, ratingValue } from "./bits";

const finName = (f: FinishId | "lam") => (f === "lam" ? "Lamination (type not stated)" : FIN[f]);
const reviewCount = (n: number) => (n === 1 ? "1 detailed review" : `${n} separate reviews`);
function Row({ k, children, src }: { k: string; children: ReactNode; src?: string | undefined }) {
  return <><dt>{k}</dt><dd>{children}{src && <span className="src">{src}</span>}</dd></>;
}
function Bar({ k, v, max, neg }: { k: string; v: number; max: number; neg?: boolean }) {
  return <div className={`bar${neg ? " neg" : ""}`}><span>{k}</span><div className="track"><div className="fill" style={{ width: `${Math.round((100 * v) / max)}%` }} /></div><span className="n">{neg ? "−" : ""}{v.toFixed(0)}/{max}</span></div>;
}
const Ask = () => <span className="muted">Not stated. Ask them.</span>;

/** Slide-over profile: header, scrolling body, call and WhatsApp pinned at the bottom. */
export function MakerProfile({ m, F, P, onClose, onWhatsApp }: { m: Maker; F: Filters; P: PriceInput; onClose: () => void; onWhatsApp: () => void }) {
  const sc = scoreOf(m, F.area, F.box), gaps = gapList(m, F), phone = m.phones[0];
  const fair = priceRange(P), q = Math.max(50, P.qty);
  const listed = (stated: boolean) => (stated ? "Listed by the manufacturer" : "Our estimate");
  const mo = F.box ? m.moq[F.box] ?? null : null;
  return (
    <>
      <div className="mhead">
        <div><div className="k">Factory profile</div><h2 id="bm-maker-title">{m.name}</h2></div>
        <button className="close" type="button" onClick={onClose} aria-label="Close"><CloseIcon /></button>
      </div>
      <div className="dbody">
        <div className="pmeta">
          <span><b>{m.area}</b>{sc.d != null ? ` · about ${Math.round(sc.d)} km from ${areaName(F.area)}` : ""}{m.year ? ` · since ${m.year.stated ? "" : "at least "}${m.year.v}` : ""}</span>
          <span className="badges" style={{ marginTop: 0 }}>{m.quoted && <span className="fit snap">Quoted through Snaplogo</span>}<TermsChip m={m} /></span>
        </div>
        {m.warns.length > 0 && <div className="badges" style={{ marginTop: -8 }}>{m.warns.map(w => <WarnChip key={w.name} l={w} />)}</div>}
        {m.about && <div><p className="about">{m.about}</p><p className="note" style={{ marginTop: 6 }}>Our summary of their website, Google listing and our calls.</p></div>}

        <div className="pfair">
          <div className="k">Fair factory range for your box · {fmt(q)} pcs</div>
          <div className="v">{inrT(fair.lo * q)} – {inrT(fair.hi * q)} <small>({inr(fair.lo)} – {inr(fair.hi)} / box)</small></div>
          <p className="note" style={{ marginTop: 4 }}>What a Bengaluru factory should charge for the box in your search, not a quote from {m.name}. Before 5% GST, cutting die and freight.</p>
        </div>

        <div className="metrics" style={{ marginTop: 0 }}>
          <Metric k={F.box ? `Min. order · ${TNAME[F.box].toLowerCase()}` : "Min. order"}>{moqValue(mo ?? Object.values(m.moq).sort((a, b) => Number(b.stated) - Number(a.stated) || a.v - b.v)[0] ?? null)}</Metric>
          <Metric k="Lead time">{leadValue(m.lead)}</Metric>
          <Metric k="Google rating" plain>{ratingValue(m)}</Metric>
        </div>

        {m.photos.length > 0 && <div className="psec"><h4>Photos of their work</h4><div className="gallery">{m.photos.map((p, i) => (
          <figure key={p.url}><Ph p={p} seed={m.id * 3 + i} /><figcaption>{p.shows}<br />{p.by === "maps" ? `${p.author ?? "A contributor"}, Google Maps` : "Their website"}</figcaption></figure>
        ))}</div></div>}

        <div className="psec"><h4>Box formats they make</h4>
          <div className="boxes">{m.types.map(t => { const f = m.moq[t] ?? null; return <span key={t} className="boxi">{TNAME[t]}<small>{f ? <>Min. {moqValue(f)}{f.stated ? ` · ${f.src}` : ""}</> : "Minimum not stated"}</small></span>; })}</div>
          {m.other.length > 0 && <p className="note" style={{ marginTop: 8 }}>Also makes: {m.other.join("; ")}.</p>}
          {(m.smallOrders || m.largeRuns) && <p className="note" style={{ marginTop: 4 }}>{[m.smallOrders, m.largeRuns].filter(Boolean).join(". ")}.</p>}
        </div>

        {m.trust.length > 0 && <div className="psec"><h4>Capabilities</h4><div className="tags" style={{ marginTop: 0 }}><Tags items={m.trust} />{m.specialisation.map(s => <span key={s} className="tag">{s}</span>)}</div></div>}
        {m.machines.length > 0 && <div className="psec"><h4>Machinery and plant</h4><ul className="dots">{m.machines.map(x => <li key={x}>{x}</li>)}</ul></div>}

        <div className="psec"><h4>Materials, printing and finishing</h4><dl className="kv">
          <Row k="Printing" {...(m.print.length ? { src: listed(m.printStated) } : {})}>{m.print.length ? (m.printStated ? m.print.map(p => PRINT[p]).join(", ") : <Est tip={`Not stated. ${m.printBasis ?? ""}`}>{m.print.map(p => PRINT[p]).join(", ")}</Est>) : <Ask />}</Row>
          <Row k="Finishes" {...(m.finStated ? { src: listed(true) } : {})}>{m.fin.length ? m.fin.map(finName).join(", ") : <Ask />}</Row>
          {m.ply.length > 0 && <Row k="Board strength" src={listed(m.plyStated)}>{m.plyStated ? plyLabel(m.ply) : <Est tip={`Not stated. ${m.plyBasis ?? ""}`}>{plyLabel(m.ply)}</Est>}</Row>}
          {m.seen.length > 0 && <Row k="Seen in their photos">{m.seen.join(", ")}</Row>}
        </dl></div>

        <div className="psec"><h4>Terms</h4><dl className="kv">
          <Row k="Lead time" {...(m.lead ? { src: m.lead.stated ? (m.lead.text && m.lead.lo != null ? `${m.lead.src}: “${m.lead.text}”` : m.lead.src) : "Our estimate" } : {})}>{leadValue(m.lead, true)}</Row>
          <Row k="Payment" {...(m.pay?.stated ? { src: m.pay.src } : {})}>{m.pay ? (m.pay.stated ? m.pay.text : <Est tip={`Not stated. Based on ${m.pay.basis ?? "other Bengaluru quotes"}.`}>{m.pay.text}</Est>) : <Ask />}</Row>
          <Row k="Samples">{m.samples ?? <Ask />}</Row>
          <Row k="Design help">{m.design ?? <span className="muted">Not stated</span>}</Row>
          <Row k="Delivery">{m.delivery ?? <Ask />}</Row>
          {m.certs.length > 0 && <Row k="Certifications">{m.certs.join(", ")}</Row>}
          {m.contact && <Row k="Named on their site">{m.contact}</Row>}
        </dl>
          {gaps.length > 0 && <div className="askbox" style={{ marginTop: 12 }}><b>Worth asking them</b><ul>{gaps.map(g => <li key={g}>{g}</li>)}</ul></div>}
        </div>

        {m.prices.length > 0 && <div className="psec"><h4>Recent quotes through Snaplogo</h4>
          {m.prices.map(p => <div key={p.item + p.price} className="qrow"><span>{p.t ? `${TNAME[p.t]}: ` : ""}{p.item}{p.qty ? `, ${fmt(p.qty)} pcs` : ""} <span className="muted">· {monthYear(p.date)}</span></span><b>{inr(p.price)}/box</b></div>)}
          <p className="note" style={{ marginTop: 6 }}>Before GST, box only. Prices depend on spec and quantity.</p>
        </div>}
        {m.clients.length > 0 && <div className="psec"><h4>Brands listed on their website</h4><div className="tags" style={{ marginTop: 0 }}>{m.clients.map(b => <span key={b} className="tag">{b}</span>)}</div><p className="note" style={{ marginTop: 6 }}>As stated by them.</p></div>}

        <div className="psec"><h4>What customers say</h4><dl className="kv">
          <Row k="Google rating">{m.rating ? <><span style={{ color: "var(--star)" }}>★</span> {m.rating.toFixed(1)} from {fmt(m.reviews)} reviews</> : "No reviews"}{m.maps && <> · <a href={m.maps} target="_blank" rel="noopener noreferrer" data-bm="google_reviews" data-maker={m.id}>read on Google</a></>}</Row>
          {m.warns.length > 0 && <Row k="Buyers have reported">{m.warns.map(w => (
            <div key={w.name}><WarnChip l={w} /> <span className="note">{reviewCount(w.quotes.length)}</span><div className="rq">{w.quotes.map(x => <span key={x.d + x.t}><q>{x.t}</q> <span className="note">{x.d.slice(0, 7)}</span></span>)}</div></div>
          ))}<p className="note">Ask them about this before you pay an advance.</p></Row>}
          {m.chips.length > 0 && <Row k="From their reviews">{m.chips.map(c => (
            <div key={c.name}><ReviewChip l={c} /> <span className="note">{reviewCount(c.quotes.length)}</span><div className="rq">{c.quotes.map(x => <span key={x.d + x.t}><q>{x.t}</q> <span className="note">{x.d.slice(0, 7)}</span></span>)}</div></div>
          ))}</Row>}
          {m.praise && <Row k="Praise">{m.praise}</Row>}
          {m.complaints && <Row k="Complaints">{m.complaints}</Row>}
        </dl>
          <p className="note" style={{ marginTop: 8 }}>{m.solicited ? "Some of their reviews look solicited, so only 10 count and their rating points drop by 30% in the match score. " : ""}Praise and complaints are our summary of their Google reviews.</p>
        </div>

        <div className="psec"><h4>Match score</h4>
          <div className="score"><b>{sc.total}</b><span className="muted">/ 100</span></div>
          <div className="bars">
            <Bar k="Google rating" v={sc.rating} max={25} /><Bar k="Proof of work" v={sc.proof} max={20} /><Bar k="Snaplogo record" v={sc.quoted} max={15} />
            <Bar k="Complete profile" v={sc.complete} max={25} /><Bar k="Distance" v={sc.dist} max={15} />
            {sc.ded > 0 && <Bar k="Review warnings" v={sc.ded} max={20} neg />}
          </div>
          <p className="note" style={{ marginTop: 8 }}>{F.area ? "" : "No delivery area chosen, so everyone gets half the distance points. "}<a href="#rank" data-bm="how_we_rank" data-maker={m.id}>How we rank</a></p>
        </div>
        <div className="row2">
          {m.website && <a className="btn sm" href={m.website} target="_blank" rel="noopener noreferrer" data-bm="website" data-maker={m.id}>Website</a>}
          {m.maps && <a className="btn sm" href={m.maps} target="_blank" rel="noopener noreferrer" data-bm="google_maps" data-maker={m.id}>Google Maps</a>}
        </div>
        <p className="note">Please mention Snaplogo when you contact them. They deal with you directly; we take no commission. {m.addr ? `Address: ${m.addr}.` : ""}</p>
      </div>
      <div className="dfoot">
        {phone ? <a className="btn" href={telHref(phone)} data-bm="call" data-ev="call_click" data-maker={m.id} data-at="profile"><PhoneIcon />{phone}</a> : <span className="btn" aria-disabled="true" style={{ opacity: .55 }}>No phone listed</span>}
        <button className="btn wa" type="button" onClick={onWhatsApp} data-bm="whatsapp_open" data-maker={m.id} data-at="profile"><WaIcon />WhatsApp enquiry</button>
      </div>
    </>
  );
}
