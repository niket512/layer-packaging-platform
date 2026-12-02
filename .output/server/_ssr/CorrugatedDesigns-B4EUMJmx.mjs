import { i as __toESM, n as __exportAll } from "../_runtime.mjs";
import { t as __exportAll$1 } from "./rolldown-runtime-D7D4PA-g.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { dt as Boxes, f as SlidersHorizontal, gt as ArrowRight, t as X } from "../_libs/lucide-react.mjs";
import { a as SelectValue, i as SelectTrigger, n as SelectContent, r as SelectItem, t as Select } from "./reference-spout-pouch-CwFiWKKD.mjs";
import { a as SheetTitle, i as SheetHeader, n as SheetContent, r as SheetDescription, t as Sheet } from "./sheet-DTWlFzgm.mjs";
import { a as PRIMARY_FILTERS, i as FAMILIES, n as CATEGORIES, o as browseDesigns, r as CLEAR_FILTERS, s as selectedDesignRequirement, t as BOX_DESIGNS } from "./packaging-catalogue-D9AoQApQ.mjs";
import { n as SHEET_DESIGNS, r as catalogueImage, t as POUCH_DESIGNS } from "./sheet-catalogue-D79ZVtsP.mjs";
import { i as trackDesign } from "./visitor-tracking-Dp3CY_TZ.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/CorrugatedDesigns-B4EUMJmx.js
var CorrugatedDesigns_B4EUMJmx_exports = /* @__PURE__ */ __exportAll({
	n: () => CorrugatedDesigns_exports,
	t: () => CorrugatedDesigns
});
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function DesignCard({ design, position, category, onDetails, onUse }) {
	const card = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		const node = card.current;
		if (!node) return;
		let timer;
		const observer = new IntersectionObserver((entries) => {
			window.clearTimeout(timer);
			if (entries.some((entry) => entry.isIntersecting && entry.intersectionRatio >= .5) && document.visibilityState === "visible") timer = window.setTimeout(() => {
				if (document.visibilityState === "visible") trackDesign("viewed", design.id, {
					position,
					category,
					family: design.family
				});
			}, 1e3);
		}, { threshold: [0, .5] });
		observer.observe(node);
		return () => {
			observer.disconnect();
			window.clearTimeout(timer);
		};
	}, [
		design.id,
		design.family,
		position,
		category
	]);
	const labels = [
		design.attributes.style?.[0],
		design.attributes.features?.[0],
		design.attributes.printing?.[0]
	].filter(Boolean);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
		ref: card,
		className: "group flex min-w-0 flex-col overflow-hidden rounded-2xl border border-border bg-card shadow-sm transition-all duration-200 motion-safe:hover:-translate-y-0.5 motion-safe:hover:shadow-md",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "relative aspect-square bg-muted/40",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				variant: "ghost",
				"aria-label": `View ${design.name}`,
				onClick: onDetails,
				className: "h-full w-full rounded-none p-2 sm:p-3",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src: catalogueImage(design.image, true),
					alt: design.name,
					loading: "lazy",
					decoding: "async",
					width: 640,
					height: 640,
					className: "h-full w-full object-contain transition-transform duration-300 motion-safe:group-hover:scale-[1.02]"
				})
			})
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "flex flex-1 flex-col border-t border-border/60 p-2.5 sm:p-3",
			children: [
				design.illustrative && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-[10px] font-medium text-muted-foreground",
					children: "Illustrative"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
					className: "mt-1 text-sm font-semibold leading-snug",
					children: design.name
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mb-2 mt-1 line-clamp-1 text-[11px] text-primary sm:mb-0 sm:mt-2 sm:text-xs",
					children: labels.join(" · ")
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mb-3 mt-2 hidden text-xs leading-relaxed sm:block text-muted-foreground",
					children: design.description
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mt-auto flex items-center justify-between gap-2",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						variant: "link",
						size: "sm",
						onClick: onDetails,
						className: "hidden h-8 px-0 text-xs sm:inline-flex",
						children: ["View details ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						size: "sm",
						onClick: onUse,
						className: "h-9 w-full rounded-full px-3 text-xs font-semibold sm:w-auto",
						children: ["Select ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
					})]
				})
			]
		})]
	});
}
var CorrugatedDesigns_exports = /* @__PURE__ */ __exportAll$1({ CorrugatedDesigns: () => CorrugatedDesigns });
var DESIGNS = [
	...SHEET_DESIGNS,
	...BOX_DESIGNS,
	...POUCH_DESIGNS
];
var PAGE = 24;
function CorrugatedDesigns({ onUseDesign, onlyFamily, selectedFamily, onFamilyChange }) {
	const [localFamily, setFamily] = (0, import_react.useState)(onlyFamily ?? "boxes");
	const family = onlyFamily ?? selectedFamily ?? localFamily;
	const [category, setCategory] = (0, import_react.useState)("all");
	const [filters, setFilters] = (0, import_react.useState)(CLEAR_FILTERS);
	const [showFilters, setShowFilters] = (0, import_react.useState)(false);
	const [limit, setLimit] = (0, import_react.useState)(PAGE);
	const [selected, setSelected] = (0, import_react.useState)(null);
	const primary = PRIMARY_FILTERS[family];
	const shown = (0, import_react.useMemo)(() => browseDesigns(DESIGNS, family, category, filters, "", "default"), [
		family,
		category,
		filters
	]);
	const reset = () => {
		setCategory("all");
		setFilters(CLEAR_FILTERS);
		setLimit(PAGE);
	};
	const switchFamily = (next) => {
		setFamily(next);
		onFamilyChange?.(next);
		reset();
	};
	(0, import_react.useEffect)(() => {
		setCategory("all");
		setFilters(CLEAR_FILTERS);
		setLimit(PAGE);
		setSelected(null);
	}, [family]);
	const useDesigns = (designs) => {
		designs.forEach((design) => trackDesign("selected", design.id, {
			position: shown.findIndex((d) => d.id === design.id) + 1,
			family,
			category
		}));
		window.__lovableEvents?.track?.("project.design_used", {
			family: designs[0]?.family ?? family,
			count: designs.length
		});
		setSelected(null);
		requestAnimationFrame(() => onUseDesign(selectedDesignRequirement(designs), designs));
	};
	const active = primary.filter((f) => filters[f.key] !== "all");
	const sentinelRef = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		const node = sentinelRef.current;
		if (!node || shown.length <= limit) return;
		const observer = new IntersectionObserver((entries) => {
			if (entries.some((e) => e.isIntersecting)) setLimit((l) => Math.min(l + PAGE, shown.length));
		}, { rootMargin: "600px 0px" });
		observer.observe(node);
		return () => observer.disconnect();
	}, [shown.length, limit]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		id: "browse-designs",
		"aria-label": "Browse packaging designs",
		className: "mt-8 border-t border-border pt-6 text-left md:mt-12 md:pt-8",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
				className: "text-xl font-semibold",
				children: "Explore formats"
			}) }),
			!onlyFamily && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				role: "tablist",
				"aria-label": "Packaging category",
				className: "mt-5 flex gap-1 overflow-x-auto border-b border-border pb-2",
				children: FAMILIES.map((f) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					role: "tab",
					"aria-selected": family === f.id,
					variant: family === f.id ? "default" : "ghost",
					size: "sm",
					onClick: () => switchFamily(f.id),
					className: "shrink-0 rounded-full text-xs",
					children: f.label
				}, f.id))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-4 flex gap-2 overflow-x-auto pb-2",
				role: "tablist",
				"aria-label": "Design categories",
				children: CATEGORIES[family].map((item) => {
					const representative = DESIGNS.find((d) => d.family === family && (item.id === "all" || d.categories.includes(item.id)));
					return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						variant: "outline",
						role: "tab",
						"aria-selected": category === item.id,
						onClick: () => {
							setCategory(item.id);
							setLimit(PAGE);
						},
						className: `h-20 w-24 shrink-0 flex-col gap-1 rounded-xl p-2 md:h-24 md:w-28 hover:bg-muted text-[11px] ${category === item.id ? "border-primary bg-accent text-primary" : "bg-card text-muted-foreground"}`,
						children: [representative ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							src: catalogueImage(representative.image, true),
							alt: "",
							width: 64,
							height: 52,
							loading: "lazy",
							decoding: "async",
							className: "h-12 w-16 object-contain"
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Boxes, { className: "!h-10 !w-10" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "whitespace-normal text-center leading-tight",
							children: item.label
						})]
					}, item.id);
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
				variant: "outline",
				size: "sm",
				onClick: () => setShowFilters((v) => !v),
				"aria-expanded": showFilters,
				className: "mt-3 rounded-full text-xs sm:hidden",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SlidersHorizontal, {}),
					"Filters",
					active.length > 0 && ` (${active.length})`
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: `mt-3 grid-cols-2 gap-2 sm:mt-4 sm:grid sm:grid-cols-2 ${showFilters ? "grid" : "hidden"}`,
				children: primary.map((filter) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
					className: "mb-1.5 block text-xs font-medium text-muted-foreground",
					children: filter.label
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
					value: filters[filter.key],
					onValueChange: (value) => {
						setFilters((previous) => ({
							...previous,
							[filter.key]: value
						}));
						setLimit(PAGE);
					},
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
						"aria-label": filter.label,
						className: "h-9 min-w-0 bg-card text-xs",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, {})
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SelectContent, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
							value: "all",
							children: "All"
						}),
						filter.options.map((value) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
							value,
							children: value
						}, value)),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
							value: "unspecified",
							children: "Unspecified"
						})
					] })]
				})] }, filter.key))
			}),
			(active.length > 0 || category !== "all") && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-3 flex flex-wrap items-center gap-1.5",
				children: [
					category !== "all" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						variant: "secondary",
						size: "sm",
						onClick: () => setCategory("all"),
						className: "h-7 rounded-full text-xs",
						"aria-label": "Remove category filter",
						children: [CATEGORIES[family].find((c) => c.id === category)?.label, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {})]
					}),
					active.map((f) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						variant: "secondary",
						size: "sm",
						className: "h-7 rounded-full text-xs",
						onClick: () => setFilters((prev) => ({
							...prev,
							[f.key]: "all"
						})),
						"aria-label": `Remove ${f.label} filter`,
						children: [
							f.label,
							": ",
							filters[f.key],
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {})
						]
					}, f.key)),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						variant: "link",
						size: "sm",
						className: "h-7 text-xs",
						onClick: reset,
						children: "Clear all filters"
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				"aria-live": "polite",
				className: "my-3 text-xs text-muted-foreground",
				children: [
					shown.length,
					" ",
					shown.length === 1 ? "design" : "designs"
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "grid grid-cols-2 gap-3 sm:gap-4 md:grid-cols-3",
				children: shown.slice(0, limit).map((d, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DesignCard, {
					design: d,
					position: index + 1,
					category,
					onDetails: () => {
						trackDesign("opened", d.id, {
							position: index + 1,
							family,
							category
						});
						setSelected(d);
					},
					onUse: () => useDesigns([d])
				}, d.id))
			}),
			shown.length > limit && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				ref: sentinelRef,
				"aria-hidden": true,
				className: "h-4"
			}),
			shown.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "py-12 text-center",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Boxes, { className: "mx-auto h-8 w-8 text-muted-foreground" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-3 text-sm font-medium",
						children: "No designs match your selection"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-1 text-xs text-muted-foreground",
						children: "Try a different category or fewer filters."
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						variant: "link",
						onClick: reset,
						children: "Reset filters"
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sheet, {
				open: selected !== null,
				onOpenChange: (open) => {
					if (!open) setSelected(null);
				},
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetContent, {
					className: "w-full overflow-y-auto sm:max-w-lg",
					onCloseAutoFocus: (e) => e.preventDefault(),
					children: selected && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SheetHeader, {
							className: "pr-6 text-left",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetTitle, { children: selected.name }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetDescription, { children: selected.description })]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							src: selected.image,
							alt: selected.name,
							decoding: "async",
							width: 640,
							height: 640,
							className: "mt-5 aspect-square w-full rounded-lg bg-card object-contain"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-xs text-muted-foreground",
							children: "Reference image — specs to be confirmed with the manufacturer."
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
							className: "mt-4 divide-y divide-border text-sm",
							children: [PRIMARY_FILTERS[selected.family].map((f) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "grid grid-cols-2 gap-3 py-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
									className: "text-muted-foreground",
									children: f.label
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
									className: "font-medium",
									children: selected.attributes[f.key]?.join(", ") || "Unspecified"
								})]
							}, f.key)), selected.details?.map(([k, v]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "grid grid-cols-2 gap-3 py-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
									className: "text-muted-foreground",
									children: k
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
									className: "font-medium",
									children: v
								})]
							}, k))]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							className: "mt-6 w-full rounded-full",
							onClick: () => useDesigns([selected]),
							children: ["Get a quote for this design ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
						})
					] })
				})
			})
		]
	});
}
//#endregion
export { CorrugatedDesigns_B4EUMJmx_exports as n, CorrugatedDesigns as t };
