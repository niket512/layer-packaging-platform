import type { ReactNode } from "react";
import { FIN, PRINT, TNAME, areaName, gapList, plyLabel, scoreOf, telHref, waLink, type FinishId, type Filters, type Maker } from "./makers";
import { Est, Ph, PhoneIcon, ReviewChip, TermsChip, WaIcon, WarnChip, fmt, inr, leadValue, monthYear, moqValue } from "./bits";

const finName = (f: FinishId | "lam") => (f === "lam" ? "Lamination (type not stated)" : FIN[f]);
const reviewCount = (n: number) => (n === 1 ? "1 detailed review" : `${n} separate reviews`);

function Row({ k, children, src }: { k: string; children: ReactNode; src?: string | undefined }) {
  return <><dt>{k}</dt><dd>{children}{src && <span className="src">{src}</span>}</dd></>;
}
function Bar({ k, v, max, neg }: { k: string; v: number; max: number; neg?: boolean }) {
  return (
    <div className={`bar ${neg ? "neg" : ""}`}>
      <span>{k}</span>
      <div className="track"><div className="fill" style={{ width: `${Math.round((100 * v) / max)}%` }} /></div>
      <span className="n">{neg ? "−" : ""}{v.toFixed(0)}/{max}</span>
    </div>
  );
}
const NotStated = () => <span className="note">Not stated. Ask them.</span>;

