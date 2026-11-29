import { useEffect, useState, useRef, useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { Check, MessageCircle, Plus, ArrowRight, HelpCircle, Box, Phone } from "lucide-react";
import { BOX_STYLE_IMAGES } from "@/components/sourcing/box-style-images";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";
import { useLpTracking, lpTrack, lpParams, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, emptyLpDraft, draftKey, lpWhatsAppUrl, LP_DISPLAY_PHONE, type LpDraft, type LpBox, type LpReceipt } from "./lp-model";
import { LpQuoteForm } from "./LpQuoteForm";

const FAQ = [
  ["Is Snaplogo a factory?", "We’re a packaging sourcing team. We help you find manufacturers and compare quotes; you choose the factory you want to work with."],
  ["Does it cost anything to request quotes?", "Requesting quotes through Snaplogo is free for brands, with no commission."],
  ["What is the minimum order?", "It depends on the box, size, printing and manufacturer. Select your approximate quantity or Not sure, and confirm the minimum order in each factory’s quote."],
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
  useEffect(() => { if (ready) { try { sessionStorage.setItem(`${draftKey(version)}.photos`, JSON.stringify(photos)); } catch { /* attachments remain available in memory */ } } }, [photos, ready, version]);
  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const toForm = (location: string) => { lpTrack("cta_click", { location }); document.getElementById("lp-quote")?.scrollIntoView({ behavior: reducedMotion() ? "auto" : "smooth", block: "start" }); if (location === "resume_banner") document.getElementById("lp-phone-hero")?.focus({ preventScroll: true }); };
  const quoteBox = (box: LpBox) => { setDraft(d => ({ ...d, box })); lpTrack("box_selected", { type: box, location: "box_card" }); lpTrack("cta_click", { location: "box_card" }); setSheet("quote"); };
  const selected = LP_BOXES.find(b => b.id === draft.box);
  const headingType = selected && selected.id !== "unsure" ? `${selected.id === "carton" ? "carton" : selected.label.toLowerCase()} box` : "box";
  const orderedBoxes = [...LP_BOXES.filter(b => b.image)].sort((a, b) => Number(b.id === draft.box) - Number(a.id === draft.box));
  const formProps = { draft, setDraft, photos, setPhotos, version, ...ids.current, busy, setBusy, editingReceipt };
  const cta = (text: string, location: string) => <Button className="lp-primary" onClick={() => toForm(location)}>{text}<ArrowRight /></Button>;
  const manufacturers = <section className="lp-section lp-warm" data-lp-section="proof"><div className="lp-inner"><h2>Find manufacturers for your box</h2><p>Match the box you need with the right kind of manufacturer, then compare your options.</p><div className="lp-maker-grid">{[{ type: "Shipping boxes", text: "Corrugated cartons for packing, storage and courier deliveries.", box: "corrugated" }, { type: "Branded mailers", text: "Custom mailer boxes for D2C orders and unboxing.", box: "mailer" }, { type: "Retail packaging", text: "Product cartons and counter displays for your retail range.", box: "carton" }, { type: "Premium & gifting", text: "Rigid and gift boxes for premium products and hampers.", box: "rigid" }].map(item => <article key={item.type} className="lp-maker"><div className="lp-maker-head"><h3>{item.type}</h3><Box size={20} /></div><p className="lp-note">{item.text}</p><Button variant="link" className="lp-link" onClick={() => quoteBox(item.box as LpBox)}>Request quotes<ArrowRight /></Button></article>)}</div><div className="lp-vetting"><h3>Your requirement, matched to manufacturers</h3><p>Share the box type and quantity. Size, printing and other details can be confirmed with the sourcing team.</p></div>{cta("Get matched with manufacturers", "manufacturers")}<div><Button asChild variant="link" className="lp-link"><a href="/manufacturer-network" target="_blank" rel="noreferrer">Browse all listed manufacturers ↗</a></Button></div></div></section>;
  const brands = <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><h3 className="lp-centred">One request. A clearer comparison.</h3><div className="lp-brand-grid">{["Price per box", "Minimum order", "Printing options", "Production time", "Sample availability", "GST & delivery"].map(label => <div key={label}>{label}</div>)}</div><p className="lp-note lp-centred">Compare the details that matter before you choose your manufacturer.</p></div></section>;
  return <div className="lp-page" id="top"><LpHeader />
    <main>
      <section className="lp-hero" data-lp-section="hero"><div className="lp-inner lp-hero-layout"><div className="lp-hero-copy"><h1>Compare quotes from {headingType} manufacturers{city ? ` in ${city}` : ""}<span className="lp-speed">First quotes in 6 hours</span></h1><p className="lp-description">Choose a box and a quantity. Compare manufacturer prices, MOQs and lead times on WhatsApp, and deal with your chosen factory directly.</p><div className="lp-trust"><span><Check />40+ vetted manufacturers</span><span><Check />No middlemen</span><span><Check />No commission</span></div><div className="lp-prices"><span>Custom size & print</span><span>Approximate details welcome</span><span>Free quote request</span></div><img className="lp-hero-photo" src={boxPhoto.url} alt="Custom printed mailer, shipping and premium boxes" width={800} height={450} /></div><div id="lp-quote">{resume && <div className="lp-resume"><span>Your unfinished request is kept.</span><Button variant="link" className="lp-link" onClick={() => { setResume(false); toForm("resume_banner"); }}>Continue</Button></div>}<LpQuoteForm {...formProps} location="hero" /><p className="lp-note lp-centred lp-after-form">Typical first quote: within 6 hours</p></div></div></section>
      {version === "b" ? <>{manufacturers}{brands}</> : <>{brands}{manufacturers}</>}
      <section className="lp-section" data-lp-section="how_it_works"><div className="lp-inner"><h2>How it works</h2><div className="lp-how-grid">{[["Tell us the box and quantity", "Pick the box type and quantity, then add your WhatsApp number. Logo and size come later.", "About 30 seconds"], ["Several vetted makers quote you", "Compare the price, MOQ and lead time from manufacturers matched to your box.", "Within 6 hours"], ["Compare, pick the best, order direct", "Ask for a sample, then deal with your chosen maker directly. No middlemen, no commission.", "You choose"]].map(([title, text, time], i) => <div key={title} className="lp-how-item"><span className="lp-number">{i+1}</span><div><h3>{title}</h3><p>{text}</p><small>{time}</small></div></div>)}</div></div></section>
      <section className="lp-section lp-warm" id="lp-sample" data-lp-section="proof"><div className="lp-inner"><p className="lp-note">Illustrative example — not a live quotation</p><h2>Compare quotes side by side</h2><p>Printed mailer box · 9 × 6 × 3 in · 1,000 pieces</p><div className="lp-table-wrap"><table className="lp-table"><thead><tr><th>Manufacturer</th><th>Per unit</th><th>Quantity</th><th>Lead time</th></tr></thead><tbody>{[{ maker: "A", price: 22, days: 12 }, { maker: "B", price: 25, days: 10 }, { maker: "C", price: 28, days: 7 }].map(quote => <tr key={quote.maker}><td>Example factory {quote.maker}</td><td>₹{quote.price}</td><td>1,000</td><td>{quote.days} days</td></tr>)}</tbody></table></div><p className="lp-note">Made-up figures to show how comparison works, not actual factory prices or an offer. GST, shipping and tooling are excluded. Confirm all charges in your real quotes.</p>{cta("Get my quotes", "sample_quote")}</div></section>
      <section className="lp-section" data-lp-section="proof"><div className="lp-inner"><p className="lp-note">An example sourcing journey</p><h2>From an idea to a box request</h2><div className="lp-case"><div><img className="lp-case-photo" src={boxPhoto.url} alt="Corrugated box reference" width={800} height={500} loading="lazy" /></div><div className="lp-case-copy"><h3>A new brand needs 1,000 mailer boxes</h3><p><b>Start simply.</b> Choose Mailer, select 500–2,000 and add a WhatsApp number. An exact size or finished design is not needed to start.</p><p><b>Add context.</b> Share a logo, reference photo or approximate dimensions when available.</p><p><b>Compare the details.</b> Review price, quantity, printing and lead time, then ask your chosen manufacturer about samples and the final delivered cost.</p><p className="lp-note">Illustrative journey, not a customer testimonial or a guarantee of savings.</p>{cta("Start my box request", "example_journey")}</div></div></div></section>
      <section className="lp-section" data-lp-section="box_types"><div className="lp-inner"><h2>Pick your box type</h2><p>Tap a box to add it to your request. Pricing and minimum order depend on your specifications.</p><div className="lp-box-grid">{orderedBoxes.map(box => { const image = BOX_STYLE_IMAGES[box.image || "mailer"]; return <article className="lp-box-card" key={box.id}>{image && <img src={image.src} srcSet={image.srcSet} sizes="(min-width: 768px) 320px, 180px" width={320} height={240} alt={box.title} loading="lazy" />}<div><h3>{box.title}</h3><p>{box.use}</p><p>Custom size & printing</p><Button variant="link" className="lp-link" onClick={() => quoteBox(box.id)}>Quote this box<ArrowRight /></Button></div></article>; })}</div><div className="lp-unsure"><HelpCircle size={32} /><div><h3>Not sure which box?</h3><p className="lp-note">Tell us what you sell. We help you choose.</p><Button variant="link" className="lp-link" onClick={() => quoteBox("unsure")}>Get help choosing<ArrowRight /></Button></div></div></div></section>
      <section className="lp-section" data-lp-section="faq"><div className="lp-inner"><h2>Questions before you ask</h2><div className="lp-faq">{FAQ.map(([q,a]) => <details key={q}><summary>{q}<Plus size={20} /></summary><p>{a}</p></details>)}</div><p className="lp-note">Still unsure about something?</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "faq" })}><MessageCircle />Ask us on WhatsApp</a></Button></div></section>
      <section className="lp-section lp-warm lp-bottom-section"><div className="lp-inner"><h2>Get quotes from box manufacturers</h2><p>Free for brands. No commission. Compare before you decide.</p><div className="lp-bottom-form"><LpQuoteForm {...formProps} location="bottom" /><Button variant="link" className="lp-link" onClick={() => { lpTrack("call_click", { location: "bottom" }); setSheet("callback"); }}><Phone />Prefer a call? Request a call back</Button></div></div></section>
    </main><footer className="lp-footer"><div className="lp-inner"><div><div className="lp-logo">Snaplogo<span>.</span></div><p className="lp-note">Packaging sourcing · India<br /><a href="mailto:contact@snapit.club">contact@snapit.club</a></p></div><div><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a> · <a href="/about" target="_blank" rel="noreferrer">About</a><p className="lp-note">© 2026 Snaplogo · India · <a href="tel:+917424960090" onClick={() => lpTrack("call_click", { location: "footer" })}>{LP_DISPLAY_PHONE}</a></p></div></div></footer>
    {sticky && !sheet && <div className="lp-sticky"><span>Free · Quotes in 6 hours</span><Button className="lp-primary" onClick={() => toForm("sticky_bar")}>Get quotes<ArrowRight /></Button></div>}
    <Dialog open={sheet !== null} onOpenChange={open => { if (!open && !busy) setSheet(null); }}><DialogContent className="lp-page lp-sheet"><DialogTitle>{sheet === "callback" ? "Let’s talk about your boxes" : `Quotes for ${selected?.title ?? "your box"}`}</DialogTitle><DialogDescription>Size and printing can be confirmed later.</DialogDescription><LpQuoteForm {...formProps} location="sheet" callback={sheet === "callback"} /></DialogContent></Dialog>
  </div>;
}
