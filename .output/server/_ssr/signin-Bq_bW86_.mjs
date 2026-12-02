import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { gt as ArrowRight } from "../_libs/lucide-react.mjs";
import { r as setBrand } from "./brand-session-_d4VV05p.mjs";
import { t as Logo } from "./Logo-h-5vqPwg.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/signin-Bq_bW86_.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function SignIn() {
	const [brand, setBrandInput] = (0, import_react.useState)("");
	const [error, setError] = (0, import_react.useState)("");
	const navigate = useNavigate$1();
	const onSubmit = (e) => {
		e.preventDefault();
		const value = brand.trim();
		if (!value) {
			setError("Please enter your brand name");
			return;
		}
		setBrand(value);
		navigate("/bottles");
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
		className: "flex min-h-screen items-center justify-center bg-muted px-5 py-16",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "w-full max-w-[420px] rounded-2xl border border-border bg-card p-7 card-soft md:p-9",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
					to: "/",
					className: "flex items-center",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Logo, {})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "mt-7 font-heading text-[26px] font-semibold tracking-tight text-foreground",
					children: "Sign in to your dashboard"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-2 text-sm text-muted-foreground",
					children: "Enter your brand name to continue — for example, gramiyaa."
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
					onSubmit,
					className: "mt-7 space-y-4",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
							htmlFor: "brand",
							className: "text-[12px] font-semibold uppercase tracking-[1.5px] text-muted-foreground",
							children: "Brand name"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
							id: "brand",
							value: brand,
							autoFocus: true,
							onChange: (e) => {
								setBrandInput(e.target.value);
								setError("");
							},
							placeholder: "gramiyaa",
							className: "mt-2 h-12 w-full rounded-xl border border-border bg-background px-4 text-[15px] text-foreground outline-hidden transition-colors focus:border-primary"
						}),
						error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-[13px] text-destructive",
							children: error
						})
					] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
						type: "submit",
						className: "inline-flex h-12 w-full items-center justify-center gap-2 rounded-full bg-primary px-6 text-[13px] font-bold uppercase tracking-wider text-primary-foreground transition-colors hover:bg-[#C2410C]",
						children: ["Sign In ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
					})]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
					className: "mt-6 text-center text-[13px] text-muted-foreground",
					children: [
						"New here?",
						" ",
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/",
							className: "font-semibold text-primary hover:underline",
							children: "Sign up"
						})
					]
				})
			]
		})
	});
}
var SplitComponent = SignIn;
//#endregion
export { SplitComponent as component };
