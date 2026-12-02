import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { O as MessageCircle } from "../_libs/lucide-react.mjs";
import { s as lpTrack } from "./lp-tracking-Dyj6bb6L.mjs";
import { l as lpWhatsAppUrl } from "./lp-model-DeS5IjCc.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/LpHeader-CIuzxhND.js
var import_jsx_runtime = require_jsx_runtime();
function LpHeader() {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
		className: "lp-header",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "lp-inner",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
				className: "lp-logo",
				href: "#top",
				"aria-label": "Snaplogo",
				children: ["Snaplogo", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "." })]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				asChild: true,
				className: "lp-chat",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
					href: lpWhatsAppUrl(),
					target: "_blank",
					rel: "noreferrer",
					onClick: () => lpTrack("whatsapp_click", { location: "header" }),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {}), "Chat"]
				})
			})]
		})
	});
}
//#endregion
export { LpHeader as t };
