import { useEffect, useState, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Check, MessageCircle, Plus, ArrowRight, HelpCircle, Phone, ShieldCheck, Clock3, Users, MapPin, Factory, ArrowUpRight, Package } from "lucide-react";
import { BOX_STYLE_IMAGES } from "@/components/sourcing/box-style-images";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";
import { useLpTracking, lpTrack, lpParams, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, emptyLpDraft, draftKey, lpWhatsAppUrl, LP_DISPLAY_PHONE, type LpDraft, type LpBox, type LpReceipt } from "./lp-model";
import { LpQuoteForm } from "./LpQuoteForm";
import { lpSearchIntent } from "./lp-personalization";
import { LP_MAKERS } from "./lp-makers";

const FAQ = [
  ["Do you take a commission or add a margin?", "No. Requesting quotes is free for brands and we add nothing to the manufacturer’s price. You pay the factory directly."],
  ["How do you make money?", "[VERIFY: how Snaplogo earns, e.g. fees paid by manufacturers]"],
  ["How are manufacturers vetted?", "[VERIFY: the checks Snaplogo runs before a manufacturer quotes]"],
  ["Is Snaplogo a factory?", "No. We match your request with box manufacturers who quote you directly on WhatsApp; you choose the factory you want to work with."],
  ["What is the minimum order?", "It depends on the box, size, printing and manufacturer. Enter your quantity, and confirm the minimum order in each factory’s quote."],
  ["Can you print my logo and artwork?", "Share your logo, artwork or reference photo with your request or on WhatsApp. The manufacturer can confirm printing options and pricing."],
  ["Can I see a sample first?", "Ask for a sample before placing an order. Availability, sample cost and delivery time should be confirmed with your chosen manufacturer."],
  ["How long does production take?", "Production time depends on your box and order quantity. Compare the lead times in your quotes and confirm the schedule before ordering."],
  ["What about GST and shipping?", "Ask each manufacturer to confirm GST, shipping, tooling and any other charges so you can compare the total cost, not just the price per box."],
  ["How will you use my number?", "Snaplogo uses your number to follow up about this packaging request. See our Privacy Policy for how your information is handled."],
];
export function LpHeader() { return <header className="lp-header"><div className="lp-inner"><a className="lp-logo" href="#top" aria-label="Snaplogo">Snaplogo<span>.</span></a><Button asChild className="lp-chat"><a href={lpWhatsAppUrl()} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "header" })}><MessageCircle />Chat</a></Button></div></header>; }
export function LpLandingPage({ version }: { version: LpVersion }) {
  const [draft, setDraft] = useState<LpDraft>(() => emptyLpDraft(version));
  const [photos, setPhotos] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [editingReceipt, setEditingReceipt] = useState<LpReceipt | null>(null);
  const [resume, setResume] = useState(false);
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState<"quote" | "callback" | null>(null);
  const [sticky, setSticky] = useState(false);
  const [allMakers, setAllMakers] = useState(false);
  const [csIndex, setCsIndex] = useState(0);
  const [csPlaying, setCsPlaying] = useState(false);
  useEffect(() => { setCsPlaying(!window.matchMedia("(prefers-reduced-motion: reduce)").matches); }, []);
  useEffect(() => { if (!csPlaying) return; const id = setInterval(() => setCsIndex(i => (i + 1) % 2), 5000); return () => clearInterval(id); }, [csPlaying]);
  const [intent, setIntent] = useState(() => lpSearchIntent(""));
  const ids = useRef({ leadId: "", chatId: "" });
  const lastStep = useRef("box");
  const step = useCallback(() => lastStep.current, []);
  useLpTracking(version, `/lp/${version}`, step);
  useEffect(() => {
    let restored = emptyLpDraft(version, window.location.search);
    try {
      // Only box and quantity are kept, for 7 days; the phone number is never stored.
      const old = JSON.parse(localStorage.getItem(draftKey(version)) ?? "null") as { box?: LpDraft["box"]; quantity?: string; expires?: number } | null;
      if (old && typeof old.expires === "number" && old.expires > Date.now()) { restored = { ...restored, box: old.box ?? restored.box, quantity: old.quantity ?? "" }; setResume(Boolean(old.quantity)); }
      else localStorage.removeItem(draftKey(version));
      sessionStorage.removeItem(draftKey(version));
    } catch { /* fresh form */ }
    // An explicit ad box type wins over an older draft, while other draft fields remain editable.
    if (!new URLSearchParams(window.location.search).has("edit") && ["bt", "kw", "utm_term", "q", "query"].some(key => new URLSearchParams(window.location.search).has(key))) restored.box = emptyLpDraft(version, window.location.search).box;
    try {
      const attachments = JSON.parse(sessionStorage.getItem(`${draftKey(version)}.photos`) ?? "[]") as string[];
      if (Array.isArray(attachments)) setPhotos(attachments.filter(p => typeof p === "string" && p.startsWith("data:image/")).slice(0, 3));
      if (new URLSearchParams(window.location.search).get("edit") === "1") {
        const receipt = JSON.parse(sessionStorage.getItem("snaplogo.lp.thanks") ?? "null") as LpReceipt | null;
        if (receipt?.version === version && receipt.leadId && receipt.chatId) {
          restored = receipt.draft; setEditingReceipt(receipt); setPhotos(receipt.photos ?? []); setResume(false);
        }
      }
    } catch { /* form works without a stored receipt */ }
    const searchIntent = lpSearchIntent(window.location.search);
    setIntent(searchIntent);
    if (!new URLSearchParams(window.location.search).has("edit") && searchIntent.box) restored.box = searchIntent.box;
    if (searchIntent.city && !restored.city) restored.city = searchIntent.city;
    ids.current = { leadId: crypto.randomUUID(), chatId: crypto.randomUUID() };
    setDraft(restored); setReady(true); lpParams();
    lpTrack("step_viewed", { step: "box", location: "hero" });
    // Hide the bar while either form is on screen, so two "Get quotes" buttons never show together.
    const forms = ["lp-quote", "lp-bottom"].map(id => document.getElementById(id)).filter((el): el is HTMLElement => Boolean(el));
    const visible = new Map<Element, boolean>();
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) visible.set(entry.target, entry.isIntersecting);
      const hero = forms[0];
      setSticky(![...visible.values()].some(Boolean) && Boolean(hero && hero.getBoundingClientRect().top < 0));
    }, { threshold: 0 });
    forms.forEach(el => observer.observe(el));
    return () => observer.disconnect();
  }, [version]);
  useEffect(() => { if (ready) { try { if (draft.box || draft.quantity) localStorage.setItem(draftKey(version), JSON.stringify({ box: draft.box, quantity: draft.quantity, expires: Date.now() + 7 * 864e5 })); } catch { /* memory-only form */ } } lastStep.current = draft.phone ? "phone" : draft.quantity ? "quantity" : "box"; }, [draft, ready, version]);
  useEffect(() => { if (ready) { try { sessionStorage.setItem(`${draftKey(version)}.photos`, JSON.stringify(photos)); } catch { /* attachments remain available in memory */ } } }, [photos, ready, version]);
  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const toForm = (location: string) => { lpTrack("cta_click", { location }); document.getElementById(location === "sticky_bar" && window.scrollY > document.body.scrollHeight / 2 ? "lp-bottom" : "lp-quote")?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" }); if (location === "resume_banner") document.getElementById("lp-phone-hero")?.focus({ preventScroll: true }); };
  const quoteBox = (box: LpBox) => { setDraft(d => ({ ...d, box })); lpTrack("box_selected", { type: box, location: "box_card" }); lpTrack("cta_click", { location: "box_card" }); setSheet("quote"); };
  const selected = LP_BOXES.find(b => b.id === draft.box);
  const orderedBoxes = [...LP_BOXES.filter(b => b.image)].sort((a, b) => Number(b.id === draft.box) - Number(a.id === draft.box));
  const formProps = { draft, setDraft, photos, setPhotos, version, ...ids.current, busy, setBusy, editingReceipt };
  const cta = (text: string, location: string) => <Button className="lp-primary" onClick={() => toForm(location)}>{text}<ArrowRight /></Button>;
  const manufacturers = <section className="lp-section lp-warm" data-lp-section="proof"><div className="lp-inner"><div className="lp-section-head"><p className="lp-tag">Live in Bangalore & Mumbai</p><h2>Manufacturers on Snaplogo</h2><p>You deal with the factory directly. Capability, MOQ and price are confirmed in each quote.</p></div><ul className={`lp-maker-list lp-maker-rich${allMakers ? " lp-maker-all" : ""}`}>{LP_MAKERS.map(m => <li className="lp-maker-card" key={m.name}><span className="lp-maker-avatar" aria-hidden="true">{m.name.replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).slice(0, 2).map(w => w[0]).join("")}</span><div className="lp-maker-body"><h3>{m.name}</h3><p className="lp-maker-area"><MapPin size={13} aria-hidden="true" />{m.area ? `${m.area}, ${m.city}` : m.city}</p><p className="lp-maker-summary">{m.summary}</p><div className="lp-maker-tags">{m.tags.map(t => <span key={t}>{t}</span>)}</div><div className="lp-maker-foot"><span>MOQ confirmed in quote</span><a href={m.website} target="_blank" rel="noopener noreferrer nofollow" onClick={() => lpTrack("cta_click", { location: "maker_website" })}>Website<ArrowUpRight size={14} /></a></div></div></li>)}</ul>{!allMakers && <Button variant="outline" className="lp-show-all" onClick={() => { setAllMakers(true); lpTrack("cta_click", { location: "show_all_makers" }); }}>Show all {LP_MAKERS.length} manufacturers</Button>}<div className="lp-section-actions">{cta("Get quotes from makers like these", "makers")}</div><p className="lp-note lp-centred"><a href="/manufacturer-network" target="_blank" rel="noreferrer" onClick={() => lpTrack("cta_click", { location: "directory_link" })}>Browse the full directory</a></p></div></section>;
  const cases = <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><div className="lp-section-head"><p className="lp-tag">Customer stories</p><h2>Brands that sourced with Snaplogo</h2></div><div className="lp-cs-grid"><article className={`lp-cs${csIndex === 0 ? " lp-cs-active" : ""}`}><div className="lp-cs-top"><span className="lp-cs-logo">Daastaan</span><span className="lp-cs-chip">Custom printed boxes</span></div><div className="lp-cs-hero"><span className="lp-cs-big">~50%</span><span className="lp-cs-big-label">lower price than their earlier quote</span></div><div className="lp-cs-quote"><p>Daastaan needed custom printed boxes and wanted to beat an earlier quote. We sent the brief to matched box manufacturers, compared what came back, and they picked a maker at almost half the price.</p></div><dl className="lp-cs-facts"><div><dt>Box</dt><dd>Custom printed</dd></div><div><dt>Makers selected</dt><dd>1</dd></div><div><dt>Saving</dt><dd>~50%</dd></div></dl></article><article className={`lp-cs${csIndex === 1 ? " lp-cs-active" : ""}`}><div className="lp-cs-top"><span className="lp-cs-logo">Meal Nest</span><span className="lp-cs-chip">Food packaging boxes</span></div><div className="lp-cs-hero"><span className="lp-cs-big">6 hrs</span><span className="lp-cs-big-label">to matched manufacturers</span></div><div className="lp-cs-quote"><p>Meal Nest shared their box requirement with us. Within six hours we connected them with matching manufacturers, and they finalised one to take the quotation forward.</p></div><dl className="lp-cs-facts"><div><dt>Matched in</dt><dd>6 hours</dd></div><div><dt>Makers shortlisted</dt><dd>Several</dd></div><div><dt>Finalised</dt><dd>1</dd></div></dl></article></div><div className="lp-cs-controls">{["Daastaan", "Meal Nest"].map((n, i) => <button key={n} type="button" className={`lp-cs-dot${csIndex === i ? " on" : ""}`} aria-label={`Show ${n} story`} aria-current={csIndex === i} onClick={() => { setCsIndex(i); setCsPlaying(false); lpTrack("cta_click", { location: i ? "story_mealnest" : "story_daastaan" }); }} />)}<button type="button" className="lp-cs-play" onClick={() => { setCsPlaying(p => !p); lpTrack("cta_click", { location: "story_play_pause" }); }}>{csPlaying ? "Pause stories" : "Play stories"}</button></div><p className="lp-note">Results depend on specifications, quantity and the quotes received.</p></div></section>;
  return <div className="lp-page" id="top"><LpHeader />
    <main>
      <section className="lp-hero" data-lp-section="hero"><div className="lp-inner lp-hero-layout"><div className="lp-hero-copy"><p className="lp-eyebrow"><Clock3 size={16} />First quotes in 6 hours</p><h1>{intent.heading}</h1><p className="lp-description">Tell us once. Vetted factories quote you directly on WhatsApp. No middlemen, no commission.</p><div className="lp-trust"><span><MapPin />Live in Bangalore & Mumbai</span><span><ShieldCheck />40+ vetted manufacturers</span><span><Users />No middlemen</span><span><Check />No commission</span></div><img className="lp-hero-photo" src={boxPhoto.url} alt="Custom printed mailer, shipping and premium boxes" width={800} height={450} /></div><div id="lp-quote">{resume && <div className="lp-resume"><span>Your unfinished request is kept.</span><Button variant="link" className="lp-link" onClick={() => { setResume(false); toForm("resume_banner"); }}>Continue</Button></div>}<LpQuoteForm {...formProps} location="hero" compactBox={Boolean(intent.box)} /></div></div></section>
      <section className="lp-section" data-lp-section="how_it_works"><div className="lp-inner"><h2>How it works</h2><div className="lp-how-grid">{[["Tell us the box and quantity", "Pick the box type and quantity, then add your WhatsApp number. Logo and size come later.", "About 30 seconds"], ["Several vetted makers quote you", "Matched manufacturers send their price, MOQ and lead time on WhatsApp, straight from the factory.", "Within 6 hours"], ["Compare, pick the best, order direct", "Ask for a sample, then deal with your chosen maker directly. No middlemen, no commission.", "You choose"]].map(([title, text, time], i) => <div key={title} className="lp-how-item lp-how-card"><span className="lp-number lp-number-dark">{i+1}</span><div><h3>{title}</h3><p>{text}</p><span className="lp-how-time">{time}</span></div></div>)}</div></div></section>
      <section className="lp-section lp-warm" data-lp-section="sample_quote"><div className="lp-inner"><p className="lp-example-tag">Illustrative example</p><h2>Compare quotes side by side</h2><div className="lp-quote-table-wrap"><table className="lp-quote-table"><thead><tr><th scope="col">Manufacturer</th><th scope="col">Per unit</th><th scope="col">MOQ</th><th scope="col">Lead time</th></tr></thead><tbody>
        <tr><th scope="row">Maker A</th><td>₹18<span className="lp-badge">Lowest</span></td><td>1,000</td><td>12 days</td></tr>
        <tr><th scope="row">Maker B</th><td>₹22</td><td>500</td><td>7 days<span className="lp-badge">Fastest</span></td></tr>
        <tr><th scope="row">Maker C</th><td>₹24</td><td>300<span className="lp-badge">Lowest</span></td><td>10 days</td></tr>
      </tbody></table></div><p className="lp-note">Illustrative figures for a printed mailer box, not a real quote. Each badge marks a different maker, so none is crowned best. Your real quotes come from the makers matched to your box.</p>{cta("Get my quotes", "sample_quote")}</div></section>
      {manufacturers}{cases}
      <section className="lp-section lp-warm" data-lp-section="box_types"><div className="lp-inner"><h2>Pick your box type</h2><p>Tap a box to add it to your request. Pricing and minimum order depend on your specifications.</p><div className="lp-box-grid">{orderedBoxes.map(box => { const image = BOX_STYLE_IMAGES[box.image || "mailer"]; return <article className="lp-box-card" key={box.id}>{image && <img src={image.src} srcSet={image.srcSet} sizes="(min-width: 768px) 320px, 180px" width={320} height={240} alt={box.title} loading="lazy" />}<div><h3>{box.title}</h3><p>{box.use}</p><p className="lp-note">MOQ and price confirmed in quote</p><Button variant="link" className="lp-link" onClick={() => quoteBox(box.id)}>Quote this box<ArrowRight /></Button></div></article>; })}</div><div className="lp-unsure"><HelpCircle size={32} /><div><h3>Not sure which box?</h3><p className="lp-note">Tell us what you sell. We help you choose.</p><Button variant="link" className="lp-link" onClick={() => quoteBox("unsure")}>Get help choosing<ArrowRight /></Button></div></div></div></section>
      <section className="lp-section" data-lp-section="faq"><div className="lp-inner"><h2>Questions before you ask</h2><div className="lp-faq">{FAQ.map(([q,a]) => <details key={q} onToggle={e => { if ((e.currentTarget as HTMLDetailsElement).open) lpTrack("cta_click", { location: `faq_${FAQ.findIndex(f => f[0] === q) + 1}` }); }}><summary>{q}<Plus size={20} /></summary><p>{a}</p></details>)}</div><p className="lp-note">Still unsure about something?</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "faq" })}><MessageCircle />Ask us on WhatsApp</a></Button></div></section>
      <section className="lp-section lp-warm lp-bottom-section"><div className="lp-inner"><p className="lp-tagline">You build your brand. Packaging is on us.</p><h2>Get quotes from box manufacturers</h2><p>Free for brands. No commission. Compare before you decide.</p><div className="lp-bottom-form" id="lp-bottom"><LpQuoteForm {...formProps} location="bottom" /><Button variant="link" className="lp-link" onClick={() => { lpTrack("call_click", { location: "bottom" }); setSheet("callback"); }}><Phone />Prefer a call? Request a call back</Button></div></div></section>
    </main><footer className="lp-footer"><div className="lp-inner"><div><div className="lp-logo">Snaplogo<span>.</span></div><p className="lp-note">You build your brand. Packaging is on us.<br />Live in Bangalore & Mumbai<br /><a href="mailto:contact@snapit.club">contact@snapit.club</a></p></div><div><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a> · <a href="/about" target="_blank" rel="noreferrer">About</a><p className="lp-note">© 2026 Snaplogo · India · <a href="tel:+917424960090" onClick={() => lpTrack("call_click", { location: "footer" })}>{LP_DISPLAY_PHONE}</a></p></div></div></footer>
    {sticky && !sheet && <div className="lp-sticky"><span>First quotes in 6 hours</span><Button className="lp-primary" onClick={() => toForm("sticky_bar")}>Get quotes<ArrowRight /></Button></div>}
    {sticky && !sheet && <button type="button" className="lp-fab" aria-label="Open the quote form" onClick={() => { lpTrack("cta_click", { location: "sticky_icon" }); setSheet("quote"); }}><Package size={20} aria-hidden="true" />Get quotes</button>}
    <Dialog open={sheet !== null} onOpenChange={open => { if (!open && !busy) setSheet(null); }}><DialogContent className="lp-page lp-sheet"><DialogTitle>{sheet === "callback" ? "Let’s talk about your boxes" : `Quotes for ${selected?.title ?? "your box"}`}</DialogTitle><DialogDescription>Size and printing can be confirmed on WhatsApp.</DialogDescription><LpQuoteForm {...formProps} location="sheet" callback={sheet === "callback"} /></DialogContent></Dialog>
  </div>;
}
