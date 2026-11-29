import { useEffect, useState, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Check, MessageCircle, Plus, ArrowRight, HelpCircle, ShieldCheck, Phone } from "lucide-react";
import { BOX_STYLE_IMAGES } from "@/components/sourcing/box-style-images";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";
import { useLpTracking, lpTrack, lpParams, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, emptyLpDraft, draftKey, lpWhatsAppUrl, type LpDraft, type LpBox } from "./lp-model";
import { LpQuoteForm } from "./LpQuoteForm";

const FAQ = [
  ["Do you take a commission or add a margin?", "No. Snaplogo takes no commission and adds nothing to the factory’s price. You deal with the manufacturer directly. [CONFIRM]"],
  ["How do you choose the manufacturers?", "Every factory is checked for [YOUR CHECKS] before it can quote. Only vetted factories that fit your box are matched to your request."],
  ["What is the minimum order?", "It depends on the box. Most mailer boxes start at [N] pieces and corrugated boxes at [N]. Each factory states its own minimum in its quote, so you can compare."],
  ["Can you print my logo and artwork?", "Yes. After you submit, share your logo and box size on WhatsApp. Printing requirements can be included in your quotation."],
  ["Can I see a sample first?", "Ask for a sample before you order. Sample cost and time depend on the factory. [CONFIRM]"],
  ["How long does production take?", "Usually [N] days after you approve the artwork. Each quote states its own lead time."],
  ["Do I get a GST invoice?", "The factory bills you with a GST invoice. [CONFIRM]"],
  ["Who sees my number?", "[VERIFY: Only Snaplogo calls you — we never share your number with factories.]"],
];
export function LpHeader() { return <header className="lp-header"><div className="lp-inner"><a className="lp-logo" href="#top" aria-label="Snaplogo">Snaplogo<span>.</span></a><Button asChild className="lp-chat"><a href={lpWhatsAppUrl()} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "header" })}><MessageCircle />Chat</a></Button></div></header>; }
export function LpLandingPage({ version }: { version: LpVersion }) {
  const [draft, setDraft] = useState<LpDraft>(() => emptyLpDraft(version));
  const [photos, setPhotos] = useState<string[]>([]);
  const [ready, setReady] = useState(false);
  const [resume, setResume] = useState(false);
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState<"quote" | "callback" | null>(null);
  const [sticky, setSticky] = useState(false);
  const [city, setCity] = useState("");
  const ids = useRef({ leadId: "", chatId: "" });
  const lastStep = useRef("box");
  const step = useCallback(() => lastStep.current, []);
  useLpTracking(version, `/lp/${version}`, step);
  useEffect(() => {
    let restored = emptyLpDraft(version, window.location.search);
    try { const old = JSON.parse(sessionStorage.getItem(draftKey(version)) ?? "null") as LpDraft | null; if (old) { restored = { ...restored, ...old }; setResume(Boolean(old.quantity || old.phone)); } } catch { /* fresh form */ }
    // An explicit ad box type wins over an older draft, while other draft fields remain editable.
    if (!new URLSearchParams(window.location.search).has("edit") && ["bt", "kw", "utm_term"].some(key => new URLSearchParams(window.location.search).has(key))) restored.box = emptyLpDraft(version, window.location.search).box;
    const cityParam = new URLSearchParams(window.location.search).get("city");
    // Only the cities already stated as served in the review brief are named in the heading.
    const supportedCity = ["Mumbai", "Bangalore"].find(c => c.toLowerCase() === cityParam?.toLowerCase()) ?? "";
    setCity(supportedCity); if (supportedCity && !restored.city) restored.city = supportedCity;
    ids.current = { leadId: crypto.randomUUID(), chatId: crypto.randomUUID() };
    setDraft(restored); setReady(true); lpParams();
    lpTrack("step_viewed", { step: "box", location: "hero" });
    const hero = document.getElementById("lp-quote");
    const observer = new IntersectionObserver(entries => { const entry = entries[0]; if (entry) setSticky(!entry.isIntersecting && entry.boundingClientRect.top < 0); }, { threshold: 0 });
    if (hero) observer.observe(hero);
    return () => observer.disconnect();
  }, [version]);
  useEffect(() => { if (ready) { try { sessionStorage.setItem(draftKey(version), JSON.stringify(draft)); } catch { /* memory-only form */ } } lastStep.current = draft.phone ? "phone" : draft.quantity ? "quantity" : "box"; }, [draft, ready, version]);
  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const toForm = (location: string) => { lpTrack("cta_click", { location }); document.getElementById("lp-quote")?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" }); };
  const quoteBox = (box: LpBox) => { setDraft(d => ({ ...d, box })); lpTrack("box_selected", { type: box, location: "box_card" }); lpTrack("cta_click", { location: "box_card" }); setSheet("quote"); };
  const selected = LP_BOXES.find(b => b.id === draft.box);
  const headingType = selected && selected.id !== "unsure" ? `${selected.id === "carton" ? "carton" : selected.label.toLowerCase()} box` : "box";
  const orderedBoxes = [...LP_BOXES.filter(b => b.image)].sort((a, b) => Number(b.id === draft.box) - Number(a.id === draft.box));
  const formProps = { draft, setDraft, photos, setPhotos, version, ...ids.current, busy, setBusy };
  const cta = (text: string, location: string) => <Button className="lp-primary" onClick={() => toForm(location)}>{text}<ArrowRight /></Button>;
  const manufacturers = <section className="lp-section lp-warm" data-lp-section="proof"><div className="lp-inner"><h2>Top manufacturers, vetted by Snaplogo</h2><p>You deal with the factory directly. We take no commission and there are no middlemen.</p><div className="lp-maker-grid">{[1, 2, 3, 4].map(n => <article key={n} className="lp-maker"><div className="lp-maker-head"><h3><mark>[Maker name]</mark></h3><span className="lp-vetted"><ShieldCheck size={14} />Vetted</span></div><p className="lp-note">[City] · Makes [box types]</p><p className="lp-note">MOQ <mark>[N]</mark> · Replies in about <mark>[N]</mark> h</p></article>)}</div><p className="lp-note"><mark>[Show names, city, products and MOQ only. No phone, website or address. Get each maker’s OK first.]</mark></p><div className="lp-vetting"><h3>What “vetted” means</h3><p>Every factory is checked for <mark>[YOUR CHECKS]</mark> before it can quote.</p><p className="lp-note"><mark>[N]</mark> h · Median time to first quote</p></div>{cta("Get quotes from makers like these", "manufacturers")}<div><Button asChild variant="link" className="lp-link"><a href="/manufacturer-network" target="_blank" rel="noreferrer">Browse all listed manufacturers ↗</a></Button></div></div></section>;
  const brands = <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><h3 className="lp-centred">Brands source their packaging through Snaplogo</h3><div className="lp-brand-grid">{[1,2,3,4,5,6].map(n => <div key={n}><mark>[Brand logo]</mark></div>)}</div><p className="lp-note lp-centred"><mark>[Swap names for real logos. Get each brand’s OK first.]</mark></p></div></section>;
  return <div className="lp-page" id="top"><LpHeader />
    <main>
      <section className="lp-hero" data-lp-section="hero"><div className="lp-inner lp-hero-layout"><div className="lp-hero-copy"><h1>Compare quotes from top {headingType} manufacturers{city ? ` in ${city}` : ""}<span className="lp-speed">First quotes in 6 hours</span></h1><p className="lp-description">Choose a box and a quantity. Compare manufacturer prices, MOQs and lead times on WhatsApp, and deal with your chosen factory directly.</p><div className="lp-trust"><span><Check />[VERIFY: 40+] vetted manufacturers</span><span><Check />No middlemen</span><span><Check />No commission</span></div><div className="lp-prices"><span>From ₹<mark>[N]</mark>/box</span><span>MOQ <mark>[N]</mark> pcs</span><span><mark>[N]</mark>-day lead time</span></div><img className="lp-hero-photo" src={boxPhoto.url} alt="Custom printed mailer, shipping and premium boxes" width={800} height={450} /></div><div id="lp-quote">{resume && <div className="lp-resume"><span>Your unfinished request is kept.</span><Button variant="link" className="lp-link" onClick={() => { setResume(false); lpTrack("cta_click", { location: "resume_banner" }); }}>Continue</Button></div>}<LpQuoteForm {...formProps} location="hero" /><p className="lp-note lp-centred lp-after-form">Typical first quote: within 6 hours</p></div></div></section>
      {version === "b" ? <>{manufacturers}{brands}</> : <>{brands}{manufacturers}</>}
      <section className="lp-section" data-lp-section="how_it_works"><div className="lp-inner"><h2>How it works</h2><div className="lp-how-grid">{[["Tell us the box and quantity", "Pick the box type and quantity, then add your WhatsApp number. Logo and size come later.", "About 30 seconds"], ["Several vetted makers quote you", "Compare the price, MOQ and lead time from manufacturers matched to your box.", "Within 6 hours"], ["Compare, pick the best, order direct", "Ask for a sample, then deal with your chosen maker directly. No middlemen, no commission.", "You choose"]].map(([title, text, time], i) => <div key={title} className="lp-how-item"><span className="lp-number">{i+1}</span><div><h3>{title}</h3><p>{text}</p><small>{time}</small></div></div>)}</div></div></section>
      <section className="lp-section lp-warm" id="lp-sample" data-lp-section="proof"><div className="lp-inner"><p className="lp-note">Illustrative example</p><h2>Compare quotes side by side</h2><div className="lp-table-wrap"><table className="lp-table"><thead><tr><th>Manufacturer</th><th>Per unit</th><th>MOQ</th><th>Lead time</th></tr></thead><tbody>{["A", "B", "C"].map(m => <tr key={m}><td>Maker {m}{m === "A" && <div className="lp-vetted">Best fit</div>}</td><td>₹ <mark>[N]</mark></td><td><mark>[N]</mark></td><td><mark>[N]</mark> days</td></tr>)}</tbody></table></div><p className="lp-note">Illustration only. Your real quotes come from the makers matched to your box.</p>{cta("Get my quotes", "sample_quote")}</div></section>
      <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><p className="lp-note">Success story</p><h2>How <mark>[Brand]</mark> found its box maker</h2><div className="lp-case"><div><img className="lp-case-photo" src={boxPhoto.url} alt="Box design examples; not a customer project" width={800} height={500} loading="lazy" /><p className="lp-note"><mark>[Photo of the finished boxes]</mark></p></div><div className="lp-case-copy"><h3><mark>[Brand logo]</mark></h3><p>[Box type] · [Quantity]</p><div className="lp-stats"><div><strong>[N]</strong><span>quotes received</span></div><div><strong>[N]</strong><span>hours to first quote</span></div><div><strong>[N]%</strong><span>saved on the earlier price</span></div></div><p><b>The need.</b> <mark>[One line: what the brand needed]</mark></p><p><b>What happened.</b> <mark>[One line: how many makers quoted and how the brand chose]</mark></p><p><b>The result.</b> <mark>[One line: price, lead time and first order]</mark></p><blockquote>“<mark>[One line from the founder, with their permission]</mark>”<p className="lp-note">[Name, role, brand]</p></blockquote>{cta("Get quotes the same way", "success_story")}</div></div></div></section>
      <section className="lp-section" data-lp-section="box_types"><div className="lp-inner"><h2>Pick your box type</h2><p>Tap a box and we add it to your request. Prices are per box at the lowest quantity.</p><div className="lp-box-grid">{orderedBoxes.map(box => { const image = BOX_STYLE_IMAGES[box.image || "mailer"]; return <article className="lp-box-card" key={box.id}>{image && <img src={image.src} srcSet={image.srcSet} sizes="(min-width: 768px) 320px, 180px" width={320} height={240} alt={box.title} loading="lazy" />}<div><h3>{box.title}</h3><p>{box.use}</p><p>From ₹<mark>[N]</mark> · MOQ <mark>[N]</mark></p><Button variant="link" className="lp-link" onClick={() => quoteBox(box.id)}>Quote this box<ArrowRight /></Button></div></article>; })}</div><div className="lp-unsure"><HelpCircle size={32} /><div><h3>Not sure which box?</h3><p className="lp-note">Tell us what you sell. We help you choose.</p><Button variant="link" className="lp-link" onClick={() => quoteBox("unsure")}>Get help choosing<ArrowRight /></Button></div></div></div></section>
      <section className="lp-section" data-lp-section="faq"><div className="lp-inner"><h2>Questions before you ask</h2><div className="lp-faq">{FAQ.map(([q,a]) => <details key={q}><summary>{q}<Plus size={20} /></summary><p>{a}</p></details>)}</div><p className="lp-note">Still unsure about something?</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "faq" })}><MessageCircle />Ask us on WhatsApp</a></Button></div></section>
      <section className="lp-section lp-warm lp-bottom-section"><div className="lp-inner"><h2>Get quotes from top manufacturers</h2><p>Free, no commission, and <mark>[VERIFY: No obligation to order]</mark>.</p><div className="lp-bottom-form"><LpQuoteForm {...formProps} location="bottom" /><Button variant="link" className="lp-link" onClick={() => { lpTrack("call_click", { location: "bottom" }); setSheet("callback"); }}><Phone />Prefer a call? Request a call back</Button></div></div></section>
    </main><footer className="lp-footer"><div className="lp-inner"><div><div className="lp-logo">Snaplogo<span>.</span></div><p className="lp-note">[Company legal name] · [Registered address]<br />GSTIN [GSTIN]</p></div><div><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a> · <a href="/about" target="_blank" rel="noreferrer">About</a><p className="lp-note">© 2026 Snaplogo · India · [VERIFY: +91 number]</p></div></div></footer>
    {sticky && !sheet && <div className="lp-sticky"><span>Free · Quotes in 6 hours</span><Button className="lp-primary" onClick={() => toForm("sticky_bar")}>Get quotes<ArrowRight /></Button></div>}
    <Dialog open={sheet !== null} onOpenChange={open => { if (!open && !busy) setSheet(null); }}><DialogContent className="lp-page lp-sheet"><DialogTitle>{sheet === "callback" ? "Let’s talk about your boxes" : `Quotes for ${selected?.title ?? "your box"}`}</DialogTitle><DialogDescription>Size and printing can be confirmed later.</DialogDescription><LpQuoteForm {...formProps} location="sheet" callback={sheet === "callback"} /></DialogContent></Dialog>
  </div>;
}