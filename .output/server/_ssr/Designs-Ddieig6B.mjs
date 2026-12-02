import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { _t as ArrowLeft } from "../_libs/lucide-react.mjs";
import { t as CorrugatedDesigns } from "./CorrugatedDesigns-B4EUMJmx.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/Designs-Ddieig6B.js
var import_jsx_runtime = require_jsx_runtime();
var DESIGN_PREFILL_KEY = "snaplogo.design-prefill";
function Designs({ onlyFamily }) {
	const navigate = useNavigate$1();
	const useDesign = (prefill, designs) => {
		try {
			sessionStorage.setItem(DESIGN_PREFILL_KEY, JSON.stringify({
				prefill,
				designs
			}));
		} catch {}
		navigate("/");
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-h-screen bg-background text-foreground",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
			className: "sticky top-0 z-10 flex h-12 items-center gap-2 border-b border-border bg-card/90 px-4 backdrop-blur md:h-16 md:px-10",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
				to: "/",
				className: "flex items-center gap-2 font-bold",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: snaplogo_orange_default,
						alt: "",
						className: "h-6 w-6"
					}),
					"snaplogo",
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "text-primary",
						children: "."
					})
				]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				asChild: true,
				variant: "ghost",
				size: "sm",
				className: "ml-auto text-muted-foreground",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
					to: "/",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "Back to sourcing"]
				})
			})]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", {
			className: "mx-auto max-w-[1000px] px-4 pb-12 pt-8 md:px-10 md:pt-12",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "text-2xl font-bold tracking-tight md:text-4xl",
					children: onlyFamily === "pouches" ? "Flexible pouch designs" : "Packaging design gallery"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-2 max-w-xl text-sm leading-relaxed text-muted-foreground sm:text-base",
					children: onlyFamily === "pouches" ? "Stand-up pouches, sachets and more — find a reference for your next packaging order." : "Browse corrugated box and flexible pouch references. Pick a design to start a sourcing request with it attached."
				}),
				!onlyFamily && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					asChild: true,
					variant: "link",
					className: "mt-2 px-0",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
						to: "/designs/flexible-pouches",
						children: "Browse flexible pouch designs"
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-6",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CorrugatedDesigns, {
						onUseDesign: useDesign,
						onlyFamily
					}, onlyFamily ?? "all")
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
					"aria-label": "Packaging advice",
					className: "mt-8 flex flex-wrap gap-4 border-t border-border pt-6 text-sm text-primary",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/blog/packaging-specification-sheet-template",
							children: "Prepare your packaging specification sheet"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/blog/custom-corrugated-boxes-pricing-guide",
							children: "Understand custom corrugated box prices"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/blog",
							children: "All packaging guides"
						})
					]
				})
			]
		})]
	});
}
//#endregion
export { Designs as t };
