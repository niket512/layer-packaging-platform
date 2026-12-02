import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { a as useSearchParams, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { A as MapPin, O as MessageCircle, Y as ExternalLink, _t as ArrowLeft, gt as ArrowRight, h as Search, st as Check, ut as Building2 } from "../_libs/lucide-react.mjs";
import { n as CheckboxIndicator, t as Checkbox$1 } from "../_libs/@radix-ui/react-checkbox+[...].mjs";
import { a as networkStates, i as networkManufacturers, o as pouchTypes, r as manufacturerContact, t as filterNetwork } from "./manufacturer-network-Cw9AX4FC.mjs";
import { a as DialogTitle, i as DialogHeader, n as DialogContent, r as DialogDescription, t as Dialog } from "./dialog-DX9O6Qtd.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/manufacturer-network-BTrG9LVM.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var Checkbox = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Checkbox$1, {
	ref,
	className: cn("peer h-4 w-4 shrink-0 rounded-sm border border-primary ring-offset-background data-[state=checked]:bg-primary data-[state=checked]:text-primary-foreground focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50", className),
	...props,
	children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CheckboxIndicator, {
		className: cn("flex items-center justify-center text-current"),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-4 w-4" })
	})
}));
Checkbox.displayName = Checkbox$1.displayName;
var summaries = {
	"M R Print Pack (Marutiram Print Pack)": {
		tiers: [{
			label: "Ready Box",
			value: "From 200 pieces"
		}],
		note: "Samples available"
	},
	"Skyline Commodities And Gases": { tiers: [{
		label: "Listed 3-ply box",
		value: "1,000 pieces"
	}] },
	"Aaradhya Enterprises": { tiers: [{
		label: "Listed 5-ply carton",
		value: "400 pieces"
	}] },
	"Vikrama Industries": { tiers: [{
		label: "Standard boxes",
		value: "5,000 boxes"
	}, {
		label: "Larger sizes",
		value: "1,000 boxes"
	}] },
	"Sunrise Industries": {
		tiers: [{
			label: "Preferred order",
			value: "1,000 pieces"
		}],
		note: "Flexible quantities"
	},
	"L D Enterprise": {
		tiers: [{
			label: "Listed industrial box",
			value: "10,000"
		}],
		note: "Unit not specified"
	},
	"Shrushi Polymers Private Limited": { tiers: [{
		label: "3-ply / 7-ply boxes",
		value: "100 pieces"
	}, {
		label: "Listed carton",
		value: "1,000 pieces"
	}] },
	"Bioleaf Manufacturing": {
		tiers: [{
			label: "Custom printed",
			value: "Typically from 1,000 units"
		}],
		note: "Depends on dimensions"
	},
	"Majoka Industries": { tiers: [{
		label: "Listed MOQ",
		value: "100 pieces"
	}] },
	"Aarisha Packaging Solutions Pvt Ltd": { tiers: [{
		label: "Flexible MOQ",
		value: "From 500 pieces"
	}] },
	"Box Makers India": { tiers: [{
		label: "Ready stock",
		value: "From 1 box"
	}] },
	"House of Packaging": { tiers: [{
		label: "Listed MOQ",
		value: "1,000 pieces"
	}] },
	"BoxCraft Packaging": {
		tiers: [{
			label: "Listed MOQ",
			value: "250"
		}],
		note: "Unit not specified"
	},
	"Sharda Packagings": { tiers: [{
		label: "Selected products",
		value: "1,000 pieces"
	}] },
	"S. B. Packs & Prints": { tiers: [
		{
			label: "Export / fish boxes",
			value: "10 pieces"
		},
		{
			label: "Heavy-duty boxes",
			value: "100 pieces"
		},
		{
			label: "Pharma printed boxes",
			value: "25 pieces"
		}
	] },
	"Well Kept Packaging": { tiers: [{
		label: "3-ply / 5-ply boxes",
		value: "500 pieces"
	}] },
	"Arushi Industries": { tiers: [{
		label: "Listed MOQ",
		value: "1,000 pieces"
	}] },
	"Vani Packaging": { tiers: [{
		label: "Listed heavy-duty carton",
		value: "100 pieces"
	}] },
	"Sambhav Printers": { tiers: [
		{
			label: "Double-wall 5-ply",
			value: "1,500 pieces"
		},
		{
			label: "Printed 5-ply cartons",
			value: "800 pieces"
		},
		{
			label: "E-commerce 3-ply",
			value: "2,500 pieces"
		}
	] },
	"VA Cartons": { tiers: [{
		label: "Listed stock 5-ply box",
		value: "5 pieces"
	}] },
	"SSQ International": { tiers: [{
		label: "LED / garment boxes",
		value: "1,000 pieces"
	}, {
		label: "Medicine boxes",
		value: "10,000 pieces"
	}] },
	"A V Packages": { tiers: [
		{
			label: "Selected products",
			value: "500 pieces"
		},
		{
			label: "Mailer boxes",
			value: "1,000 pieces"
		},
		{
			label: "Die-cut boxes",
			value: "5,000 pieces"
		},
		{
			label: "Heavy-duty industrial",
			value: "100 kg"
		}
	] },
	"Global Packaging Industries": { tiers: [{
		label: "Custom / carton products",
		value: "500 kg"
	}, {
		label: "Selected 3-ply boxes",
		value: "500 boxes"
	}] },
	"Print Impression India Private Limited": { tiers: [{
		label: "Printed corrugated box",
		value: "5,000 pieces"
	}] },
	"VEA Industries": { tiers: [{
		label: "Selected products",
		value: "500 pieces"
	}, {
		label: "Heavy-duty product",
		value: "1,000 pieces"
	}] },
	"Hycorr Containers Pvt. Ltd.": { tiers: [{
		label: "Listed MOQ",
		value: "5,000 pieces"
	}] },
	"Swiss Pac Pvt Ltd": { tiers: [
		{
			label: "Stock",
			value: "100 pieces"
		},
		{
			label: "Digital custom",
			value: "1,000 pieces"
		},
		{
			label: "Rotogravure",
			value: "10,000 pieces"
		}
	] },
	"Giriraj Flexi Pack Pvt Ltd": {
		tiers: [{
			label: "Listed MOQ",
			value: "500 kg"
		}],
		note: "Confirm with supplier"
	},
	"Sambhav Foils & Flexibles": { tiers: [{
		label: "Selected pouches",
		value: "300–500 pieces"
	}, {
		label: "Laminates / rolls",
		value: "200–500 kg"
	}] },
	"PouchKart / Pacific Group": { tiers: [{
		label: "Starting order",
		value: "From 500 pieces"
	}, {
		label: "Average MOQ",
		value: "5,000 pieces"
	}] },
	"Pouch Factory": {
		tiers: [{
			label: "Pouches",
			value: "2,000–15,000 pieces"
		}, {
			label: "Spout pouch",
			value: "250 kg"
		}],
		note: "Depends on product"
	},
	"Royal Prints": { tiers: [
		{
			label: "Pouches",
			value: "3,000–20,000 pieces"
		},
		{
			label: "Flexo",
			value: "From 50 kg"
		},
		{
			label: "Spout",
			value: "100 kg"
		}
	] },
	"Nicepack Polyplast (P) Ltd": { tiers: [{
		label: "Listed MOQ",
		value: "1,000 kg"
	}] },
	"Stark Packmate": { tiers: [{
		label: "Rolls",
		value: "200–400 kg"
	}, {
		label: "Pouches",
		value: "10,000–20,000 pieces"
	}] }
};
function manufacturerMoq(company, notes = "") {
	const known = summaries[company];
	if (known) return known;
	return {
		tiers: [],
		note: /project-specific|varies|depends/i.test(notes) ? "Depends on specification" : /small.*bulk|bulk.*small|flexible|small or bulk/i.test(notes) ? "Flexible orders · confirm quantity" : void 0
	};
}
function ContactDetails({ entry }) {
	const contact = manufacturerContact(entry.company_name);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "min-w-0",
		children: contact.whatsapp ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
			asChild: true,
			variant: "secondary",
			size: "sm",
			className: "h-10 gap-2 rounded-md px-3 text-xs text-primary",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
				href: contact.whatsapp,
				target: "_blank",
				rel: "noopener noreferrer",
				title: "Open this listed number in WhatsApp; account availability is unconfirmed",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, { className: "h-4 w-4" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: "flex flex-col items-start leading-tight",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "font-semibold",
							children: "WhatsApp"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "mt-0.5 text-[11px] font-normal tabular-nums",
							children: contact.phone
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ExternalLink, { className: "h-3 w-3" })
				]
			})
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
			className: "inline-flex items-center gap-1.5 text-xs text-muted-foreground",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, { className: "h-3.5 w-3.5" }), "Contact not published"]
		})
	});
}
function MinimumOrder({ entry }) {
	const summary = manufacturerMoq(entry.company_name, entry.moq_or_packaging_notes);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-w-0",
		children: [summary.tiers.length ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
			className: "space-y-2",
			children: summary.tiers.map((tier) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 desk:block",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
					className: "text-xs leading-snug text-muted-foreground",
					children: tier.label
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
					className: "text-sm font-semibold tabular-nums text-foreground desk:mt-0.5",
					children: tier.value
				})]
			}, tier.label))
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "text-sm text-muted-foreground",
			children: "Confirm with supplier"
		}), summary.note && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "mt-1.5 text-xs leading-snug text-muted-foreground",
			children: summary.note
		})]
	});
}
function ProductSnapshot({ entry }) {
	const compact = entry.products_and_capabilities.split(/[,;]/).map((value) => value.trim()).filter(Boolean).filter((value) => value.length <= 42);
	if (compact.length < 2) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		className: "line-clamp-2 text-sm leading-relaxed text-muted-foreground",
		children: entry.products_and_capabilities || "Product details to be confirmed."
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "flex flex-wrap gap-1.5",
		children: compact.slice(0, 4).map((value, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			className: `max-w-full break-words rounded border border-border bg-muted/50 px-2 py-1 text-xs leading-snug text-foreground ${index === 3 ? "hidden sm:inline" : ""}`,
			children: value
		}, `${value}-${index}`))
	});
}
function ManufacturerNetwork() {
	const [params, setParams] = useSearchParams();
	const query = params.get("q") ?? "";
	const state = params.get("state") ?? "";
	const family = params.get("family") ?? "";
	const pouchType = params.get("type") ?? "";
	const contactsOnly = params.get("contact") === "yes";
	const [limit, setLimit] = (0, import_react.useState)(24);
	const [selected, setSelected] = (0, import_react.useState)(null);
	const results = (0, import_react.useMemo)(() => filterNetwork(query, state, family, pouchType, contactsOnly), [
		query,
		state,
		family,
		pouchType,
		contactsOnly
	]);
	const loadMore = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		const element = loadMore.current;
		if (!element || results.length <= limit) return;
		const observer = new IntersectionObserver(([entry]) => {
			if (entry?.isIntersecting) setLimit((value) => value + 24);
		}, { rootMargin: "300px" });
		observer.observe(element);
		return () => observer.disconnect();
	}, [limit, results.length]);
	const update = (key, value) => {
		const next = new URLSearchParams(params);
		if (value) next.set(key, value);
		else next.delete(key);
		if (key === "family") next.delete("type");
		setParams(next, { replace: true });
		setLimit(24);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-h-screen bg-background text-foreground",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
				className: "border-b border-border",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mx-auto flex max-w-content items-center justify-between gap-3 px-4 py-4 sm:px-6",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
						to: "/",
						className: "text-xl font-bold",
						children: ["snaplogo", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "text-primary",
							children: "."
						})]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						asChild: true,
						size: "sm",
						className: "rounded-full",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
							to: "/",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "sm:hidden",
									children: "Get quotes"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "hidden sm:inline",
									children: "Get packaging quotes"
								}),
								" ",
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})
							]
						})
					})]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", {
				className: "mx-auto max-w-content px-4 pb-12 sm:px-6",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
						to: "/",
						className: "mt-3 inline-flex items-center gap-1.5 text-xs text-muted-foreground hover:text-primary sm:mt-5",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, { className: "h-3.5 w-3.5" }), "Back to sourcing"]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						className: "grid gap-3 border-b border-border pb-4 pt-3 sm:gap-5 sm:pb-5 sm:pt-4 md:grid-cols-[1fr_260px] md:items-end",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
							className: "text-2xl font-bold leading-tight sm:text-3xl desk:text-4xl",
							children: "Manufacturer network"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-1.5 max-w-2xl text-sm leading-relaxed text-muted-foreground",
							children: "Packaging businesses across India"
						})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex gap-7 md:justify-end",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex items-baseline gap-2 md:block",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "text-lg font-bold sm:text-2xl",
									children: networkManufacturers.length
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "text-xs text-muted-foreground",
									children: "Listed businesses"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex items-baseline gap-2 md:block",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "text-lg font-bold sm:text-2xl",
									children: networkStates.length
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "text-xs text-muted-foreground",
									children: "States covered"
								})]
							})]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						"aria-label": "Manufacturer directory",
						className: "mt-2",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "sticky top-0 z-10 border-b border-border bg-background py-3",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
										className: "mb-3 flex gap-2",
										"aria-label": "Packaging categories",
										children: [
											["", "All packaging"],
											["boxes", "Boxes"],
											["pouches", "Pouches"]
										].map(([value, label]) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
											size: "sm",
											variant: family === value ? "default" : "outline",
											"aria-pressed": family === value,
											onClick: () => update("family", value),
											children: label
										}, value))
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: `grid grid-cols-2 gap-2 ${family === "pouches" ? "desk:grid-cols-[minmax(0,1fr)_180px_180px]" : "desk:grid-cols-[minmax(0,1fr)_220px]"}`,
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "relative col-span-2 desk:col-span-1",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Search, { className: "absolute left-3 top-3 h-4 w-4 text-muted-foreground" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
													"aria-label": "Search manufacturers",
													value: query,
													onChange: (event) => update("q", event.target.value),
													placeholder: "Company, city or packaging type",
													className: "h-11 pl-9 desk:h-10"
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("select", {
												"aria-label": "Filter by state",
												className: "h-10 min-w-0 rounded-md border border-input bg-background px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring",
												value: state,
												onChange: (event) => update("state", event.target.value),
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
													value: "",
													children: "All states"
												}), networkStates.map((value) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", { children: value }, value))]
											}),
											family === "pouches" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("select", {
												"aria-label": "Filter by pouch style",
												className: "h-10 min-w-0 rounded-md border border-input bg-background px-3 text-sm focus-visible:ring-2 focus-visible:ring-ring",
												value: pouchType,
												onChange: (event) => update("type", event.target.value),
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
													value: "",
													children: "All pouch styles"
												}), pouchTypes.map((value) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", { children: value }, value))]
											})
										]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
										className: "mt-3 flex w-fit cursor-pointer items-center gap-2 text-xs text-muted-foreground",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Checkbox, {
											checked: contactsOnly,
											onCheckedChange: (checked) => update("contact", checked === true ? "yes" : "")
										}), "With contact number"]
									})
								]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "my-3 flex items-center justify-between",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									"aria-live": "polite",
									className: "text-sm text-muted-foreground",
									children: [
										results.length,
										" businesses",
										state && ` in ${state}`
									]
								}), (query || state || family || contactsOnly) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									variant: "ghost",
									size: "sm",
									onClick: () => {
										setParams({});
										setLimit(24);
									},
									children: "Clear filters"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "hidden grid-cols-[1.2fr_1.3fr_1fr_160px] gap-4 border-b border-border bg-muted/40 px-4 py-3 text-xs font-semibold text-muted-foreground desk:grid",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Company & location" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Products" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Minimum order" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Contact" })
								]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "grid gap-3 sm:grid-cols-2 desk:grid-cols-1 desk:gap-0",
								children: results.slice(0, limit).map((entry) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
									className: "grid min-w-0 content-start gap-3 overflow-hidden rounded-lg border border-border bg-card p-3 sm:p-4 desk:grid-cols-[1.2fr_1.3fr_1fr_160px] desk:gap-4 desk:rounded-none desk:border-x-0 desk:border-t-0 desk:py-4",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "flex items-start gap-2.5",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
												"aria-hidden": "true",
												className: "flex h-9 w-9 shrink-0 items-center justify-center rounded-md bg-secondary text-xs font-bold text-primary",
												children: entry.company_name.split(/\s+/).slice(0, 2).map((word) => word[0]).join("").toUpperCase()
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "min-w-0",
												children: [
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
														className: "break-words text-base font-semibold leading-snug",
														children: entry.company_name
													}),
													/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
														className: "mt-1 flex items-start gap-1 text-xs leading-relaxed text-muted-foreground",
														children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MapPin, { className: "mt-0.5 h-3.5 w-3.5 shrink-0" }), entry.location_label || [entry.city, entry.state].filter(Boolean).join(", ") || "Location not provided"]
													}),
													entry.business_type && entry.business_type !== "Packaging business" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mt-1 text-xs font-medium text-primary",
														children: entry.business_type
													})
												]
											})]
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "min-w-0",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ProductSnapshot, { entry })
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "-mx-3 bg-muted/40 px-3 py-2.5 sm:-mx-4 sm:px-4 desk:mx-0 desk:bg-transparent desk:p-0",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
												className: "mb-1.5 text-[11px] font-semibold uppercase text-muted-foreground desk:hidden",
												children: "Minimum order"
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MinimumOrder, { entry })]
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "flex flex-wrap items-center justify-between gap-2 desk:flex-col desk:items-start desk:justify-start",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ContactDetails, { entry }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
												variant: "ghost",
												size: "sm",
												className: "h-11 shrink-0 px-2 text-xs desk:h-9",
												onClick: () => setSelected(entry),
												children: ["Full details ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
											})]
										})
									]
								}, `${entry.company_name}-${entry.city}`))
							}),
							!results.length && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "py-12 text-center",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Building2, { className: "mx-auto h-8 w-8 text-muted-foreground" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
										className: "mt-3 font-semibold",
										children: "No matching businesses"
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
										className: "mt-1 text-sm text-muted-foreground",
										children: "Try another city, packaging type or state."
									})
								]
							}),
							results.length > limit && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								ref: loadMore,
								className: "mt-6 text-center",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									variant: "outline",
									className: "rounded-full",
									onClick: () => setLimit((value) => value + 24),
									children: ["Show more manufacturers ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
								})
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("footer", {
						className: "mt-10 flex flex-wrap justify-between gap-3 border-t border-border pt-5 text-xs text-muted-foreground",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "mailto:contact@snapit.club",
							children: "contact@snapit.club"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/privacy-policy",
							children: "Privacy policy"
						})]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Dialog, {
				open: !!selected,
				onOpenChange: (open) => {
					if (!open) setSelected(null);
				},
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogContent, {
					className: "max-h-[85dvh] w-[calc(100%-2rem)] max-w-2xl overflow-y-auto rounded-lg",
					children: selected && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(DialogHeader, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogTitle, {
							className: "pr-6 text-xl leading-snug",
							children: selected.company_name
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogDescription, { children: selected.location_label || [selected.city, selected.state].filter(Boolean).join(", ") })] }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ContactDetails, { entry: selected }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
							className: "space-y-4 text-sm",
							children: [
								["Products & capabilities", selected.products_and_capabilities],
								["Address", selected.address],
								["Industries served", selected.industries_served],
								["Order notes", selected.moq_or_packaging_notes],
								["Quality & certifications", selected.certifications_or_quality_claims],
								["Notes", selected.notes]
							].filter(([, value]) => value).map(([label, value]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
								className: "font-semibold",
								children: label
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
								className: "mt-1 whitespace-pre-wrap break-words leading-relaxed text-muted-foreground",
								children: value
							})] }, label))
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "text-xs leading-relaxed text-muted-foreground",
							children: "A listing does not imply a partnership or endorsement by Snaplogo. Confirm factory ownership, specifications and commercial terms before ordering."
						})
					] })
				})
			})
		]
	});
}
var SplitComponent = ManufacturerNetwork;
//#endregion
export { SplitComponent as component };
