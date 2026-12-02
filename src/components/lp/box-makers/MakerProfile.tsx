import type { ReactNode } from "react";
import { FIN, PRINT, TNAME, areaName, plyLabel, scoreOf, type FinishId, type Filters, type Maker } from "./makers";
import { Est, Ph, StartupTag, fmt, inr, leadFact, moqFact } from "./bits";

function KV({ k, children, src }: { k: string; children: ReactNode; src?: string | undefined }) {
  return <><div className="k">{k}</div><div>{children}{src && <span className="src">{src}</span>}</div></>;
}
function Bar({ k, v, max, neg }: { k: string; v: number; max: number; neg?: boolean }) {
  return (
    <div className={`bar ${neg ? "neg" : ""}`}>
      <span>{k}</span>
      <div className="track"><div className="fill" style={{ width: `${Math.round((100 * v) / max)}%` }} /></div>
      <span className="n">{neg ? "−" : ""}{v.toFixed(0)} / {max}</span>
    </div>
  );
}
const Quote = ({ q }: { q: { d: string; t: string } }) => <div className="quote">“{q.t}”<small>Google review, {q.d}</small></div>;
const reviewCount = (n: number) => (n === 1 ? "1 detailed review" : `${n} separate reviews`);
const NotStated = ({ ask = true }: { ask?: boolean }) => <span className="note">Not stated{ask ? ". Ask them." : ""}</span>;
const finName = (f: FinishId | "lam") => (f === "lam" ? "Lamination (type not stated)" : FIN[f]);
const monthYear = (d: string) => { const t = new Date(d); return Number.isNaN(t.getTime()) ? d : t.toLocaleDateString("en-IN", { month: "short", year: "numeric" }); };

