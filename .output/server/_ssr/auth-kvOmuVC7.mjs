import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as lovable } from "./lovable-DasPttMT.mjs";
import { t as Label } from "./label-DBD1bRRP.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { n as toast } from "../_libs/sonner.mjs";
import { J as Factory, g as Rocket } from "../_libs/lucide-react.mjs";
import { t as useAuth } from "./use-auth-CTqkpoEB.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/auth-kvOmuVC7.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function Auth() {
	const navigate = useNavigate$1();
	const { user, role, loading, chooseRole } = useAuth();
	const [mode, setMode] = (0, import_react.useState)("signin");
	const [email, setEmail] = (0, import_react.useState)("");
	const [password, setPassword] = (0, import_react.useState)("");
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [pick, setPick] = (0, import_react.useState)("founder");
	const [company, setCompany] = (0, import_react.useState)("");
	(0, import_react.useEffect)(() => {
		if (!loading && user && role) navigate("/dashboard/procure", { replace: true });
	}, [
		loading,
		user,
		role,
		navigate
	]);
	const submit = async (e) => {
		e.preventDefault();
		setBusy(true);
		try {
			if (mode === "signup") {
				const { data, error } = await supabase.auth.signUp({
					email,
					password,
					options: { emailRedirectTo: `${window.location.origin}/auth` }
				});
				if (error) throw error;
				if (!data.session) toast.success("Check your email to confirm your account, then sign in");
			} else {
				const { error } = await supabase.auth.signInWithPassword({
					email,
					password
				});
				if (error) throw error;
			}
		} catch (err) {
			toast.error(err.message);
		} finally {
			setBusy(false);
		}
	};
	const google = async () => {
		const res = await lovable.auth.signInWithOAuth("google", { redirect_uri: `${window.location.origin}/auth` });
		if (res.error) toast.error(res.error.message);
	};
	const saveRole = async () => {
		setBusy(true);
		try {
			await chooseRole(pick, company);
		} catch (err) {
			toast.error(err.message);
		} finally {
			setBusy(false);
		}
	};
	const roleCard = (r, title, sub, Icon) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
		type: "button",
		onClick: () => setPick(r),
		className: cn("flex flex-1 flex-col items-start gap-1 rounded-xl border p-4 text-left transition", pick === r ? "border-primary bg-secondary" : "border-border bg-card hover:border-primary/40"),
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Icon, { className: "h-5 w-5 text-primary" }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "text-sm font-semibold text-foreground",
				children: title
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "text-xs text-muted-foreground",
				children: sub
			})
		]
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "grid min-h-screen place-items-center bg-muted px-4 py-10",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "w-full max-w-md rounded-2xl border border-border bg-card p-8 shadow-sm",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
				to: "/",
				className: "flex items-center gap-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
					src: snaplogo_orange_default,
					alt: "Snaplogo",
					className: "h-8 w-8"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "font-heading text-lg font-bold text-foreground",
					children: "Snaplogo Procure"
				})]
			}), user && !role && !loading ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-6 space-y-4",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
						className: "text-xl font-semibold text-foreground",
						children: "How will you use Snaplogo"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex gap-3",
						children: [roleCard("founder", "I'm a founder", "Source, compare quotes and track orders", Rocket), roleCard("supplier", "I'm a supplier", "Respond to RFQs and update orders", Factory)]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1.5",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
							htmlFor: "company",
							children: "Company name"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							id: "company",
							value: company,
							onChange: (e) => setCompany(e.target.value),
							placeholder: "e.g. Gramiyaa"
						})]
					}),
					pick === "supplier" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "text-xs text-muted-foreground",
						children: [
							"You'll see RFQs from founders who added ",
							user.email,
							" to their supplier list"
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						className: "w-full rounded-full",
						disabled: busy,
						onClick: saveRole,
						children: "Continue"
					})
				]
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "mt-6 text-xl font-semibold text-foreground",
					children: mode === "signin" ? "Sign in to manage procurement" : "Create your account"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					variant: "outline",
					className: "mt-5 w-full rounded-full",
					onClick: google,
					children: "Continue with Google"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "my-4 flex items-center gap-3 text-xs text-muted-foreground",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-px flex-1 bg-border" }),
						"or",
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-px flex-1 bg-border" })
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
					onSubmit: submit,
					className: "space-y-3",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "space-y-1.5",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
								htmlFor: "email",
								children: "Email"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								id: "email",
								type: "email",
								required: true,
								value: email,
								onChange: (e) => setEmail(e.target.value)
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "space-y-1.5",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
								htmlFor: "password",
								children: "Password"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								id: "password",
								type: "password",
								required: true,
								minLength: 6,
								value: password,
								onChange: (e) => setPassword(e.target.value)
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							type: "submit",
							className: "w-full rounded-full",
							disabled: busy,
							children: mode === "signin" ? "Sign in" : "Sign up"
						})
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
					className: "mt-4 w-full text-center text-sm text-muted-foreground hover:text-foreground",
					onClick: () => setMode(mode === "signin" ? "signup" : "signin"),
					children: mode === "signin" ? "New here? Create an account" : "Already have an account? Sign in"
				})
			] })]
		})
	});
}
var SplitComponent = Auth;
//#endregion
export { SplitComponent as component };
