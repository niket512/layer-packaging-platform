import { describe, expect, it } from "vitest";
import { lpHead } from "./lp-head";
import { seoFor } from "@/lib/seo-metadata";

describe("landing-page search visibility", () => {
  it("allows Version A in both central and leaf metadata", () => {
    expect(seoFor("/lp/a").indexable).toBe(true);
    expect(seoFor("/lp/a").canonical).toBe("https://snaplogo.in/lp/a");
    expect(lpHead("Version A", "Description", undefined, true).meta.find(m => "name" in m && m.name === "robots")?.content).toBe("index,follow");
  });
  it("keeps Version B and confirmation excluded", () => {
    expect(seoFor("/lp/b").indexable).toBe(false);
    expect(seoFor("/lp/thanks").indexable).toBe(false);
    expect(lpHead("Review", "Description").meta.find(m => "name" in m && m.name === "robots")?.content).toBe("noindex,nofollow");
  });
});