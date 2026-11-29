import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import { CheckCircle2, MessageCircle, Download, ArrowRight } from "lucide-react";
import { useLpTracking, lpTrack } from "@/lib/lp-tracking";
import { LP_BOXES, LP_PHONE, LP_DISPLAY_PHONE, lpWhatsAppUrl, storeLpReceipt, type LpReceipt } from "./lp-model";
import { LpHeader } from "./LpHeader";
import { canFireLpConversion } from "./lp-conversion";

type Receipt = LpReceipt;
export function LpThanksPage() {
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [loaded, setLoaded] = useState(false);
  const consumed = useRef(false);
  const lastStep = () => "saved";
  useLpTracking(receipt?.version ?? "a", "/lp/thanks", lastStep);
  useEffect(() => {
    if (consumed.current) return;
    consumed.current = true;
    let saved: Receipt | null = null;
    try { saved = JSON.parse(sessionStorage.getItem("snaplogo.lp.thanks") ?? "null") as Receipt | null; } catch { /* no saved enquiry */ }
    if (saved && saved.leadId && saved.draft && (saved.version === "a" || saved.version === "b")) {
      setReceipt(saved);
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
  const chosen = LP_BOXES.find(b => b.id === receipt?.draft.box);
  return <div className="lp-page" id="top"><LpHeader /><main className="lp-inner lp-thanks-main">
    {!receipt ? <><h1>{loaded ? "Your box quotes start here" : "Checking your request…"}</h1><p>Submit your box type, quantity and WhatsApp number to request quotes.</p><Button asChild className="lp-primary"><a href="/lp/a">Get quotes<ArrowRight /></a></Button></> : <>
      <span className="lp-received"><CheckCircle2 size={20} />Saved</span><h1>Request received</h1><p>Your request is received. We will contact you soon. First quotes in about 6 hours.</p><Button asChild className="lp-primary"><a href={lpWhatsAppUrl(receipt.draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "thanks_confirm" })}><MessageCircle />Chat With Our Team</a></Button><p className="lp-note lp-centred">Sends your request ID. Takes about 10 seconds.</p>
      <section className="lp-thanks-summary"><h2>Your request</h2><div className="lp-summary-row"><span>Box type</span><b>{chosen?.title}</b></div><div className="lp-summary-row"><span>Quantity</span><b>{receipt.draft.quantity}</b></div><div className="lp-summary-row"><span>WhatsApp</span><b>+91 {receipt.draft.phone}</b></div><div className="lp-summary-row"><span>Request ID</span><b>SL-{receipt.leadId.slice(0,8).toUpperCase()}</b></div></section>
      <section><h2>What happens next</h2><div className="lp-how-grid lp-thanks-steps">{[["Snaplogo shares your quotes on WhatsApp", `Questions? Our number is ${LP_DISPLAY_PHONE}.`], ["We confirm your request", "Keep ready: box size, print/design and budget."], ["Quotes arrive on WhatsApp", "Quotes reach your WhatsApp within 6 hours of the call."]].map(([title, text], i) => <div className="lp-how-item" key={title}><span className="lp-number">{i+1}</span><div><h3>{title}</h3><p>{text}</p></div></div>)}</div><p className="lp-note">Keep our number handy for questions about your request.</p><Button variant="outline" className="lp-save-contact" onClick={saveNumber}><Download />Save our number</Button></section>
      <section><h2>While you wait</h2><Button asChild variant="link" className="lp-link"><a href="/manufacturer-network" target="_blank" rel="noreferrer">Browse listed manufacturers<ArrowRight /></a></Button><p className="lp-note">Factories across India, by city and box type.</p><Button asChild variant="link" className="lp-link"><a href="/designs" target="_blank" rel="noreferrer">Explore box designs<ArrowRight /></a></Button><p className="lp-note">Save ideas to send with your request.</p><Button asChild variant="link" className="lp-link"><a href={lpWhatsAppUrl(receipt.draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "thanks_photos" })}>Send box photos on WhatsApp<MessageCircle /></a></Button></section>
    </>}
  </main><footer className="lp-footer"><div className="lp-inner"><p className="lp-note">© 2026 Snaplogo · India</p><a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a></div></footer></div>;
}