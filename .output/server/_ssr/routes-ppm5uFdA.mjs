import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as SourcingAgent } from "./SourcingAgent-CJLL2OX7.mjs";
import { t as Route } from "./routes-6LD476uS.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/routes-ppm5uFdA.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var AppHome = (0, import_react.lazy)(() => import("./AppHome-DgvqE-a4.mjs"));
function HomeRoute() {
	const { appHost, formVariant } = Route.useLoaderData();
	return appHost ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_react.Suspense, {
		fallback: null,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppHome, {})
	}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SourcingAgent, {
		requirementMode: "form",
		initialFormVariant: formVariant ?? void 0
	});
}
//#endregion
export { HomeRoute as component };
