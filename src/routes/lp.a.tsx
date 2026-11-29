import { createFileRoute } from "@tanstack/react-router";
import { LpLandingPage } from "@/components/lp/LpLandingPage";
import { lpHead } from "@/components/lp/lp-head";
import boxPhoto from "@/assets/snaplogo-box-photo.webp.asset.json";

export const Route = createFileRoute("/lp/a")({
  head: () => lpHead("Mailer Box Quotes — Version A | Snaplogo", "Compare custom mailer box manufacturer quotes on WhatsApp. Isolated Snaplogo landing-page review.", boxPhoto.url),
  component: () => <LpLandingPage version="a" />,
});