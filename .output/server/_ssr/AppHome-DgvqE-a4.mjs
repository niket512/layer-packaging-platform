import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { r as useSession, t as AppShell } from "./AppShell-Dp_FNavy.mjs";
import { h as Search } from "../_libs/lucide-react.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/AppHome-DgvqE-a4.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function AppHome() {
	const { user, roles } = useSession();
	const [rows, setRows] = (0, import_react.useState)([]);
	const [loading, setLoading] = (0, import_react.useState)(true);
	const [q, setQ] = (0, import_react.useState)("");
	const [cat, setCat] = (0, import_react.useState)(null);
	(0, import_react.useEffect)(() => {
		supabase.from("market_products").select("id,name,category,material,capacity,dimensions,moq,description,image_url,stores!inner(name,location,status)").eq("status", "approved").eq("stores.status", "approved").order("created_at", { ascending: false }).limit(1e3).then(({ data }) => {
			setRows(data ?? []);
			setLoading(false);
		});
	}, []);
	const cats = (0, import_react.useMemo)(() => [...new Set(rows.map((r) => r.category).filter(Boolean))], [rows]);
	const shown = (0, import_react.useMemo)(() => {
		const t = q.trim().toLowerCase();
		return rows.filter((r) => (!cat || r.category === cat) && (!t || [
			r.name,
			r.category,
			r.material,
			r.capacity,
			r.description,
			r.stores?.name,
			r.stores?.location
		].join(" ").toLowerCase().includes(t)));
	}, [
		rows,
		q,
		cat
	]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AppShell, {
		user,
		isAdmin: roles.includes("admin"),
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
				className: "font-heading text-3xl font-bold text-foreground",
				children: "Search every catalogue"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "mt-1 text-muted-foreground",
				children: "Products from verified manufacturers, in one place."
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "relative mt-5",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Search, { className: "absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
					value: q,
					onChange: (e) => setQ(e.target.value),
					placeholder: "Search by product, material, capacity or manufacturer",
					className: "h-12 rounded-full bg-background pl-11"
				})]
			}),
			cats.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-3 flex flex-wrap gap-2",
				children: [null, ...cats].map((c) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
					onClick: () => setCat(c),
					className: cn("rounded-full border px-3 py-1 text-sm", cat === c ? "border-primary bg-primary text-primary-foreground" : "border-border bg-background text-foreground"),
					children: c ?? "All"
				}, c ?? "all"))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "mt-5 text-sm text-muted-foreground",
				children: loading ? "Loading…" : `${shown.length} products`
			}),
			!loading && rows.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-4 rounded-2xl border border-dashed border-border bg-background p-10 text-center text-muted-foreground",
				children: "No catalogues published yet. Manufacturers can add theirs from My store."
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3",
				children: shown.map((r) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "rounded-2xl border border-border bg-card p-5 shadow-sm",
					children: [
						r.image_url && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							src: r.image_url,
							alt: r.name,
							loading: "lazy",
							className: "mb-3 aspect-square w-full rounded-xl bg-background object-contain"
						}),
						r.category && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "text-[11px] font-semibold uppercase tracking-wider text-primary",
							children: r.category
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
							className: "mt-1 font-semibold text-foreground",
							children: r.name
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "text-sm text-muted-foreground",
							children: [r.stores?.name, r.stores?.location ? ` · ${r.stores.location}` : ""]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
							className: "mt-3 space-y-1 text-sm",
							children: [
								["Material", r.material],
								["Capacity", r.capacity],
								["Size", r.dimensions],
								["MOQ", r.moq]
							].filter(([, v]) => v).map(([k, v]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex gap-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
									className: "w-20 text-muted-foreground",
									children: k
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
									className: "text-foreground",
									children: v
								})]
							}, k))
						}),
						r.description && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-sm text-muted-foreground",
							children: r.description
						})
					]
				}, r.id))
			})
		]
	});
}
//#endregion
export { AppHome as default };
