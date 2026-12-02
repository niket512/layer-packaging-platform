import { createFileRoute } from "@tanstack/react-router";
import { BoxMakersPage } from "@/components/lp/box-makers/BoxMakersPage";
import boxMakersCss from "@/components/lp/box-makers/box-makers.css?url";

const TITLE = "Box Makers in Bengaluru: Compare Fits and Fair Prices | Snaplogo";
const DESCRIPTION = "Describe your box, compare Bengaluru box manufacturers with every estimate labelled, check a fair factory price, then contact makers directly. Free for brands.";
const FONTS = "https://fonts.googleapis.com/css2?family=Familjen+Grotesk:wght@500;600;700&family=Hanken+Grotesk:wght@400;500;600;700&family=IBM+Plex+Mono:wght@400;500;600&display=swap";

/** Noindex until Google ratings and photos are fetched live; central metadata in seo-metadata.ts says the same. */
export const Route = createFileRoute("/lp/box-makers")({
  head: () => ({
    meta: [
      { title: TITLE }, { name: "description", content: DESCRIPTION }, { name: "robots", content: "noindex,nofollow" },
      { property: "og:title", content: TITLE }, { property: "og:description", content: DESCRIPTION }, { property: "og:type", content: "website" },
    ],
    links: [{ rel: "stylesheet", href: FONTS }, { rel: "stylesheet", href: boxMakersCss }],
  }),
  component: BoxMakersPage,
});
