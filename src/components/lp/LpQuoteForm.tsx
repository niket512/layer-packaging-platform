import { useState, useRef, useEffect, type FormEvent } from "react";
import { defaultParseSearch, useRouter } from "@tanstack/react-router";
import { Check, MessageCircle, ImagePlus, X, Loader2, Phone } from "lucide-react";
import { BOX_STYLE_IMAGES } from "@/components/sourcing/box-style-images";
import { Button } from "@/components/ui/button";
import { imageFileToDataUrl } from "@/lib/image-data-url";
import { lpTrack, lpStep, flushLp, lpQuery, type LpVersion } from "@/lib/lp-tracking";
import { LP_BOXES, lpErrors, lpWhatsAppUrl, LP_CONSENT, prepareLpSave, saveLpEnquiry, correctLpRequest, storeLpReceipt, type LpDraft, type LpReceipt } from "./lp-model";

export function LpQuoteForm({ draft, setDraft, photos, setPhotos, version, location, callback = false, leadId, chatId, busy, setBusy, editingReceipt, compactBox = false }: {
  draft: LpDraft; setDraft: (value: LpDraft) => void; photos: string[]; setPhotos: (value: string[]) => void;
  version: LpVersion; location: string; callback?: boolean; leadId: string; chatId: string; busy: boolean; setBusy: (value: boolean) => void; editingReceipt?: LpReceipt | null; compactBox?: boolean;
}) {
  const hero = location === "hero";
  const router = useRouter();
  const prepared = useRef(false);
  const prepare = () => {
    if (prepared.current) return;
    prepared.current = true;
    void prepareLpSave().catch(() => { prepared.current = false; });
    void router.preloadRoute({ to: "/lp/thanks" }).catch(() => {});
  };
  const [boxLine, setBoxLine] = useState(compactBox);
  useEffect(() => setBoxLine(compactBox), [compactBox]);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [extra, setExtra] = useState(Boolean(photos.length || draft.message));
  useEffect(() => { if (photos.length || draft.message) setExtra(true); }, [photos.length, draft.message]);
  const [adding, setAdding] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const form = useRef<HTMLFormElement>(null);
  useEffect(() => {
    const options = form.current?.querySelector<HTMLElement>(".lp-visual-options");
    const selected = options?.querySelector<HTMLElement>('[aria-pressed="true"]');
    if (!options || !selected) return;
    const offset = selected.getBoundingClientRect().left - options.getBoundingClientRect().left;
    if (offset < 0 || offset + selected.offsetWidth > options.clientWidth) options.scrollLeft += offset;
  }, [draft.box]);
  const guard = useRef(false);
  const set = (field: keyof LpDraft, value: string) => {
    setDraft({ ...draft, [field]: value });
    setErrors(e => ({ ...e, [field]: "" }));
  };
  const focus = (field: string) => lpTrack("field_focus", { field, location });
  const done = (field: keyof LpDraft) => {
    lpTrack("field_done", { field, filled: Boolean(draft[field]), location });
    if (field === "phone") {
      const error = lpErrors(draft)["phone"];
      if (error) { setErrors(e => ({ ...e, phone: error })); lpTrack("field_error", { field, message: "invalid_phone", location }); }
    }
  };
  const errorText = (field: string) => errors[field] ? <p role="alert" className="lp-error">{errors[field]}</p> : null;
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (busy || guard.current) return;
    lpTrack("submit_attempt", { location, callback });
    const problems = lpErrors(draft);
    if (Object.keys(problems).length) {
      setErrors(problems);
      for (const field of Object.keys(problems)) lpTrack("field_error", { field, message: field === "phone" ? "invalid_phone" : "required", location });
      const first = Object.keys(problems)[0];
      if (first) {
        const el = form.current?.querySelector<HTMLElement>(`[data-field="${first}"]`);
        el?.scrollIntoView({ block: "center", behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
        el?.querySelector<HTMLElement>("input,button")?.focus({ preventScroll: true });
      }
      return;
    }
    guard.current = true; setBusy(true); setErrors({}); lpStep("contact_submitted");
    try {
      const saved = editingReceipt ? await correctLpRequest(editingReceipt, draft, photos) : await saveLpEnquiry(draft, photos, leadId, chatId, version, callback ? "callback" : "quote");
      lpStep("request_saved"); lpTrack("submit_success", { location, callback, correction: Boolean(editingReceipt) });
      storeLpReceipt({ ...saved, pending: !editingReceipt });
      void flushLp();
      // Keep the loaded app alive instead of downloading and hydrating it again.
      void router.navigate({ to: "/lp/thanks", search: () => defaultParseSearch(lpQuery()) }).catch(() => {
        window.location.assign(`/lp/thanks${lpQuery()}`);
      });
    } catch (error) {
      lpTrack("submit_fail", { location, message: "save_failed" });
      setErrors({ submit: error instanceof Error ? error.message : "Your details are kept. Please try again." });
      guard.current = false; setBusy(false);
    }
  };
  const upload = async (files: File[]) => {
    if (adding) return;
    setAdding(true);
    try { const urls = await Promise.all(files.slice(0, 3 - photos.length).map(f => imageFileToDataUrl(f))); setPhotos([...photos, ...urls].slice(0, 3)); lpTrack("field_done", { field: "photos", filled: true, location }); }
    catch { setErrors(e => ({ ...e, photos: "Couldn’t add that image. Please choose a JPG, PNG or WebP photo." })); lpTrack("field_error", { field: "photos", message: "upload_failed", location }); }
    finally { setAdding(false); if (file.current) file.current.value = ""; }
  };
  return <form ref={form} className="lp-form" aria-label={`${callback ? "Callback" : "Quote"} request ${location}`} noValidate onFocusCapture={prepare} onPointerDownCapture={prepare} onSubmit={e => void submit(e)} data-lp-section="form">
    {!hero && <div className="lp-form-head"><h2>{editingReceipt ? "Update your request" : callback ? "Request a call back" : "Get quotes on WhatsApp"}</h2><span className="lp-time">{editingReceipt ? "Already saved" : "About 30 seconds"}</span></div>}
    {editingReceipt && <p className="lp-note">Changes go to your existing conversation with Snaplogo; your original enquiry is kept.</p>}
    {hero && boxLine && draft.box ? <p className="lp-box-line" data-field="box">Box: {LP_BOXES.find(b => b.id === draft.box)?.label}. <Button type="button" variant="link" className="lp-link" onClick={() => setBoxLine(false)}>Change</Button></p> : <fieldset className="lp-field" data-field="box"><legend>Which box do you need? <span className="lp-optional">(skip if unsure)</span></legend><div className="lp-pills">{LP_BOXES.map(box => <Button key={box.id} type="button" variant="outline" className="lp-pill" aria-pressed={draft.box === box.id} onClick={() => { set("box", box.id); lpTrack("box_selected", { type: box.id, location }); lpTrack("step_viewed", { step: "quantity", location }); lpStep("brief_shown"); }}>{draft.box === box.id && <Check aria-hidden="true" />}{box.label}</Button>)}</div>{errorText("box")}</fieldset>}
    <div className="lp-field" data-field="quantity"><label htmlFor={`lp-qty-${location}`}>How many boxes? <span className="lp-optional">(optional)</span></label><input id={`lp-qty-${location}`} className="lp-select" inputMode="numeric" placeholder="e.g. 1000" value={draft.quantity} onChange={e => set("quantity", e.target.value.replace(/\D/g, "").slice(0, 7))} onFocus={() => lpTrack("field_focus", { field: "quantity", location })} onBlur={() => { if (draft.quantity) { lpTrack("field_done", { field: "quantity", filled: true, location }); lpTrack("step_viewed", { step: "phone", location }); lpStep("contact_shown"); } }} />{errorText("quantity")}</div>
    <div className="lp-field" data-field="phone"><label htmlFor={`lp-phone-${location}`}>WhatsApp number</label><div className="lp-phone"><span>+91</span><input id={`lp-phone-${location}`} type="tel" inputMode="numeric" autoComplete="tel-national" placeholder="10-digit mobile number" maxLength={10} value={draft.phone} aria-invalid={Boolean(errors["phone"])} aria-describedby={hero ? undefined : `lp-phone-note-${location}`} onFocus={() => focus("phone")} onChange={e => set("phone", e.target.value.replace(/\D/g, "").slice(0, 10))} onBlur={() => done("phone")} /></div>{errorText("phone")}{!hero && <p id={`lp-phone-note-${location}`} className="lp-note">We’ll use this number to follow up about your box request.</p>}</div>
    {!hero && <Button type="button" variant="link" className="lp-link" aria-expanded={extra} onClick={() => { setExtra(v => !v); lpTrack("cta_click", { location, action: "optional_details" }); }}>{extra ? "− Hide photos or details" : "+ Add photos or details (optional)"}</Button>}
    {!hero && extra && <div className="lp-extra">
      <div className="lp-field"><label htmlFor={`lp-image-${location}`}>Reference photos (up to 3)</label><input ref={file} id={`lp-image-${location}`} hidden type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={e => void upload(Array.from(e.target.files ?? []))} /><Button type="button" variant="outline" disabled={adding || photos.length >= 3} onClick={() => file.current?.click()}>{adding ? <Loader2 className="animate-spin" /> : <ImagePlus />}Add image</Button>{errorText("photos")}</div>
      {photos.length > 0 && <div className="lp-previews">{photos.map((src, i) => <div key={src}><img src={src} width={64} height={64} alt={`Attached reference ${i + 1}`} /><Button className="lp-remove" variant="ghost" size="icon" type="button" aria-label={`Remove reference ${i + 1}`} onClick={() => setPhotos(photos.filter((_, j) => i !== j))}><X /></Button></div>)}</div>}
      <div className="lp-field"><label htmlFor={`lp-message-${location}`}>Message (optional)</label><textarea id={`lp-message-${location}`} rows={2} maxLength={2000} value={draft.message} onChange={e => set("message", e.target.value)} onFocus={() => focus("message")} onBlur={() => done("message")} /></div>
    </div>}
    {errorText("submit")}
    <Button type="submit" className="lp-primary" disabled={busy || adding}>{busy ? <><Loader2 className="animate-spin" />{editingReceipt ? "Saving changes…" : "Sending request…"}</> : <>{callback ? <Phone /> : <MessageCircle />}{editingReceipt ? "Save changes" : callback ? "Request a call back" : "Get quotes on WhatsApp"}</>}</Button>
    <p className="lp-note lp-centred">{LP_CONSENT} <a href="/privacy-policy" target="_blank" rel="noreferrer">Privacy</a></p>
    {!callback && <><div className="lp-divider">or</div><Button asChild variant="ghost" className="lp-link"><a href={lpWhatsAppUrl(draft)} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location })}><MessageCircle />Chat on WhatsApp instead</a></Button></>}
  </form>;
}