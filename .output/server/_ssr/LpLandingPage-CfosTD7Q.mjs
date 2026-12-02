import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { C as useRouter, Lt as defaultParseSearch } from "../_libs/@tanstack/react-router+[...].mjs";
import { A as MapPin, H as ImagePlus, N as LoaderCircle, O as MessageCircle, b as Phone, et as Clock3, gt as ArrowRight, ht as ArrowUpRight, i as Users, nt as CircleQuestionMark, p as ShieldCheck, st as Check, t as X, w as Package, y as Plus } from "../_libs/lucide-react.mjs";
import { t as imageFileToDataUrl } from "./image-data-url-Io8Gyckv.mjs";
import { a as DialogTitle, n as DialogContent, r as DialogDescription, t as Dialog } from "./dialog-DX9O6Qtd.mjs";
import { c as useLpTracking, n as lpParams, o as lpStep, r as lpQuery, s as lpTrack, t as flushLp } from "./lp-tracking-Dyj6bb6L.mjs";
import { a as correctLpRequest, c as lpErrors, d as saveLpEnquiry, f as storeLpReceipt, l as lpWhatsAppUrl, n as LP_CONSENT, o as draftKey, r as LP_DISPLAY_PHONE, s as emptyLpDraft, t as LP_BOXES, u as prepareLpSave } from "./lp-model-DeS5IjCc.mjs";
import { n as lpSearchIntent } from "./lp-personalization-CbztjXlc.mjs";
import { t as snaplogo_box_photo_webp_asset_default } from "./snaplogo-box-photo.webp.asset-CPQJhEnr.mjs";
import { t as BOX_STYLE_IMAGES } from "./box-style-images-C4mWSlCX.mjs";
import { t as LpHeader } from "./LpHeader-CIuzxhND.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/LpLandingPage-CfosTD7Q.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
function LpQuoteForm({ draft, setDraft, photos, setPhotos, version, location, callback = false, leadId, chatId, busy, setBusy, editingReceipt, compactBox = false }) {
	const hero = location === "hero";
	const router = useRouter();
	const prepared = (0, import_react.useRef)(false);
	const prepare = () => {
		if (prepared.current) return;
		prepared.current = true;
		prepareLpSave().catch(() => {
			prepared.current = false;
		});
		router.preloadRoute({ to: "/lp/thanks" }).catch(() => {});
	};
	const [boxLine, setBoxLine] = (0, import_react.useState)(compactBox);
	(0, import_react.useEffect)(() => setBoxLine(compactBox), [compactBox]);
	const [errors, setErrors] = (0, import_react.useState)({});
	const [extra, setExtra] = (0, import_react.useState)(Boolean(photos.length || draft.message));
	(0, import_react.useEffect)(() => {
		if (photos.length || draft.message) setExtra(true);
	}, [photos.length, draft.message]);
	const [adding, setAdding] = (0, import_react.useState)(false);
	const file = (0, import_react.useRef)(null);
	const form = (0, import_react.useRef)(null);
	(0, import_react.useEffect)(() => {
		const options = form.current?.querySelector(".lp-visual-options");
		const selected = options?.querySelector("[aria-pressed=\"true\"]");
		if (!options || !selected) return;
		const offset = selected.getBoundingClientRect().left - options.getBoundingClientRect().left;
		if (offset < 0 || offset + selected.offsetWidth > options.clientWidth) options.scrollLeft += offset;
	}, [draft.box]);
	const guard = (0, import_react.useRef)(false);
	const set = (field, value) => {
		setDraft({
			...draft,
			[field]: value
		});
		setErrors((e) => ({
			...e,
			[field]: ""
		}));
	};
	const focus = (field) => lpTrack("field_focus", {
		field,
		location
	});
	const done = (field) => {
		lpTrack("field_done", {
			field,
			filled: Boolean(draft[field]),
			location
		});
		if (field === "phone") {
			const error = lpErrors(draft)["phone"];
			if (error) {
				setErrors((e) => ({
					...e,
					phone: error
				}));
				lpTrack("field_error", {
					field,
					message: "invalid_phone",
					location
				});
			}
		}
	};
	const errorText = (field) => errors[field] ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		role: "alert",
		className: "lp-error",
		children: errors[field]
	}) : null;
	const submit = async (event) => {
		event.preventDefault();
		if (busy || guard.current) return;
		lpTrack("submit_attempt", {
			location,
			callback
		});
		const problems = lpErrors(draft);
		if (Object.keys(problems).length) {
			setErrors(problems);
			for (const field of Object.keys(problems)) lpTrack("field_error", {
				field,
				message: field === "phone" ? "invalid_phone" : "required",
				location
			});
			const first = Object.keys(problems)[0];
			if (first) {
				const el = form.current?.querySelector(`[data-field="${first}"]`);
				el?.scrollIntoView({
					block: "center",
					behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"
				});
				el?.querySelector("input,button")?.focus({ preventScroll: true });
			}
			return;
		}
		guard.current = true;
		setBusy(true);
		setErrors({});
		lpStep("contact_submitted");
		try {
			const saved = editingReceipt ? await correctLpRequest(editingReceipt, draft, photos) : await saveLpEnquiry(draft, photos, leadId, chatId, version, callback ? "callback" : "quote");
			lpStep("request_saved");
			lpTrack("submit_success", {
				location,
				callback,
				correction: Boolean(editingReceipt)
			});
			storeLpReceipt({
				...saved,
				pending: !editingReceipt
			});
			flushLp();
			router.navigate({
				to: "/lp/thanks",
				search: () => defaultParseSearch(lpQuery())
			}).catch(() => {
				window.location.assign(`/lp/thanks${lpQuery()}`);
			});
		} catch (error) {
			lpTrack("submit_fail", {
				location,
				message: "save_failed"
			});
			setErrors({ submit: error instanceof Error ? error.message : "Your details are kept. Please try again." });
			guard.current = false;
			setBusy(false);
		}
	};
	const upload = async (files) => {
		if (adding) return;
		setAdding(true);
		try {
			const urls = await Promise.all(files.slice(0, 3 - photos.length).map((f) => imageFileToDataUrl(f)));
			setPhotos([...photos, ...urls].slice(0, 3));
			lpTrack("field_done", {
				field: "photos",
				filled: true,
				location
			});
		} catch {
			setErrors((e) => ({
				...e,
				photos: "Couldn’t add that image. Please choose a JPG, PNG or WebP photo."
			}));
			lpTrack("field_error", {
				field: "photos",
				message: "upload_failed",
				location
			});
		} finally {
			setAdding(false);
			if (file.current) file.current.value = "";
		}
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
		ref: form,
		className: "lp-form",
		"aria-label": `${callback ? "Callback" : "Quote"} request ${location}`,
		noValidate: true,
		onFocusCapture: prepare,
		onPointerDownCapture: prepare,
		onSubmit: (e) => void submit(e),
		"data-lp-section": "form",
		children: [
			!hero && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "lp-form-head",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: editingReceipt ? "Update your request" : callback ? "Request a call back" : "Get quotes on WhatsApp" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "lp-time",
					children: editingReceipt ? "Already saved" : "About 30 seconds"
				})]
			}),
			editingReceipt && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "lp-note",
				children: "Changes go to your existing conversation with Snaplogo; your original enquiry is kept."
			}),
			hero && boxLine && draft.box ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "lp-box-line",
				"data-field": "box",
				children: [
					"Box: ",
					LP_BOXES.find((b) => b.id === draft.box)?.label,
					". ",
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						type: "button",
						variant: "link",
						className: "lp-link",
						onClick: () => setBoxLine(false),
						children: "Change"
					})
				]
			}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
				className: "lp-field",
				"data-field": "box",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("legend", { children: ["Which box do you need? ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "lp-optional",
						children: "(skip if unsure)"
					})] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "lp-pills",
						children: LP_BOXES.map((box) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							type: "button",
							variant: "outline",
							className: "lp-pill",
							"aria-pressed": draft.box === box.id,
							onClick: () => {
								set("box", box.id);
								lpTrack("box_selected", {
									type: box.id,
									location
								});
								lpTrack("step_viewed", {
									step: "quantity",
									location
								});
								lpStep("brief_shown");
							},
							children: [draft.box === box.id && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { "aria-hidden": "true" }), box.label]
						}, box.id))
					}),
					errorText("box")
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "lp-field",
				"data-field": "quantity",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
						htmlFor: `lp-qty-${location}`,
						children: ["How many boxes? ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "lp-optional",
							children: "(optional)"
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
						id: `lp-qty-${location}`,
						className: "lp-select",
						inputMode: "numeric",
						placeholder: "e.g. 1000",
						value: draft.quantity,
						onChange: (e) => set("quantity", e.target.value.replace(/\D/g, "").slice(0, 7)),
						onFocus: () => lpTrack("field_focus", {
							field: "quantity",
							location
						}),
						onBlur: () => {
							if (draft.quantity) {
								lpTrack("field_done", {
									field: "quantity",
									filled: true,
									location
								});
								lpTrack("step_viewed", {
									step: "phone",
									location
								});
								lpStep("contact_shown");
							}
						}
					}),
					errorText("quantity")
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "lp-field",
				"data-field": "phone",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
						htmlFor: `lp-phone-${location}`,
						children: "WhatsApp number"
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-phone",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "+91" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
							id: `lp-phone-${location}`,
							type: "tel",
							inputMode: "numeric",
							autoComplete: "tel-national",
							placeholder: "10-digit mobile number",
							maxLength: 10,
							value: draft.phone,
							"aria-invalid": Boolean(errors["phone"]),
							"aria-describedby": hero ? void 0 : `lp-phone-note-${location}`,
							onFocus: () => focus("phone"),
							onChange: (e) => set("phone", e.target.value.replace(/\D/g, "").slice(0, 10)),
							onBlur: () => done("phone")
						})]
					}),
					errorText("phone"),
					!hero && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						id: `lp-phone-note-${location}`,
						className: "lp-note",
						children: "We’ll use this number to follow up about your box request."
					})
				]
			}),
			!hero && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				type: "button",
				variant: "link",
				className: "lp-link",
				"aria-expanded": extra,
				onClick: () => {
					setExtra((v) => !v);
					lpTrack("cta_click", {
						location,
						action: "optional_details"
					});
				},
				children: extra ? "− Hide photos or details" : "+ Add photos or details (optional)"
			}),
			!hero && extra && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "lp-extra",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-field",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
								htmlFor: `lp-image-${location}`,
								children: "Reference photos (up to 3)"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								ref: file,
								id: `lp-image-${location}`,
								hidden: true,
								type: "file",
								accept: "image/jpeg,image/png,image/webp",
								multiple: true,
								onChange: (e) => void upload(Array.from(e.target.files ?? []))
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								type: "button",
								variant: "outline",
								disabled: adding || photos.length >= 3,
								onClick: () => file.current?.click(),
								children: [adding ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, {}), "Add image"]
							}),
							errorText("photos")
						]
					}),
					photos.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "lp-previews",
						children: photos.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
							src,
							width: 64,
							height: 64,
							alt: `Attached reference ${i + 1}`
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							className: "lp-remove",
							variant: "ghost",
							size: "icon",
							type: "button",
							"aria-label": `Remove reference ${i + 1}`,
							onClick: () => setPhotos(photos.filter((_, j) => i !== j)),
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {})
						})] }, src))
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-field",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
							htmlFor: `lp-message-${location}`,
							children: "Message (optional)"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
							id: `lp-message-${location}`,
							rows: 2,
							maxLength: 2e3,
							value: draft.message,
							onChange: (e) => set("message", e.target.value),
							onFocus: () => focus("message"),
							onBlur: () => done("message")
						})]
					})
				]
			}),
			errorText("submit"),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				type: "submit",
				className: "lp-primary",
				disabled: busy || adding,
				children: busy ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }), editingReceipt ? "Saving changes…" : "Sending request…"] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [callback ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Phone, {}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {}), editingReceipt ? "Save changes" : callback ? "Request a call back" : "Get quotes on WhatsApp"] })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
				className: "lp-note lp-centred",
				children: [
					LP_CONSENT,
					" ",
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
						href: "/privacy-policy",
						target: "_blank",
						rel: "noreferrer",
						children: "Privacy"
					})
				]
			}),
			!callback && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "lp-divider",
				children: "or"
			}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
				asChild: true,
				variant: "ghost",
				className: "lp-link",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
					href: lpWhatsAppUrl(draft),
					target: "_blank",
					rel: "noreferrer",
					onClick: () => lpTrack("whatsapp_click", { location }),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {}), "Chat on WhatsApp instead"]
				})
			})] })
		]
	});
}
/** First ten: directory listings (src/data/manufacturer-network.json), copied here so the landing page does not ship the whole directory. Directory facts only. The rest are from each maker's public website (researched Nov 2026); listed, not network-verified. */
var LP_MAKERS = [
	{
		name: "Akshay Packaging Industries",
		city: "Bangalore",
		area: "Whitefield",
		summary: "Customised cartons for primary, secondary and bulk packaging.",
		tags: ["Cartons", "Custom"],
		website: "https://www.akshaypackaging.com/"
	},
	{
		name: "Integrated Packaging Solution",
		city: "Mumbai",
		area: "Sakinaka",
		summary: "3, 5 and 7-ply corrugated boxes; flexo, litho and offset printed boxes and mailers.",
		tags: [
			"Mailers",
			"Printed",
			"Corrugated"
		],
		website: "https://www.integratedpackagingsolution.co.in/"
	},
	{
		name: "Marudhar Packaging",
		city: "Bangalore",
		area: "Peenya",
		summary: "Corrugated, gift, printed and laminated boxes, plus partitions.",
		tags: [
			"Gift",
			"Printed",
			"Corrugated"
		],
		website: "https://www.marudharpackaging.com/"
	},
	{
		name: "Keval Pack",
		city: "Mumbai",
		area: "Goregaon",
		summary: "5-ply corrugated boxes, food-packing boxes, printed duplex cartons and gift boxes.",
		tags: [
			"Cartons",
			"Gift",
			"Food"
		],
		website: "https://www.kevalpack.in/"
	},
	{
		name: "Box Makers India",
		city: "Bangalore",
		area: "JP Nagar",
		summary: "300+ types of corrugated carton boxes, including universal and self-lock boxes.",
		tags: ["Corrugated", "Mailers"],
		website: "https://boxmakersindia.com/"
	},
	{
		name: "S. B. Packs & Prints",
		city: "Mumbai",
		area: "",
		summary: "Export cartons, heavy-duty 7-ply and printed corrugated boxes.",
		tags: ["Export", "Printed"],
		website: "https://www.sbpacksandprint.com/"
	},
	{
		name: "Multi Packaging Industry",
		city: "Bangalore",
		area: "Bommasandra",
		summary: "Tray-type boxes, printed PDQ trays and colour flexo printed boxes.",
		tags: ["Display", "Printed"],
		website: "https://multipackaging.in/"
	},
	{
		name: "National Packaging Company",
		city: "Bangalore",
		area: "",
		summary: "Corrugated, board, E-flute and wax-coated boxes; small, fast-turnaround runs.",
		tags: ["Corrugated", "E-flute"],
		website: "https://www.nationalpackaging.co.in/"
	},
	{
		name: "Astra Pack",
		city: "Bangalore",
		area: "",
		summary: "Corrugated boxes, sheets, rolls and partitions, plus package design.",
		tags: ["Corrugated", "Design"],
		website: "https://www.astrapack.in/"
	},
	{
		name: "Motto Packaging Industries",
		city: "Bangalore",
		area: "Indiranagar",
		summary: "3 to 9-ply corrugated, export-quality and E-flute printed boxes.",
		tags: ["Corrugated", "Export"],
		website: "http://mottopackaging.com/"
	},
	{
		name: "Sunraj Corrugators",
		city: "Mumbai",
		area: "",
		summary: "Corrugated packaging for different industry segments, since 1995.",
		tags: ["Corrugated"],
		website: "https://sunrajindia.com/"
	},
	{
		name: "Coral Packaging",
		city: "Bangalore",
		area: "Peenya",
		summary: "Corrugated and printed corrugated boxes.",
		tags: ["Corrugated", "Printed"],
		website: "https://www.coralpackaging.in/"
	},
	{
		name: "Shivam Packaging Industries",
		city: "Mumbai",
		area: "",
		summary: "Made-to-order corrugated packaging for bulk B2B orders.",
		tags: ["Corrugated", "Bulk"],
		website: "https://www.shivampackaging.in/"
	},
	{
		name: "BoxCart",
		city: "Bangalore",
		area: "",
		summary: "Custom corrugated boxes, serving Bengaluru since 2015.",
		tags: ["Corrugated", "Custom"],
		website: "https://boxcart.co.in/"
	},
	{
		name: "Indigo Packaging",
		city: "Mumbai",
		area: "",
		summary: "Custom high-strength corrugated boxes.",
		tags: ["Corrugated", "Custom"],
		website: "https://indigopackaging.in/"
	},
	{
		name: "Shri Hari Industries",
		city: "Bangalore",
		area: "",
		summary: "Corrugated boxes from automated production lines.",
		tags: ["Corrugated"],
		website: "https://shrihariindustriesindia.com/"
	},
	{
		name: "Vanshika Prints",
		city: "Mumbai",
		area: "",
		summary: "Corrugated boxes, printed mono cartons, labels and stickers.",
		tags: [
			"Cartons",
			"Printed",
			"Corrugated"
		],
		website: "https://www.vanshikaprints.com/"
	},
	{
		name: "Skanda Packaging Solutions",
		city: "Bangalore",
		area: "",
		summary: "Corrugated box manufacturer based in Bengaluru.",
		tags: ["Corrugated"],
		website: "https://skandapackaging.in/"
	},
	{
		name: "Tatva Packaging",
		city: "Mumbai",
		area: "",
		summary: "Custom corrugated and rigid boxes for e-commerce, FMCG and retail.",
		tags: [
			"Rigid",
			"Corrugated",
			"Mailers"
		],
		website: "https://www.tatvapackaging.com/"
	},
	{
		name: "Aruna Enterprises",
		city: "Bangalore",
		area: "",
		summary: "Corrugated boxes and cartons.",
		tags: ["Corrugated", "Cartons"],
		website: "https://arunaenterprisesblr.com/"
	},
	{
		name: "Euroworld",
		city: "Mumbai",
		area: "Kurla West",
		summary: "Heavy-duty corrugated boxes, since 1990.",
		tags: ["Corrugated", "Heavy-duty"],
		website: "https://www.euroworldmumbai.co.in/"
	},
	{
		name: "Akshaya Cartons",
		city: "Bangalore",
		area: "",
		summary: "Corrugated boards, boxes and allied products; 7-ply plant.",
		tags: ["Corrugated", "Cartons"],
		website: "https://akshayacartons.com/"
	},
	{
		name: "Klonobox",
		city: "Mumbai",
		area: "",
		summary: "Corrugated cartons: manufacturing, packaging and printing.",
		tags: ["Corrugated", "Printed"],
		website: "https://klonobox.co.in/"
	},
	{
		name: "Trimurti Packaging",
		city: "Bangalore",
		area: "",
		summary: "Corrugated boxes manufacturer.",
		tags: ["Corrugated"],
		website: "https://trimurtipackaging.in/"
	},
	{
		name: "Royal Corrugated Boxes",
		city: "Mumbai",
		area: "Navi Mumbai",
		summary: "Corrugated box manufacturer and supplier.",
		tags: ["Corrugated"],
		website: "https://www.royalcorrugatedboxes.com/"
	},
	{
		name: "SLV Printers",
		city: "Bangalore",
		area: "",
		summary: "Print and custom packaging, since 2000.",
		tags: ["Printed", "Cartons"],
		website: "https://slvprinters.com/"
	},
	{
		name: "Corrucartons",
		city: "Mumbai",
		area: "Lower Parel",
		summary: "Corrugated cartons.",
		tags: ["Corrugated", "Cartons"],
		website: "https://corrucartons.com/"
	},
	{
		name: "Ess Cee Print Pack",
		city: "Bangalore",
		area: "Peenya",
		summary: "Printing and packaging house, since 1999.",
		tags: ["Printed", "Cartons"],
		website: "https://essceeprintpack.com/"
	},
	{
		name: "Green Pack Creations",
		city: "Mumbai",
		area: "",
		summary: "Rigid boxes, cartons, tags, labels and gift sets.",
		tags: [
			"Rigid",
			"Gift",
			"Cartons"
		],
		website: "https://greenpackcreations.com/"
	},
	{
		name: "PackForth Packaging Solutions",
		city: "Bangalore",
		area: "",
		summary: "Premium custom rigid boxes.",
		tags: ["Rigid", "Custom"],
		website: "https://packforth.in/"
	},
	{
		name: "The Baxsaa Co",
		city: "Mumbai",
		area: "",
		summary: "Corrugated boxes, luxury rigid and magnetic gift boxes.",
		tags: [
			"Rigid",
			"Gift",
			"Corrugated"
		],
		website: "https://thebaxsaaco.com/"
	},
	{
		name: "T-Prints Fab",
		city: "Bangalore",
		area: "",
		summary: "Rigid boxes and luxury packaging printing.",
		tags: ["Rigid", "Printed"],
		website: "https://www.tprintsfab.com/"
	},
	{
		name: "PackNova",
		city: "Mumbai",
		area: "",
		summary: "Custom cartons and rigid boxes for brands that ship.",
		tags: ["Cartons", "Rigid"],
		website: "https://packnovaindia.com/"
	},
	{
		name: "Omkar Print Lab",
		city: "Bangalore",
		area: "",
		summary: "Rigid boxes overlaid with printed material.",
		tags: ["Rigid", "Printed"],
		website: "https://omkarprintlab.in/"
	},
	{
		name: "Rohil Industries",
		city: "Mumbai",
		area: "",
		summary: "Rigid gift boxes and custom packaging, est. 1998.",
		tags: ["Rigid", "Gift"],
		website: "https://rohilindustries.in/"
	},
	{
		name: "K Print",
		city: "Mumbai",
		area: "",
		summary: "Personalised luxury rigid boxes.",
		tags: ["Rigid", "Gift"],
		website: "https://kprint.co.in/"
	},
	{
		name: "DCFPL",
		city: "Bangalore",
		area: "Hesaraghatta Road",
		summary: "Printed corrugated cartons.",
		tags: ["Printed", "Corrugated"],
		website: "https://www.dcfpl.in/"
	},
	{
		name: "Ambest Prints",
		city: "Mumbai",
		area: "",
		summary: "Premium rigid box packaging.",
		tags: ["Rigid", "Printed"],
		website: "https://www.ambest.in/"
	},
	{
		name: "The Box Co",
		city: "Mumbai",
		area: "Girgaon",
		summary: "Custom boxes printed, foiled and folded in their own factory.",
		tags: ["Custom", "Printed"],
		website: "https://theboxco.co.in/"
	},
	{
		name: "Lathikasri Packaging",
		city: "Bangalore",
		area: "",
		summary: "Custom paper bags and corporate gift boxes.",
		tags: ["Gift", "Custom"],
		website: "https://lathikasripackaging.com/"
	}
];
var FAQ = [
	["Do you take a commission or add a margin?", "No. Requesting quotes is free for brands and we add nothing to the manufacturer’s price. You pay the factory directly."],
	["How do you make money?", "[VERIFY: how Snaplogo earns, e.g. fees paid by manufacturers]"],
	["How are manufacturers vetted?", "[VERIFY: the checks Snaplogo runs before a manufacturer quotes]"],
	["Is Snaplogo a factory?", "No. We match your request with box manufacturers who quote you directly on WhatsApp; you choose the factory you want to work with."],
	["What is the minimum order?", "It depends on the box, size, printing and manufacturer. Enter your quantity, and confirm the minimum order in each factory’s quote."],
	["Can you print my logo and artwork?", "Share your logo, artwork or reference photo with your request or on WhatsApp. The manufacturer can confirm printing options and pricing."],
	["Can I see a sample first?", "Ask for a sample before placing an order. Availability, sample cost and delivery time should be confirmed with your chosen manufacturer."],
	["How long does production take?", "Production time depends on your box and order quantity. Compare the lead times in your quotes and confirm the schedule before ordering."],
	["What about GST and shipping?", "Ask each manufacturer to confirm GST, shipping, tooling and any other charges so you can compare the total cost, not just the price per box."],
	["How will you use my number?", "Snaplogo uses your number to follow up about this packaging request. See our Privacy Policy for how your information is handled."]
];
function LpLandingPage({ version }) {
	const [draft, setDraft] = (0, import_react.useState)(() => emptyLpDraft(version));
	const [photos, setPhotos] = (0, import_react.useState)([]);
	const [ready, setReady] = (0, import_react.useState)(false);
	const [editingReceipt, setEditingReceipt] = (0, import_react.useState)(null);
	const [resume, setResume] = (0, import_react.useState)(false);
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [sheet, setSheet] = (0, import_react.useState)(null);
	const [sticky, setSticky] = (0, import_react.useState)(false);
	const [allMakers, setAllMakers] = (0, import_react.useState)(false);
	const [csIndex, setCsIndex] = (0, import_react.useState)(0);
	const [csPlaying, setCsPlaying] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		setCsPlaying(!window.matchMedia("(prefers-reduced-motion: reduce)").matches);
	}, []);
	(0, import_react.useEffect)(() => {
		if (!csPlaying) return;
		const id = setInterval(() => setCsIndex((i) => (i + 1) % 2), 5e3);
		return () => clearInterval(id);
	}, [csPlaying]);
	const [intent, setIntent] = (0, import_react.useState)(() => lpSearchIntent(""));
	const ids = (0, import_react.useRef)({
		leadId: "",
		chatId: ""
	});
	const lastStep = (0, import_react.useRef)("box");
	const step = (0, import_react.useCallback)(() => lastStep.current, []);
	useLpTracking(version, `/lp/${version}`, step);
	(0, import_react.useEffect)(() => {
		let restored = emptyLpDraft(version, window.location.search);
		try {
			const old = JSON.parse(localStorage.getItem(draftKey(version)) ?? "null");
			if (old && typeof old.expires === "number" && old.expires > Date.now()) {
				restored = {
					...restored,
					box: old.box ?? restored.box,
					quantity: old.quantity ?? ""
				};
				setResume(Boolean(old.quantity));
			} else localStorage.removeItem(draftKey(version));
			sessionStorage.removeItem(draftKey(version));
		} catch {}
		if (!new URLSearchParams(window.location.search).has("edit") && [
			"bt",
			"kw",
			"utm_term",
			"q",
			"query"
		].some((key) => new URLSearchParams(window.location.search).has(key))) restored.box = emptyLpDraft(version, window.location.search).box;
		try {
			const attachments = JSON.parse(sessionStorage.getItem(`${draftKey(version)}.photos`) ?? "[]");
			if (Array.isArray(attachments)) setPhotos(attachments.filter((p) => typeof p === "string" && p.startsWith("data:image/")).slice(0, 3));
			if (new URLSearchParams(window.location.search).get("edit") === "1") {
				const receipt = JSON.parse(sessionStorage.getItem("snaplogo.lp.thanks") ?? "null");
				if (receipt?.version === version && receipt.leadId && receipt.chatId) {
					restored = receipt.draft;
					setEditingReceipt(receipt);
					setPhotos(receipt.photos ?? []);
					setResume(false);
				}
			}
		} catch {}
		const searchIntent = lpSearchIntent(window.location.search);
		setIntent(searchIntent);
		if (!new URLSearchParams(window.location.search).has("edit") && searchIntent.box) restored.box = searchIntent.box;
		if (searchIntent.city && !restored.city) restored.city = searchIntent.city;
		ids.current = {
			leadId: crypto.randomUUID(),
			chatId: crypto.randomUUID()
		};
		setDraft(restored);
		setReady(true);
		lpParams();
		lpTrack("step_viewed", {
			step: "box",
			location: "hero"
		});
		const forms = ["lp-quote", "lp-bottom"].map((id) => document.getElementById(id)).filter((el) => Boolean(el));
		const visible = /* @__PURE__ */ new Map();
		const observer = new IntersectionObserver((entries) => {
			for (const entry of entries) visible.set(entry.target, entry.isIntersecting);
			const hero = forms[0];
			setSticky(![...visible.values()].some(Boolean) && Boolean(hero && hero.getBoundingClientRect().top < 0));
		}, { threshold: 0 });
		forms.forEach((el) => observer.observe(el));
		return () => observer.disconnect();
	}, [version]);
	(0, import_react.useEffect)(() => {
		if (ready) try {
			if (draft.box || draft.quantity) localStorage.setItem(draftKey(version), JSON.stringify({
				box: draft.box,
				quantity: draft.quantity,
				expires: Date.now() + 6048e5
			}));
		} catch {}
		lastStep.current = draft.phone ? "phone" : draft.quantity ? "quantity" : "box";
	}, [
		draft,
		ready,
		version
	]);
	(0, import_react.useEffect)(() => {
		if (ready) try {
			sessionStorage.setItem(`${draftKey(version)}.photos`, JSON.stringify(photos));
		} catch {}
	}, [
		photos,
		ready,
		version
	]);
	const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
	const toForm = (location) => {
		lpTrack("cta_click", { location });
		document.getElementById(location === "sticky_bar" && window.scrollY > document.body.scrollHeight / 2 ? "lp-bottom" : "lp-quote")?.scrollIntoView({
			behavior: reducedMotion() ? "auto" : "smooth",
			block: "start"
		});
		if (location === "resume_banner") document.getElementById("lp-phone-hero")?.focus({ preventScroll: true });
	};
	const quoteBox = (box) => {
		setDraft((d) => ({
			...d,
			box
		}));
		lpTrack("box_selected", {
			type: box,
			location: "box_card"
		});
		lpTrack("cta_click", { location: "box_card" });
		setSheet("quote");
	};
	const selected = LP_BOXES.find((b) => b.id === draft.box);
	const orderedBoxes = [...LP_BOXES.filter((b) => b.image)].sort((a, b) => Number(b.id === draft.box) - Number(a.id === draft.box));
	const formProps = {
		draft,
		setDraft,
		photos,
		setPhotos,
		version,
		...ids.current,
		busy,
		setBusy,
		editingReceipt
	};
	const cta = (text, location) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
		className: "lp-primary",
		onClick: () => toForm(location),
		children: [text, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
	});
	const manufacturers = /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		className: "lp-section lp-warm",
		"data-lp-section": "proof",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "lp-inner",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-section-head",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "lp-tag",
							children: "Live in Bangalore & Mumbai"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Manufacturers on Snaplogo" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "You deal with the factory directly. Capability, MOQ and price are confirmed in each quote." })
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
					className: `lp-maker-list lp-maker-rich${allMakers ? " lp-maker-all" : ""}`,
					children: LP_MAKERS.map((m) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
						className: "lp-maker-card",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "lp-maker-avatar",
							"aria-hidden": "true",
							children: m.name.replace(/[^A-Za-z ]/g, "").split(" ").filter(Boolean).slice(0, 2).map((w) => w[0]).join("")
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "lp-maker-body",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: m.name }),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "lp-maker-area",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MapPin, {
										size: 13,
										"aria-hidden": "true"
									}), m.area ? `${m.area}, ${m.city}` : m.city]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "lp-maker-summary",
									children: m.summary
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "lp-maker-tags",
									children: m.tags.map((t) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: t }, t))
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "lp-maker-foot",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "MOQ confirmed in quote" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
										href: m.website,
										target: "_blank",
										rel: "noopener noreferrer nofollow",
										onClick: () => lpTrack("cta_click", { location: "maker_website" }),
										children: ["Website", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowUpRight, { size: 14 })]
									})]
								})
							]
						})]
					}, m.name))
				}),
				!allMakers && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					variant: "outline",
					className: "lp-show-all",
					onClick: () => {
						setAllMakers(true);
						lpTrack("cta_click", { location: "show_all_makers" });
					},
					children: [
						"Show all ",
						LP_MAKERS.length,
						" manufacturers"
					]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "lp-section-actions",
					children: cta("Get quotes from makers like these", "makers")
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "lp-note lp-centred",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
						href: "/manufacturer-network",
						target: "_blank",
						rel: "noreferrer",
						onClick: () => lpTrack("cta_click", { location: "directory_link" }),
						children: "Browse the full directory"
					})
				})
			]
		})
	});
	const cases = /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		className: "lp-section",
		"data-lp-section": "proof",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
			className: "lp-inner",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-section-head",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "lp-tag",
						children: "Customer stories"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Brands that sourced with Snaplogo" })]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-cs-grid",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
						className: `lp-cs${csIndex === 0 ? " lp-cs-active" : ""}`,
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-cs-top",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-logo",
									children: "Daastaan"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-chip",
									children: "Custom printed boxes"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-cs-hero",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-big",
									children: "~50%"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-big-label",
									children: "lower price than their earlier quote"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "lp-cs-quote",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Daastaan needed custom printed boxes and wanted to beat an earlier quote. We sent the brief to matched box manufacturers, compared what came back, and they picked a maker at almost half the price." })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
								className: "lp-cs-facts",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Box" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "Custom printed" })] }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Makers selected" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "1" })] }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Saving" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "~50%" })] })
								]
							})
						]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
						className: `lp-cs${csIndex === 1 ? " lp-cs-active" : ""}`,
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-cs-top",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-logo",
									children: "Meal Nest"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-chip",
									children: "Food packaging boxes"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-cs-hero",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-big",
									children: "6 hrs"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-cs-big-label",
									children: "to matched manufacturers"
								})]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "lp-cs-quote",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Meal Nest shared their box requirement with us. Within six hours we connected them with matching manufacturers, and they finalised one to take the quotation forward." })
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dl", {
								className: "lp-cs-facts",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Matched in" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "6 hours" })] }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Makers shortlisted" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "Several" })] }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", { children: "Finalised" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", { children: "1" })] })
								]
							})
						]
					})]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-cs-controls",
					children: [["Daastaan", "Meal Nest"].map((n, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						type: "button",
						className: `lp-cs-dot${csIndex === i ? " on" : ""}`,
						"aria-label": `Show ${n} story`,
						"aria-current": csIndex === i,
						onClick: () => {
							setCsIndex(i);
							setCsPlaying(false);
							lpTrack("cta_click", { location: i ? "story_mealnest" : "story_daastaan" });
						}
					}, n)), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						type: "button",
						className: "lp-cs-play",
						onClick: () => {
							setCsPlaying((p) => !p);
							lpTrack("cta_click", { location: "story_play_pause" });
						},
						children: csPlaying ? "Pause stories" : "Play stories"
					})]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "lp-note",
					children: "Results depend on specifications, quantity and the quotes received."
				})
			]
		})
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "lp-page",
		id: "top",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpHeader, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", { children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-hero",
					"data-lp-section": "hero",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner lp-hero-layout",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "lp-hero-copy",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "lp-eyebrow",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Clock3, { size: 16 }), "First quotes in 6 hours"]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", { children: intent.heading }),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
									className: "lp-description",
									children: ["Tell us once. Vetted factories quote you directly on WhatsApp. ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", {
										className: "lp-strong-accent",
										children: "No middlemen, no commission."
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "lp-trust",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MapPin, {}), "Live in Bangalore & Mumbai"] }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ShieldCheck, {}), "40+ vetted manufacturers"] }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
											className: "lp-trust-key",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Users, {}), "No middlemen"]
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
											className: "lp-trust-key",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, {}), "No commission"]
										})
									]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									className: "lp-hero-photo",
									src: snaplogo_box_photo_webp_asset_default.url,
									alt: "Custom printed mailer, shipping and premium boxes",
									width: 800,
									height: 450
								})
							]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							id: "lp-quote",
							children: [resume && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-resume",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Your unfinished request is kept." }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									variant: "link",
									className: "lp-link",
									onClick: () => {
										setResume(false);
										toForm("resume_banner");
									},
									children: "Continue"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpQuoteForm, {
								...formProps,
								location: "hero",
								compactBox: Boolean(intent.box)
							})]
						})]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-section",
					"data-lp-section": "how_it_works",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "How it works" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "lp-how-grid",
							children: [
								[
									"Tell us the box and quantity",
									"Pick the box type and quantity, then add your WhatsApp number. Logo and size come later.",
									"About 30 seconds"
								],
								[
									"Several vetted makers quote you",
									"Matched manufacturers send their price, MOQ and lead time on WhatsApp, straight from the factory.",
									"Within 6 hours"
								],
								[
									"Compare, pick the best, order direct",
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: ["Ask for a sample, then deal with your chosen maker directly. ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", {
										className: "lp-strong-accent",
										children: "No middlemen, no commission."
									})] }),
									"You choose"
								]
							].map(([title, text, time], i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-how-item lp-how-card",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-number lp-number-dark",
									children: i + 1
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: title }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: text }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "lp-how-time",
										children: time
									})
								] })]
							}, i))
						})]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-section lp-warm",
					"data-lp-section": "sample_quote",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "lp-example-tag",
								children: "Illustrative example"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Compare quotes side by side" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "lp-quote-table-wrap",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
									className: "lp-quote-table",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", { children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											scope: "col",
											children: "Manufacturer"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											scope: "col",
											children: "Per unit"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											scope: "col",
											children: "MOQ"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
											scope: "col",
											children: "Lead time"
										})
									] }) }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tbody", { children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												scope: "row",
												children: "Maker A"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", { children: ["₹18", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "lp-badge",
												children: "Lowest"
											})] }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "1,000" }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "12 days" })
										] }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												scope: "row",
												children: "Maker B"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "₹22" }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "500" }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", { children: ["7 days", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "lp-badge",
												children: "Fastest"
											})] })
										] }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
												scope: "row",
												children: "Maker C"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "₹24" }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", { children: ["300", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "lp-badge",
												children: "Lowest"
											})] }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", { children: "10 days" })
										] })
									] })]
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "lp-note",
								children: "Illustrative figures for a printed mailer box, not a real quote. Each badge marks a different maker, so none is crowned best. Your real quotes come from the makers matched to your box."
							}),
							cta("Get my quotes", "sample_quote")
						]
					})
				}),
				manufacturers,
				cases,
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-section lp-warm",
					"data-lp-section": "box_types",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Pick your box type" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Tap a box to add it to your request. Pricing and minimum order depend on your specifications." }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "lp-box-grid",
								children: orderedBoxes.map((box) => {
									const image = BOX_STYLE_IMAGES[box.image || "mailer"];
									return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("article", {
										className: "lp-box-card",
										children: [image && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
											src: image.src,
											srcSet: image.srcSet,
											sizes: "(min-width: 768px) 320px, 180px",
											width: 320,
											height: 240,
											alt: box.title,
											loading: "lazy"
										}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: box.title }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: box.use }),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
												className: "lp-note",
												children: "MOQ and price confirmed in quote"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
												variant: "link",
												className: "lp-link",
												onClick: () => quoteBox(box.id),
												children: ["Quote this box", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
											})
										] })]
									}, box.id);
								})
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-unsure",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleQuestionMark, { size: 32 }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: "Not sure which box?" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
										className: "lp-note",
										children: "Tell us what you sell. We help you choose."
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
										variant: "link",
										className: "lp-link",
										onClick: () => quoteBox("unsure"),
										children: ["Get help choosing", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
									})
								] })]
							})
						]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-section",
					"data-lp-section": "faq",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Questions before you ask" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "lp-faq",
								children: FAQ.map(([q, a]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
									onToggle: (e) => {
										if (e.currentTarget.open) lpTrack("cta_click", { location: `faq_${FAQ.findIndex((f) => f[0] === q) + 1}` });
									},
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("summary", { children: [q, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, { size: 20 })] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: a })]
								}, q))
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "lp-note",
								children: "Still unsure about something?"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
								asChild: true,
								variant: "link",
								className: "lp-link",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
									href: lpWhatsAppUrl(draft),
									target: "_blank",
									rel: "noreferrer",
									onClick: () => lpTrack("whatsapp_click", { location: "faq" }),
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {}), "Ask us on WhatsApp"]
								})
							})
						]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
					className: "lp-section lp-warm lp-bottom-section",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-inner",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "lp-tagline",
								children: "You build your brand. Packaging is on us."
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Get quotes from box manufacturers" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", { children: [
								"Free for brands. ",
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", {
									className: "lp-strong-accent",
									children: "No commission."
								}),
								" Compare before you decide."
							] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-bottom-form",
								id: "lp-bottom",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpQuoteForm, {
									...formProps,
									location: "bottom"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									variant: "link",
									className: "lp-link",
									onClick: () => {
										lpTrack("call_click", { location: "bottom" });
										setSheet("callback");
									},
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Phone, {}), "Prefer a call? Request a call back"]
								})]
							})
						]
					})
				})
			] }),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("footer", {
				className: "lp-footer",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-inner",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "lp-logo",
						children: ["Snaplogo", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "." })]
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "lp-note",
						children: [
							"You build your brand. Packaging is on us.",
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("br", {}),
							"Live in Bangalore & Mumbai",
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("br", {}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
								href: "mailto:contact@snapit.club",
								children: "contact@snapit.club"
							})
						]
					})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "/privacy-policy",
							target: "_blank",
							rel: "noreferrer",
							children: "Privacy"
						}),
						" · ",
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
							href: "/about",
							target: "_blank",
							rel: "noreferrer",
							children: "About"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
							className: "lp-note",
							children: ["© 2026 Snaplogo · India · ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
								href: "tel:+917424960090",
								onClick: () => lpTrack("call_click", { location: "footer" }),
								children: LP_DISPLAY_PHONE
							})]
						})
					] })]
				})
			}),
			sticky && !sheet && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "lp-sticky",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "First quotes in 6 hours" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					className: "lp-primary",
					onClick: () => toForm("sticky_bar"),
					children: ["Get quotes", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
				})]
			}),
			sticky && !sheet && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("button", {
				type: "button",
				className: "lp-fab",
				"aria-label": "Open the quote form",
				onClick: () => {
					lpTrack("cta_click", { location: "sticky_icon" });
					setSheet("quote");
				},
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Package, {
					size: 20,
					"aria-hidden": "true"
				}), "Get quotes"]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Dialog, {
				open: sheet !== null,
				onOpenChange: (open) => {
					if (!open && !busy) setSheet(null);
				},
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(DialogContent, {
					className: "lp-page lp-sheet",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogTitle, { children: sheet === "callback" ? "Let’s talk about your boxes" : `Quotes for ${selected?.title ?? "your box"}` }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DialogDescription, { children: "Size and printing can be confirmed on WhatsApp." }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpQuoteForm, {
							...formProps,
							location: "sheet",
							callback: sheet === "callback"
						})
					]
				})
			})
		]
	});
}
//#endregion
export { LpLandingPage as t };