export function MakerProfile({ m, F, onClose }: { m: Maker; F: Filters; onClose: () => void }) {
  const sc = scoreOf(m, F.area), wa = waLink(m, F), gaps = gapList(m, F);
  const listed = (stated: boolean) => (stated ? "Listed by the manufacturer" : "Our estimate");
  return (
    <>
      <div className="mhead">
        <div>
          <h2 id="bm-maker-title">{m.name}</h2>
          <div className="cwhere">{m.addr ?? m.area}{sc.d != null ? ` · about ${Math.round(sc.d)} km from ${areaName(F.area)}` : ""}</div>
        </div>
        <button className="close" type="button" onClick={onClose} aria-label="Close">×</button>
      </div>
      <div className="mbody">
        <div className="mgrid">
          <div>
            {m.photos.length > 0 && <div className="gallery">{m.photos.map((p, i) => (
              <figure key={p.url}><Ph p={p} seed={m.id * 3 + i} /><figcaption>{p.shows}<br />{p.by === "maps" ? `Photo: ${p.author ?? "a contributor"} on Google Maps` : "From their website"}</figcaption></figure>
            ))}</div>}
            <div className="msec">
              <div className="badges" style={{ marginBottom: 10 }}>
                {m.quoted && <span className="fit snap">Quoted through Snaplogo</span>}
                {m.warns.map(w => <WarnChip key={w.name} l={w} />)}
                <TermsChip m={m} />
                {m.specialisation.map(s => <span key={s} className="marker">{s}</span>)}
              </div>
              {m.about && <p>{m.about}</p>}
              <p className="note" style={{ marginTop: 6 }}>Our summary of their website, Google listing and our calls.</p>
            </div>
            <div className="msec"><h3>What they make</h3>
              <div className="boxlist">{m.types.map(t => {
                const mo = m.moq[t] ?? null;
                return <div key={t} className="boxitem">{TNAME[t]}<small>{mo ? <>Min. {moqValue(mo)}{mo.stated ? ` · ${mo.src}` : ""}</> : "Minimum not stated"}</small></div>;
              })}</div>
              {m.other.length > 0 && <p className="note" style={{ marginTop: 8 }}>Also makes: {m.other.join("; ")}.</p>}
              {(m.smallOrders || m.largeRuns) && <p className="note" style={{ marginTop: 4 }}>{[m.smallOrders, m.largeRuns].filter(Boolean).join(". ")}.</p>}
            </div>
            <div className="msec"><h3>Materials, printing and finishing</h3><dl className="kv">
              <Row k="Printing" {...(m.print.length ? { src: listed(m.printStated) } : {})}>{m.print.length ? (m.printStated ? m.print.map(p => PRINT[p]).join(", ") : <Est tip={`Not stated. ${m.printBasis ?? ""}`}>{m.print.map(p => PRINT[p]).join(", ")}</Est>) : <NotStated />}</Row>
              <Row k="Finishes" {...(m.finStated ? { src: listed(true) } : {})}>{m.fin.length ? m.fin.map(finName).join(", ") : <NotStated />}</Row>
              {m.ply.length > 0 && <Row k="Board strength" src={listed(m.plyStated)}>{m.plyStated ? plyLabel(m.ply) : <Est tip={`Not stated. ${m.plyBasis ?? ""}`}>{plyLabel(m.ply)}</Est>}</Row>}
              {m.seen.length > 0 && <Row k="Seen in their photos">{m.seen.join(", ")}</Row>}
              {m.machines.length > 0 && <Row k="Machines">{m.machines.join(" · ")}</Row>}
            </dl></div>
            <div className="msec"><h3>Terms</h3><dl className="kv">
              <Row k="Lead time" {...(m.lead ? { src: m.lead.stated ? (m.lead.text && m.lead.lo != null ? `${m.lead.src}: “${m.lead.text}”` : m.lead.src) : "Our estimate" } : {})}>{leadValue(m.lead, true)}</Row>
              <Row k="Payment" {...(m.pay?.stated ? { src: m.pay.src } : {})}>{m.pay ? (m.pay.stated ? m.pay.text : <Est tip={`Not stated. Based on ${m.pay.basis ?? "other Bengaluru quotes"}.`}>{m.pay.text}</Est>) : <NotStated />}</Row>
              <Row k="Samples">{m.samples ?? <NotStated />}</Row>
              <Row k="Design help">{m.design ?? <span className="note">Not stated</span>}</Row>
              <Row k="Delivery">{m.delivery ?? <NotStated />}</Row>
              {m.certs.length > 0 && <Row k="Certifications">{m.certs.join(", ")}</Row>}
              <Row k="In business since" {...(m.year?.stated ? { src: m.year.src } : {})}>{m.year ? (m.year.stated ? String(m.year.v) : <Est tip={m.year.basis ?? ""}>{`at least ${m.year.v}`}</Est>) : <span className="note">Not shown</span>}</Row>
            </dl></div>
            {m.prices.length > 0 && <div className="msec"><h3>Recent quotes through Snaplogo</h3>
              {m.prices.map(p => <div key={p.item + p.price} className="quote-row"><span>{p.t ? `${TNAME[p.t]}: ` : ""}{p.item}{p.qty ? `, ${fmt(p.qty)} pcs` : ""} <span className="note">· {monthYear(p.date)}</span></span><b className="num">{inr(p.price)}/box</b></div>)}
              <p className="note" style={{ marginTop: 6 }}>Before GST, box only. Prices depend on spec and quantity.</p>
            </div>}
            {m.clients.length > 0 && <div className="msec"><h3>Brands listed on their website</h3><div className="markers">{m.clients.map(b => <span key={b} className="marker">{b}</span>)}</div><p className="note" style={{ marginTop: 6 }}>As stated by them.</p></div>}
            <div className="msec"><h3>What customers say</h3><dl className="kv">
              <Row k="Google rating">{m.rating ? <><span className="star">★</span> {m.rating.toFixed(1)} from {fmt(m.reviews)} reviews</> : "No reviews"}{m.maps && <> · <a href={m.maps} target="_blank" rel="noopener noreferrer">read on Google</a></>}</Row>
              {m.warns.length > 0 && <Row k="Buyers have reported">{m.warns.map(w => (
                <div key={w.name}><WarnChip l={w} /> <span className="note">{reviewCount(w.quotes.length)}</span>
                  <div className="rquote">{w.quotes.map(q => <span key={q.d + q.t}><q>{q.t}</q> <span className="note">{q.d.slice(0, 7)}</span></span>)}</div></div>
              ))}<p className="note">Ask them about this before you pay an advance.</p></Row>}
              {m.chips.length > 0 && <Row k="From their reviews">{m.chips.map(c => (
                <div key={c.name}><ReviewChip l={c} /> <span className="note">{reviewCount(c.quotes.length)}</span>
                  <div className="rquote">{c.quotes.map(q => <span key={q.d + q.t}><q>{q.t}</q> <span className="note">{q.d.slice(0, 7)}</span></span>)}</div></div>
              ))}</Row>}
              {m.praise && <Row k="Praise">{m.praise}</Row>}
              {m.complaints && <Row k="Complaints">{m.complaints}</Row>}
            </dl>
              <p className="note" style={{ marginTop: 8 }}>{m.solicited ? "Some of their reviews look solicited, so only 10 count and their rating points drop by 30% in the match score. " : ""}Praise and complaints are our summary of their Google reviews.</p>
            </div>
          </div>
          <aside className="side">
            <div className="sidebox"><h3>Contact directly</h3>
              {wa && <a className="btn wa" href={wa} target="_blank" rel="noopener noreferrer"><WaIcon />WhatsApp</a>}
              {m.phones.map(ph => <a key={ph} className="btn" href={telHref(ph)}><PhoneIcon />{ph}</a>)}
              {!wa && !m.phones.length && <p className="note">No number listed.</p>}
              <div style={{ display: "flex", gap: 8 }}>
                {m.website && <a className="btn" style={{ flex: 1 }} href={m.website} target="_blank" rel="noopener noreferrer">Website</a>}
                {m.maps && <a className="btn" style={{ flex: 1 }} href={m.maps} target="_blank" rel="noopener noreferrer">Maps</a>}
              </div>
              {m.contact && <p className="note">Contact on their website: {m.contact}</p>}
              <p className="note">Please mention Snaplogo. They deal with you directly; we take no commission.</p>
            </div>
            {gaps.length > 0 && <div className="askbox"><b>Worth asking them</b><ul>{gaps.map(g => <li key={g}>{g}</li>)}</ul></div>}
            <div className="sidebox"><h3>Match score</h3>
              <div className="score"><b>{sc.total}</b><span>/ 100</span></div>
              <div className="bars">
                <Bar k="Google rating" v={sc.rating} max={25} /><Bar k="Proof of work" v={sc.proof} max={20} /><Bar k="Snaplogo record" v={sc.quoted} max={15} />
                <Bar k="Profile" v={sc.complete} max={25} /><Bar k="Distance" v={sc.dist} max={15} />
                {sc.ded > 0 && <Bar k="Warnings" v={sc.ded} max={20} neg />}
              </div>
              <p className="note">{F.area ? "" : "No delivery area chosen, so every maker gets half the distance points. "}<a href="#rank">How we rank</a></p>
            </div>
          </aside>
        </div>
      </div>
    </>
  );
}
