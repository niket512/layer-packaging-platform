import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/Footer-JtJnROuB.js
var import_jsx_runtime = require_jsx_runtime();
function Footer() {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("footer", {
		className: "border-t border-border bg-background",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto flex max-w-content flex-col items-center gap-3 px-5 py-5 text-center md:h-16 md:flex-row md:flex-wrap md:justify-between md:gap-3 md:py-0 md:px-8 md:text-left",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex items-center gap-2",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: snaplogo_orange_default,
						alt: "Snaplogo",
						className: "h-5 w-5 object-contain"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "font-heading text-sm font-bold tracking-tight text-foreground",
						children: "Snaplogo"
					})]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
					className: "text-xs text-muted-foreground",
					children: [
						"© ",
						(/* @__PURE__ */ new Date()).getFullYear(),
						" Snaplogo · Built for India's D2C ecosystem"
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex items-center gap-4 text-xs text-muted-foreground",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "/team",
							className: "transition-colors hover:text-primary",
							children: "Team"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "·" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "/privacy-policy",
							className: "transition-colors hover:text-primary",
							children: "Privacy Policy"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "·" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "mailto:contact@snapit.club",
							className: "transition-colors hover:text-primary",
							children: "Contact"
						})
					]
				})
			]
		})
	});
}
//#endregion
export { Footer as t };
