import { createFileRoute } from "@tanstack/react-router";
import { LpLandingPage } from "@/components/lp/LpLandingPage";
import { lpHead } from "@/components/lp/lp-head";

export const Route = createFileRoute("/lp/b")({
  head: () => lpHead("Box Manufacturer Quotes — Version B | Snaplogo", "Choose a box type and compare manufacturer quotes on WhatsApp. Isolated Snaplogo landing-page review."),
  component: () => <LpLandingPage version="b" />,
});