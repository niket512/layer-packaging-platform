import type { ReactNode } from "react";
import { FIN, PRINT, TNAME, areaName, scoreOf, type Filters, type Maker } from "./makers";
import { Ph, StartupTag, fmt, inr, leadFact, moqFact } from "./bits";

function KV({ k, children, src }: { k: string; children: ReactNode; src?: string }) {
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
const Quote = ({ q }: { q: string }) => <div className="quote">“{q}”<small>Google review (sample text)</small></div>;

export function MakerProfile({ m, F, onContact, onPriceFor }: { m: Maker; F: Filters; quoteHref: string; onContact: (k: "wa" | "call") => void; onPriceFor: () => void }) {
  const sc = scoreOf(m, F.area), lead = leadFact(m.lead);
  const printSrc = m.printStated ? "Stated by the manufacturer" : "Our estimate";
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
        <p className="where">{m.addr}{sc.d != null ? ` · ${sc.d.toFixed(1)} km from ${areaName(F.area)}` : ""}</p>
      </div>
      <div className="pgrid">
        <div className="pmain">
          <div className="box"><h2>What they make <small>minimum order per box type</small></h2>
            <div className="tablewrap"><table><thead><tr><th>Box type</th><th className="r">Minimum order</th><th>Source</th></tr></thead>
              <tbody>{m.types.map(t => { const f = moqFact(m.moq[t]!); return <tr key={t}><td>{TNAME[t]}</td><td className="r">{f.v}</td><td>{f.s}</td></tr>; })}</tbody>
            </table></div>
          </div>
          <div className="box"><h2>Terms</h2><div className="kv">
            <KV k="Lead time" src={lead.s}>{lead.v}</KV>
            <KV k="Payment" {...(m.pay ? { src: m.pay.src } : {})}>{m.pay ? m.pay.text : <span className="note">Not stated yet. Ask them.</span>}</KV>
            <KV k="Samples">{m.samples ? "Samples before bulk, paid" : "Not stated"}</KV>
            <KV k="Design help">{m.design ? "Helps with dieline and artwork" : "Not stated"}</KV>
            <KV k="Delivery">{m.area === "Peenya" || m.area === "Yeshwanthpur" ? "Within Bengaluru by their own tempo" : "By tempo or transporter, charges extra"}</KV>
          </div></div>
          <div className="box"><h2>Materials and print</h2><div className="kv">
            <KV k="Printing" src={printSrc}>{m.print.map(p => PRINT[p]).join(", ")}</KV>
            <KV k="Finishes" src={printSrc}>{m.fin.map(f => FIN[f]).join(", ")}</KV>
            {m.ply.length > 0 && <KV k="Board strength" src={m.plyStated ? "Stated by the manufacturer" : "Our estimate"}>{m.ply.join(", ")} ply</KV>}
            <KV k="Machines">{m.machines.join(", ")}</KV>
          </div></div>
          <div className="box"><h2>Proof of work</h2><div className="kv">
            <KV k="Founded" {...(m.year ? { src: m.year.stated ? "Stated by the manufacturer" : "From the web domain or oldest Google review" } : {})}>{m.year ? (m.year.stated ? String(m.year.v) : `Since at least ${m.year.v}`) : <span className="note">Not shown</span>}</KV>
            <KV k="Client brands">{m.clients.length ? <>{m.clients.join(", ")} <span className="note">(as stated by them)</span></> : <span className="note">None listed</span>}</KV>
            <KV k="Certification">{m.cert ?? <span className="note">None listed</span>}</KV>
            <KV k="Contact">{m.owner ?? <span className="note">Not named</span>}</KV>
          </div></div>
          <div className="box"><h2>Photos of their work <small>{m.photos.length} photos</small></h2>
            <div className="gallery">{m.photos.length ? m.photos.slice(0, 8).map(p => (
              <figure key={p.seed}><Ph p={p} /><figcaption>{p.cap}<br />{p.maps ? `Photo: ${p.by}, via Google Maps` : "From their website"}</figcaption></figure>
            )) : <p className="note">No photos of their work yet.</p>}</div>
          </div>
          <div className="box"><h2>Reviews <small>Google {m.rating.toFixed(1)} ★ from {m.reviews} reviews</small></h2>
            {m.chips.map(c => <div key={c.name} className="rv"><h4><span className="tag good">{c.name}</span> <small className="note">{c.quotes.length} separate reviews</small></h4>{c.quotes.map(q => <Quote key={q} q={q} />)}</div>)}
            {m.warns.map(w => <div key={w.name} className="rv"><h4><span className="tag bad">{w.name}</span> <small className="note">{w.quotes.length} separate reviews</small></h4>{w.quotes.map(q => <Quote key={q} q={q} />)}</div>)}
            {m.complaint && <div className="rv"><h4>Complaints <small className="note">single reviews, no warning created</small></h4><Quote q={m.complaint} /></div>}
            {!m.chips.length && !m.warns.length && !m.complaint && <p className="note">No review chips or warnings. A chip or warning needs at least 2 separate reviews saying the same thing.</p>}
            <p className="note" style={{ marginTop: 8 }}>Short labels come from Google reviews. Google returns only 5 reviews per maker, so labels are sparse.</p>
          </div>
          {m.prices.length > 0 && (
            <div className="box"><h2>Recent prices they quoted through Snaplogo</h2>
              <div className="tablewrap"><table><thead><tr><th>Box</th><th className="r">Qty</th><th>Print</th><th className="r">Per box</th><th>When</th></tr></thead>
                <tbody>{m.prices.map(p => <tr key={p.item + p.qty}><td>{p.item}</td><td className="r num">{fmt(p.qty)}</td><td>{p.print}</td><td className="r num">{inr(p.price)}</td><td>{p.when}</td></tr>)}</tbody>
              </table></div>
              <p className="note" style={{ marginTop: 8 }}>Before GST. Sample figures.</p>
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
