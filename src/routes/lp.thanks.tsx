import { createFileRoute } from "@tanstack/react-router";
import { LpThanksPage } from "@/components/lp/LpThanksPage";
import { lpHead } from "@/components/lp/lp-head";

export const Route = createFileRoute("/lp/thanks")({
  head: () => lpHead("Box Quote Request Received | Snaplogo", "Your Snaplogo box quote request is saved. Confirm on WhatsApp, check your number and share extra box details."),
  component: LpThanksPage,
});