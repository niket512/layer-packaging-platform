import { useEffect, useState, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Check, MessageCircle, Plus, ArrowRight, HelpCircle, Phone, ShieldCheck, Clock3, Users, MapPin, Factory, ExternalLink } from "lucide-react";
import { BOX_STYLE_IMAGES } from "@/components/sourcing/box-style-images";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";
import { useLpTracking, lpTrack, lpParams, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, emptyLpDraft, draftKey, lpWhatsAppUrl, LP_DISPLAY_PHONE, type LpDraft, type LpBox, type LpReceipt } from "./lp-model";
import { LpQuoteForm } from "./LpQuoteForm";
import { lpSearchIntent } from "./lp-personalization";
import { lpMakers } from "./lp-makers";
import daastaanConcept from "@/assets/daastaan-box-concept.webp";
import mealNestConcept from "@/assets/meal-nest-box-concept.webp";

const FAQ = [
  ["Is Snaplogo a factory?", "We’re a packaging sourcing team. We help you find manufacturers and compare quotes; you choose the factory you want to work with."],
  ["Does it cost anything to request quotes?", "Requesting quotes through Snaplogo is free for brands, with no commission."],
  ["What is the minimum order?", "It depends on the box, size, printing and manufacturer. Tap 500 or enter your quantity, and confirm the minimum order in each factory’s quote."],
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
  const [intent, setIntent] = useState(() => lpSearchIntent(""));
  const [makerCity, setMakerCity] = useState("All");
  const [allMakersOpen, setAllMakersOpen] = useState(false);
  const ids = useRef({ leadId: "", chatId: "" });
  const lastStep = useRef("box");
  const step = useCallback(() => lastStep.current, []);
  useLpTracking(version, `/lp/${version}`, step);
  useEffect(() => {
    let restored = emptyLpDraft(version, window.location.search);
    try { const old = JSON.parse(sessionStorage.getItem(draftKey(version)) ?? "null") as LpDraft | null; if (old) { restored = { ...restored, ...old }; setResume(Boolean(old.quantity || old.phone)); } } catch { /* fresh form */ }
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
    const hero = document.getElementById("lp-quote");
    const observer = new IntersectionObserver(entries => { const entry = entries[0]; if (entry) setSticky(!entry.isIntersecting && entry.boundingClientRect.top < 0); }, { threshold: 0 });
    if (hero) observer.observe(hero);
    return () => observer.disconnect();
  }, [version]);
  useEffect(() => { if (ready) { try { sessionStorage.setItem(draftKey(version), JSON.stringify(draft)); } catch { /* memory-only form */ } } lastStep.current = draft.phone ? "phone" : draft.quantity ? "quantity" : "box"; }, [draft, ready, version]);
  useEffect(() => { if (ready) { try { sessionStorage.setItem(`${draftKey(version)}.photos`, JSON.stringify(photos)); } catch { /* attachments remain available in memory */ } } }, [photos, ready, version]);
  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const toForm = (location: string) => { lpTrack("cta_click", { location }); document.getElementById("lp-quote")?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" }); if (location === "resume_banner") document.getElementById("lp-phone-hero")?.focus({ preventScroll: true }); };
  const quoteBox = (box: LpBox) => { setDraft(d => ({ ...d, box })); lpTrack("box_selected", { type: box, location: "box_card" }); lpTrack("cta_click", { location: "box_card" }); setSheet("quote"); };
  const selected = LP_BOXES.find(b => b.id === draft.box);
  const orderedBoxes = [...LP_BOXES.filter(b => b.image)].sort((a, b) => Number(b.id === draft.box) - Number(a.id === draft.box));
  const formProps = { draft, setDraft, photos, setPhotos, version, ...ids.current, busy, setBusy, editingReceipt };
  const cta = (text: string, location: string) => <Button className="lp-primary" onClick={() => toForm(location)}>{text}<ArrowRight /></Button>;
  const allMakers = lpMakers();
  const shownMakers = allMakers.filter(m => makerCity === "All" || m.city === makerCity);
  const manufacturers = <section className="lp-section lp-warm" data-lp-section="proof"><div className="lp-inner"><div className="lp-section-head"><p className="lp-tag">Manufacturer directory</p><h2>Box makers in Bangalore & Mumbai</h2><p>A sample of listed manufacturers. We match your request to makers like these and confirm capability, MOQ and price in each quote.</p></div><div className="lp-city-tabs" role="group" aria-label="Manufacturer city">{(["All", "Bangalore", "Mumbai"] as const).map(city => <Button key={city} variant="outline" className="lp-option" aria-pressed={makerCity === city} onClick={() => setMakerCity(city)}>{city}<span className="lp-count">{city === "All" ? allMakers.length : allMakers.filter(m => m.city === city).length}</span></Button>)}</div><ul className="lp-maker-list">{(allMakersOpen ? shownMakers : shownMakers.slice(0, 4)).map(m => <li className="lp-maker-card" key={m.name}><span className="lp-maker-avatar" aria-hidden="true"><Factory size={20} /></span><div className="lp-maker-body"><div className="lp-maker-top"><div className="lp-maker-title"><h3>{m.name}</h3><p><MapPin size={13} aria-hidden="true" />{m.area ? `${m.area}, ${m.city}` : m.city}</p></div><span className="lp-listed"><Check size={12} aria-hidden="true" />Listed</span></div><p className="lp-maker-summary">{m.summary}</p>{m.tags.length > 0 && <div className="lp-maker-tags">{m.tags.map(t => <span key={t}>{t}</span>)}</div>}<div className="lp-maker-foot"><span>{m.moq ? `MOQ: ${m.moq.charAt(0).toUpperCase()}${m.moq.slice(1)}` : "MOQ confirmed in quote"}</span><a href={m.website} target="_blank" rel="noreferrer" aria-label={`Visit ${m.name} website`}>Website<ExternalLink size={13} aria-hidden="true" /></a></div></div></li>)}</ul>{!allMakersOpen && shownMakers.length > 4 && <Button variant="outline" className="lp-option lp-more" onClick={() => setAllMakersOpen(true)}>Show all {shownMakers.length} makers</Button>}<p className="lp-note">Listings come from public business information; a listing is not a Snaplogo quality guarantee.</p><div className="lp-section-actions">{cta("Get quotes from makers like these", "makers")}<Button asChild variant="link" className="lp-link"><a href="/manufacturer-network" target="_blank" rel="noreferrer">Browse the full directory ↗</a></Button></div></div></section>;
  const caseStudy = (c: { name: string; image: string; alt: string; product: string; metrics: [string, string][]; challenge: string; approach: string; outcome: string }) => <article className="lp-study" key={c.name}><div className="lp-study-media"><img src={c.image} width={1000} height={667} loading="lazy" alt={c.alt} /><span>Brand-inspired concept, not the actual packaging</span></div><div className="lp-study-body"><div className="lp-study-meta"><span className="lp-study-logo">{c.name}</span><span>{c.product}</span></div><dl className="lp-study-metrics">{c.metrics.map(([value, label]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl><dl className="lp-study-story"><div><dt>Challenge</dt><dd>{c.challenge}</dd></div><div><dt>What we did</dt><dd>{c.approach}</dd></div><div><dt>Outcome</dt><dd>{c.outcome}</dd></div></dl></div></article>;
  const cases = <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><div className="lp-section-head"><p className="lp-tag">Case studies</p><h2>How brands found their box makers</h2></div><div className="lp-study-grid">{[
    { name: "Daastaan", image: daastaanConcept, alt: "Brand-inspired Daastaan printed mailer box concept with heritage spice illustrations", product: "Custom printed boxes", metrics: [["~50%", "lower than earlier quote"], ["1", "manufacturer selected"]], challenge: "Daastaan needed custom printed boxes and had an earlier quote it wanted to improve on.", approach: "Our sourcing team shared the requirement with matched box manufacturers and compared what came back.", outcome: "Daastaan found a manufacturer at almost 50% less than its earlier quoted price." },
    { name: "Meal Nest", image: mealNestConcept, alt: "Brand-inspired Meal Nest delivery box concept with green botanical artwork", product: "Custom boxes", metrics: [["6 hrs", "to matched manufacturers"], ["1", "finalized for quotation"]], challenge: "Meal Nest wanted to reach suitable box manufacturers quickly.", approach: "We matched the request with manufacturers and shared them within six hours.", outcome: "Meal Nest reviewed the options and finalized one manufacturer for quotation." },
  ].map(c => caseStudy(c as Parameters<typeof caseStudy>[0]))}</div><p className="lp-note">Results depend on specifications, quantity and the quotes received.</p></div></section>;
  return <div className="lp-page" id="top"><LpHeader />
    <main>
      <section className="lp-hero" data-lp-section="hero"><div className="lp-inner lp-hero-layout"><div className="lp-hero-copy"><p className="lp-eyebrow"><Users size={16} />Your packaging sourcing team</p><h1>{intent.heading}</h1><p className="lp-description">Connect quickly with multiple manufacturers. Our sourcing agents help you compare quotes on WhatsApp within 6 hours.</p><div className="lp-trust"><span><ShieldCheck />40+ vetted factories</span><span><Clock3 />Quotes in 6 hours</span><span><Check />Free · no commission</span></div><img className="lp-hero-photo" src={boxPhoto.url} alt="Custom printed mailer, shipping and premium boxes" width={800} height={450} /></div><div id="lp-quote">{resume && <div className="lp-resume"><span>Your unfinished request is kept.</span><Button variant="link" className="lp-link" onClick={() => { setResume(false); toForm("resume_banner"); }}>Continue</Button></div>}<LpQuoteForm {...formProps} location="hero" /></div></div></section>
      <section className="lp-section" data-lp-section="how_it_works"><div className="lp-inner"><h2>How it works</h2><div className="lp-how-grid">{[["Tell us the box and quantity", "Pick the box type and quantity, then add your WhatsApp number. Logo and size come later.", "About 30 seconds"], ["Several vetted makers quote you", "Compare the price, MOQ and lead time from manufacturers matched to your box.", "Within 6 hours"], ["Compare, pick the best, order direct", "Ask for a sample, then deal with your chosen maker directly. No middlemen, no commission.", "You choose"]].map(([title, text, time], i) => <div key={title} className="lp-how-item"><span className="lp-number">{i+1}</span><div><h3>{title}</h3><p>{text}</p><small>{time}</small></div></div>)}</div></div></section>
      {manufacturers}{cases}
      <section className="lp-section lp-warm" data-lp-section="box_types"><div className="lp-inner"><h2>Pick your box type</h2><p>Tap a box to add it to your request. Pricing and minimum order depend on your specifications.</p><div className="lp-box-grid">{orderedBoxes.map(box => { const image = BOX_STYLE_IMAGES[box.image || "mailer"]; return <article className="lp-box-card" key={box.id}>{image && <img src={image.src} srcSet={image.srcSet} sizes="(min-width: 768px) 320px, 180px" width={320} height={240} alt={box.title} loading="lazy" />}<div><h3>{box.title}</h3><p>{box.use}</p><p>Custom size & printing</p><Button variant="link" className="lp-link" onClick={() => quoteBox(box.id)}>Quote this box<ArrowRight /></Button></div></article>; })}</div><div className="lp-unsure"><HelpCircle size={32} /><div><h3>Not sure which box?</h3><p className="lp-note">Tell us what you sell. We help you choose.</p><Button variant="link" className="lp-link" onClick={() => quoteBox("unsure")}>Get help choosing<ArrowRight /></Button></div></div></div></section>
      <section className="lp-section" data-lp-section="faq"><div className="lp-inner"><h2>Questions before you ask</h2><div className="lp-faq">{FAQ.map(([q,a]) => <details key={q}><summary>{q}<Plus size={20} /></summary><p>{a}</p></details>)}</div><p className="lp-note">Still unsure about something?</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "faq" })}><MessageCircle />Ask us on WhatsApp</a></Button></div></section>
      <section className="lp-section lp-warm lp-bottom-section"><div className="lp-inner"><h2>Get quotes from box manufacturers</h2><p>Free for brands. No commission. Compare before you decide.</p><div className="lp-bottom-form"><LpQuoteForm {...formProps} location="bottom" /><Button variant="link" className="lp-link" onClick={() => { lpTrack("call_click", { location: "bottom" }); setSheet("callback"); }}><Phone />Prefer a call? Request a call back</Button></div></div></section>
    </main><footer className="lp-footer"><div className="lp-inner"><div><div className="lp-logo">Snaplogo<span>.</span></div><p className="lp-note">Packaging sourcing · India<br /><a href="mailto:contact@snapit.club">contact@snapit.club</a></p></div><div><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a> · <a href="/about" target="_blank" rel="noreferrer">About</a><p className="lp-note">© 2026 Snaplogo · India · <a href="tel:+917424960090" onClick={() => lpTrack("call_click", { location: "footer" })}>{LP_DISPLAY_PHONE}</a></p></div></div></footer>
    {sticky && !sheet && <div className="lp-sticky"><span>Free · Quotes in 6 hours</span><Button className="lp-primary" onClick={() => toForm("sticky_bar")}>Get quotes<ArrowRight /></Button></div>}
    <Dialog open={sheet !== null} onOpenChange={open => { if (!open && !busy) setSheet(null); }}><DialogContent className="lp-page lp-sheet"><DialogTitle>{sheet === "callback" ? "Let’s talk about your boxes" : `Quotes for ${selected?.title ?? "your box"}`}</DialogTitle><DialogDescription>Size and printing can be confirmed later.</DialogDescription><LpQuoteForm {...formProps} location="sheet" callback={sheet === "callback"} /></DialogContent></Dialog>
  </div>;
}
