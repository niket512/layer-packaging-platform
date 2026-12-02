import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { n as useLocation$1, r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as lovable } from "./lovable-DasPttMT.mjs";
import { t as Label } from "./label-DBD1bRRP.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { n as isAppHostname, t as currentHost } from "./request-host-B0JT9f40.mjs";
import { n as toast } from "../_libs/sonner.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/AppShell-Dp_FNavy.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var isAppHost = () => isAppHostname(currentHost());
var appPath = (p) => isAppHost() ? p || "/" : `/app${p}`;
function useSession() {
	const [user, setUser] = (0, import_react.useState)(null);
	const [roles, setRoles] = (0, import_react.useState)([]);
	const [loading, setLoading] = (0, import_react.useState)(true);
	const load = async (u) => {
		setUser(u);
		if (u) {
			const { data } = await supabase.from("user_roles").select("role").eq("user_id", u.id);
			setRoles((data ?? []).map((r) => r.role));
		} else setRoles([]);
		setLoading(false);
	};
	(0, import_react.useEffect)(() => {
		const { data: sub } = supabase.auth.onAuthStateChange((_e, s) => setTimeout(() => void load(s?.user ?? null), 0));
		supabase.auth.getSession().then(({ data }) => load(data.session?.user ?? null));
		return () => sub.subscription.unsubscribe();
	}, []);
	return {
		user,
		roles,
		loading,
		reload: () => load(user)
	};
}
function SignInBox({ title }) {
	const [mode, setMode] = (0, import_react.useState)("signin");
	const [email, setEmail] = (0, import_react.useState)("");
	const [password, setPassword] = (0, import_react.useState)("");
	const [busy, setBusy] = (0, import_react.useState)(false);
	const submit = async (e) => {
		e.preventDefault();
		setBusy(true);
		const res = mode === "signup" ? await supabase.auth.signUp({
			email,
			password,
			options: { emailRedirectTo: window.location.href }
		}) : await supabase.auth.signInWithPassword({
			email,
			password
		});
		setBusy(false);
		if (res.error) toast.error(res.error.message);
		else if (mode === "signup" && !res.data.session) toast.success("Check your email to confirm, then sign in");
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "mx-auto max-w-sm rounded-2xl border border-border bg-card p-6 shadow-sm",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
				className: "text-lg font-semibold text-foreground",
				children: title
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				variant: "outline",
				className: "mt-4 w-full rounded-full",
				onClick: async () => {
					const r = await lovable.auth.signInWithOAuth("google", { redirect_uri: window.location.origin });
					if (r.error) toast.error(r.error.message);
				},
				children: "Continue with Google"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
				onSubmit: submit,
				className: "mt-4 space-y-3",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
							htmlFor: "em",
							children: "Email"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							id: "em",
							type: "email",
							required: true,
							value: email,
							onChange: (e) => setEmail(e.target.value)
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
							htmlFor: "pw",
							children: "Password"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							id: "pw",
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
						children: mode === "signin" ? "Sign in" : "Create account"
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
				className: "mt-3 w-full text-sm text-muted-foreground hover:text-foreground",
				onClick: () => setMode(mode === "signin" ? "signup" : "signin"),
				children: mode === "signin" ? "New here? Create an account" : "Have an account? Sign in"
			})
		]
	});
}
function AppShell({ children, isAdmin, user }) {
	const navigate = useNavigate$1();
	const { pathname } = useLocation$1();
	const links = [
		{
			to: appPath(""),
			label: "Search"
		},
		{
			to: appPath("/store"),
			label: "My store"
		},
		...isAdmin ? [{
			to: appPath("/admin"),
			label: "Admin review"
		}, {
			to: "/admin/chats",
			label: "Chats"
		}] : []
	];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-h-screen bg-muted",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
			className: "sticky top-0 z-20 border-b border-border bg-background",
			children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mx-auto flex min-h-16 max-w-[1200px] flex-wrap items-center justify-between gap-2 px-4 py-3 sm:h-16 sm:flex-nowrap sm:py-0 md:px-6",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex items-center gap-2",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: snaplogo_orange_default,
						alt: "Snaplogo",
						className: "h-7 w-7"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "font-heading font-bold text-foreground",
						children: "Snaplogo"
					})]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
					className: "flex w-full min-w-0 items-center gap-1 overflow-x-auto sm:w-auto",
					children: [links.map((l) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
						to: l.to,
						className: cn("shrink-0 rounded-full px-3 py-1.5 text-sm font-medium", pathname === l.to ? "bg-primary text-primary-foreground" : "text-foreground hover:bg-muted"),
						children: l.label
					}, l.to)), user && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						className: "ml-2 shrink-0 text-sm text-muted-foreground hover:text-foreground",
						onClick: () => supabase.auth.signOut().then(() => navigate(appPath(""))),
						children: "Sign out"
					})]
				})]
			})
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
			className: "mx-auto max-w-[1200px] px-4 py-8 md:px-6",
			children
		})]
	});
}
//#endregion
export { SignInBox as n, useSession as r, AppShell as t };
