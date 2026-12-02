import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { a as AccordionTrigger$1, i as AccordionItem$1, n as AccordionContent$1, r as AccordionHeader, t as Accordion$1, y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { n as toast } from "../_libs/sonner.mjs";
import { D as MessageSquare, E as Minus, K as FileText, L as LayoutDashboard, S as Paperclip, W as Funnel, Z as CreditCard, ct as ChartColumn, d as Sparkles, gt as ArrowRight, h as Search, i as Users, l as Target, mt as ArrowUp, n as Workflow, o as Truck, ot as ChevronDown, p as ShieldCheck, pt as Bell, q as FileCheck, rt as CircleCheck, st as Check, t as X, y as Plus } from "../_libs/lucide-react.mjs";
import { n as category_stand_up_pouches_default, t as category_flat_pouches_default } from "./category-flat-pouches-DG0mrmXr.mjs";
import { t as Footer } from "./Footer-JtJnROuB.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/about-ZlVs_t1S.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var scrollToAccess = () => {
	document.getElementById("sign-up")?.scrollIntoView({ behavior: "smooth" });
	window.dispatchEvent(new Event("open-access-form"));
};
function Header() {
	const [scrolled, setScrolled] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		const onScroll = () => setScrolled(window.scrollY > 8);
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, []);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
		className: cn("sticky top-0 z-50 bg-background transition-all duration-200", scrolled ? "border-b border-border" : "border-b border-transparent"),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto flex h-14 max-w-content items-center justify-between px-5 md:h-16 md:px-8",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
				href: "#",
				className: "flex items-center gap-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src: snaplogo_orange_default,
					alt: "Snaplogo",
					className: "h-6 w-6 object-contain md:h-7 md:w-7"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "font-heading text-base font-bold tracking-tight text-foreground md:text-lg",
					children: "Snaplogo"
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center gap-2 md:gap-5",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
					to: "/signin",
					className: "hidden text-sm font-medium text-foreground transition-colors hover:text-primary sm:block",
					children: "Sign In"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					variant: "hero",
					size: "pill",
					onClick: scrollToAccess,
					className: "h-10 px-4 text-[12px] md:h-12 md:px-6 md:text-[13px]",
					children: "Get Started"
				})]
			})]
		})
	});
}
var chips = [
	"Pouches & Sachets",
	"Custom Wrappers",
	"Rigid Boxes",
	"Labels & Stickers",
	"Mailer Boxes",
	"Bottles"
];
var openForm = (query, file) => {
	document.getElementById("sign-up")?.scrollIntoView({ behavior: "smooth" });
	window.dispatchEvent(new CustomEvent("open-access-form", { detail: {
		requirement: query,
		file
	} }));
};
function HeroSection() {
	const [query, setQuery] = (0, import_react.useState)("");
	const [file, setFile] = (0, import_react.useState)(null);
	const fileInputRef = (0, import_react.useRef)(null);
	const onSubmit = (e) => {
		e.preventDefault();
		openForm(query, file);
	};
	const onChipClick = (label) => {
		setQuery(label);
		openForm(label, file);
	};
	const onFileChange = (e) => {
		const f = e.target.files?.[0] ?? null;
		setFile(f);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		className: "relative overflow-hidden pt-10 pb-14 md:pt-20 md:pb-28 hero-bloom",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "relative mx-auto max-w-content px-5 md:px-8",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "grid items-center gap-10 md:grid-cols-[1.05fr_1fr] md:gap-14",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "text-center md:text-left",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "inline-flex items-center gap-2 rounded-full border border-primary/30 bg-secondary px-3 py-1 text-[11px] font-semibold uppercase tracking-[1.2px] text-primary",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sparkles, { className: "h-3.5 w-3.5" }), "AI procurement for D2C"]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h1", {
								className: "mt-5 font-heading text-[40px] font-bold leading-[1.02] tracking-[-0.02em] text-foreground sm:text-[56px] md:text-[68px] lg:text-[76px]",
								children: [
									"Source ",
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "text-primary",
										children: "smarter"
									}),
									",",
									" ",
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("br", { className: "hidden sm:block" }),
									"ship ",
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "text-primary",
										children: "faster"
									}),
									"."
								]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mx-auto mt-5 max-w-[560px] text-[15px] leading-relaxed text-muted-foreground md:mx-0 md:mt-6 md:text-[18px]",
								children: "Snaplogo's AI agents find verified manufacturers, manage samples, track orders, and handle payments — so your packaging ships on time, every time."
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "mt-7 flex flex-wrap items-center justify-center gap-3 md:justify-start",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
									onClick: () => openForm(),
									className: "inline-flex h-12 items-center gap-2 rounded-full bg-primary px-6 text-[13px] font-bold uppercase tracking-wider text-primary-foreground transition-all hover:bg-[#C2410C] hover:shadow-[0_10px_30px_-10px_hsl(var(--primary)/0.6)]",
									children: ["Sign Up ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
									href: "#how-it-works",
									className: "inline-flex h-12 items-center gap-2 rounded-full border border-border bg-background px-6 text-[13px] font-bold uppercase tracking-wider text-foreground transition-colors hover:border-primary hover:text-primary",
									children: "See how it works"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "mt-6 flex flex-wrap items-center justify-center gap-x-5 gap-y-2 text-[13px] text-muted-foreground md:justify-start",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-1.5",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { className: "h-4 w-4 text-primary" }), " Verified manufacturers"]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-1.5",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { className: "h-4 w-4 text-primary" }), " 50% faster sourcing"]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-1.5",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { className: "h-4 w-4 text-primary" }), " No credit card"]
									})
								]
							})
						]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "relative",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "absolute -inset-6 -z-10 rounded-[2rem] bg-gradient-to-br from-primary/10 via-transparent to-primary/5 blur-2xl" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "rounded-2xl border border-border bg-card p-3 shadow-[0_20px_60px_-20px_rgba(15,23,42,0.18)] md:p-4",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "flex items-center gap-1.5 px-2 pb-3",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-2.5 w-2.5 rounded-full bg-[#FF5F57]" }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-2.5 w-2.5 rounded-full bg-[#FEBC2E]" }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-2.5 w-2.5 rounded-full bg-[#28C840]" }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "ml-3 hidden flex-1 rounded-md bg-muted px-3 py-1 text-[11px] text-muted-foreground sm:block",
											children: "app.snaplogo.in / sourcing / pouches-q3"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
											className: "ml-auto inline-flex items-center gap-1.5 rounded-full bg-secondary px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-primary",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-1.5 w-1.5 animate-pulse rounded-full bg-primary" }), " Live"]
										})
									]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "flex items-center justify-between gap-1 rounded-xl bg-muted/60 p-1.5 text-[10px] font-semibold uppercase tracking-wider text-muted-foreground",
									children: [
										"Brief",
										"Match",
										"Sample",
										"Order",
										"Delivery"
									].map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
										className: `flex-1 rounded-lg px-2 py-1.5 text-center ${i === 0 ? "bg-background text-primary shadow-sm" : ""}`,
										children: s
									}, s))
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
									onSubmit,
									className: "mt-4 flex items-center rounded-xl border border-primary/40 bg-background p-1.5 focus-within:border-primary",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Search, { className: "ml-2 h-4 w-4 shrink-0 text-muted-foreground" }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
											type: "text",
											value: query,
											onChange: (e) => setQuery(e.target.value),
											placeholder: "Describe what you're sourcing…",
											className: "h-9 min-w-0 flex-1 bg-transparent px-2 text-sm text-foreground outline-hidden placeholder:text-muted-foreground"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
											ref: fileInputRef,
											type: "file",
											accept: "image/*",
											className: "hidden",
											onChange: onFileChange
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
											type: "button",
											onClick: () => fileInputRef.current?.click(),
											"aria-label": "Upload image",
											className: "inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-muted-foreground transition-colors hover:bg-secondary hover:text-primary",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Paperclip, { className: "h-4 w-4" })
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
											type: "submit",
											"aria-label": "Search",
											className: "inline-flex h-9 items-center gap-1.5 rounded-lg bg-primary px-3 text-[11px] font-bold uppercase tracking-wider text-primary-foreground transition-colors hover:bg-[#C2410C]",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sparkles, { className: "h-3.5 w-3.5" }), " Ask AI"]
										})
									]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "mt-4 space-y-2 rounded-xl bg-muted/50 p-3",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: "flex items-center gap-2 text-[10px] font-semibold uppercase tracking-wider text-primary",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sparkles, { className: "h-3 w-3" }), " AI Parsed Brief"]
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
										className: "grid grid-cols-2 gap-y-1.5 text-[12px]",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
												className: "text-muted-foreground",
												children: "Category"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
												className: "text-right font-semibold text-foreground",
												children: "Stand-up Pouches"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
												className: "text-muted-foreground",
												children: "Quantity"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
												className: "text-right font-semibold text-foreground",
												children: "10,000 units"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
												className: "text-muted-foreground",
												children: "Material"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
												className: "text-right font-semibold text-foreground",
												children: "Food-grade laminate"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
												className: "text-muted-foreground",
												children: "Lead time"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
												className: "text-right font-semibold text-foreground",
												children: `< 21 days`
											})
										]
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "mt-3 flex items-center justify-between rounded-xl border border-border bg-background px-3 py-2.5",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: "flex items-center gap-2 text-[12px]",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { className: "h-4 w-4 text-primary" }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "font-semibold text-foreground",
												children: "12 verified matches"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "text-muted-foreground",
												children: "in Mumbai, Delhi, Bengaluru"
											})
										]
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4 text-primary" })]
								})
							]
						})]
					})]
				}),
				file && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-4 flex items-center justify-center md:justify-start",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "inline-flex items-center gap-2 rounded-full border border-border bg-secondary px-3 py-1 text-xs text-foreground",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Paperclip, { className: "h-3.5 w-3.5 text-primary" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "max-w-[240px] truncate",
								children: file.name
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
								type: "button",
								onClick: () => {
									setFile(null);
									if (fileInputRef.current) fileInputRef.current.value = "";
								},
								"aria-label": "Remove file",
								className: "text-muted-foreground hover:text-foreground",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-3.5 w-3.5" })
							})
						]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mt-10 flex flex-wrap items-center justify-center gap-2 md:justify-start",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "text-[11px] font-semibold uppercase tracking-[1.5px] text-muted-foreground",
						children: "Popular →"
					}), chips.map((c) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						type: "button",
						onClick: () => onChipClick(c),
						className: "inline-flex h-8 items-center rounded-full border border-border bg-background px-3 text-[12px] text-foreground transition-colors hover:border-primary hover:bg-secondary hover:text-primary md:text-[13px]",
						children: c
					}, c))]
				})
			]
		})
	});
}
function useScrollReveal(threshold = .2) {
	const ref = (0, import_react.useRef)(null);
	const [isVisible, setIsVisible] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		const el = ref.current;
		if (!el) return;
		const observer = new IntersectionObserver(([entry]) => {
			if (entry?.isIntersecting) {
				setIsVisible(true);
				observer.unobserve(el);
			}
		}, { threshold });
		observer.observe(el);
		return () => observer.disconnect();
	}, [threshold]);
	return {
		ref,
		isVisible
	};
}
var Accordion = Accordion$1;
var AccordionItem = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionItem$1, {
	ref,
	className: cn("border-b", className),
	...props
}));
AccordionItem.displayName = "AccordionItem";
var AccordionTrigger = import_react.forwardRef(({ className, children, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionHeader, {
	className: "flex",
	children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AccordionTrigger$1, {
		ref,
		className: cn("flex flex-1 items-center justify-between py-4 font-medium transition-all hover:underline [&[data-state=open]>svg]:rotate-180", className),
		...props,
		children: [children, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChevronDown, { className: "h-4 w-4 shrink-0 transition-transform duration-200" })]
	})
}));
AccordionTrigger.displayName = AccordionTrigger$1.displayName;
var AccordionContent = import_react.forwardRef(({ className, children, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionContent$1, {
	ref,
	className: "overflow-hidden text-sm transition-all data-[state=closed]:animate-accordion-up data-[state=open]:animate-accordion-down",
	...props,
	children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: cn("pb-4 pt-0", className),
		children
	})
}));
AccordionContent.displayName = AccordionContent$1.displayName;
var features$1 = [{
	icon: Search,
	title: "Smart Discovery",
	tagline: "Find the right manufacturer in minutes, not weeks.",
	accordions: [
		{
			icon: Sparkles,
			q: "AI-powered matching",
			a: "Upload your spec, design, or formulation. Snap AI scans 1,000+ verified manufacturers and surfaces the best fit by MOQ, price, lead time, and past projects."
		},
		{
			icon: ShieldCheck,
			q: "Every manufacturer verified",
			a: "GST-checked, capacity-audited, sample-reviewed. No fly-by-night brokers — only partners who've delivered for real brands."
		},
		{
			icon: FileText,
			q: "Quotes you can compare",
			a: "Side-by-side quotes with apples-to-apples pricing — material, MOQ, lead time, sample cost. No hidden markups, no broker commissions."
		}
	]
}, {
	icon: LayoutDashboard,
	title: "Order 360",
	tagline: "From PO to doorstep — managed in one dashboard.",
	accordions: [
		{
			icon: MessageSquare,
			q: "Sample & approval workflow",
			a: "Coordinate sample requests, sign-offs, and revisions in one clean thread — not across WhatsApp, email, and phone calls."
		},
		{
			icon: Truck,
			q: "Live production & shipment tracking",
			a: "Real-time status from production floor to your warehouse. Know exactly where your order is at every stage."
		},
		{
			icon: CreditCard,
			q: "Payments & milestones",
			a: "Tracked advance, balance, and milestone payments. Clear records, GST-compliant invoices, zero chasing."
		}
	]
}];
function BrandsDeepDiveSection() {
	const { ref, isVisible } = useScrollReveal(.1);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "for-brands",
		className: "bg-muted py-14 md:py-20",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-[5vw] md:px-8",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "label-eyebrow",
						children: "For Brands & Retailers"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "mt-3 font-heading text-[32px] font-semibold tracking-tight text-foreground md:text-[38px]",
						children: "Source faster. Manage smarter. Ship on time."
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-4 text-base text-muted-foreground",
						children: "Two pillars built for D2C and retail brands — AI discovery up front, end-to-end order management after."
					})
				]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-12 grid gap-6 md:grid-cols-2",
				children: features$1.map((f, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: `flex h-full flex-col rounded-2xl border border-border bg-card p-7 card-soft transition-all hover:-translate-y-1 hover:border-primary/40 ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
					style: { animationDelay: `${120 + i * 120}ms` },
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex items-center gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "flex h-11 w-11 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-[0_8px_24px_-8px_hsl(var(--primary)/0.6)]",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(f.icon, { className: "h-5 w-5" })
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "font-heading text-lg font-semibold text-foreground",
								children: f.title
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-3 text-base text-muted-foreground",
							children: f.tagline
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Accordion, {
							type: "single",
							collapsible: true,
							className: "mt-5 w-full",
							children: f.accordions.map((a, j) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AccordionItem, {
								value: `${i}-${j}`,
								className: "border-border",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionTrigger, {
									className: "text-left text-sm font-semibold text-foreground hover:no-underline",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "flex items-center gap-2.5",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(a.icon, { className: "h-4 w-4 text-primary" }), a.q]
									})
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionContent, {
									className: "pl-[26px] text-sm leading-relaxed text-muted-foreground",
									children: a.a
								})]
							}, a.q))
						})
					]
				}, f.title))
			})]
		})
	});
}
var features = [{
	icon: Bell,
	title: "Lead Engine",
	tagline: "Only verified, ready-to-act brands — no spam, no tyre-kickers.",
	accordions: [
		{
			icon: ShieldCheck,
			q: "Every lead is verified",
			a: "Brand GST, SKUs live in market, decision-maker contact, and intent confirmed before a lead reaches you. No more wasted intro calls."
		},
		{
			icon: Funnel,
			q: "Smart filtering by your capabilities",
			a: "You only see briefs that match your MOQ, materials, machines, and turnaround. Skip the noise that doesn't fit your line."
		},
		{
			icon: Target,
			q: "Match score on every brief",
			a: "Snap AI scores each brief against your past projects so you can prioritise the highest-fit opportunities first."
		}
	]
}, {
	icon: Workflow,
	title: "Manufacturer OS",
	tagline: "Run every client conversation, sample, and order from one place.",
	accordions: [
		{
			icon: Users,
			q: "All clients in one dashboard",
			a: "Active briefs, samples in flight, production schedules, dispatched orders — every client and order in a single view."
		},
		{
			icon: FileCheck,
			q: "Samples, approvals, POs handled",
			a: "Capture sample feedback, lock approvals, raise POs, and track milestone payments without switching tools."
		},
		{
			icon: ChartColumn,
			q: "Capacity & revenue insights",
			a: "See line utilisation, pipeline value, and repeat-order share so you can plan ahead and grow with the right brands."
		}
	]
}];
function ManufacturersDeepDiveSection() {
	const { ref, isVisible } = useScrollReveal(.1);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "for-manufacturers",
		className: "bg-background py-14 md:py-20",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-[5vw] md:px-8",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "label-eyebrow",
						children: "For Manufacturers"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "mt-3 font-heading text-[32px] font-semibold tracking-tight text-foreground md:text-[38px]",
						children: "Better leads. Less chasing. More orders."
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-4 text-base text-muted-foreground",
						children: "Two pillars built for contract manufacturers — a clean lead pipeline up top, a complete operating system below."
					})
				]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-12 grid gap-6 md:grid-cols-2",
				children: features.map((f, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: `flex h-full flex-col rounded-2xl border border-border bg-card p-7 card-soft transition-all hover:-translate-y-1 hover:border-primary/40 ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
					style: { animationDelay: `${120 + i * 120}ms` },
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex items-center gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "flex h-11 w-11 items-center justify-center rounded-xl bg-primary text-primary-foreground shadow-[0_8px_24px_-8px_hsl(var(--primary)/0.6)]",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(f.icon, { className: "h-5 w-5" })
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "font-heading text-lg font-semibold text-foreground",
								children: f.title
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-3 text-base text-muted-foreground",
							children: f.tagline
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Accordion, {
							type: "single",
							collapsible: true,
							className: "mt-5 w-full",
							children: f.accordions.map((a, j) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AccordionItem, {
								value: `${i}-${j}`,
								className: "border-border",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionTrigger, {
									className: "text-left text-sm font-semibold text-foreground hover:no-underline",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "flex items-center gap-2.5",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(a.icon, { className: "h-4 w-4 text-primary" }), a.q]
									})
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AccordionContent, {
									className: "pl-[26px] text-sm leading-relaxed text-muted-foreground",
									children: a.a
								})]
							}, a.q))
						})
					]
				}, f.title))
			})]
		})
	});
}
var steps = [
	{
		n: "1",
		title: "Submit Your Brief",
		desc: "Share your product, packaging type, quantity, and timeline."
	},
	{
		n: "2",
		title: "Get Matched",
		desc: "We surface verified manufacturers suited to your requirements."
	},
	{
		n: "3",
		title: "Review & Approve",
		desc: "Compare options, confirm samples, lock in pricing."
	},
	{
		n: "4",
		title: "Order Managed",
		desc: "Snaplogo coordinates with the manufacturer end-to-end."
	},
	{
		n: "5",
		title: "Track to Delivery",
		desc: "Real-time updates on production and shipping, no follow-up needed."
	}
];
function HowItWorksSection() {
	const { ref, isVisible } = useScrollReveal();
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "how-it-works",
		className: "py-12 md:py-[88px] bg-muted",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-5 md:px-6",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "label-eyebrow",
							children: "How Snaplogo Works"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							className: "mt-3 font-heading text-[26px] font-semibold leading-tight tracking-tight text-foreground md:text-[38px]",
							children: "From brief to delivery — and everything that makes it work"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-3 text-[15px] leading-relaxed text-muted-foreground md:mt-4 md:text-base",
							children: "Five simple steps move your order from inquiry to your warehouse. Behind each step, Snaplogo handles the sourcing, pricing, samples, and coordination — so you can procure with confidence."
						})
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-16 hidden md:block",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "relative px-4",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "absolute left-[10%] right-[10%] top-6 h-px bg-border" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "relative grid grid-cols-5 gap-6",
							children: steps.map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: `flex min-w-0 flex-col items-center px-2 text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
								style: { animationDelay: `${i * 100}ms` },
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
										className: "relative z-10 flex h-12 w-12 items-center justify-center rounded-full bg-primary text-base font-bold text-primary-foreground shadow-md",
										children: s.n
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
										className: "mt-5 font-heading text-base font-semibold text-foreground",
										children: s.title
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
										className: "mt-1 text-[13px] leading-relaxed text-muted-foreground",
										children: s.desc
									})
								]
							}, s.n))
						})]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-12 md:hidden",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "relative space-y-8",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "absolute left-6 top-2 bottom-2 w-px bg-border" }), steps.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "relative flex gap-4",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "relative z-10 flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary text-base font-bold text-primary-foreground",
								children: s.n
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "pt-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
									className: "font-heading text-base font-semibold text-foreground",
									children: s.title
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-1 text-sm leading-relaxed text-muted-foreground",
									children: s.desc
								})]
							})]
						}, s.n))]
					})
				})
			]
		})
	});
}
var items$1 = [
	{
		image: category_stand_up_pouches_default,
		title: "Stand-Up Pouches",
		desc: "Custom printed, food-grade, flexible MOQs. Perfect for snacks, supplements, and pantry brands."
	},
	{
		image: category_flat_pouches_default,
		title: "Flat & Pillow Pouches",
		desc: "Lightweight, cost-effective packaging for sachets, powders, and single-serve formats."
	},
	{
		image: "/assets/category-wrappers-bxwRIBR1.webp",
		title: "Custom Wrappers",
		desc: "High-quality printed wrappers for confectionery, bakery, and FMCG products."
	}
];
function WhatWeOfferSection() {
	const { ref, isVisible } = useScrollReveal();
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "what-we-offer",
		className: "pt-12 md:pt-[88px] pb-8 md:pb-10 bg-background",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-5 md:px-6",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "label-eyebrow",
							children: "What We Offer"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							className: "mt-3 font-heading text-[26px] font-semibold leading-tight tracking-tight text-foreground md:text-[38px]",
							children: "Starting with packaging — built to grow with you"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-3 text-[15px] leading-relaxed text-muted-foreground md:mt-4 md:text-base",
							children: "We're beginning with flexible, high-quality packaging solutions for FMCG brands — pouches, wrappers, and more — with plans to expand across categories."
						})
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-8 grid gap-4 md:mt-12 md:gap-6 md:grid-cols-3",
					children: items$1.map((it, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: `rounded-2xl border border-border bg-card p-6 card-soft ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
						style: { animationDelay: `${i * 80}ms` },
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "h-40 overflow-hidden rounded-xl bg-secondary",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									src: it.image,
									alt: it.title,
									loading: "lazy",
									width: 800,
									height: 640,
									className: "h-full w-full object-cover"
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "mt-5 font-heading text-lg font-semibold text-foreground",
								children: it.title
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-2 text-base leading-relaxed text-muted-foreground",
								children: it.desc
							})
						]
					}, it.title))
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-8 text-center",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
						href: "#sign-up",
						className: "inline-flex items-center gap-1.5 text-sm font-semibold text-primary hover:underline",
						children: ["More categories coming soon ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
					})
				})
			]
		})
	});
}
function CTASection() {
	const { ref, isVisible } = useScrollReveal();
	const [showForm, setShowForm] = (0, import_react.useState)(false);
	const [submitted, setSubmitted] = (0, import_react.useState)(false);
	const [submitting, setSubmitting] = (0, import_react.useState)(false);
	const [brand, setBrand] = (0, import_react.useState)("");
	const [email, setEmail] = (0, import_react.useState)("");
	const [requirement, setRequirement] = (0, import_react.useState)("");
	const [quickEmail, setQuickEmail] = (0, import_react.useState)("");
	(0, import_react.useEffect)(() => {
		const handler = (e) => {
			const detail = e.detail;
			if (detail?.email) {
				setEmail(detail.email);
				setQuickEmail(detail.email);
			}
			if (detail?.requirement) setRequirement(detail.requirement);
			setShowForm(true);
			setTimeout(() => document.getElementById("cta-brand")?.focus(), 80);
		};
		window.addEventListener("open-access-form", handler);
		return () => window.removeEventListener("open-access-form", handler);
	}, []);
	const handleSubmit = async (e) => {
		e.preventDefault();
		if (!email.trim() || !brand.trim() || !requirement.trim()) return;
		setSubmitting(true);
		const { error } = await supabase.from("access_requests").insert({
			brand: brand.trim(),
			email: email.trim(),
			requirement: requirement.trim()
		});
		setSubmitting(false);
		if (error) {
			toast.error("Submission failed", { description: error.message });
			return;
		}
		setSubmitted(true);
	};
	const handleQuickSubmit = (e) => {
		e.preventDefault();
		setEmail(quickEmail);
		setShowForm(true);
		setTimeout(() => document.getElementById("cta-brand")?.focus(), 50);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "sign-up",
		className: "bg-primary py-16 md:py-24",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "mx-auto max-w-content px-6 text-center",
			children: submitted ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: isVisible ? "animate-reveal-up" : "opacity-0",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { className: "mx-auto h-12 w-12 text-primary-foreground" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "mt-4 font-heading text-3xl font-semibold text-primary-foreground",
						children: "We'll be in touch"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-2 text-base text-primary-foreground/80",
						children: "Thanks for signing up. Our team will reach out shortly."
					})
				]
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: isVisible ? "animate-reveal-up" : "opacity-0",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "mx-auto max-w-2xl font-heading text-[32px] font-semibold tracking-tight text-primary-foreground md:text-[38px]",
						children: "Start sourcing smarter today"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mx-auto mt-4 max-w-xl text-base text-primary-foreground/80 md:text-lg",
						children: "Join D2C brands already using Snaplogo to find better manufacturers and ship faster."
					}),
					!showForm ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
						onSubmit: handleQuickSubmit,
						className: "mx-auto mt-8 flex w-full max-w-md items-center rounded-full bg-background p-1.5 shadow-md",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
							type: "email",
							required: true,
							value: quickEmail,
							onChange: (e) => setQuickEmail(e.target.value),
							placeholder: "your@brand.com",
							className: "h-10 flex-1 bg-transparent px-4 text-sm text-foreground outline-hidden placeholder:text-muted-foreground"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
							type: "submit",
							className: "inline-flex h-10 items-center gap-2 rounded-full bg-primary px-5 text-[13px] font-bold uppercase tracking-wider text-primary-foreground transition-colors hover:bg-[#C2410C]",
							children: ["Sign Up ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
						})]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-3 text-xs text-primary-foreground/70",
						children: "No credit card required. Free to get started."
					})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
						onSubmit: handleSubmit,
						className: "mx-auto mt-8 max-w-md space-y-3 rounded-2xl bg-background p-6 text-left card-soft",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
								htmlFor: "cta-brand",
								className: "mb-1.5 block text-sm font-medium text-foreground",
								children: ["Brand name ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-primary",
									children: "*"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								id: "cta-brand",
								type: "text",
								required: true,
								maxLength: 100,
								value: brand,
								onChange: (e) => setBrand(e.target.value),
								className: "w-full rounded-xl border border-border bg-background px-4 py-2.5 text-sm text-foreground outline-hidden focus:border-primary focus:ring-2 focus:ring-primary/20 placeholder:text-muted-foreground",
								placeholder: "Your brand name"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
								htmlFor: "cta-email",
								className: "mb-1.5 block text-sm font-medium text-foreground",
								children: ["Email ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-primary",
									children: "*"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								id: "cta-email",
								type: "email",
								required: true,
								maxLength: 255,
								value: email,
								onChange: (e) => setEmail(e.target.value),
								className: "w-full rounded-xl border border-border bg-background px-4 py-2.5 text-sm text-foreground outline-hidden focus:border-primary focus:ring-2 focus:ring-primary/20 placeholder:text-muted-foreground",
								placeholder: "you@brand.com"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
								htmlFor: "cta-requirement",
								className: "mb-1.5 block text-sm font-medium text-foreground",
								children: ["What do you need? ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-primary",
									children: "*"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
								id: "cta-requirement",
								required: true,
								maxLength: 1e3,
								rows: 3,
								value: requirement,
								onChange: (e) => setRequirement(e.target.value),
								className: "w-full resize-none rounded-xl border border-border bg-background px-4 py-2.5 text-sm text-foreground outline-hidden focus:border-primary focus:ring-2 focus:ring-primary/20 placeholder:text-muted-foreground",
								placeholder: "e.g. 5,000 stand-up pouches for a snacks launch..."
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
								type: "submit",
								disabled: submitting,
								className: "inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-primary text-[13px] font-bold uppercase tracking-wider text-primary-foreground transition-colors hover:bg-[#C2410C] disabled:opacity-60",
								children: [submitting ? "Submitting..." : "Submit", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
							})
						]
					})
				]
			})
		})
	});
}
var rows = [
	{
		feature: "Manufacturer Discovery",
		old: "100 calls, weeks of effort",
		snap: "Matched in minutes"
	},
	{
		feature: "Pricing Transparency",
		old: "Bait-and-switch quotes",
		snap: "Clear pricing upfront and NO Commission"
	},
	{
		feature: "MOQ Flexibility",
		old: "Built for large brands only",
		snap: "Emerging-brand friendly"
	},
	{
		feature: "Order Coordination",
		old: "WhatsApp chaos",
		snap: "Managed, single thread"
	},
	{
		feature: "Order Visibility",
		old: "Silent after payment",
		snap: "Live tracking dashboard"
	},
	{
		feature: "Quality Consistency",
		old: "Hit or miss post-sample",
		snap: "Verified, monitored partners"
	}
];
function ComparisonSection() {
	const { ref, isVisible } = useScrollReveal();
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "why-snaplogo",
		className: "py-14 md:py-[88px] bg-background",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-6",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "label-eyebrow",
					children: "Why Snaplogo"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
					className: "mt-3 font-heading text-[32px] font-semibold tracking-tight text-foreground md:text-[38px]",
					children: "The smarter alternative to brokers and directories"
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: `mx-auto mt-12 max-w-4xl overflow-hidden rounded-2xl border border-border card-soft ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				style: { animationDelay: "150ms" },
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "overflow-x-auto",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
						className: "w-full min-w-[640px] border-collapse text-sm",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
							className: "bg-primary text-primary-foreground",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
									className: "px-5 py-4 text-left font-heading text-sm font-semibold",
									children: "Feature"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
									className: "px-5 py-4 text-left font-heading text-sm font-semibold",
									children: "The Old Way"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
									className: "px-5 py-4 text-left font-heading text-sm font-semibold",
									children: "Snaplogo"
								})
							]
						}) }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: rows.map((r, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
							className: i % 2 === 0 ? "bg-background" : "bg-muted",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
									className: "px-5 py-4 font-semibold text-foreground",
									children: r.feature
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
									className: "px-5 py-4 text-muted-foreground",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-2",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-4 w-4 text-destructive" }), r.old]
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
									className: "px-5 py-4 font-medium text-primary",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "inline-flex items-center gap-2",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-4 w-4 text-primary" }), r.snap]
									})
								})
							]
						}, r.feature)) })]
					})
				})
			})]
		})
	});
}
var reviews = [
	{
		quote: "Used to spend two weeks finding a pouch manufacturer. Now I spend that time arguing about flavour names instead. Much better problem to have.",
		name: "Ravi V.",
		role: "Founder, The Snack Lab",
		initials: "RV"
	},
	{
		quote: "Our last supplier went silent post-payment. Snaplogo's tracking meant we actually knew where our order was — a novel concept, apparently.",
		name: "Ananya S.",
		role: "Co-Founder, Bare Basics",
		initials: "AS"
	},
	{
		quote: "Pricing was exactly what was quoted. I almost called to check if something had gone wrong. It hadn't. Highly recommend.",
		name: "Karan M.",
		role: "Head of Ops, Daily Ritual",
		initials: "KM"
	}
];
function Card({ r }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "w-[320px] shrink-0 rounded-2xl border border-border bg-card p-7 card-soft",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
			className: "italic text-base leading-relaxed text-foreground line-clamp-4",
			children: [
				"\"",
				r.quote,
				"\""
			]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mt-5 flex items-center gap-3",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "flex h-10 w-10 items-center justify-center rounded-full bg-secondary text-sm font-bold text-primary",
				children: r.initials
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "text-sm font-semibold text-foreground",
				children: r.name
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "text-xs text-muted-foreground",
				children: r.role
			})] })]
		})]
	});
}
function ReviewsSection() {
	const { ref, isVisible } = useScrollReveal();
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		ref,
		id: "reviews",
		className: "py-14 md:py-[88px] bg-muted overflow-hidden",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "mx-auto max-w-content px-6",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "label-eyebrow",
					children: "What Brands Say"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
					className: "mt-3 font-heading text-[32px] font-semibold tracking-tight text-foreground md:text-[38px]",
					children: "Procurement, the way it should've always been"
				})]
			})
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "mt-12 marquee-pause",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "flex w-max gap-5 pr-6 animate-marquee",
				children: [...reviews, ...reviews].map((r, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Card, { r }, i))
			})
		})]
	});
}
var faqs = [
	{
		q: "What categories does Snaplogo cover?",
		a: "We're starting with flexible packaging (pouches, wrappers) for FMCG brands, with more categories coming soon."
	},
	{
		q: "What MOQs can I expect?",
		a: "Our manufacturer network is specifically selected to work with smaller quantities suited for emerging D2C brands."
	},
	{
		q: "How does pricing work?",
		a: "You receive a clear, itemised quote before committing to any order. No hidden charges or last-minute revisions."
	},
	{
		q: "How do you ensure quality?",
		a: "All manufacturers on our platform are onboarded through a verification process. We also manage sample approvals before production begins."
	},
	{
		q: "Is Snaplogo free to use?",
		a: "Getting started and discovering manufacturers is free. We'll share pricing details for managed services at sign-up."
	},
	{
		q: "How long does an order typically take?",
		a: "Timelines vary by product and quantity, but we'll share a clear production and delivery estimate before your order is confirmed."
	},
	{
		q: "Do you charge commissions?",
		a: "No. We charge no commission and maintain complete pricing transparency with the manufacturers."
	}
];
function FAQSection() {
	const { ref, isVisible } = useScrollReveal();
	const [openIndex, setOpenIndex] = (0, import_react.useState)(0);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		ref,
		id: "faq",
		className: "py-12 md:py-[88px] bg-background",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto max-w-content px-5 md:px-6",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: `mx-auto max-w-2xl text-center ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "label-eyebrow",
					children: "FAQs"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
					className: "mt-3 font-heading text-[26px] font-semibold leading-tight tracking-tight text-foreground md:text-[38px]",
					children: "Common questions"
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: `mx-auto mt-8 max-w-2xl md:mt-12 ${isVisible ? "animate-reveal-up" : "opacity-0"}`,
				style: { animationDelay: "150ms" },
				children: faqs.map((faq, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "border-b border-border",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
						onClick: () => setOpenIndex(openIndex === i ? null : i),
						className: "flex w-full items-center justify-between py-5 text-left",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "pr-4 font-heading text-base font-semibold text-foreground",
							children: faq.q
						}), openIndex === i ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Minus, { className: "h-5 w-5 shrink-0 text-primary" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, { className: "h-5 w-5 shrink-0 text-muted-foreground" })]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: `overflow-hidden transition-all duration-300 ${openIndex === i ? "max-h-40 pb-5" : "max-h-0"}`,
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "text-base leading-relaxed text-muted-foreground",
							children: faq.a
						})
					})]
				}, i))
			})]
		})
	});
}
function ScrollProgress() {
	const [progress, setProgress] = (0, import_react.useState)(0);
	(0, import_react.useEffect)(() => {
		const onScroll = () => {
			const h = document.documentElement;
			const scrolled = h.scrollTop;
			const max = h.scrollHeight - h.clientHeight;
			setProgress(max > 0 ? scrolled / max * 100 : 0);
		};
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, []);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "fixed left-0 right-0 top-0 z-[60] h-0.5 bg-transparent",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "h-full bg-primary transition-[width] duration-150 ease-out",
			style: { width: `${progress}%` }
		})
	});
}
function BackToTop() {
	const [visible, setVisible] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		const onScroll = () => setVisible(window.scrollY > 600);
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, []);
	if (!visible) return null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
		onClick: () => window.scrollTo({
			top: 0,
			behavior: "smooth"
		}),
		"aria-label": "Back to top",
		className: "fixed bottom-6 right-6 z-50 flex h-11 w-11 items-center justify-center rounded-full border border-border bg-surface-raised text-heading shadow-lg shadow-primary/10 transition-all duration-200 hover:border-primary/40 hover:bg-amber-subtle active:scale-95",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowUp, { className: "h-5 w-5" })
	});
}
function useScrollSpy(ids, offset = 100) {
	const [activeId, setActiveId] = (0, import_react.useState)("");
	(0, import_react.useEffect)(() => {
		const onScroll = () => {
			let current = "";
			for (const id of ids) {
				const el = document.getElementById(id);
				if (!el) continue;
				if (el.getBoundingClientRect().top - offset <= 0) current = id;
			}
			setActiveId(current);
		};
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, [ids, offset]);
	return activeId;
}
var items = [
	{
		id: "capabilities",
		label: "How It Helps"
	},
	{
		id: "how-it-works",
		label: "How It Works"
	},
	{
		id: "what-we-offer",
		label: "What We Offer"
	},
	{
		id: "platform",
		label: "Dashboard"
	},
	{
		id: "why-snaplogo",
		label: "Compare"
	},
	{
		id: "reviews",
		label: "Reviews"
	},
	{
		id: "faq",
		label: "FAQs"
	}
];
function SectionNav() {
	const [show, setShow] = (0, import_react.useState)(false);
	const active = useScrollSpy(items.map((i) => i.id), 140);
	(0, import_react.useEffect)(() => {
		const onScroll = () => setShow(window.scrollY > 480);
		onScroll();
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => window.removeEventListener("scroll", onScroll);
	}, []);
	const onClick = (e, id) => {
		e.preventDefault();
		document.getElementById(id)?.scrollIntoView({ behavior: "smooth" });
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: cn("sticky top-16 z-40 h-12 border-b border-border bg-background transition-opacity duration-200", show ? "opacity-100" : "pointer-events-none opacity-0"),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("nav", {
			className: "mx-auto h-full max-w-content overflow-x-auto px-[5vw] md:px-8",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
				className: "flex h-full items-center justify-start gap-6 whitespace-nowrap md:justify-center md:gap-8",
				children: items.map((it) => {
					const isActive = active === it.id;
					return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", {
						className: "flex h-full items-center",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: `#${it.id}`,
							onClick: (e) => onClick(e, it.id),
							className: cn("flex h-full items-center border-b-2 text-[13px] font-medium transition-colors", isActive ? "border-primary text-primary" : "border-transparent text-muted-foreground hover:text-primary"),
							children: it.label
						})
					}, it.id);
				})
			})
		})
	});
}
function Index() {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-h-screen bg-background",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ScrollProgress, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Header, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(HeroSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SectionNav, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(BrandsDeepDiveSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ManufacturersDeepDiveSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(HowItWorksSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(WhatWeOfferSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CTASection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ComparisonSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ReviewsSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(FAQSection, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Footer, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(BackToTop, {})
		]
	});
}
var SplitComponent = Index;
//#endregion
export { SplitComponent as component };
