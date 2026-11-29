import lpCss from "./lp.css?url";

export function lpHead(title: string, description: string, image?: string, indexable = false) {
  return {
    meta: [
      { title }, { name: "description", content: description },
      { name: "robots", content: indexable ? "index,follow" : "noindex,nofollow" },
      { property: "og:title", content: title }, { property: "og:description", content: description },
      { property: "og:type", content: "website" }, { name: "twitter:card", content: "summary_large_image" },
      { name: "twitter:title", content: title }, { name: "twitter:description", content: description },
      ...(image?.startsWith("https://") ? [{ property: "og:image", content: image }, { name: "twitter:image", content: image }] : []),
    ],
    links: [{ rel: "stylesheet", href: lpCss }],
  };
}