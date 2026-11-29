import lpCss from "./lp.css?url";

export function lpHead(title: string, description: string) {
  return {
    meta: [
      { title }, { name: "description", content: description },
      { name: "robots", content: "noindex,nofollow" },
      { property: "og:title", content: title }, { property: "og:description", content: description },
      { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
    ],
    links: [{ rel: "stylesheet", href: lpCss }],
  };
}