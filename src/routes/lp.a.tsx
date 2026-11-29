import { createFileRoute } from "@tanstack/react-router";
import { LpLandingPage } from "@/components/lp/LpLandingPage";
import { lpHead } from "@/components/lp/lp-head";

export const Route = createFileRoute("/lp/a")({
  head: () => lpHead("Mailer Box Quotes — Version A | Snaplogo", "Compare custom mailer box manufacturer quotes on WhatsApp. Isolated Snaplogo landing-page review."),
  component: () => <LpLandingPage version="a" />,
});