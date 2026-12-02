import { i as __toESM } from "../_runtime.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { n as toast } from "../_libs/sonner.mjs";
import { n as SignInBox, r as useSession, t as AppShell } from "./AppShell-Dp_FNavy.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/AppAdmin-DHSJumFF.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function AppAdmin() {
	const { user, roles, loading } = useSession();
	const isAdmin = roles.includes("admin");
	const [stores, setStores] = (0, import_react.useState)([]);
	const [products, setProducts] = (0, import_react.useState)([]);
	const refresh = (0, import_react.useCallback)(async () => {
		const [s, p] = await Promise.all([supabase.from("stores").select("*").order("created_at", { ascending: false }), supabase.from("market_products").select("*, stores(name)").eq("status", "pending").order("created_at").limit(500)]);
		setStores(s.data ?? []);
		setProducts(p.data ?? []);
	}, []);
	(0, import_react.useEffect)(() => {
		if (isAdmin) refresh();
	}, [isAdmin, refresh]);
	if (loading) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		className: "text-muted-foreground",
		children: "Loading…"
	}) });
	if (!user) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SignInBox, { title: "Admin sign in" }) });
	if (!isAdmin) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, {
		user,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "text-muted-foreground",
			children: "You don't have admin access."
		})
	});
	const setStore = async (id, status) => {
		const { error } = await supabase.from("stores").update({ status }).eq("id", id);
		if (error) toast.error(error.message);
		else refresh();
	};
	const setProducts_ = async (ids, status) => {
		if (!ids.length) return;
		const { error } = await supabase.from("market_products").update({ status }).in("id", ids);
		if (error) toast.error(error.message);
		else {
			toast.success(`${ids.length} ${status}`);
			refresh();
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AppShell, {
		user,
		isAdmin: true,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
				className: "font-heading text-3xl font-bold text-foreground",
				children: "Admin review"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
				className: "mt-6 font-semibold text-foreground",
				children: "Manufacturer stores"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-2 space-y-2",
				children: [stores.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-sm text-muted-foreground",
					children: "No stores yet."
				}), stores.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-wrap items-center gap-3 rounded-xl border border-border bg-card px-4 py-3",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "min-w-0 flex-1",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "font-medium text-foreground",
								children: [
									s.name,
									" ",
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "ml-1 text-xs capitalize text-muted-foreground",
										children: ["· ", s.status]
									})
								]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "truncate text-xs text-muted-foreground",
								children: [s.location, s.categories].filter(Boolean).join(" · ")
							})]
						}),
						s.status !== "approved" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							size: "sm",
							className: "rounded-full",
							onClick: () => setStore(s.id, "approved"),
							children: "Approve"
						}),
						s.status !== "rejected" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							size: "sm",
							variant: "outline",
							className: "rounded-full",
							onClick: () => setStore(s.id, "rejected"),
							children: "Reject"
						})
					]
				}, s.id))]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-8 flex flex-wrap items-center justify-between gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h2", {
					className: "font-semibold text-foreground",
					children: [
						"Products waiting (",
						products.length,
						")"
					]
				}), products.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					size: "sm",
					className: "rounded-full",
					onClick: () => setProducts_(products.map((p) => p.id), "approved"),
					children: "Approve all"
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-2 space-y-2",
				children: [products.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-sm text-muted-foreground",
					children: "Nothing to review."
				}), products.map((p) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-wrap items-center gap-3 rounded-xl border border-border bg-card px-4 py-3",
					children: [
						p.image_url ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							src: p.image_url,
							alt: "",
							className: "h-12 w-12 shrink-0 rounded-lg border border-border bg-background object-contain"
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: "h-12 w-12 shrink-0 rounded-lg bg-muted" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "min-w-0 flex-1",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium text-foreground",
								children: p.name
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "truncate text-xs text-muted-foreground",
								children: [
									p.stores?.name,
									p.category,
									p.material,
									p.capacity,
									p.dimensions
								].filter(Boolean).join(" · ")
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							size: "sm",
							className: "rounded-full",
							onClick: () => setProducts_([p.id], "approved"),
							children: "Approve"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							size: "sm",
							variant: "outline",
							className: "rounded-full",
							onClick: () => setProducts_([p.id], "rejected"),
							children: "Reject"
						})
					]
				}, p.id))]
			})
		]
	});
}
//#endregion
export { AppAdmin as t };
