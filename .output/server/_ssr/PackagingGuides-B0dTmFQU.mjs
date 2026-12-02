import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { i as useParams$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { _t as ArrowLeft, gt as ArrowRight } from "../_libs/lucide-react.mjs";
import { t as BOX_DESIGNS } from "./packaging-catalogue-D9AoQApQ.mjs";
import { t as NotFound } from "./NotFound-CI7n1KiW.mjs";
import { t as packaging_articles_default } from "./packaging-articles-BMx0RsmO.mjs";
import { t as Markdown } from "../_libs/react-markdown+[...].mjs";
import { t as remarkGfm } from "../_libs/remark-gfm.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/PackagingGuides-B0dTmFQU.js
var import_jsx_runtime = require_jsx_runtime();
var PUBLISHED = "2026-11-06";
var sectionId = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
function PackagingGuides() {
	const { slug } = useParams$1();
	const article = packaging_articles_default.find((item) => item.slug === slug);
	if (slug && !article) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(NotFound, {});
	const sections = article?.body.match(/^## .+$/gm)?.map((line) => line.slice(3)) ?? [];
	const schema = article ? [{
		"@context": "https://schema.org",
		"@type": "Article",
		headline: article.heading,
		description: article.description,
		mainEntityOfPage: `https://snaplogo.in/blog/${article.slug}`,
		image: new URL(BOX_DESIGNS[0]?.image ?? "/og-image.png", "https://snaplogo.in").href,
		datePublished: PUBLISHED,
		author: {
			"@type": "Organization",
			name: "Snaplogo",
			url: "https://snaplogo.in/about"
		},
		publisher: {
			"@type": "Organization",
			name: "Snaplogo",
			url: "https://snaplogo.in"
		}
	}, {
		"@context": "https://schema.org",
		"@type": "BreadcrumbList",
		itemListElement: [
			{
				"@type": "ListItem",
				position: 1,
				name: "Home",
				item: "https://snaplogo.in/"
			},
			{
				"@type": "ListItem",
				position: 2,
				name: "Packaging guides",
				item: "https://snaplogo.in/blog"
			},
			{
				"@type": "ListItem",
				position: 3,
				name: article.heading,
				item: `https://snaplogo.in/blog/${article.slug}`
			}
		]
	}] : null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "theme-sourcing min-h-screen bg-background text-foreground",
		children: [
			schema && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("script", {
				type: "application/ld+json",
				dangerouslySetInnerHTML: { __html: JSON.stringify(schema).replace(/</g, "\\u003c") }
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
				className: "sticky top-0 z-10 border-b border-border bg-card/95 backdrop-blur",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
					"aria-label": "Main navigation",
					className: "mx-auto flex h-16 max-w-content items-center gap-3 px-4 sm:px-8",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
							to: "/",
							className: "flex items-center gap-2 font-bold",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									src: snaplogo_orange_default,
									alt: "",
									className: "h-7 w-7"
								}),
								"snaplogo",
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-primary",
									children: "."
								})
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "ml-auto",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/designs",
								children: "Designs"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							size: "sm",
							className: "rounded-full",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
								to: "/",
								children: ["Request quotes", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
							})
						})
					]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
				className: "mx-auto max-w-content px-4 py-8 sm:px-8 sm:py-12",
				children: article ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
						"aria-label": "Breadcrumb",
						className: "mb-6 flex flex-wrap gap-2 text-xs text-muted-foreground",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/",
								children: "Home"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								"aria-hidden": true,
								children: "/"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/blog",
								children: "Packaging guides"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								"aria-hidden": true,
								children: "/"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Buyer guide" })
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "max-w-3xl",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs font-semibold uppercase text-primary",
								children: "Snaplogo · Packaging buyer guide"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "mt-1 text-xs text-muted-foreground",
								children: ["Published ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("time", {
									dateTime: PUBLISHED,
									children: "6 November 2026"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
								className: "mt-3 text-3xl font-bold leading-tight sm:text-4xl",
								children: article.heading
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-4 text-base leading-relaxed text-muted-foreground",
								children: article.description
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "mt-10 grid items-start gap-10 lg:grid-cols-[minmax(0,1fr)_240px]",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
							className: "min-w-0 max-w-3xl",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Markdown, {
									remarkPlugins: [remarkGfm],
									components: {
										h2: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
											id: sectionId(String(children)),
											className: "mb-4 mt-10 scroll-mt-24 text-2xl font-semibold leading-snug",
											children
										}),
										h3: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
											className: "mb-3 mt-7 text-lg font-semibold leading-snug",
											children
										}),
										p: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
											className: "mb-4 text-base leading-7",
											children
										}),
										ul: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
											className: "mb-5 list-disc space-y-2 pl-6 text-base leading-7 marker:text-primary",
											children
										}),
										ol: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
											className: "mb-5 list-decimal space-y-2 pl-6 text-base leading-7",
											children
										}),
										table: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											role: "region",
											"aria-label": "Packaging comparison table",
											tabIndex: 0,
											className: "my-6 overflow-x-auto rounded-lg border border-border focus-visible:outline-primary",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("table", {
												className: "w-full min-w-[540px] border-collapse text-left text-sm leading-relaxed",
												children
											})
										}),
										th: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											scope: "col",
											className: "border-b border-border bg-muted px-4 py-3 font-semibold",
											children
										}),
										td: ({ children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "border-b border-border px-4 py-3 align-top",
											children
										}),
										a: ({ href, children }) => href?.startsWith("/") ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
											to: href,
											className: "font-medium text-primary underline underline-offset-4",
											children
										}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
											href,
											className: "font-medium text-primary underline underline-offset-4",
											rel: "noopener noreferrer",
											children
										})
									},
									children: article.body
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
									className: "mt-10 border-t border-border pt-6",
									"aria-labelledby": "design-references",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
											id: "design-references",
											className: "text-xl font-semibold",
											children: "Explore packaging references"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "mt-4 grid grid-cols-2 gap-4",
											children: BOX_DESIGNS.slice(0, 2).map((design) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("figure", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
												src: design.image,
												alt: design.name,
												width: 512,
												height: 512,
												loading: "lazy",
												className: "aspect-square w-full rounded-lg border border-border bg-card object-contain"
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("figcaption", {
												className: "mt-2 text-xs leading-relaxed text-muted-foreground",
												children: [design.name, " · Illustrative reference, not a manufacturer specification."]
											})] }, design.id))
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "mt-4 flex flex-wrap gap-4 text-sm",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
												to: "/designs",
												className: "font-semibold text-primary underline underline-offset-4",
												children: "Browse corrugated box designs"
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
												to: "/designs/flexible-pouches",
												className: "font-semibold text-primary underline underline-offset-4",
												children: "Explore flexible pouch designs"
											})]
										})
									]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
									className: "mt-10 border-t border-border py-8",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
											className: "text-2xl font-semibold",
											children: "Ready to compare packaging quotes?"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
											className: "mt-3 text-sm leading-relaxed text-muted-foreground",
											children: "Share your size, quantity and printing needs. Leave unknown specifications open for manufacturer guidance."
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
											asChild: true,
											className: "mt-5 rounded-full",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
												to: "/",
												children: ["Submit your packaging requirement", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
											})
										})
									]
								})
							]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("aside", {
							className: "lg:sticky lg:top-24",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
								"aria-label": "Article contents",
								className: "border-l border-border pl-5",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
									className: "text-sm font-semibold",
									children: "In this guide"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
									className: "mt-4 space-y-3",
									children: sections.map((title) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
										href: `#${sectionId(title)}`,
										className: "text-sm leading-relaxed text-muted-foreground hover:text-primary",
										children: title
									}) }, title))
								})]
							})
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						className: "mt-10 border-t border-border pt-8",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							className: "text-2xl font-semibold",
							children: "Related packaging guides"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "mt-5 grid gap-4 sm:grid-cols-3",
							children: packaging_articles_default.filter((item) => item.slug !== slug).map((item) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
								to: `/blog/${item.slug}`,
								className: "rounded-lg border border-border bg-card p-5 transition-colors hover:border-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
									className: "text-base font-semibold leading-snug",
									children: item.title
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "mt-4 inline-flex items-center gap-2 text-sm text-primary",
									children: ["Read guide", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
								})]
							}, item.slug))
						})]
					})
				] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
						className: "text-3xl font-bold sm:text-4xl",
						children: "Packaging guides for D2C brands"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-4 max-w-2xl leading-relaxed text-muted-foreground",
						children: "Find manufacturers, compare quotes and prepare a clearer packaging brief."
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "mt-8 grid gap-5 sm:grid-cols-2",
						children: packaging_articles_default.map((item) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
							to: `/blog/${item.slug}`,
							className: "rounded-lg border border-border bg-card p-6 transition-colors hover:border-primary",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
									className: "text-xl font-semibold leading-snug",
									children: item.title
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-3 text-sm leading-relaxed text-muted-foreground",
									children: item.description
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "mt-5 inline-flex items-center gap-2 text-sm font-semibold text-primary",
									children: ["Read guide", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
								})
							]
						}, item.slug))
					})
				] })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("footer", {
				className: "border-t border-border",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
					"aria-label": "Footer",
					className: "mx-auto flex max-w-content flex-wrap gap-5 px-4 py-6 text-sm text-muted-foreground sm:px-8",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
							to: "/blog",
							className: "inline-flex items-center gap-2",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, { className: "h-4 w-4" }), "All guides"]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/about",
							children: "About Snaplogo"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/designs",
							children: "Packaging designs"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/privacy-policy",
							children: "Privacy policy"
						})
					]
				})
			})
		]
	});
}
//#endregion
export { PackagingGuides as t };
