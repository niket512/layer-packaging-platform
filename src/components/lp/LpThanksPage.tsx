import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { CheckCircle2, MessageCircle, Download, Check, ArrowRight, Loader2 } from "lucide-react";
import { useLpTracking, lpTrack, lpQuery, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, LP_PHONE, LP_DISPLAY_PHONE, lpWhatsAppUrl, saveLpChat, storeLpReceipt, extraDetailsMessage, draftKey, type LpReceipt } from "./lp-model";
import { LpHeader } from "./LpLandingPage";
import { canFireLpConversion } from "./lp-conversion";

type Receipt = LpReceipt;
export function LpThanksPage() {
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [name, setName] = useState("");
  const [city, setCity] = useState("");
  const [size, setSize] = useState({ length: "", width: "", height: "" });
  const [printing, setPrinting] = useState("");
  const [status, setStatus] = useState("");
  const [saving, setSaving] = useState(false);
  const consumed = useRef(false);
  const lastStep = () => "saved";
  useLpTracking(receipt?.version ?? "a", "/lp/thanks", lastStep);
  useEffect(() => {
    if (consumed.current) return;
    consumed.current = true;
    let saved: Receipt | null = null;
    try { saved = JSON.parse(sessionStorage.getItem("snaplogo.lp.thanks") ?? "null") as Receipt | null; } catch { /* no saved enquiry */ }
    if (saved && saved.leadId && saved.draft && (saved.version === "a" || saved.version === "b")) {
      setReceipt(saved); setName(saved.draft.name); setCity(saved.draft.city);
      if (saved.extra) { setSize({ length: saved.extra.length, width: saved.extra.width, height: saved.extra.height }); setPrinting(saved.extra.printing); }
      const sendTo = import.meta.env["VITE_LP_GOOGLE_ADS_SEND_TO"] ?? "";
      if (canFireLpConversion(saved, sendTo)) {
        const w = window as Window & { dataLayer?: unknown[]; gtag?: (...args: unknown[]) => void };
        const emit = w.gtag ?? ((...args: unknown[]) => { w.dataLayer ??= []; w.dataLayer.push(args); });
        emit("event", "conversion", { send_to: sendTo, transaction_id: saved.leadId });
      }
      // Consume the receipt once, including internal reviews and unconfigured conversions.
      try { storeLpReceipt({ ...saved, pending: false }); } catch { /* memory guard still prevents duplicate events */ }
    }
    setLoaded(true);
  }, []);
  const saveNumber = () => {
    const vcard = `BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Snaplogo\r\nORG:Snaplogo\r\nTEL;TYPE=CELL:+${LP_PHONE}\r\nEND:VCARD\r\n`;
    const url = URL.createObjectURL(new Blob([vcard], { type: "text/vcard" }));
    const a = document.createElement("a"); a.href = url; a.download = "Snaplogo.vcf"; a.click(); URL.revokeObjectURL(url);
    lpTrack("cta_click", { location: "thanks", action: "save_number" });
  };
  const saveDetails = async () => {
    if (!receipt || saving) return;
    if (Object.values(size).some(v => v && (!Number.isFinite(Number(v)) || Number(v) <= 0))) { setStatus("Enter positive dimensions, or leave unknown dimensions blank."); return; }
    const extra = { ...size, printing };
    const draft = { ...receipt.draft, name, city, message: extraDetailsMessage(receipt.draft.message, extra) };
    setSaving(true); setStatus("");
    try {
      await saveLpChat(draft, receipt.photos ?? [], receipt.leadId, receipt.chatId, receipt.version);
      const next = { ...receipt, draft, extra, pending: false };
      setReceipt(next); storeLpReceipt(next); sessionStorage.setItem(draftKey(receipt.version), JSON.stringify(draft));
      setStatus("Extra details saved with your conversation."); lpTrack("field_done", { field: "extra_details", filled: true, location: "thanks" });
    } catch { setStatus("Couldn’t save extra details. Your original request is saved; you can send these on WhatsApp."); }
    finally { setSaving(false); }
  };
  const chosen = LP_BOXES.find(b => b.id === receipt?.draft.box);
  return <div className="lp-page" id="top"><LpHeader /><main className="lp-inner lp-thanks-main">
    {!receipt ? <><h1>{loaded ? "Your box quotes start here" : "Checking your request…"}</h1><p>Submit your box type, quantity and WhatsApp number to request quotes.</p><Button asChild className="lp-primary"><a href="/lp/a">Get quotes<ArrowRight /></a></Button></> : <>
      <span className="lp-received"><CheckCircle2 size={20} />Saved</span><h1>Request received</h1><p>Your request is saved. Confirm on WhatsApp so makers can reach you. First quotes in about 6 hours.</p><Button asChild className="lp-primary"><a href={lpWhatsAppUrl(receipt.draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "thanks_confirm" })}><MessageCircle />Confirm on WhatsApp</a></Button><p className="lp-note lp-centred">Sends your request ID. Takes about 10 seconds.</p>
      <section className="lp-thanks-summary"><div className="lp-form-head"><h2>Your request</h2><Button asChild variant="link" className="lp-link"><a href={`/lp/${receipt.version}${lpQuery()}${lpQuery() ? "&" : "?"}edit=1`} onClick={() => lpTrack("cta_click", { location: "thanks_edit" })}>Wrong number? Edit</a></Button></div><div className="lp-summary-row"><span>Box type</span><b>{chosen?.title}</b></div><div className="lp-summary-row"><span>Quantity</span><b>{receipt.draft.quantity}</b></div><div className="lp-summary-row"><span>WhatsApp</span><b>+91 {receipt.draft.phone}</b></div><div className="lp-summary-row"><span>Request ID</span><b>SL-{receipt.leadId.slice(0,8).toUpperCase()}</b></div><Button asChild variant="link" className="lp-link"><a href="#lp-extra-details" onClick={() => lpTrack("cta_click", { location: "thanks_edit_details" })}>Edit details</a></Button></section>
      <section><h2>What happens next</h2><div className="lp-how-grid lp-thanks-steps">{[["Matched makers send their quotes on WhatsApp", `Questions? Our number is ${LP_DISPLAY_PHONE}.`], ["We confirm your request", "Keep ready: box size, print/design and budget."], ["Quotes arrive on WhatsApp", "Quotes reach your WhatsApp within 6 hours of the call."]].map(([title, text], i) => <div className="lp-how-item" key={title}><span className="lp-number">{i+1}</span><div><h3>{title}</h3><p>{text}</p></div></div>)}</div><p className="lp-note">Keep our number handy for questions about your request.</p><Button variant="outline" className="lp-save-contact" onClick={saveNumber}><Download />Save our number</Button></section>
      <section className="lp-thanks-summary" id="lp-extra-details"><h2>Get better quotes, faster</h2><p className="lp-note">Optional, about a minute. You can send these on WhatsApp instead.</p><div className="lp-extra"><div className="lp-field"><label htmlFor="lp-thanks-name">Your name</label><input id="lp-thanks-name" value={name} onChange={e => setName(e.target.value)} maxLength={150} /></div><fieldset className="lp-field"><legend>Box size, in mm</legend><div className="lp-size-grid">{(["length", "width", "height"] as const).map(key => <input key={key} aria-label={key} placeholder={key[0]?.toUpperCase() + key.slice(1)} type="number" min={1} value={size[key]} onChange={e => setSize(s => ({ ...s, [key]: e.target.value }))} />)}</div></fieldset><fieldset className="lp-field"><legend>Printing</legend><div className="lp-options">{["No print", "1 colour", "Full colour", "Not sure"].map(p => <Button type="button" variant="outline" className="lp-option" aria-pressed={printing === p} key={p} onClick={() => setPrinting(p)}>{printing === p && <Check />}{p}</Button>)}</div></fieldset><div className="lp-field"><label htmlFor="lp-thanks-city">City</label><input id="lp-thanks-city" value={city} onChange={e => setCity(e.target.value)} maxLength={150} /></div><p className="lp-note">Have a logo? Send it in the WhatsApp chat when you’re ready.</p><Button className="lp-primary" onClick={() => void saveDetails()} disabled={saving}>{saving && <Loader2 className="animate-spin" />}Save details</Button>{status && <p role="status" className="lp-note">{status}</p>}</div></section>
      <section><h2>While you wait</h2><Button asChild variant="link" className="lp-link"><a href="/manufacturer-network" target="_blank" rel="noreferrer">Browse listed manufacturers<ArrowRight /></a></Button><p className="lp-note">Factories across India, by city and box type.</p><Button asChild variant="link" className="lp-link"><a href="/designs" target="_blank" rel="noreferrer">Explore box designs<ArrowRight /></a></Button><p className="lp-note">Save ideas to send with your request.</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(receipt.draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "thanks_photos" })}>Send box photos on WhatsApp<MessageCircle /></a></Button></section>
    </>}
  </main><footer className="lp-footer"><div className="lp-inner"><p className="lp-note">© 2026 Snaplogo · India</p><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a></div></footer></div>;
}