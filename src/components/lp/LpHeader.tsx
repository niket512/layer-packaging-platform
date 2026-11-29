import { MessageCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { lpTrack } from "@/lib/lp-tracking";
import { lpWhatsAppUrl } from "./lp-model";

export function LpHeader() {
  return <header className="lp-header"><div className="lp-inner"><a className="lp-logo" href="#top" aria-label="Snaplogo">Snaplogo<span>.</span></a><Button asChild className="lp-chat"><a href={lpWhatsAppUrl()} target="_blank" rel="noreferrer" onClick={() => lpTrack("whatsapp_click", { location: "header" })}><MessageCircle />Chat</a></Button></div></header>;
}