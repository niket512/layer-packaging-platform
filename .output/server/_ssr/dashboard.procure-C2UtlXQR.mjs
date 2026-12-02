import { i as __toESM } from "../_runtime.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { t as Label } from "./label-DBD1bRRP.mjs";
import { t as snaplogo_orange_default } from "./snaplogo-orange-DCbW60kT.mjs";
import { n as toast } from "../_libs/sonner.mjs";
import { B as Inbox, K as FileText, L as LayoutDashboard, M as LogOut, a as Trophy, c as Trash2, i as Users, m as Send, r as WandSparkles, tt as ClipboardList, w as Package, y as Plus } from "../_libs/lucide-react.mjs";
import { a as SheetTitle, i as SheetHeader, n as SheetContent, t as Sheet } from "./sheet-DTWlFzgm.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { t as requireSupabaseAuth } from "./auth-middleware-TS2luttZ.mjs";
import { t as Textarea } from "./textarea-C03-A3RU.mjs";
import { t as createSsrRpc } from "./createSsrRpc-DPjPABiU.mjs";
import { a as literalType, c as recordType, l as stringType, r as discriminatedUnionType, s as objectType, t as arrayType, u as unknownType } from "../_libs/zod.mjs";
import { t as useAuth } from "./use-auth-CTqkpoEB.mjs";
import { a as DialogTitle, i as DialogHeader, n as DialogContent, t as Dialog } from "./dialog-DX9O6Qtd.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/dashboard.procure-C2UtlXQR.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function PlainMarkdown({ text }) {
	const bold = (s) => s.split(/(\*\*[^*]+\*\*)/g).map((part, i) => part.startsWith("**") ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", { children: part.slice(2, -2) }, i) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: part }, i));
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "space-y-1.5 text-[13px] leading-relaxed text-foreground",
		children: text.split("\n").filter((l) => l.trim()).map((l, i) => {
			const t = l.trim().replace(/^#+\s*/, "");
			if (/^[-*•]\s/.test(t)) return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "pl-4 -indent-3",
				children: ["• ", bold(t.replace(/^[-*•]\s/, ""))]
			}, i);
			return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: bold(t) }, i);
		})
	});
}
var Body = discriminatedUnionType("mode", [objectType({
	mode: literalType("draft_rfq"),
	ask: stringType().trim().min(1).max(2e3)
}).strict(), objectType({
	mode: literalType("compare"),
	rfq: recordType(unknownType()),
	quotes: arrayType(unknownType()).min(1).max(100)
}).strict()]);
var procureAi = createServerFn({ method: "POST" }).middleware([requireSupabaseAuth]).inputValidator(Body).handler(createSsrRpc("4576f70be9091ecc765eeb0fb46002a6a3a5e9440f775d4d9744de1c9f1244cc"));
var PO_STATUSES = [
	{
		id: "draft",
		label: "Draft"
	},
	{
		id: "sent",
		label: "Sent"
	},
	{
		id: "accepted",
		label: "Accepted"
	},
	{
		id: "in_production",
		label: "In production"
	},
	{
		id: "shipped",
		label: "Shipped"
	},
	{
		id: "delivered",
		label: "Delivered"
	},
	{
		id: "closed",
		label: "Closed"
	}
];
var poLabel = (s) => PO_STATUSES.find((x) => x.id === s)?.label ?? s;
var poStep = (s) => PO_STATUSES.findIndex((x) => x.id === s);
var inr = (n) => n == null ? "—" : `₹${Number(n).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
var fmtDate = (d) => d ? new Date(d).toLocaleDateString("en-IN", {
	day: "numeric",
	month: "short",
	year: "numeric"
}) : "—";
async function callProcureAi(body) {
	try {
		return await procureAi({ data: body });
	} catch (error) {
		if (error instanceof Error && error.message.includes("Unauthorized")) throw new Error("Please sign in to use AI features");
		throw error;
	}
}
var nextPoNumber = () => `PO-${(/* @__PURE__ */ new Date()).toISOString().slice(2, 10).replace(/-/g, "")}-${Math.floor(Math.random() * 9e3 + 1e3)}`;
var Empty = ({ title, sub, action }) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
	className: "rounded-2xl border border-dashed border-border bg-card px-6 py-12 text-center",
	children: [
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "font-semibold text-foreground",
			children: title
		}),
		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "mt-1 text-sm text-muted-foreground",
			children: sub
		}),
		action && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "mt-4",
			children: action
		})
	]
});
var StatusPill = ({ s }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
	className: cn("rounded-full px-2.5 py-0.5 text-[11px] font-medium", s === "delivered" || s === "closed" || s === "awarded" ? "bg-emerald-500/10 text-emerald-700" : s === "draft" || s === "submitted" ? "bg-muted text-muted-foreground" : "bg-secondary text-secondary-foreground"),
	children: s === "open" ? "Open" : s === "awarded" ? "Awarded" : s === "submitted" ? "Submitted" : s === "rejected" ? "Not selected" : poLabel(s)
});
var Field = ({ label, children }) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
	className: "space-y-1.5",
	children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
		className: "text-xs",
		children: label
	}), children]
});
function Overview({ go }) {
	const [c, setC] = (0, import_react.useState)({
		rfqs: 0,
		quotes: 0,
		pos: 0,
		suppliers: 0
	});
	(0, import_react.useEffect)(() => {
		(async () => {
			const [r, q, p, s] = await Promise.all([
				supabase.from("rfqs").select("id", {
					count: "exact",
					head: true
				}).eq("status", "open"),
				supabase.from("quotes").select("id", {
					count: "exact",
					head: true
				}).eq("status", "submitted"),
				supabase.from("purchase_orders").select("id", {
					count: "exact",
					head: true
				}).not("status", "in", "(delivered,closed)"),
				supabase.from("suppliers").select("id", {
					count: "exact",
					head: true
				})
			]);
			setC({
				rfqs: r.count ?? 0,
				quotes: q.count ?? 0,
				pos: p.count ?? 0,
				suppliers: s.count ?? 0
			});
		})();
	}, []);
	const tiles = [
		{
			k: "rfqs",
			label: "Open RFQs",
			v: c.rfqs
		},
		{
			k: "rfqs",
			label: "Quotes to review",
			v: c.quotes
		},
		{
			k: "pos",
			label: "Active orders",
			v: c.pos
		},
		{
			k: "suppliers",
			label: "Suppliers",
			v: c.suppliers
		}
	];
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "space-y-6",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "grid grid-cols-2 gap-3 md:grid-cols-4",
			children: tiles.map((t) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
				onClick: () => go(t.k),
				className: "rounded-2xl border border-border bg-card p-4 text-left hover:border-primary/40",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-[11px] font-semibold uppercase tracking-wider text-muted-foreground",
					children: t.label
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-2 text-2xl font-bold text-foreground",
					children: t.v
				})]
			}, t.label))
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "rounded-2xl border border-border bg-card p-5",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "font-semibold text-foreground",
				children: "How it works"
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
				className: "mt-3 grid gap-2 md:grid-cols-4",
				children: [
					"Add your suppliers",
					"Create an RFQ and invite them",
					"Compare quotes and award",
					"Send the PO and track delivery"
				].map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
					className: "rounded-xl bg-muted p-3 text-sm text-foreground",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "mr-2 font-bold text-primary",
						children: i + 1
					}), s]
				}, s))
			})]
		})]
	});
}
function SuppliersView() {
	const [list, setList] = (0, import_react.useState)([]);
	const [open, setOpen] = (0, import_react.useState)(false);
	const [f, setF] = (0, import_react.useState)({
		name: "",
		category: "",
		location: "",
		contact_name: "",
		email: "",
		phone: "",
		notes: ""
	});
	const load = (0, import_react.useCallback)(async () => {
		const { data } = await supabase.from("suppliers").select("*").order("created_at", { ascending: false });
		setList(data ?? []);
	}, []);
	(0, import_react.useEffect)(() => {
		load();
	}, [load]);
	const save = async () => {
		if (!f.name.trim()) {
			toast.error("Supplier name is required");
			return;
		}
		const { error } = await supabase.from("suppliers").insert({
			...f,
			email: f.email.trim().toLowerCase() || null
		});
		if (error) {
			toast.error(error.message);
			return;
		}
		setOpen(false);
		setF({
			name: "",
			category: "",
			location: "",
			contact_name: "",
			email: "",
			phone: "",
			notes: ""
		});
		load();
	};
	const rate = async (s, rating) => {
		await supabase.from("suppliers").update({ rating }).eq("id", s.id);
		load();
	};
	const remove = async (s) => {
		if (!confirm(`Remove ${s.name}?`)) return;
		await supabase.from("suppliers").delete().eq("id", s.id);
		load();
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "space-y-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center justify-between",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-sm text-muted-foreground",
					children: "Suppliers sign in with the email you add here to see your RFQs"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					className: "rounded-full",
					onClick: () => setOpen(true),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, { className: "mr-1 h-4 w-4" }), "Add supplier"]
				})]
			}),
			list.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Empty, {
				title: "No suppliers yet",
				sub: "Add the manufacturers you work with or want quotes from"
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "grid gap-3 md:grid-cols-2",
				children: list.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "rounded-2xl border border-border bg-card p-4",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex items-start justify-between gap-2",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-semibold text-foreground",
								children: s.name
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: [s.category, s.location].filter(Boolean).join(" · ") || "—"
							})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
								onClick: () => remove(s),
								className: "text-muted-foreground hover:text-destructive",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Trash2, { className: "h-4 w-4" })
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "mt-2 text-sm text-foreground",
							children: [
								s.contact_name,
								" ",
								s.email && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "text-muted-foreground",
									children: ["· ", s.email]
								})
							]
						}),
						s.phone && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "text-xs text-muted-foreground",
							children: s.phone
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "mt-2 flex gap-1",
							children: [
								1,
								2,
								3,
								4,
								5
							].map((n) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
								onClick: () => rate(s, n),
								className: cn("text-lg leading-none", (s.rating ?? 0) >= n ? "text-primary" : "text-border"),
								children: "★"
							}, n))
						}),
						s.notes && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-2 text-xs text-muted-foreground",
							children: s.notes
						})
					]
				}, s.id))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Dialog, {
				open,
				onOpenChange: setOpen,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(DialogContent, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogHeader, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogTitle, { children: "Add supplier" }) }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid grid-cols-2 gap-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Company name *",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: f.name,
									onChange: (e) => setF({
										...f,
										name: e.target.value
									})
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Category",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: f.category,
									onChange: (e) => setF({
										...f,
										category: e.target.value
									}),
									placeholder: "Pouches, bottles…"
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Location",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: f.location,
									onChange: (e) => setF({
										...f,
										location: e.target.value
									})
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Contact person",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: f.contact_name,
									onChange: (e) => setF({
										...f,
										contact_name: e.target.value
									})
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Email (for supplier sign-in)",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									type: "email",
									value: f.email,
									onChange: (e) => setF({
										...f,
										email: e.target.value
									})
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Phone",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: f.phone,
									onChange: (e) => setF({
										...f,
										phone: e.target.value
									})
								})
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
						label: "Notes",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
							rows: 2,
							value: f.notes,
							onChange: (e) => setF({
								...f,
								notes: e.target.value
							})
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						className: "rounded-full",
						onClick: save,
						children: "Save supplier"
					})
				] })
			})
		]
	});
}
var emptyRfq = {
	title: "",
	category: "",
	description: "",
	specs: "",
	quantity: "",
	unit: "units",
	target_price: "",
	due_date: ""
};
function RfqsView({ onPoCreated }) {
	const [list, setList] = (0, import_react.useState)([]);
	const [open, setOpen] = (0, import_react.useState)(false);
	const [ask, setAsk] = (0, import_react.useState)("");
	const [drafting, setDrafting] = (0, import_react.useState)(false);
	const [f, setF] = (0, import_react.useState)(emptyRfq);
	const [active, setActive] = (0, import_react.useState)(null);
	const load = (0, import_react.useCallback)(async () => {
		const { data } = await supabase.from("rfqs").select("*, quotes(count)").order("created_at", { ascending: false });
		setList(data ?? []);
	}, []);
	(0, import_react.useEffect)(() => {
		load();
	}, [load]);
	const draft = async () => {
		if (!ask.trim()) return;
		setDrafting(true);
		try {
			const { draft: d } = await callProcureAi({
				mode: "draft_rfq",
				ask
			});
			setF({
				...f,
				title: String(d["title"] ?? ""),
				category: String(d["category"] ?? ""),
				description: String(d["description"] ?? ""),
				specs: String(d["specs"] ?? ""),
				quantity: d["quantity"] ? String(d["quantity"]) : "",
				unit: String(d["unit"] ?? "units"),
				target_price: d["target_price"] ? String(d["target_price"]) : ""
			});
		} catch (e) {
			toast.error(e.message);
		} finally {
			setDrafting(false);
		}
	};
	const create = async () => {
		if (!f.title.trim()) {
			toast.error("Give the RFQ a title");
			return;
		}
		const { data, error } = await supabase.from("rfqs").insert({
			title: f.title,
			category: f.category || null,
			description: f.description || null,
			specs: f.specs || null,
			quantity: f.quantity ? Number(f.quantity) : null,
			unit: f.unit || "units",
			target_price: f.target_price ? Number(f.target_price) : null,
			due_date: f.due_date || null
		}).select().single();
		if (error) {
			toast.error(error.message);
			return;
		}
		setOpen(false);
		setF(emptyRfq);
		setAsk("");
		await load();
		setActive(data);
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "space-y-4",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "flex justify-end",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					className: "rounded-full",
					onClick: () => setOpen(true),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, { className: "mr-1 h-4 w-4" }), "New RFQ"]
				})
			}),
			list.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Empty, {
				title: "No RFQs yet",
				sub: "Describe what you need and invite suppliers to quote"
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "overflow-hidden rounded-2xl border border-border bg-card",
				children: list.map((r) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
					onClick: () => setActive(r),
					className: "flex w-full items-center justify-between gap-3 border-b border-border px-4 py-3 text-left last:border-0 hover:bg-muted",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "font-medium text-foreground",
						children: r.title
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "text-xs text-muted-foreground",
						children: [
							r.quantity ? `${Number(r.quantity).toLocaleString("en-IN")} ${r.unit}` : "Qty —",
							" · Due ",
							fmtDate(r.due_date),
							" · ",
							r.quotes?.[0]?.count ?? 0,
							" quotes"
						]
					})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(StatusPill, { s: r.status })]
				}, r.id))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Dialog, {
				open,
				onOpenChange: setOpen,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(DialogContent, {
					className: "max-h-[90vh] max-w-2xl overflow-y-auto",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogHeader, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogTitle, { children: "New request for quote" }) }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "rounded-xl bg-secondary p-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
								className: "text-xs",
								children: "Describe it in one line and let AI draft the RFQ"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "mt-2 flex gap-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									value: ask,
									onChange: (e) => setAsk(e.target.value),
									placeholder: "e.g. 10,000 matte stand-up pouches for 250 g coffee with zip"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									variant: "outline",
									className: "shrink-0 rounded-full",
									disabled: drafting,
									onClick: draft,
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(WandSparkles, { className: "mr-1 h-4 w-4" }), drafting ? "Drafting…" : "Draft with AI"]
								})]
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "grid grid-cols-2 gap-3",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "col-span-2",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
										label: "Title *",
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
											value: f.title,
											onChange: (e) => setF({
												...f,
												title: e.target.value
											})
										})
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
									label: "Category",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										value: f.category,
										onChange: (e) => setF({
											...f,
											category: e.target.value
										})
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
									label: "Quote due by",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										type: "date",
										value: f.due_date,
										onChange: (e) => setF({
											...f,
											due_date: e.target.value
										})
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
									label: "Quantity",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										type: "number",
										value: f.quantity,
										onChange: (e) => setF({
											...f,
											quantity: e.target.value
										})
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
									label: "Unit",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										value: f.unit,
										onChange: (e) => setF({
											...f,
											unit: e.target.value
										})
									})
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
									label: "Target price per unit (₹)",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										type: "number",
										value: f.target_price,
										onChange: (e) => setF({
											...f,
											target_price: e.target.value
										})
									})
								})
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
							label: "Description",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
								rows: 2,
								value: f.description,
								onChange: (e) => setF({
									...f,
									description: e.target.value
								})
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
							label: "Specifications",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
								rows: 6,
								value: f.specs,
								onChange: (e) => setF({
									...f,
									specs: e.target.value
								})
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							className: "rounded-full",
							onClick: create,
							children: "Create RFQ"
						})
					]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(RfqDetail, {
				rfq: active,
				onClose: () => {
					setActive(null);
					load();
				},
				onPoCreated
			})
		]
	});
}
function RfqDetail({ rfq, onClose, onPoCreated }) {
	const [suppliers, setSuppliers] = (0, import_react.useState)([]);
	const [invited, setInvited] = (0, import_react.useState)([]);
	const [quotes, setQuotes] = (0, import_react.useState)([]);
	const [analysis, setAnalysis] = (0, import_react.useState)("");
	const [analysing, setAnalysing] = (0, import_react.useState)(false);
	const [manual, setManual] = (0, import_react.useState)({
		supplier_id: "",
		unit_price: "",
		moq: "",
		lead_time_days: "",
		terms: ""
	});
	const load = (0, import_react.useCallback)(async () => {
		if (!rfq) return;
		const [s, i, q] = await Promise.all([
			supabase.from("suppliers").select("*").order("name"),
			supabase.from("rfq_invites").select("supplier_id").eq("rfq_id", rfq.id),
			supabase.from("quotes").select("*, suppliers(name)").eq("rfq_id", rfq.id).order("unit_price")
		]);
		setSuppliers(s.data ?? []);
		setInvited((i.data ?? []).map((x) => x.supplier_id));
		setQuotes(q.data ?? []);
	}, [rfq]);
	(0, import_react.useEffect)(() => {
		setAnalysis("");
		load();
	}, [load]);
	if (!rfq) return null;
	const toggleInvite = async (id) => {
		if (invited.includes(id)) await supabase.from("rfq_invites").delete().eq("rfq_id", rfq.id).eq("supplier_id", id);
		else await supabase.from("rfq_invites").insert({
			rfq_id: rfq.id,
			supplier_id: id
		});
		load();
	};
	const addManual = async () => {
		if (!manual.supplier_id || !manual.unit_price) {
			toast.error("Pick a supplier and enter a price");
			return;
		}
		const { error } = await supabase.from("quotes").upsert({
			rfq_id: rfq.id,
			supplier_id: manual.supplier_id,
			unit_price: Number(manual.unit_price),
			moq: manual.moq ? Number(manual.moq) : null,
			lead_time_days: manual.lead_time_days ? Number(manual.lead_time_days) : null,
			terms: manual.terms || null
		}, { onConflict: "rfq_id,supplier_id" });
		if (error) {
			toast.error(error.message);
			return;
		}
		setManual({
			supplier_id: "",
			unit_price: "",
			moq: "",
			lead_time_days: "",
			terms: ""
		});
		load();
	};
	const compare = async () => {
		setAnalysing(true);
		try {
			const { analysis: a } = await callProcureAi({
				mode: "compare",
				rfq: {
					title: rfq.title,
					specs: rfq.specs,
					quantity: rfq.quantity,
					unit: rfq.unit,
					target_price: rfq.target_price,
					due_date: rfq.due_date
				},
				quotes: quotes.map((q) => ({
					supplier: q.suppliers?.name,
					unit_price: q.unit_price,
					moq: q.moq,
					lead_time_days: q.lead_time_days,
					terms: q.terms,
					notes: q.notes
				}))
			});
			setAnalysis(a);
		} catch (e) {
			toast.error(e.message);
		} finally {
			setAnalysing(false);
		}
	};
	const award = async (q) => {
		await supabase.from("quotes").update({ status: "awarded" }).eq("id", q.id);
		await supabase.from("quotes").update({ status: "rejected" }).eq("rfq_id", rfq.id).neq("id", q.id);
		await supabase.from("rfqs").update({ status: "awarded" }).eq("id", rfq.id);
		const qty = rfq.quantity ? Number(rfq.quantity) : null;
		const { error } = await supabase.from("purchase_orders").insert({
			rfq_id: rfq.id,
			quote_id: q.id,
			supplier_id: q.supplier_id,
			po_number: nextPoNumber(),
			title: rfq.title,
			quantity: qty,
			unit_price: q.unit_price,
			total: qty ? qty * Number(q.unit_price) : null
		});
		if (error) {
			toast.error(error.message);
			return;
		}
		toast.success("Quote awarded — a draft purchase order is ready");
		onClose();
		onPoCreated();
	};
	const best = quotes.length ? Math.min(...quotes.map((q) => Number(q.unit_price))) : null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sheet, {
		open: !!rfq,
		onOpenChange: (o) => !o && onClose(),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SheetContent, {
			className: "w-full overflow-y-auto sm:max-w-2xl",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetHeader, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetTitle, { children: rfq.title }) }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-4 space-y-5 text-sm",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid grid-cols-3 gap-3 rounded-xl bg-muted p-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Quantity"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: rfq.quantity ? `${Number(rfq.quantity).toLocaleString("en-IN")} ${rfq.unit}` : "—"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Target"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: inr(rfq.target_price)
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Due"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: fmtDate(rfq.due_date)
							})] })
						]
					}),
					rfq.description && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-foreground",
						children: rfq.description
					}),
					rfq.specs && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("pre", {
						className: "whitespace-pre-wrap rounded-xl border border-border p-3 font-sans text-[13px] text-foreground",
						children: rfq.specs
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mb-2 font-semibold",
						children: "Invite suppliers"
					}), suppliers.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-muted-foreground",
						children: "Add suppliers first in the Suppliers tab"
					}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "flex flex-wrap gap-2",
						children: suppliers.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
							disabled: rfq.status !== "open",
							onClick: () => toggleInvite(s.id),
							className: cn("rounded-full border px-3 py-1 text-xs", invited.includes(s.id) ? "border-primary bg-secondary text-secondary-foreground" : "border-border"),
							children: [
								invited.includes(s.id) ? "✓ " : "",
								s.name,
								!s.email && " (no email)"
							]
						}, s.id))
					})] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "mb-2 flex items-center justify-between",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "font-semibold",
								children: [
									"Quotes (",
									quotes.length,
									")"
								]
							}), quotes.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								size: "sm",
								variant: "outline",
								className: "rounded-full",
								disabled: analysing,
								onClick: compare,
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(WandSparkles, { className: "mr-1 h-3.5 w-3.5" }), analysing ? "Comparing…" : "Compare with AI"]
							})]
						}),
						quotes.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "text-muted-foreground",
							children: "No quotes yet — invited suppliers can submit after signing in, or log one below"
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "overflow-x-auto rounded-xl border border-border",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
								className: "w-full text-left text-[13px]",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
									className: "bg-muted text-xs text-muted-foreground",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											className: "p-2",
											children: "Supplier"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											className: "p-2",
											children: "Unit price"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											className: "p-2",
											children: "MOQ"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											className: "p-2",
											children: "Lead time"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											className: "p-2",
											children: "Terms"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", { className: "p-2" })
									] })
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: quotes.map((q) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
									className: "border-t border-border",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "p-2 font-medium",
											children: q.suppliers?.name
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: cn("p-2", Number(q.unit_price) === best && "font-semibold text-primary"),
											children: inr(q.unit_price)
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "p-2",
											children: q.moq ? Number(q.moq).toLocaleString("en-IN") : "—"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "p-2",
											children: q.lead_time_days ? `${q.lead_time_days} days` : "—"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "p-2 text-muted-foreground",
											children: q.terms ?? "—"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
											className: "p-2 text-right",
											children: rfq.status === "open" ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
												size: "sm",
												className: "h-7 rounded-full",
												onClick: () => award(q),
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Trophy, { className: "mr-1 h-3 w-3" }), "Award"]
											}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(StatusPill, { s: q.status })
										})
									]
								}, q.id)) })]
							})
						}),
						analysis && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "mt-3 rounded-xl border border-primary/30 bg-secondary/50 p-3",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PlainMarkdown, { text: analysis })
						})
					] }),
					rfq.status === "open" && invited.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "rounded-xl border border-border p-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mb-2 text-xs font-semibold text-muted-foreground",
								children: "Log a quote received by phone or email"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "grid grid-cols-2 gap-2 md:grid-cols-5",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("select", {
										className: "h-9 rounded-md border border-input bg-background px-2 text-sm md:col-span-2",
										value: manual.supplier_id,
										onChange: (e) => setManual({
											...manual,
											supplier_id: e.target.value
										}),
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
											value: "",
											children: "Supplier"
										}), suppliers.filter((s) => invited.includes(s.id)).map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
											value: s.id,
											children: s.name
										}, s.id))]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										className: "h-9",
										type: "number",
										placeholder: "₹ / unit",
										value: manual.unit_price,
										onChange: (e) => setManual({
											...manual,
											unit_price: e.target.value
										})
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										className: "h-9",
										type: "number",
										placeholder: "MOQ",
										value: manual.moq,
										onChange: (e) => setManual({
											...manual,
											moq: e.target.value
										})
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										className: "h-9",
										type: "number",
										placeholder: "Days",
										value: manual.lead_time_days,
										onChange: (e) => setManual({
											...manual,
											lead_time_days: e.target.value
										})
									})
								]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "mt-2 flex gap-2",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									className: "h-9",
									placeholder: "Terms (e.g. 50% advance)",
									value: manual.terms,
									onChange: (e) => setManual({
										...manual,
										terms: e.target.value
									})
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									size: "sm",
									className: "rounded-full",
									onClick: addManual,
									children: "Add"
								})]
							})
						]
					})
				]
			})]
		})
	});
}
function OrdersView({ supplierMode = false }) {
	const [list, setList] = (0, import_react.useState)([]);
	const [active, setActive] = (0, import_react.useState)(null);
	const load = (0, import_react.useCallback)(async () => {
		const { data } = await supabase.from("purchase_orders").select("*, suppliers(name)").order("created_at", { ascending: false });
		setList(data ?? []);
	}, []);
	(0, import_react.useEffect)(() => {
		load();
	}, [load]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "space-y-4",
		children: [list.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Empty, {
			title: "No purchase orders yet",
			sub: supplierMode ? "Orders sent to you will appear here" : "Award a quote on an RFQ to create your first PO"
		}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "grid gap-3",
			children: list.map((p) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
				onClick: () => setActive(p),
				className: "rounded-2xl border border-border bg-card p-4 text-left hover:border-primary/40",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-start justify-between gap-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "font-semibold text-foreground",
							children: p.title
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "text-xs text-muted-foreground",
							children: [
								p.po_number,
								" · ",
								p.suppliers?.name,
								" · ",
								inr(p.total)
							]
						})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(StatusPill, { s: p.status })]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "mt-3 h-1.5 overflow-hidden rounded-full bg-muted",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "h-full rounded-full bg-primary",
							style: { width: `${Math.max(4, poStep(p.status) / (PO_STATUSES.length - 1) * 100)}%` }
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "mt-2 text-xs text-muted-foreground",
						children: ["Expected ship ", fmtDate(p.expected_ship_date)]
					})
				]
			}, p.id))
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PoDetail, {
			po: active,
			supplierMode,
			onClose: () => {
				setActive(null);
				load();
			}
		})]
	});
}
function PoDetail({ po, supplierMode, onClose }) {
	const [p, setP] = (0, import_react.useState)(po);
	const [updates, setUpdates] = (0, import_react.useState)([]);
	const [note, setNote] = (0, import_react.useState)("");
	const [ship, setShip] = (0, import_react.useState)("");
	const load = (0, import_react.useCallback)(async () => {
		if (!po) return;
		const [a, b] = await Promise.all([supabase.from("purchase_orders").select("*").eq("id", po.id).single(), supabase.from("po_updates").select("*").eq("po_id", po.id).order("created_at", { ascending: false })]);
		setP(a.data);
		setUpdates(b.data ?? []);
		setShip(a.data?.expected_ship_date ?? "");
	}, [po]);
	(0, import_react.useEffect)(() => {
		load();
	}, [load]);
	if (!po || !p) return null;
	const founderSet = async (status) => {
		const { error } = await supabase.from("purchase_orders").update({
			status,
			expected_ship_date: ship || null
		}).eq("id", p.id);
		if (error) {
			toast.error(error.message);
			return;
		}
		await supabase.from("po_updates").insert({
			po_id: p.id,
			status,
			note: note || null
		});
		setNote("");
		load();
	};
	const supplierSet = async (status) => {
		const { error } = await supabase.rpc("supplier_update_po", {
			_po_id: p.id,
			_status: status,
			_note: note || "",
			_ship: ship || null
		});
		if (error) {
			toast.error(error.message);
			return;
		}
		setNote("");
		load();
	};
	const addNote = async () => {
		if (!note.trim()) return;
		await supabase.from("po_updates").insert({
			po_id: p.id,
			note
		});
		setNote("");
		load();
	};
	const step = poStep(p.status);
	const supplierNext = [
		"accepted",
		"in_production",
		"shipped",
		"delivered"
	].filter((s) => poStep(s) > step);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Sheet, {
		open: !!po,
		onOpenChange: (o) => !o && onClose(),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(SheetContent, {
			className: "w-full overflow-y-auto sm:max-w-xl",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetHeader, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SheetTitle, { children: p.po_number }) }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-4 space-y-5 text-sm",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "font-semibold text-foreground",
						children: p.title
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid grid-cols-3 gap-3 rounded-xl bg-muted p-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Quantity"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: p.quantity ? Number(p.quantity).toLocaleString("en-IN") : "—"
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Unit price"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: inr(p.unit_price)
							})] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-xs text-muted-foreground",
								children: "Total"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "font-medium",
								children: inr(p.total)
							})] })
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
						className: "flex flex-wrap gap-1.5",
						children: PO_STATUSES.map((s, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", {
							className: cn("rounded-full px-2.5 py-1 text-[11px]", i <= step ? "bg-primary text-primary-foreground" : "bg-muted text-muted-foreground"),
							children: s.label
						}, s.id))
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-2 rounded-xl border border-border p-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Field, {
								label: "Expected ship date",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									type: "date",
									value: ship,
									onChange: (e) => setShip(e.target.value)
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
								rows: 2,
								placeholder: "Add a note (optional)",
								value: note,
								onChange: (e) => setNote(e.target.value)
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex flex-wrap gap-2",
								children: [
									!supplierMode && p.status === "draft" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
										size: "sm",
										className: "rounded-full",
										onClick: () => founderSet("sent"),
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Send, { className: "mr-1 h-3.5 w-3.5" }), "Approve & send to supplier"]
									}),
									!supplierMode && p.status === "delivered" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
										size: "sm",
										className: "rounded-full",
										onClick: () => founderSet("closed"),
										children: "Close order"
									}),
									!supplierMode && p.status !== "draft" && p.status !== "closed" && p.status !== "delivered" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("select", {
										className: "h-8 rounded-full border border-input bg-background px-3 text-xs",
										value: "",
										onChange: (e) => e.target.value && founderSet(e.target.value),
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
											value: "",
											children: "Update status…"
										}), PO_STATUSES.filter((_, i) => i > step).map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("option", {
											value: s.id,
											children: s.label
										}, s.id))]
									}),
									supplierMode && supplierNext.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
										size: "sm",
										variant: s === supplierNext[0] ? "default" : "outline",
										className: "rounded-full",
										onClick: () => supplierSet(s),
										children: ["Mark ", poLabel(s).toLowerCase()]
									}, s)),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
										size: "sm",
										variant: "ghost",
										className: "rounded-full",
										onClick: addNote,
										children: "Post note"
									})
								]
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mb-2 font-semibold",
						children: "Timeline"
					}), updates.length === 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-muted-foreground",
						children: "No updates yet"
					}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
						className: "space-y-2",
						children: updates.map((u) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
							className: "rounded-xl bg-muted p-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "text-xs text-muted-foreground",
								children: [new Date(u.created_at).toLocaleString("en-IN"), u.status && ` · ${poLabel(u.status)}`]
							}), u.note && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-1 text-foreground",
								children: u.note
							})]
						}, u.id))
					})] })
				]
			})]
		})
	});
}
function SupplierInvites() {
	const [invites, setInvites] = (0, import_react.useState)([]);
	const [quotes, setQuotes] = (0, import_react.useState)([]);
	const [forms, setForms] = (0, import_react.useState)({});
	const load = (0, import_react.useCallback)(async () => {
		const [i, q] = await Promise.all([supabase.from("rfq_invites").select("supplier_id, rfqs(*)").order("created_at", { ascending: false }), supabase.from("quotes").select("*")]);
		setInvites(i.data ?? []);
		setQuotes(q.data ?? []);
	}, []);
	(0, import_react.useEffect)(() => {
		load();
	}, [load]);
	const submit = async (inv) => {
		const r = inv.rfqs;
		const f = forms[r.id];
		if (!f?.unit_price) {
			toast.error("Enter your price per unit");
			return;
		}
		const existing = quotes.find((q) => q.rfq_id === r.id);
		const payload = {
			unit_price: Number(f.unit_price),
			moq: f.moq ? Number(f.moq) : null,
			lead_time_days: f.lead_time_days ? Number(f.lead_time_days) : null,
			terms: f.terms || null,
			notes: f.notes || null
		};
		const { error } = existing ? await supabase.from("quotes").update(payload).eq("id", existing.id) : await supabase.from("quotes").insert({
			...payload,
			rfq_id: r.id,
			supplier_id: inv.supplier_id
		});
		if (error) {
			toast.error(error.message);
			return;
		}
		toast.success(existing ? "Quote revised" : "Quote submitted");
		load();
	};
	if (invites.length === 0) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Empty, {
		title: "No RFQ invites yet",
		sub: "When a founder adds your sign-in email as a supplier and invites you, the request appears here"
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "grid gap-4",
		children: invites.filter((i) => i.rfqs).map((inv) => {
			const r = inv.rfqs;
			const q = quotes.find((x) => x.rfq_id === r.id);
			const f = forms[r.id] ?? {
				unit_price: q ? String(q.unit_price) : "",
				moq: q?.moq ? String(q.moq) : "",
				lead_time_days: q?.lead_time_days ? String(q.lead_time_days) : "",
				terms: q?.terms ?? "",
				notes: q?.notes ?? ""
			};
			const setF = (patch) => setForms({
				...forms,
				[r.id]: {
					...f,
					...patch
				}
			});
			const editable = r.status === "open" && (!q || q.status === "submitted");
			return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "rounded-2xl border border-border bg-card p-5",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-start justify-between gap-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "font-semibold text-foreground",
							children: r.title
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "text-xs text-muted-foreground",
							children: [
								r.quantity ? `${Number(r.quantity).toLocaleString("en-IN")} ${r.unit}` : "Qty —",
								" · Target ",
								inr(r.target_price),
								" · Due ",
								fmtDate(r.due_date)
							]
						})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(StatusPill, { s: q ? q.status : r.status })]
					}),
					r.description && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-2 text-sm text-foreground",
						children: r.description
					}),
					r.specs && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("pre", {
						className: "mt-2 whitespace-pre-wrap rounded-xl bg-muted p-3 font-sans text-[13px] text-foreground",
						children: r.specs
					}),
					editable ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "mt-3 grid grid-cols-2 gap-2 md:grid-cols-4",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								type: "number",
								placeholder: "₹ per unit *",
								value: f.unit_price,
								onChange: (e) => setF({ unit_price: e.target.value })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								type: "number",
								placeholder: "MOQ",
								value: f.moq,
								onChange: (e) => setF({ moq: e.target.value })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								type: "number",
								placeholder: "Lead time (days)",
								value: f.lead_time_days,
								onChange: (e) => setF({ lead_time_days: e.target.value })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								placeholder: "Payment terms",
								value: f.terms,
								onChange: (e) => setF({ terms: e.target.value })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								className: "col-span-2 md:col-span-3",
								placeholder: "Notes for the founder",
								value: f.notes,
								onChange: (e) => setF({ notes: e.target.value })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
								className: "rounded-full",
								onClick: () => submit(inv),
								children: q ? "Revise quote" : "Submit quote"
							})
						]
					}) : q ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "mt-3 text-sm text-muted-foreground",
						children: [
							"Your quote: ",
							inr(q.unit_price),
							" / unit · MOQ ",
							q.moq ?? "—",
							" · ",
							q.lead_time_days ?? "—",
							" days"
						]
					}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-3 text-sm text-muted-foreground",
						children: "This RFQ is closed"
					})
				]
			}, r.id);
		})
	});
}
function Procure() {
	const navigate = useNavigate$1();
	const { user, role, loading } = useAuth();
	const [view, setView] = (0, import_react.useState)("overview");
	(0, import_react.useEffect)(() => {
		if (!loading && (!user || !role)) navigate("/auth", { replace: true });
	}, [
		loading,
		user,
		role,
		navigate
	]);
	(0, import_react.useEffect)(() => setView(role === "supplier" ? "invites" : "overview"), [role]);
	if (loading || !user || !role) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "grid min-h-screen place-items-center text-muted-foreground",
		children: "Loading…"
	});
	const nav = role === "founder" ? [
		{
			id: "overview",
			label: "Overview",
			icon: LayoutDashboard
		},
		{
			id: "rfqs",
			label: "RFQs",
			icon: FileText
		},
		{
			id: "pos",
			label: "Purchase orders",
			icon: ClipboardList
		},
		{
			id: "suppliers",
			label: "Suppliers",
			icon: Users
		}
	] : [{
		id: "invites",
		label: "RFQ invites",
		icon: Inbox
	}, {
		id: "orders",
		label: "My orders",
		icon: ClipboardList
	}];
	const title = nav.find((n) => n.id === view)?.label ?? "";
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-h-screen bg-muted",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
			className: "sticky top-0 z-20 flex h-16 items-center justify-between border-b border-border bg-background px-4 md:px-6",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
				to: "/",
				className: "flex items-center gap-2",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: snaplogo_orange_default,
						alt: "Snaplogo",
						className: "h-7 w-7"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "font-heading font-bold text-foreground",
						children: "Snaplogo Procure"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "ml-1 rounded-full bg-secondary px-2 py-0.5 text-[11px] font-medium capitalize text-secondary-foreground",
						children: role
					})
				]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "hidden text-sm text-muted-foreground sm:inline",
					children: user.email
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
					onClick: () => supabase.auth.signOut().then(() => navigate("/auth")),
					className: "flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LogOut, { className: "h-4 w-4" }), "Sign out"]
				})]
			})]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "mx-auto flex max-w-[1200px] flex-col gap-6 px-4 py-6 md:flex-row md:px-6",
			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
				className: "flex gap-1 overflow-x-auto md:w-52 md:shrink-0 md:flex-col",
				children: [nav.map((n) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
					onClick: () => setView(n.id),
					className: cn("flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium", view === n.id ? "bg-primary text-primary-foreground" : "text-foreground hover:bg-background"),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(n.icon, { className: "h-4 w-4" }), n.label]
				}, n.id)), role === "founder" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
					to: "/bottles",
					className: "flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm font-medium text-foreground hover:bg-background",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Package, { className: "h-4 w-4" }), "Packaging catalogue"]
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", {
				className: "min-w-0 flex-1",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
						className: "mb-4 font-heading text-2xl font-bold text-foreground",
						children: title
					}),
					view === "overview" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Overview, { go: setView }),
					view === "rfqs" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RfqsView, { onPoCreated: () => setView("pos") }),
					view === "pos" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(OrdersView, {}),
					view === "suppliers" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SuppliersView, {}),
					view === "invites" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SupplierInvites, {}),
					view === "orders" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(OrdersView, { supplierMode: true })
				]
			})]
		})]
	});
}
var SplitComponent = Procure;
//#endregion
export { SplitComponent as component };
