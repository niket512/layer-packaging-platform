import { i as __toESM } from "../_runtime.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { t as Label } from "./label-DBD1bRRP.mjs";
import { n as toast } from "../_libs/sonner.mjs";
import { n as SignInBox, r as useSession, t as AppShell } from "./AppShell-Dp_FNavy.mjs";
import { G as FileUp, H as ImagePlus, c as Trash2 } from "../_libs/lucide-react.mjs";
import { l as createServerFn } from "./createServerFn-yTfeHp1H.mjs";
import { t as requireSupabaseAuth } from "./auth-middleware-TS2luttZ.mjs";
import { t as Textarea } from "./textarea-C03-A3RU.mjs";
import { t as imageFileToDataUrl } from "./image-data-url-Io8Gyckv.mjs";
import { t as createSsrRpc } from "./createSsrRpc-DPjPABiU.mjs";
import { l as stringType, o as numberType, s as objectType, t as arrayType } from "../_libs/zod.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/AppStore-C0xyvvW6.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var pdfjsPromise;
function loadPdfjs() {
	pdfjsPromise ??= Promise.all([import("../_libs/pdfjs-dist.mjs").then((n) => n.t), import("./pdf.worker.min-rIC0noZo.mjs")]).then(([lib, worker]) => {
		lib.GlobalWorkerOptions.workerSrc = worker.default;
		return lib;
	});
	return pdfjsPromise;
}
var mul = (a, b) => [
	a[0] * b[0] + a[2] * b[1],
	a[1] * b[0] + a[3] * b[1],
	a[0] * b[2] + a[2] * b[3],
	a[1] * b[2] + a[3] * b[3],
	a[0] * b[4] + a[2] * b[5] + a[4],
	a[1] * b[4] + a[3] * b[5] + a[5]
];
/** Finds where embedded photos are drawn on a page (fractions, top-left origin), reading order. */
async function imageBoxes(pdfjs, page, vp) {
	const ops = await page.getOperatorList();
	const O = pdfjs.OPS;
	let ctm = [
		1,
		0,
		0,
		1,
		0,
		0
	];
	const stack = [];
	const boxes = [];
	for (let i = 0; i < ops.fnArray.length; i++) {
		const fn = ops.fnArray[i];
		if (fn === O.save) stack.push(ctm);
		else if (fn === O.restore) ctm = stack.pop() ?? ctm;
		else if (fn === O.transform) ctm = mul(ctm, ops.argsArray[i]);
		else if (fn === O.paintImageXObject || fn === O.paintInlineImageXObject || fn === O.paintImageMaskXObject) {
			const m = mul(vp.transform, ctm);
			const xs = [
				m[4],
				m[0] + m[4],
				m[2] + m[4],
				m[0] + m[2] + m[4]
			];
			const ys = [
				m[5],
				m[1] + m[5],
				m[3] + m[5],
				m[1] + m[3] + m[5]
			];
			const b = [
				Math.min(...xs) / vp.width,
				Math.min(...ys) / vp.height,
				Math.max(...xs) / vp.width,
				Math.max(...ys) / vp.height
			];
			const w = b[2] - b[0], h = b[3] - b[1];
			if (w > .06 && h > .06 && w * h < .7) boxes.push(b.map((v) => Math.min(1, Math.max(0, v))));
		}
	}
	return boxes.sort((a, b) => Math.abs(a[1] - b[1]) < .05 ? a[0] - b[0] : a[1] - b[1]);
}
var overlap = (a, b) => {
	return Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
};
/** Renders every page to a small JPEG, for scanned PDFs that have no text. */
async function pdfPageImages(file, maxPx = 1400) {
	const doc = await (await loadPdfjs()).getDocument({ data: await file.arrayBuffer() }).promise;
	const out = [];
	for (let n = 1; n <= Math.min(doc.numPages, 60); n++) {
		const page = await doc.getPage(n);
		const base = page.getViewport({ scale: 1 });
		const viewport = page.getViewport({ scale: maxPx / Math.max(base.width, base.height) });
		const c = document.createElement("canvas");
		c.width = viewport.width;
		c.height = viewport.height;
		await page.render({
			canvasContext: c.getContext("2d"),
			viewport
		}).promise;
		out.push({
			page: n,
			url: c.toDataURL("image/jpeg", .75)
		});
		page.cleanup();
	}
	await doc.destroy();
	return out;
}
/** Reads the PDF's text page by page in the browser, so big PDFs don't need to be sent to the AI whole. */
async function pdfPageText(file, maxChars = 25e4) {
	const pdfjs = await loadPdfjs();
	const doc = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
	let out = "";
	for (let n = 1; n <= doc.numPages && out.length < maxChars; n++) {
		const page = await doc.getPage(n);
		const text = (await page.getTextContent()).items.map((i) => "str" in i ? i.str : "").join(" ").replace(/\s+/g, " ").trim();
		const photos = (await imageBoxes(pdfjs, page, page.getViewport({ scale: 1 }))).length;
		out += `\n=== Page ${n} (${photos} product photos) ===\n${text}\n`;
		page.cleanup();
	}
	await doc.destroy();
	return out.slice(0, maxChars);
}
/** Renders the needed PDF pages in the browser and returns a JPEG data URL per product. */
async function cropProductImages(file, items) {
	const pdfjs = await loadPdfjs();
	const doc = await pdfjs.getDocument({ data: await file.arrayBuffer() }).promise;
	const out = {};
	const byPage = /* @__PURE__ */ new Map();
	for (const it of items) {
		if (!it.page || it.page < 1 || it.page > doc.numPages) continue;
		byPage.set(it.page, [...byPage.get(it.page) ?? [], it]);
	}
	for (const [pageNo, list] of byPage) {
		const page = await doc.getPage(pageNo);
		const viewport = page.getViewport({ scale: 2 });
		const photos = await imageBoxes(pdfjs, page, viewport);
		const canvas = document.createElement("canvas");
		canvas.width = viewport.width;
		canvas.height = viewport.height;
		await page.render({
			canvasContext: canvas.getContext("2d"),
			viewport
		}).promise;
		const used = /* @__PURE__ */ new Set();
		list.forEach((it, idx) => {
			let box = null;
			if (photos.length) {
				let best = -1;
				if (it.bbox) {
					let score = 0;
					photos.forEach((p, i) => {
						const s = overlap(p, it.bbox);
						if (s > score) {
							score = s;
							best = i;
						}
					});
				}
				if (best < 0) best = photos.findIndex((_, i) => !used.has(i));
				if (best < 0) best = idx % photos.length;
				used.add(best);
				box = photos[best] ?? null;
			} else if (it.bbox) box = it.bbox;
			else if (list.length === 1) box = [
				.05,
				.05,
				.95,
				.95
			];
			if (!box) return;
			const [x0, y0, x1, y1] = box;
			const pad = .005;
			const sx = Math.max(0, (x0 - pad) * canvas.width);
			const sy = Math.max(0, (y0 - pad) * canvas.height);
			const sw = Math.min(canvas.width - sx, (x1 - x0 + pad * 2) * canvas.width);
			const sh = Math.min(canvas.height - sy, (y1 - y0 + pad * 2) * canvas.height);
			if (sw < 10 || sh < 10) return;
			const scale = Math.min(1, 600 / Math.max(sw, sh));
			const c = document.createElement("canvas");
			c.width = Math.round(sw * scale);
			c.height = Math.round(sh * scale);
			const ctx = c.getContext("2d");
			ctx.fillStyle = "#fff";
			ctx.fillRect(0, 0, c.width, c.height);
			ctx.drawImage(canvas, sx, sy, sw, sh, 0, 0, c.width, c.height);
			out[it.id] = c.toDataURL("image/jpeg", .82);
		});
		page.cleanup();
	}
	await doc.destroy();
	return out;
}
var Body = objectType({
	uploadId: stringType().uuid(),
	text: stringType().max(26e4).optional(),
	images: arrayType(objectType({
		page: numberType().int().positive(),
		url: stringType().startsWith("data:image/jpeg;base64,").max(3e6)
	}).strict()).max(6).optional()
}).strict();
var extractCatalogue = createServerFn({ method: "POST" }).middleware([requireSupabaseAuth]).inputValidator(Body).handler(createSsrRpc("d48d827af9139b71ed0cb791321cabb8d0f981b5cb82c314650eba154262403b"));
var badge = {
	draft: "bg-muted text-muted-foreground",
	pending: "bg-secondary text-secondary-foreground",
	approved: "bg-primary text-primary-foreground",
	rejected: "bg-destructive text-destructive-foreground",
	processing: "bg-secondary text-secondary-foreground",
	done: "bg-primary text-primary-foreground",
	failed: "bg-destructive text-destructive-foreground",
	uploaded: "bg-muted text-muted-foreground"
};
var Badge = ({ s }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
	className: `rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${badge[s] ?? ""}`,
	children: s
});
var FIELDS = [
	"name",
	"category",
	"material",
	"capacity",
	"dimensions",
	"moq"
];
function AppStore() {
	const { user, roles, loading, reload } = useSession();
	const [store, setStore] = (0, import_react.useState)(null);
	const [products, setProducts] = (0, import_react.useState)([]);
	const [uploads, setUploads] = (0, import_react.useState)([]);
	const [form, setForm] = (0, import_react.useState)({
		name: "",
		location: "",
		categories: "",
		description: ""
	});
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [editing, setEditing] = (0, import_react.useState)(null);
	const refresh = (0, import_react.useCallback)(async () => {
		if (!user) return;
		const { data: s } = await supabase.from("stores").select("*").eq("owner_id", user.id).maybeSingle();
		setStore(s);
		if (s) {
			setForm({
				name: s.name,
				location: s.location ?? "",
				categories: s.categories ?? "",
				description: s.description ?? ""
			});
			const [p, u] = await Promise.all([supabase.from("market_products").select("*").eq("store_id", s.id).order("created_at", { ascending: false }), supabase.from("catalogue_uploads").select("*").eq("store_id", s.id).order("created_at", { ascending: false })]);
			setProducts(p.data ?? []);
			setUploads(u.data ?? []);
		}
	}, [user]);
	(0, import_react.useEffect)(() => {
		refresh();
	}, [refresh]);
	if (loading) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		className: "text-muted-foreground",
		children: "Loading…"
	}) });
	const isAdmin = roles.includes("admin");
	if (!user) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SignInBox, { title: "Sign in to manage your store" }) });
	const otherRole = roles.find((r) => r === "founder" || r === "supplier");
	if (otherRole && !roles.includes("manufacturer") && !isAdmin) return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AppShell, {
		user,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
			className: "text-muted-foreground",
			children: [
				"This account is set up as a ",
				otherRole,
				". Sign in with a different account to run a manufacturer store."
			]
		})
	});
	const saveStore = async () => {
		if (!form.name.trim()) {
			toast.error("Store name is required");
			return;
		}
		setBusy(true);
		if (!roles.length) {
			const { error } = await supabase.from("user_roles").insert({
				user_id: user.id,
				role: "manufacturer"
			});
			if (error) {
				setBusy(false);
				toast.error(error.message);
				return;
			}
			await reload();
		}
		const payload = {
			name: form.name.trim(),
			location: form.location || null,
			categories: form.categories || null,
			description: form.description || null
		};
		const { error } = store ? await supabase.from("stores").update({
			...payload,
			status: "pending"
		}).eq("id", store.id) : await supabase.from("stores").insert(payload);
		setBusy(false);
		if (error) {
			toast.error(error.message);
			return;
		}
		toast.success(store ? "Store updated and sent for review" : "Store created — it will go live after review");
		refresh();
	};
	const uploadPdf = async (file) => {
		if (!store) return;
		if (file.type !== "application/pdf") {
			toast.error("Please choose a PDF");
			return;
		}
		if (file.size > 20971520) {
			toast.error("PDF must be under 20 MB");
			return;
		}
		setBusy(true);
		const path = `${user.id}/${crypto.randomUUID()}.pdf`;
		const { error: upErr } = await supabase.storage.from("catalogue-pdfs").upload(path, file, { contentType: "application/pdf" });
		if (upErr) {
			setBusy(false);
			toast.error(upErr.message);
			return;
		}
		const { data: row, error } = await supabase.from("catalogue_uploads").insert({
			store_id: store.id,
			file_path: path,
			file_name: file.name
		}).select().single();
		if (error || !row) {
			setBusy(false);
			toast.error(error?.message ?? "Upload failed");
			return;
		}
		refresh();
		toast.info("Reading your catalogue with AI — this can take a minute");
		let text = "";
		try {
			text = await pdfPageText(file);
		} catch (e) {
			console.error("page text failed", e);
		}
		const useText = text.replace(/=== Page.*===/g, "").trim().length > 300;
		const chunks = [];
		if (useText) {
			let cur = "";
			for (const part of text.split(/(?=\n=== Page )/)) {
				if (cur && cur.length + part.length > 3e4) {
					chunks.push({ text: cur });
					cur = "";
				}
				cur += part;
			}
			if (cur.trim()) chunks.push({ text: cur });
		} else try {
			const imgs = await pdfPageImages(file);
			for (let i = 0; i < imgs.length; i += 3) chunks.push({ images: imgs.slice(i, i + 3) });
		} catch (e) {
			console.error("page pictures failed", e);
			chunks.push({});
		}
		let total = 0;
		let fnErr = null;
		for (let i = 0; i < chunks.length; i++) {
			if (chunks.length > 1) toast.info(`Reading part ${i + 1} of ${chunks.length}…`);
			try {
				const res = await extractCatalogue({ data: {
					uploadId: row.id,
					...chunks[i]
				} });
				total += res.count;
			} catch (error) {
				fnErr = error;
				break;
			}
		}
		if (fnErr && !total) {
			const msg = fnErr instanceof Error ? fnErr.message : "Could not read this catalogue";
			toast.error(msg);
		} else {
			toast.success(`Found ${total} products — cutting out their photos…`);
			try {
				const { data: fresh } = await supabase.from("market_products").select("id,page,bbox").eq("upload_id", row.id);
				const crops = await cropProductImages(file, (fresh ?? []).filter((p) => p.page).map((p) => ({
					id: p.id,
					page: p.page,
					bbox: Array.isArray(p.bbox) ? p.bbox : null
				})));
				await Promise.all(Object.entries(crops).map(([id, url]) => supabase.from("market_products").update({ image_url: url }).eq("id", id)));
				toast.success(`Added ${Object.keys(crops).length} product photos — review them below, then submit`);
			} catch {
				toast.error("Products saved, but photos could not be cut from this PDF");
			}
		}
		setBusy(false);
		refresh();
	};
	const updateProduct = async (p, patch) => {
		const { error } = await supabase.from("market_products").update(patch).eq("id", p.id);
		if (error) toast.error(error.message);
		else refresh();
	};
	const removeProduct = async (id) => {
		await supabase.from("market_products").delete().eq("id", id);
		refresh();
	};
	const submitAll = async () => {
		const ids = products.filter((p) => p.status === "draft" || p.status === "rejected").map((p) => p.id);
		if (!ids.length) return;
		const { error } = await supabase.from("market_products").update({ status: "pending" }).in("id", ids);
		if (error) toast.error(error.message);
		else {
			toast.success(`${ids.length} products sent for review`);
			refresh();
		}
	};
	const addProduct = async () => {
		if (!store) return;
		const { data } = await supabase.from("market_products").insert({
			store_id: store.id,
			name: "New product"
		}).select().single();
		if (data) setEditing(data.id);
		refresh();
	};
	const drafts = products.filter((p) => p.status === "draft" || p.status === "rejected").length;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AppShell, {
		user,
		isAdmin,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex flex-wrap items-center gap-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "font-heading text-3xl font-bold text-foreground",
					children: "My store"
				}), store && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Badge, { s: store.status })]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
				className: "mt-5 grid gap-3 rounded-2xl border border-border bg-card p-5 shadow-sm md:grid-cols-2",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, { children: "Store name" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							value: form.name,
							onChange: (e) => setForm({
								...form,
								name: e.target.value
							}),
							placeholder: "e.g. Aasic Plastics"
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, { children: "Location" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							value: form.location,
							onChange: (e) => setForm({
								...form,
								location: e.target.value
							}),
							placeholder: "City, State"
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1 md:col-span-2",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, { children: "What you make" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
							value: form.categories,
							onChange: (e) => setForm({
								...form,
								categories: e.target.value
							}),
							placeholder: "HDPE bottles, jars, caps"
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-1 md:col-span-2",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, { children: "About" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
							rows: 2,
							value: form.description,
							onChange: (e) => setForm({
								...form,
								description: e.target.value
							})
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "md:col-span-2",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							className: "rounded-full",
							disabled: busy,
							onClick: saveStore,
							children: store ? "Save store" : "Create store"
						})
					})
				]
			}),
			store && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
				className: "mt-6 rounded-2xl border border-border bg-card p-5 shadow-sm",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-wrap items-center justify-between gap-3",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "font-semibold text-foreground",
						children: "Upload a catalogue PDF"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-sm text-muted-foreground",
						children: "AI pulls out your products so you only need to check them."
					})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
						className: `inline-flex cursor-pointer items-center gap-2 rounded-full bg-primary px-4 py-2 text-sm font-medium text-primary-foreground ${busy ? "pointer-events-none opacity-60" : ""}`,
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(FileUp, { className: "h-4 w-4" }),
							busy ? "Working…" : "Choose PDF",
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								type: "file",
								accept: "application/pdf",
								className: "hidden",
								onChange: (e) => {
									const f = e.target.files?.[0];
									e.target.value = "";
									if (f) uploadPdf(f);
								}
							})
						]
					})]
				}), uploads.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
					className: "mt-4 divide-y divide-border text-sm",
					children: uploads.map((u) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
						className: "flex items-center justify-between py-2",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "truncate text-foreground",
							children: u.file_name
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "flex items-center gap-2",
							children: [u.error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "text-xs text-destructive",
								children: u.error
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Badge, { s: u.status })]
						})]
					}, u.id))
				})]
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
				className: "mt-6",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex flex-wrap items-center justify-between gap-3",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h2", {
						className: "font-semibold text-foreground",
						children: [
							"Products (",
							products.length,
							")"
						]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex gap-2",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							variant: "outline",
							className: "rounded-full",
							onClick: addProduct,
							children: "Add product"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							className: "rounded-full",
							disabled: !drafts,
							onClick: submitAll,
							children: [
								"Submit ",
								drafts || "",
								" for review"
							]
						})]
					})]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mt-3 space-y-2",
					children: [products.length === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "rounded-2xl border border-dashed border-border bg-background p-8 text-center text-sm text-muted-foreground",
						children: "No products yet. Upload a PDF or add one by hand."
					}), products.map((p) => editing === p.id ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ProductEditor, {
						p,
						onCancel: () => setEditing(null),
						onSave: async (patch) => {
							await updateProduct(p, {
								...patch,
								status: "draft"
							});
							setEditing(null);
						}
					}, p.id) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
								title: p.status === "approved" ? void 0 : "Add or change photo",
								className: `relative h-12 w-12 shrink-0 ${p.status === "approved" ? "" : "cursor-pointer"}`,
								children: [p.image_url ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									src: p.image_url,
									alt: "",
									className: "h-12 w-12 rounded-lg border border-border bg-background object-contain"
								}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "flex h-12 w-12 items-center justify-center rounded-lg bg-muted",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-4 w-4 text-muted-foreground" })
								}), p.status !== "approved" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
									type: "file",
									accept: "image/*",
									className: "hidden",
									onChange: async (e) => {
										const f = e.target.files?.[0];
										e.target.value = "";
										if (!f) return;
										try {
											await updateProduct(p, {
												image_url: await imageFileToDataUrl(f),
												status: "draft"
											});
											toast.success("Photo added");
										} catch (err) {
											toast.error(err.message);
										}
									}
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "min-w-0 flex-1",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "truncate font-medium text-foreground",
									children: p.name
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "truncate text-xs text-muted-foreground",
									children: [
										p.category,
										p.material,
										p.capacity,
										p.dimensions,
										p.moq && `MOQ ${p.moq}`
									].filter(Boolean).join(" · ")
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Badge, { s: p.status }),
							p.status !== "approved" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
								className: "text-sm text-primary",
								onClick: () => setEditing(p.id),
								children: "Edit"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
								"aria-label": "Delete",
								onClick: () => removeProduct(p.id),
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Trash2, { className: "h-4 w-4 text-muted-foreground hover:text-destructive" })
							})
						]
					}, p.id))]
				})]
			})] })
		]
	});
}
function ProductEditor({ p, onSave, onCancel }) {
	const [v, setV] = (0, import_react.useState)(() => Object.fromEntries([...FIELDS, "description"].map((k) => [k, p[k] ?? ""])));
	const [img, setImg] = (0, import_react.useState)(p.image_url);
	const pick = async (f) => {
		if (!f) return;
		try {
			setImg(await imageFileToDataUrl(f));
		} catch (e) {
			toast.error(e.message);
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "grid gap-2 rounded-xl border border-primary bg-card p-4 md:grid-cols-3",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center gap-3 md:col-span-3",
				children: [
					img ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: img,
						alt: "",
						className: "h-20 w-20 rounded-lg border border-border bg-background object-contain"
					}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "flex h-20 w-20 items-center justify-center rounded-lg bg-muted",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-5 w-5 text-muted-foreground" })
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
						className: "inline-flex cursor-pointer items-center gap-2 rounded-full border border-border px-3 py-1.5 text-sm text-foreground hover:bg-muted",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-4 w-4" }),
							img ? "Change photo" : "Add photo",
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								type: "file",
								accept: "image/*",
								className: "hidden",
								onChange: (e) => {
									const f = e.target.files?.[0];
									e.target.value = "";
									pick(f);
								}
							})
						]
					}),
					img && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						className: "text-sm text-muted-foreground hover:text-destructive",
						onClick: () => setImg(null),
						children: "Remove"
					})
				]
			}),
			FIELDS.map((k) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "space-y-1",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, {
					className: "capitalize",
					children: k === "moq" ? "MOQ" : k
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
					value: v[k],
					onChange: (e) => setV({
						...v,
						[k]: e.target.value
					})
				})]
			}, k)),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "space-y-1 md:col-span-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Label, { children: "Description" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
					rows: 2,
					value: v["description"],
					onChange: (e) => setV({
						...v,
						description: e.target.value
					})
				})]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex gap-2 md:col-span-3",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					size: "sm",
					className: "rounded-full",
					onClick: () => onSave({
						...Object.fromEntries(Object.entries(v).map(([k, x]) => [k, k === "name" ? x.trim() || "Untitled product" : x.trim() || null])),
						image_url: img
					}),
					children: "Save"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					size: "sm",
					variant: "ghost",
					onClick: onCancel,
					children: "Cancel"
				})]
			})
		]
	});
}
//#endregion
export { AppStore as t };