export function MakerProfile({ m, F, onContact, onPriceFor }: { m: Maker; F: Filters; quoteHref: string; onContact: (k: "wa" | "call") => void; onPriceFor: () => void }) {
  const sc = scoreOf(m, F.area), lead = leadFact(m.lead);
  const printSrc = m.printStated ? "Listed by the manufacturer" : "Our estimate";
  return (
    <>
      <div className="crumbs"><a href="#find">← Back to results</a></div>
      <div className="ptitle">
        <h1 id="bm-h1" tabIndex={-1}>{m.name}</h1>
        <div className="badges">
          <span className="tag plain">{m.area}</span>
          {m.quoted && <span className="tag quoted">Quoted through Snaplogo</span>}
          <StartupTag m={m} />
          {m.warns.map(w => <span key={w.name} className="tag bad">{w.name}</span>)}
        </div>
        {m.addr && <p className="where">{m.addr}{sc.d != null ? ` · about ${sc.d.toFixed(0)} km from ${areaName(F.area)}` : ""}</p>}
        <div className="links">
          {m.website && <a href={m.website} target="_blank" rel="noopener noreferrer">Website</a>}
          {m.maps && <a href={m.maps} target="_blank" rel="noopener noreferrer">Google Maps</a>}
        </div>
      </div>
      <div className="pgrid">
        <div className="pmain">
          {m.about && <div className="box"><h2>About</h2><p>{m.about}</p>
            {m.specialisation.length > 0 && <div className="tagrow" style={{ marginTop: 10 }}>{m.specialisation.map(s => <span key={s} className="tag plain">{s}</span>)}</div>}
            <p className="note" style={{ marginTop: 8 }}>Our summary of their website, Google listing and our calls.</p>
          </div>}
          <div className="box"><h2>What they make <small>minimum order per box type</small></h2>
            <div className="tablewrap"><table><thead><tr><th>Box type</th><th className="r">Minimum order</th><th>Source</th></tr></thead>
              <tbody>{m.types.map(t => { const f = moqFact(m.moq[t] ?? null); return <tr key={t}><td>{TNAME[t]}</td><td className="r">{f.v}</td><td>{f.s}</td></tr>; })}</tbody>
            </table></div>
            {m.other.length > 0 && <p className="note" style={{ marginTop: 8 }}>Also makes: {m.other.join("; ")}.</p>}
            {(m.smallOrders || m.largeRuns) && <p className="note" style={{ marginTop: 6 }}>{[m.smallOrders, m.largeRuns].filter(Boolean).join(". ")}.</p>}
          </div>
          <div className="box"><h2>Terms</h2><div className="kv">
            <KV k="Lead time" src={m.lead?.stated && m.lead.text && m.lead.lo != null ? `${lead.s}: “${m.lead.text}”` : lead.s}>{lead.v}</KV>
            <KV k="Payment" src={m.pay?.stated ? m.pay.src : m.pay ? "Our estimate" : undefined}>
              {m.pay ? (m.pay.stated ? m.pay.text : <Est tip={`Based on ${m.pay.basis ?? "other Bengaluru quotes"}.`}>{m.pay.text}</Est>) : <NotStated />}
            </KV>
            <KV k="Samples">{m.samples ?? <NotStated />}</KV>
            <KV k="Design help">{m.design ?? <NotStated ask={false} />}</KV>
            <KV k="Delivery">{m.delivery ?? <NotStated />}</KV>
          </div></div>
          <div className="box"><h2>Materials and print</h2><div className="kv">
            <KV k="Printing" src={m.print.length ? printSrc : undefined}>{m.print.length ? (m.printStated ? m.print.map(p => PRINT[p]).join(", ") : <Est tip={`Not stated. ${m.printBasis ?? ""}`}>{m.print.map(p => PRINT[p]).join(", ")}</Est>) : <NotStated />}</KV>
            <KV k="Finishes" src={m.finStated ? "Listed by the manufacturer" : undefined}>{m.fin.length ? m.fin.map(finName).join(", ") : <NotStated />}</KV>
            {m.ply.length > 0 && <KV k="Board strength" src={m.plyStated ? "Listed by the manufacturer" : "Our estimate"}>{m.plyStated ? plyLabel(m.ply) : <Est tip={`Not stated. ${m.plyBasis ?? ""}`}>{plyLabel(m.ply)}</Est>}</KV>}
            <KV k="Machines">{m.machines.length ? <ul style={{ margin: 0, paddingLeft: 18 }}>{m.machines.map(x => <li key={x}>{x}</li>)}</ul> : <NotStated ask={false} />}</KV>
          </div></div>
          <div className="box"><h2>Proof of work</h2><div className="kv">
            <KV k="Founded" src={m.year ? (m.year.stated ? m.year.src : "Our estimate") : undefined}>{m.year ? (m.year.stated ? String(m.year.v) : <Est tip={m.year.basis ?? ""}>{`Since at least ${m.year.v}`}</Est>) : <span className="note">Not shown</span>}</KV>
            <KV k="Client brands">{m.clients.length ? <>{m.clients.join(", ")} <span className="note">(as stated by them)</span></> : <span className="note">None listed</span>}</KV>
            <KV k="Certification">{m.certs.length ? m.certs.join(", ") : <span className="note">None listed</span>}</KV>
            <KV k="Contact">{m.contact ?? <span className="note">Not named on their website</span>}</KV>
          </div></div>
          <div className="box"><h2>Photos of their work <small>{m.photos.length} photos</small></h2>
            <div className="gallery">{m.photos.length ? m.photos.map((p, i) => (
              <figure key={p.url}><Ph p={p} seed={m.id * 3 + i} credit={false} /><figcaption>{p.shows}<br />{p.by === "maps" ? `Photo: ${p.author ?? "a contributor"}, via Google Maps` : "From their website"}</figcaption></figure>
            )) : <p className="note">No photos of their work yet.{m.seen.length ? ` Their listing shows: ${m.seen.join("; ")}.` : ""}</p>}</div>
          </div>
          <div className="box"><h2>Reviews <small>Google {m.rating.toFixed(1)} ★ from {fmt(m.reviews)} reviews</small></h2>
            {m.chips.map(c => <div key={c.name} className="rv"><h4><span className="tag good">{c.name}</span> <small className="note">{reviewCount(c.quotes.length)}</small></h4>{c.quotes.map(q => <Quote key={q.d + q.t} q={q} />)}</div>)}
            {m.warns.map(w => <div key={w.name} className="rv"><h4><span className="tag bad">{w.name}</span> <small className="note">{reviewCount(w.quotes.length)}</small></h4>{w.quotes.map(q => <Quote key={q.d + q.t} q={q} />)}</div>)}
            {(m.praise || m.complaints) && <div className="rv"><h4>What buyers say <small className="note">our summary of their Google reviews</small></h4>
              {m.praise && <p style={{ fontSize: 14 }}><b>Praise:</b> {m.praise}</p>}
              {m.complaints && <p style={{ fontSize: 14, marginTop: 4 }}><b>Complaints:</b> {m.complaints}</p>}
            </div>}
            {m.solicited && <p className="note" style={{ marginTop: 8 }}>Some of their reviews look solicited, so only 10 of their reviews count and their rating points drop by 30% in the match score.</p>}
            <p className="note" style={{ marginTop: 8 }}>A chip or warning needs at least 2 separate reviews saying the same thing. Google returns only a few reviews per maker, so labels are sparse.</p>
          </div>
          {m.prices.length > 0 && (
            <div className="box"><h2>Recent prices they quoted through Snaplogo</h2>
              <div className="tablewrap"><table><thead><tr><th>Box</th><th className="r">Qty</th><th className="r">Per box</th><th>When</th></tr></thead>
                <tbody>{m.prices.map(p => <tr key={p.item + p.price}><td>{p.item}</td><td className="r num">{p.qty ? fmt(p.qty) : "—"}</td><td className="r num">{inr(p.price)}</td><td>{monthYear(p.date)}</td></tr>)}</tbody>
              </table></div>
              <p className="note" style={{ marginTop: 8 }}>Before GST. A dash means the quantity was not given with the quote.</p>
            </div>
          )}
        </div>
        <aside className="pside">
          <div className="box contact"><h2>Contact directly</h2>
            <button className="btn btn-accent" type="button" onClick={() => onContact("wa")}>WhatsApp</button>
            <button className="btn" type="button" onClick={() => onContact("call")}>Call</button>
            <p className="note">Please say you found them on Snaplogo. They deal with you directly. We take no commission.</p>
            <a className="btn btn-ghost" href="#price" onClick={onPriceFor}>Check the fair price for your box</a>
          </div>
          <div className="box"><h2>Match score</h2>
            <div className="score"><b>{sc.total}</b><span>/ 100</span></div>
            <div className="bars">
              <Bar k="Google rating" v={sc.rating} max={25} /><Bar k="Proof of work" v={sc.proof} max={20} /><Bar k="Quoted via Snaplogo" v={sc.quoted} max={15} />
              <Bar k="Complete profile" v={sc.complete} max={25} /><Bar k="Distance" v={sc.dist} max={15} />
              {sc.ded > 0 && <Bar k="Review warnings" v={sc.ded} max={20} neg />}
            </div>
            <p className="note" style={{ marginTop: 10 }}>{F.area ? "" : "No delivery area chosen, so distance scores half. "}<a href="#rank">How we rank</a></p>
          </div>
        </aside>
      </div>
    </>
  );
}
