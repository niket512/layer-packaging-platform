import { t as cn } from "./utils-C_uf36nf.mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/Logo-h-5vqPwg.js
var import_jsx_runtime = require_jsx_runtime();
/** Snaplogo wordmark logo. Use `dark` when it sits on a dark background. */
function Logo({ dark = false, className }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
		src: dark ? "/snaplogo-logo-dark.svg" : "/snaplogo-logo.svg",
		alt: "Snaplogo",
		width: 289,
		height: 60,
		className: cn("h-7 w-auto md:h-8", className)
	});
}
//#endregion
export { Logo as t };
