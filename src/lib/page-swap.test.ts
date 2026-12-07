import { describe, expect, it } from "vitest";
import { seoFor } from "./seo-metadata";

describe("exchanged public page identities", () => {
  it("keeps the public homepage and enquiry page at their requested destinations", () => {
    expect(seoFor("/").canonical).toBe("https://snaplogo.in/");
    expect(seoFor("/about").canonical).toBe("https://snaplogo.in/about");
    expect(seoFor("/").indexable).toBe(true);
    expect(seoFor("/about").indexable).toBe(true);
    expect(seoFor("/").route).toBe("/");
    expect(seoFor("/about").route).toBe("/about");
  });

  it("preserves the marketplace homepage on the app subdomain", () => {
    expect(seoFor("/", true).route).toBe("/app");
    expect(seoFor("/", true).canonical).toBe("https://snaplogo.in/app");
  });
});