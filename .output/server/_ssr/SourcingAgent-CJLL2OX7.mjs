import { i as __toESM } from "../_runtime.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Input } from "./input-DZABqqwC.mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { w as useHydrated } from "../_libs/@tanstack/react-router+[...].mjs";
import { n as useLocation$1, r as useNavigate$1, t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { D as MessageSquare, H as ImagePlus, N as LoaderCircle, _t as ArrowLeft, at as ChevronRight, ft as Box, gt as ArrowRight, mt as ArrowUp, nt as CircleQuestionMark, st as Check, t as X, x as Pencil, y as Plus } from "../_libs/lucide-react.mjs";
import { a as SelectValue, i as SelectTrigger, n as SelectContent, o as reference_flatbottom_pouch_default, r as SelectItem, s as reference_spout_pouch_default, t as Select } from "./reference-spout-pouch-CwFiWKKD.mjs";
import { i as design_ship_kraft_default, n as design_mailer_white_default, r as design_printed_kraft_default, t as design_diecut_open_default } from "./design-diecut-open-_P4BWT3V.mjs";
import { a as trackFormField, n as flushVisitorTracking, o as trackFunnel, r as readAttribution, s as trackJourney, t as currentVisitorSessionId } from "./visitor-tracking-Dp3CY_TZ.mjs";
import { n as category_stand_up_pouches_default, t as category_flat_pouches_default } from "./category-flat-pouches-DG0mrmXr.mjs";
import { _ as sourcingSubmission, b as validatedQuestions, c as mergeSourcingBrief, d as readSaved, f as readSourcingStream, g as sourcingRequest, h as sourcingProjectTitle, l as needsSourcingDesign, p as recordSourcingFollowUp, s as looksLikeSourcingPhone, y as validSourcingPhone } from "./sourcing-BsioEI0I.mjs";
import { t as imageFileToDataUrl } from "./image-data-url-Io8Gyckv.mjs";
import { a as designFormPrefill, c as indianMobile, i as applyDesignToForm, n as FORM_STEPS, o as formBrief, r as SIZE_SUGGESTIONS, s as formSubmission, t as FORM_FORMATS } from "./sourcing-form-Dq3N81_L.mjs";
import { t as snaplogo_box_photo_webp_asset_default } from "./snaplogo-box-photo.webp.asset-CPQJhEnr.mjs";
import { t as BOX_STYLE_IMAGES } from "./box-style-images-C4mWSlCX.mjs";
import { t as Logo } from "./Logo-h-5vqPwg.mjs";
import { n as rememberFormVariant } from "./form-variant-CVmHGMvF.mjs";
import { r as markConversionPending, t as SourcingBrief } from "./SourcingBrief-Bhc5a0Ob.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/SourcingAgent-CJLL2OX7.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var Response = (0, import_react.lazy)(() => import("./message-BNe84pO-.mjs").then((n) => n.i).then((module) => ({ default: module.MessageResponse })));
/** The markdown renderer is needed for replies, never for the first form screen. */
function LazyMessageResponse({ children }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_react.Suspense, {
		fallback: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
			className: "whitespace-pre-wrap",
			children
		}),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Response, { children })
	});
}
/** Mount optional catalogue/map code only as the reader approaches it. */
function DeferredSection({ children, className }) {
	const host = (0, import_react.useRef)(null);
	const [visible, setVisible] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		const element = host.current;
		if (!element) return;
		if (!("IntersectionObserver" in window)) {
			setVisible(true);
			return;
		}
		const observer = new IntersectionObserver((entries) => {
			if (entries.some((entry) => entry.isIntersecting)) {
				setVisible(true);
				observer.disconnect();
			}
		}, { rootMargin: "400px" });
		observer.observe(element);
		return () => observer.disconnect();
	}, []);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		ref: host,
		className: visible ? void 0 : className,
		children: visible ? children : null
	});
}
function TrustStory() {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
		"aria-label": "Brands",
		className: "mx-auto mt-5 w-full max-w-[1120px] border-y border-border py-3 text-left sm:mt-6 sm:py-4",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
			className: "pb-3 text-center text-xs font-semibold uppercase tracking-[1.5px] text-muted-foreground",
			children: "Brands trust Snaplogo for packaging sourcing"
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "grid grid-cols-3 items-center gap-x-3 gap-y-3 pb-2 sm:grid-cols-6 sm:gap-x-5",
			children: [
				"Dastaan",
				"Bloom Naturals",
				"Kaapi Co.",
				"Urban Roots",
				"Masala Tales",
				"Pure Sip"
			].map((b) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "min-w-0 text-center text-sm font-bold leading-snug text-foreground sm:text-base",
				children: b
			}, b))
		})] })
	});
}
function chatSnapshot(project) {
	return {
		title: sourcingProjectTitle(project).slice(0, 200),
		transcript: project.turns.slice(-200).map(({ matches: _matches, ...turn }) => turn),
		brief: project.brief ?? [],
		status: project.submitted ? "submitted" : "ongoing",
		contact: project.phone ?? null,
		submission_id: project.submissionId ?? null,
		session_id: currentVisitorSessionId()
	};
}
async function syncSourcingChat(project) {
	if (!project.turns.length) return;
	const key = `snaplogo.chat.write.${project.id}`;
	let token;
	try {
		token = localStorage.getItem(key) ?? crypto.randomUUID();
		localStorage.setItem(key, token);
	} catch {
		return;
	}
	const { error } = await supabase.rpc("save_sourcing_chat", {
		_id: project.id,
		_token: token,
		_snapshot: JSON.parse(JSON.stringify(chatSnapshot(project))),
		_revision: Date.now()
	});
	if (error) throw new Error("Chat sync unavailable");
}
var STYLE_IMAGES = {
	"Shipping box": design_ship_kraft_default,
	"Mailer box": design_mailer_white_default,
	"Product box": design_printed_kraft_default,
	"Die-cut box": design_diecut_open_default,
	"Gift box": design_mailer_white_default,
	"Stand-up pouch": category_stand_up_pouches_default,
	"Flat pouch": category_flat_pouches_default,
	"Flat-bottom pouch": reference_flatbottom_pouch_default,
	"Spout pouch": reference_spout_pouch_default,
	"Sachet / stick pack": category_flat_pouches_default
};
var STEPS$1 = FORM_STEPS.map((step) => step.label);
var DRAFT_KEY = "snaplogo.form.draft";
var draftKey = () => `${DRAFT_KEY}:${location.pathname}`;
function RequirementForm({ family, onFamilyChange: setFamily, reference, referencePhotos, referenceDesigns, onActive, panelOpen = false, onlyFamily }) {
	const navigate = useNavigate$1();
	const formId = (0, import_react.useId)();
	const hydrated = useHydrated();
	const hydratedAtMount = (0, import_react.useRef)(hydrated).current;
	const draft = (0, import_react.useRef)(null);
	const readDraft = () => {
		try {
			draft.current = !referenceDesigns.length ? JSON.parse(localStorage.getItem(draftKey()) ?? "{}") ?? {} : {};
		} catch {
			draft.current = {};
		}
		return draft.current ?? {};
	};
	if (draft.current === null && hydratedAtMount) readDraft();
	const [step, setStep] = (0, import_react.useState)(() => Math.min(2, Math.max(0, draft.current?.step ?? 0)));
	const [values, setValues] = (0, import_react.useState)(() => draft.current?.values ?? {});
	const [brief, setBrief] = (0, import_react.useState)([]);
	const [notes, setNotes] = (0, import_react.useState)(() => draft.current?.notes ?? "");
	const [phone, setPhone] = (0, import_react.useState)(() => draft.current?.phone ?? "");
	const earlySaved = (0, import_react.useRef)("");
	const [photos, setPhotos] = (0, import_react.useState)([]);
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [error, setError] = (0, import_react.useState)("");
	const file = (0, import_react.useRef)(null);
	const id = (0, import_react.useRef)(draft.current?.id ?? crypto.randomUUID());
	const savedId = (0, import_react.useRef)(crypto.randomUUID());
	const heading = (0, import_react.useRef)(null);
	const previousStep = (0, import_react.useRef)(step);
	(0, import_react.useEffect)(() => {
		setValues((previous) => previous["format"] && !FORM_FORMATS[family].includes(previous["format"]) ? Object.fromEntries(Object.entries(previous).filter(([key]) => ![
			"format",
			"wall",
			"closure",
			"material"
		].includes(key))) : previous);
	}, [family]);
	(0, import_react.useEffect)(() => {
		if (!hydrated || draft.current !== null) return;
		const saved = readDraft();
		if (saved.id) id.current = saved.id;
		if (saved.values) setValues(saved.values);
		if (saved.notes) setNotes(saved.notes);
		if (saved.phone) setPhone(saved.phone);
		const restoredStep = Math.min(2, Math.max(0, saved.step ?? 0));
		if (restoredStep) {
			previousStep.current = restoredStep;
			setStep(restoredStep);
		}
	}, [hydrated]);
	(0, import_react.useEffect)(() => {
		if (referenceDesigns.length || draft.current === null) return;
		try {
			localStorage.setItem(draftKey(), JSON.stringify({
				step,
				values,
				phone,
				notes,
				id: id.current
			}));
		} catch {}
	}, [
		referenceDesigns.length,
		step,
		values,
		phone,
		notes
	]);
	(0, import_react.useEffect)(() => {
		trackJourney({
			kind: "form_step",
			step: String(step + 1)
		});
	}, [step]);
	const recordedFields = (0, import_react.useRef)(/* @__PURE__ */ new Set());
	(0, import_react.useEffect)(() => {
		const completed = {
			...Object.fromEntries(Object.entries(values).map(([key, value]) => [key, Boolean(value.trim())])),
			phone: Boolean(phone.trim()),
			notes: Boolean(notes.trim()),
			photos: photos.length + referencePhotos.length > 0
		};
		for (const key of /* @__PURE__ */ new Set([...recordedFields.current, ...Object.keys(completed)])) if (completed[key] || recordedFields.current.has(key)) {
			trackFormField(key, completed[key] ?? false, step);
			recordedFields.current.add(key);
		}
	}, [
		values,
		phone,
		notes,
		photos,
		referencePhotos,
		step
	]);
	(0, import_react.useEffect)(() => {
		if (previousStep.current === step) return;
		previousStep.current = step;
		heading.current?.focus({ preventScroll: true });
		const form = heading.current?.closest("form");
		if (form && form.getBoundingClientRect().top < 64) form.scrollIntoView({
			block: "start",
			behavior: "smooth"
		});
	}, [step]);
	(0, import_react.useEffect)(() => {
		const prefill = applyDesignToForm(family, values, referenceDesigns, step);
		if (!prefill) return;
		setFamily(prefill.family);
		setValues(prefill.values);
		setStep(prefill.step);
		if (prefill.step === 3) setBrief((previous) => {
			const refreshed = formBrief(prefill.family, prefill.values);
			const updatedTopics = /* @__PURE__ */ new Set(["format", ...Object.keys(prefill.values).filter((key) => prefill.values[key] !== values[key])]);
			return [...previous.filter((field) => !updatedTopics.has(field.topic)), ...refreshed.filter((field) => updatedTopics.has(field.topic))];
		});
		setError("");
	}, [referenceDesigns, setFamily]);
	(0, import_react.useEffect)(() => {
		if (!panelOpen || !referenceDesigns.length) return;
		const timer = window.setTimeout(() => {
			const form = heading.current?.closest("form");
			if (!form) return;
			for (const topic of [
				"format",
				"quantity",
				"printing",
				"material",
				"delivery",
				"phone"
			]) {
				const control = form.querySelector(`[id="${formId}-${[
					"format",
					"printing",
					"material"
				].includes(topic) ? "selected" : "form"}-${topic}"]`);
				if (!control) continue;
				if (control instanceof HTMLInputElement ? !control.value.trim() : control.textContent?.trim() === "Not selected") {
					control.focus({ preventScroll: true });
					control.scrollIntoView({ block: "nearest" });
					break;
				}
			}
		}, 320);
		return () => window.clearTimeout(timer);
	}, [
		panelOpen,
		referenceDesigns,
		formId
	]);
	const change = (topic, value) => {
		onActive();
		trackFormField(topic, Boolean(value.trim()), step);
		setValues((v) => ({
			...v,
			[topic]: value
		}));
	};
	const choices = (topic, label, options) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
		className: "min-w-0",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("legend", {
			className: "mb-2 text-sm font-semibold",
			children: label
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "grid grid-cols-2 gap-2 sm:grid-cols-4",
			children: options.map((option) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
				type: "button",
				size: "sm",
				variant: "outline",
				"aria-pressed": values[topic] === option,
				onClick: () => change(topic, option),
				className: `h-auto min-h-12 justify-between gap-2 whitespace-normal rounded-lg px-3 py-2 text-left text-sm normal-case tracking-normal transition-colors ${values[topic] === option ? "border-primary bg-accent text-primary ring-1 ring-primary hover:bg-accent" : "bg-background hover:border-primary/40"}`,
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: option }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: `flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${values[topic] === option ? "border-primary bg-primary text-primary-foreground" : "border-border"}`,
					children: values[topic] === option && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3 w-3" })
				})]
			}, option))
		})]
	});
	const field = (topic, label, placeholder) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-w-0",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
			htmlFor: `${formId}-form-${topic}`,
			className: "mb-1.5 flex flex-wrap items-baseline gap-1.5 text-sm font-semibold",
			children: [label.replace(" (optional)", ""), label.includes("(optional)") && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
				className: "text-xs font-normal text-muted-foreground",
				children: "Optional"
			})]
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
			id: `${formId}-form-${topic}`,
			className: "h-11 rounded-lg bg-card text-base",
			value: values[topic] ?? "",
			maxLength: 240,
			placeholder,
			onChange: (e) => change(topic, e.target.value)
		})]
	});
	const allImages = [...referencePhotos, ...photos].slice(0, 4);
	const hasReference = referenceDesigns.length > 0;
	const detailLabels = {
		format: "Packaging style",
		quantity: "Quantity",
		printing: "Printing",
		material: "Material",
		closure: "Closure",
		delivery: "Delivery city",
		phone: "WhatsApp number"
	};
	const remainingDetails = [
		"format",
		"quantity",
		"printing",
		"material",
		"delivery",
		"phone"
	].filter((key) => !(key === "phone" ? phone : values[key])?.trim());
	const addedDetails = [
		"format",
		"printing",
		"closure"
	].filter((key) => values[key]?.trim());
	(0, import_react.useEffect)(() => {
		if (hasReference) {
			trackFunnel("brief_shown");
			trackFunnel("contact_shown");
		}
	}, [hasReference]);
	const changeDelivery = (value) => {
		change("delivery", value);
		setBrief((b) => {
			const rest = b.filter((f) => f.topic !== "delivery");
			return value.trim() ? [...rest, {
				topic: "delivery",
				value: value.trim(),
				source: "buyer"
			}] : rest;
		});
	};
	const saveEarlyContact = (number) => {
		if (earlySaved.current === number) return;
		earlySaved.current = number;
		syncSourcingChat({
			id: id.current,
			title: "Guided packaging request",
			brief: formBrief(family, values),
			submitted: false,
			phone: number,
			turns: [{
				query: "Guided packaging request (in progress)",
				matches: [],
				images: []
			}]
		}).catch(() => {
			earlySaved.current = "";
		});
	};
	const advance = (skipPhone = false) => {
		if (step === 0 && !values["format"]) {
			trackJourney({
				kind: "form_error",
				step: "1",
				reason: "format_required"
			});
			setError("Choose a packaging style, or pick “Not sure, help me choose”.");
			return;
		}
		if (step === 1 && !skipPhone && phone.trim()) {
			const number = indianMobile(phone);
			if (!number) {
				trackJourney({
					kind: "form_error",
					step: "2",
					reason: "phone_invalid"
				});
				setError("Enter a 10-digit Indian mobile number, e.g. 98765 43210 — or skip for now.");
				return;
			}
			saveEarlyContact(number);
		}
		setError("");
		onActive();
		if (step === 0) trackFunnel("contact_shown");
		if (step === 1) trackFunnel("brief_shown");
		setStep((s) => Math.min(2, s + 1));
	};
	const submit = async (submittedBrief = brief) => {
		if (busy) return;
		const number = indianMobile(phone);
		if (!number) {
			trackJourney({
				kind: "form_error",
				step: String(step + 1),
				reason: "phone_invalid"
			});
			setError("Enter a 10-digit Indian mobile number so we can send your quotes, e.g. 98765 43210.");
			return;
		}
		const details = [notes, reference].filter(Boolean).join("\n\n");
		const payload = formSubmission(submittedBrief, number, details, allImages);
		if (!payload) return;
		setBusy(true);
		setError("");
		trackFunnel("contact_submitted");
		try {
			const { error: insertError } = await supabase.from("requirement_submissions").insert({
				...payload,
				id: savedId.current,
				attribution: {
					...readAttribution(),
					enquiry_id: savedId.current,
					submitted_at: (/* @__PURE__ */ new Date()).toISOString()
				}
			});
			if (insertError) throw new Error("Your request couldn’t be sent. Please try again.");
			trackFunnel("request_saved");
			window.__lovableEvents?.track?.("project.sourcing_request_submitted", { channel: "form" });
			flushVisitorTracking();
			await syncSourcingChat({
				id: id.current,
				title: "Guided packaging request",
				brief: submittedBrief,
				submitted: true,
				submissionId: savedId.current,
				phone: number,
				turns: [{
					query: payload.requirement,
					matches: [],
					images: allImages
				}]
			}).catch(() => {});
			markConversionPending(id.current);
			try {
				localStorage.removeItem(draftKey());
				localStorage.setItem("snaplogo.sourcing.thankyou", JSON.stringify({
					leadId: id.current,
					submissionId: savedId.current,
					phone: number,
					brief: submittedBrief
				}));
			} catch {}
			navigate("/sourcing/thank-you");
		} catch (e) {
			trackJourney({
				kind: "form_error",
				step: String(step + 1),
				reason: "save_failed"
			});
			setError(e instanceof Error ? e.message : "Please try again.");
		} finally {
			setBusy(false);
		}
	};
	const presets = (topic, options) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "mt-2 flex flex-wrap gap-2",
		"aria-label": topic === "quantity" ? "Suggested quantities" : "Example dimensions",
		children: options.map((value) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
			type: "button",
			variant: "outline",
			size: "sm",
			"aria-pressed": values[topic] === value,
			onClick: () => change(topic, value),
			className: `h-11 rounded-full px-3 text-xs normal-case tracking-normal ${values[topic] === value ? "border-primary bg-accent text-primary" : "bg-card text-muted-foreground"}`,
			children: value
		}, value))
	});
	if (hasReference) {
		const prefilled = designFormPrefill(referenceDesigns)?.values ?? {};
		const compactChoice = (topic, label, options, fromCatalogue = false) => {
			const catalogueSelected = fromCatalogue && Boolean(prefilled[topic]) && values[topic] === prefilled[topic];
			return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "min-w-0",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
					className: "mb-1.5 flex min-h-5 flex-wrap items-center justify-between gap-1 text-sm font-medium text-muted-foreground",
					htmlFor: `${formId}-selected-${topic}`,
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: label }), fromCatalogue && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: `flex items-center gap-1 text-xs ${catalogueSelected ? "text-primary" : "text-muted-foreground"}`,
						children: [catalogueSelected && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3 w-3" }), catalogueSelected ? "From catalogue" : "Your choice"]
					})]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Select, {
					value: values[topic] ?? "",
					onValueChange: (value) => change(topic, value),
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectTrigger, {
						id: `${formId}-selected-${topic}`,
						"aria-label": label,
						className: `h-11 min-w-0 text-base [&>span]:truncate ${catalogueSelected ? "border-primary/40 bg-accent text-foreground" : "bg-card"}`,
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectValue, { placeholder: "Not selected" })
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectContent, { children: options.map((option) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SelectItem, {
						value: option,
						children: option
					}, option)) })]
				})]
			});
		};
		return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
			"aria-label": "Packaging requirement form",
			className: "bg-card text-left sm:mt-3 sm:rounded-lg sm:border sm:border-border",
			onSubmit: (event) => {
				event.preventDefault();
				if (!values["format"]) {
					setError("Choose a packaging style, or select Not sure.");
					trackJourney({
						kind: "form_error",
						step: "1",
						reason: "format_required"
					});
					return;
				}
				const currentBrief = formBrief(family, values);
				setBrief(currentBrief);
				submit(currentBrief);
			},
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "sticky top-[60px] z-10 flex items-center gap-3 border-b border-border bg-card px-4 py-3 sm:px-6",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src: referenceDesigns[0]?.image,
						alt: "Selected packaging reference",
						className: "h-14 w-14 shrink-0 rounded-md bg-muted object-contain"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "min-w-0",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							ref: heading,
							tabIndex: -1,
							className: "text-base font-semibold outline-hidden",
							children: "Your packaging request"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-0.5 break-words text-sm text-muted-foreground",
							children: referenceDesigns.map((design) => design.name).join(", ")
						})]
					})]
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
					disabled: busy,
					className: "min-w-0",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
						"aria-label": "Selected specifications",
						className: "grid min-w-0 grid-cols-1 gap-3 border-b border-border px-4 py-3 xs:grid-cols-2 sm:px-6",
						children: [
							[
								"format",
								"Packaging style",
								FORM_FORMATS[family]
							],
							...prefilled["printing"] ? [[
								"printing",
								"Printing",
								[
									"Plain",
									"Logo only",
									"Multicolour",
									"Not sure"
								]
							]] : [],
							...prefilled["closure"] ? [[
								"closure",
								"Closure",
								[
									"Heat seal",
									"Zipper",
									"Spout",
									"Not sure"
								]
							]] : []
						].map(([topic, label, options]) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { children: compactChoice(topic, label, options, true) }, topic))
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						"aria-label": "Details from you",
						className: "min-w-0 space-y-3 px-4 py-3 sm:px-6",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
								className: "text-sm font-semibold",
								children: "A few details from you"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "grid gap-3 sm:grid-cols-2",
								children: [field("quantity", "Initial quantity", "e.g. 2,000 pieces"), field("size", family === "boxes" ? "Box dimensions (optional)" : "Dimensions or fill (optional)", family === "boxes" ? "Length × width × height in inches" : "e.g. 250 g or width × height in cm")]
							}),
							!prefilled["printing"] && compactChoice("printing", "Printing", [
								"Plain",
								"Logo only",
								"Multicolour",
								"Not sure"
							]),
							family !== "boxes" && !prefilled["closure"] && compactChoice("closure", "Closure · Optional", [
								"Heat seal",
								"Zipper",
								"Spout",
								"Not sure"
							]),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "space-y-3 border-t border-border pt-3",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", {
										className: "text-sm font-semibold",
										children: "Quote updates"
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: "grid gap-3 sm:grid-cols-2",
										children: [field("delivery", "Delivery city", "e.g. Pune"), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
												htmlFor: `${formId}-form-phone`,
												className: "mb-1.5 block text-sm font-semibold",
												children: "WhatsApp number"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
												id: `${formId}-form-phone`,
												type: "tel",
												autoComplete: "tel",
												inputMode: "tel",
												className: "h-11 rounded-lg text-base",
												placeholder: "+91 98765 43210",
												maxLength: 25,
												value: phone,
												onChange: (event) => {
													setPhone(event.target.value);
													trackFormField("phone", Boolean(event.target.value.trim()), step);
												},
												required: true
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
												className: "mt-1 text-xs text-muted-foreground",
												children: "Your quotes will be sent on WhatsApp."
											})
										] })]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
										htmlFor: `${formId}-form-notes`,
										className: "mb-1.5 flex items-baseline gap-1.5 text-sm font-semibold",
										children: ["Anything else?", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "text-xs font-normal text-muted-foreground",
											children: "Optional"
										})]
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
										id: `${formId}-form-notes`,
										value: notes,
										onChange: (event) => setNotes(event.target.value),
										maxLength: 1500,
										rows: 2,
										className: "block w-full resize-y rounded-lg border border-input bg-card px-3 py-2 text-base outline-hidden focus-visible:ring-2 focus-visible:ring-ring",
										placeholder: "Any other requirements"
									})] })
								]
							})
						]
					})]
				}),
				error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					role: "alert",
					className: "px-4 pb-4 text-sm text-destructive",
					children: error
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "sticky bottom-0 z-10 flex flex-col-reverse items-center justify-between gap-2 border-t border-border bg-card px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:flex-row sm:gap-3 sm:px-6",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
						className: "text-xs text-muted-foreground",
						children: "Free request · No commission"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						type: "submit",
						disabled: busy,
						className: "h-12 w-full rounded-full px-5 sm:w-auto",
						children: busy ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: ["Get Free Quotes", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})] })
					})]
				})
			]
		});
	}
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
		"aria-label": "Packaging requirement form",
		onChange: (e) => {
			const target = e.target;
			if (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement) {
				const fieldName = target.id.replace(`${formId}-form-`, "");
				trackFormField(fieldName, Boolean(target.value.trim()), step);
			}
		},
		onSubmit: (e) => {
			e.preventDefault();
			if (step === 2) {
				const current = formBrief(family, values);
				setBrief(current);
				submit(current);
			} else advance();
		},
		className: "mt-3 scroll-mt-20 overflow-hidden rounded-2xl border border-border bg-card text-left shadow-lg shadow-primary/5",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "border-b border-border px-4 pb-4 pt-4 sm:px-7 sm:pb-5 sm:pt-5",
				children: [
					hasReference && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "mb-4 border-b border-border pb-4",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-base font-semibold text-primary",
								children: remainingDetails.length ? `Just ${remainingDetails.length} details left` : "Your details are ready"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-1 text-sm text-muted-foreground",
								children: remainingDetails.length ? remainingDetails.map((key) => detailLabels[key]).join(" · ") : "Review your brief below."
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mt-2 text-xs text-muted-foreground",
								children: "Dimensions and extra specifications are optional."
							})
						]
					}),
					!hasReference && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
						"aria-label": "Request progress",
						className: "mb-4 grid grid-cols-3 gap-3 sm:mb-5 sm:gap-4",
						children: STEPS$1.map((label, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", {
							"aria-current": step === i ? "step" : void 0,
							className: `min-w-0 border-t-2 pt-2 ${i <= step ? "border-primary" : "border-border"}`,
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: `flex items-center gap-1.5 text-xs font-semibold sm:text-sm ${step === i ? "text-primary" : i < step ? "text-foreground" : "text-muted-foreground"}`,
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "shrink-0",
									children: i < step ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3.5 w-3.5" }) : `${i + 1}.`
								}), label]
							})
						}, label))
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "flex items-center justify-between gap-2",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							ref: heading,
							tabIndex: -1,
							className: "text-xl font-semibold outline-hidden sm:text-2xl",
							children: [
								onlyFamily === "boxes" ? "Choose your box style" : "Choose your packaging",
								"Your WhatsApp number",
								"A few details & get quotes"
							][step]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "shrink-0 text-xs text-muted-foreground",
							children: [step + 1, " / 3"]
						})]
					}),
					step > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
						className: "mt-1.5 text-sm text-muted-foreground",
						children: [family === "boxes" ? "Boxes" : "Pouches & sachets", values["format"] ? ` · ${values["format"]}` : ""]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
				disabled: busy,
				className: "space-y-5 px-4 py-4 sm:px-7 sm:py-6",
				children: [
					hasReference && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "border-b border-border pb-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "flex items-center gap-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: referenceDesigns[0]?.image,
								alt: "Selected packaging reference",
								className: "h-12 w-12 shrink-0 rounded-md object-cover"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "min-w-0",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "break-words text-sm font-semibold",
									children: referenceDesigns.map((d) => d.name).join(", ")
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-1 text-xs font-medium text-primary",
									children: "Reference selected"
								})]
							})]
						}), addedDetails.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
							className: "mt-3 grid gap-2 sm:grid-cols-2",
							children: addedDetails.map((key) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "flex items-start gap-2 text-sm",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "mt-0.5 h-4 w-4 shrink-0 text-primary" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("dt", {
									className: "text-xs text-muted-foreground",
									children: [detailLabels[key], " · Already added"]
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
									className: "font-medium",
									children: values[key]
								})] })]
							}, key))
						})]
					}),
					step === 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [!onlyFamily && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("legend", {
						className: "mb-2 text-sm font-semibold",
						children: "Packaging type"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "grid grid-cols-2 gap-3",
						children: ["boxes", "pouches"].map((f) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							type: "button",
							variant: "outline",
							"aria-pressed": family === f,
							className: `relative h-auto flex-col gap-0 overflow-hidden rounded-lg p-0 text-sm normal-case tracking-normal transition-all motion-safe:hover:-translate-y-0.5 hover:shadow-sm ${family === f ? "border-primary bg-accent ring-1 ring-primary hover:bg-accent" : "bg-background"}`,
							onClick: () => {
								if (f !== family) {
									setFamily(f);
									setValues({});
								}
								onActive();
							},
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
								src: f === "boxes" ? "/assets/design-ship-kraft-BWANQ0LI.webp" : "/assets/category-stand-up-pouches-7j_j9prC.webp",
								alt: "",
								className: "h-12 w-full object-contain p-1 mix-blend-multiply sm:h-20"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "flex min-h-10 w-full items-center justify-between gap-1 px-2 py-2 text-[13px] sm:px-3 sm:text-sm",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "min-w-0 whitespace-normal text-left",
									children: f === "boxes" ? "Boxes" : "Pouches & sachets"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: `flex h-4 w-4 shrink-0 items-center justify-center rounded-full border ${family === f ? "border-primary bg-primary text-primary-foreground" : "border-border"}`,
									children: family === f && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3 w-3" })
								})]
							})]
						}, f))
					})] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("legend", {
						className: "mb-2 text-sm font-semibold",
						children: "Packaging style"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "grid grid-cols-3 gap-2 sm:gap-3",
						children: FORM_FORMATS[family].map((option) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							type: "button",
							variant: "outline",
							"aria-pressed": values["format"] === option,
							onClick: () => change("format", option),
							className: `relative h-auto min-w-0 flex-col gap-1 whitespace-normal rounded-lg px-1.5 py-2 text-xs normal-case tracking-normal transition-all motion-safe:hover:-translate-y-0.5 hover:shadow-sm sm:px-3 sm:text-sm ${values["format"] === option ? "border-primary bg-accent text-primary ring-1 ring-primary hover:bg-accent" : "bg-background hover:border-primary/40"}`,
							children: [
								STYLE_IMAGES[option] ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									src: STYLE_IMAGES[option],
									alt: "",
									className: "h-11 w-full object-contain mix-blend-multiply sm:h-16"
								}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
									className: "flex h-11 items-center sm:h-16",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleQuestionMark, { className: "h-7 w-7 text-muted-foreground" })
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "flex min-h-8 items-center justify-center text-center leading-4",
									children: option
								}),
								values["format"] === option && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "absolute right-1.5 top-1.5 flex h-4 w-4 items-center justify-center rounded-full bg-primary text-primary-foreground",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3 w-3" })
								})
							]
						}, option))
					})] })] }),
					step === 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "space-y-3",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "text-sm leading-6 text-muted-foreground",
								children: "Share your number so our team can help you find the right packaging manufacturer."
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
									htmlFor: `${formId}-form-phone`,
									className: "mb-1.5 block text-sm font-semibold",
									children: "WhatsApp number"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "flex h-12 items-center overflow-hidden rounded-lg border border-input bg-card focus-within:ring-2 focus-within:ring-ring",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "border-r border-border px-3 text-base text-muted-foreground",
										children: "+91"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										id: `${formId}-form-phone`,
										className: "h-12 rounded-none border-0 bg-transparent text-base focus-visible:ring-0 focus-visible:ring-offset-0",
										type: "tel",
										autoComplete: "tel-national",
										inputMode: "numeric",
										maxLength: 16,
										value: phone,
										onChange: (e) => {
											setPhone(e.target.value);
											setError("");
										},
										placeholder: "98765 43210",
										autoFocus: true
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-2 text-xs leading-5 text-muted-foreground",
									children: "We only use it to share manufacturer options and your quotation. No spam."
								})
							] }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
								type: "button",
								variant: "ghost",
								className: "h-11 w-full rounded-full text-sm normal-case tracking-normal text-muted-foreground",
								onClick: () => advance(true),
								children: "Skip for now"
							})
						]
					}),
					step === 2 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "grid gap-5 sm:grid-cols-2 sm:gap-6",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [field("quantity", "Initial quantity (optional)", "e.g. 2,000 pieces"), presets("quantity", [
								"500 pieces",
								"1,000 pieces",
								"5,000 pieces"
							])] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
								field("size", family === "boxes" ? "Box dimensions (optional)" : "Dimensions or fill (optional)", family === "boxes" ? "Length × width × height, e.g. 8 × 6 × 4 in" : "e.g. 250 g or width × height in cm"),
								presets("size", SIZE_SUGGESTIONS[family]),
								values["size"] === "Not sure about dimensions" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-2 text-xs text-muted-foreground",
									children: "No problem — our team will help you work out the size."
								})
							] })]
						}),
						choices("printing", "Printing", [
							"Plain",
							"Logo only",
							"Multicolour",
							"Not sure"
						]),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
							className: "group border-t border-border pt-3",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("summary", {
								className: "flex min-h-11 cursor-pointer items-center justify-between text-sm font-semibold",
								children: ["More specifications ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-xs font-normal text-primary group-open:hidden",
									children: "Optional +"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "space-y-4 pt-3",
								children: [
									choices("material", "Material preference", family === "boxes" ? [
										"Kraft",
										"White-top",
										"Not sure"
									] : [
										"Mono-material",
										"Multilayer",
										"Paper-based",
										"Not sure"
									]),
									family === "boxes" ? choices("wall", "Corrugated wall", [
										"3-ply",
										"5-ply",
										"7-ply",
										"Not sure"
									]) : choices("closure", "Closure", [
										"Heat seal",
										"Zipper",
										"Spout",
										"Not sure"
									]),
									choices("finishing", "Finishing preference", [
										"Matte",
										"Gloss",
										"No preference"
									])
								]
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
							ref: file,
							type: "file",
							accept: "image/*",
							multiple: true,
							hidden: true,
							onChange: async (e) => {
								const files = Array.from(e.target.files ?? []);
								setBusy(true);
								setError("");
								try {
									const added = await Promise.all(files.slice(0, 4 - allImages.length).map((f) => imageFileToDataUrl(f)));
									setPhotos((p) => [...p, ...added]);
								} catch (e) {
									setError(e instanceof Error ? e.message : "Couldn’t add that photo.");
								} finally {
									setBusy(false);
									if (file.current) file.current.value = "";
								}
							}
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							type: "button",
							variant: "outline",
							className: "h-auto min-h-11 w-full justify-start gap-3 whitespace-normal rounded-lg border-dashed py-2 text-left bg-accent/30 px-4 text-sm hover:bg-accent/60",
							disabled: allImages.length >= 4,
							onClick: () => file.current?.click(),
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [allImages.length ? "Add another photo" : "Add design / photos", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "ml-1 text-xs font-normal text-muted-foreground",
								children: "Optional"
							})] })]
						}),
						allImages.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "flex flex-wrap gap-2",
							children: allImages.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "relative",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
									src,
									alt: `Design reference ${i + 1}`,
									className: "h-14 w-14 rounded-lg border border-border object-cover"
								}), i >= referencePhotos.length && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									type: "button",
									variant: "outline",
									size: "icon",
									"aria-label": `Remove photo ${i + 1}`,
									className: "absolute -right-2 -top-2 h-6 w-6 rounded-full",
									onClick: () => setPhotos((p) => p.filter((_, j) => j !== i - referencePhotos.length)),
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-3 w-3" })
								})]
							}, i))
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "grid gap-5 border-t border-border pt-4 sm:grid-cols-2 sm:gap-6",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
								htmlFor: `${formId}-form-delivery`,
								className: "mb-1.5 flex items-baseline gap-1.5 text-sm font-semibold",
								children: ["Delivery city", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "text-xs font-normal text-muted-foreground",
									children: "Optional"
								})]
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								id: `${formId}-form-delivery`,
								className: "h-11 rounded-lg bg-card text-base",
								value: values["delivery"] ?? "",
								maxLength: 240,
								placeholder: "e.g. Pune, 411001",
								onChange: (e) => changeDelivery(e.target.value)
							})] }), indianMobile(phone) && earlySaved.current ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mb-1.5 text-sm font-semibold",
								children: "WhatsApp number"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
								className: "flex h-11 items-center justify-between rounded-lg border border-border bg-muted/40 px-3 text-base",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: indianMobile(phone) }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
									type: "button",
									className: "text-sm text-primary underline-offset-2 hover:underline",
									onClick: () => setStep(1),
									children: "Change"
								})]
							})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
									htmlFor: `${formId}-form-phone`,
									className: "mb-1.5 block text-sm font-semibold",
									children: "WhatsApp number"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
									id: `${formId}-form-phone`,
									className: "h-11 rounded-lg bg-card text-base",
									type: "tel",
									autoComplete: "tel",
									inputMode: "tel",
									maxLength: 16,
									value: phone,
									onChange: (e) => {
										setPhone(e.target.value);
										setError("");
									},
									placeholder: "98765 43210"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
									className: "mt-1 text-xs text-muted-foreground",
									children: "Needed to send your quotation."
								})
							] })]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
							htmlFor: `${formId}-form-notes`,
							className: "mb-1.5 flex items-baseline gap-1.5 text-sm font-semibold",
							children: ["Anything else?", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "text-xs font-normal text-muted-foreground",
								children: "Optional"
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
							id: `${formId}-form-notes`,
							value: notes,
							maxLength: 1500,
							onChange: (e) => setNotes(e.target.value),
							placeholder: "e.g. Coffee, 250 g; matte finish",
							rows: 2,
							className: "block min-h-20 w-full resize-y rounded-lg border border-input bg-card px-3 py-2 text-base outline-hidden focus-visible:ring-2 focus-visible:ring-ring"
						})] })
					] })
				]
			}),
			error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "px-4 pb-4 text-sm text-destructive sm:px-6",
				children: error
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center justify-between gap-3 border-t border-border bg-muted/30 px-4 py-4 sm:px-7",
				children: [step > 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					type: "button",
					variant: "ghost",
					disabled: busy,
					className: "h-12 rounded-full px-3",
					onClick: () => {
						setStep((s) => s - 1);
						setError("");
					},
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "Back"]
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { "aria-hidden": "true" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					type: "submit",
					disabled: busy,
					className: "h-12 min-w-44 rounded-full px-5 text-sm font-semibold sm:min-w-52",
					children: [busy ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : step === 2 ? "Get Free Quotes" : "Continue", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
				})]
			})
		]
	});
}
var BOX_TYPES = [
	{
		id: "corrugated",
		use: "Shipping",
		label: "Corrugated shipping box",
		description: "Strong outer boxes for shipping and storage"
	},
	{
		id: "mailer",
		use: "D2C unboxing",
		label: "Mailer box",
		description: "Self-locking e-commerce boxes for unboxing"
	},
	{
		id: "product",
		use: "Retail shelf",
		label: "Product Box",
		description: "Printed retail cartons for shelves"
	},
	{
		id: "rigid",
		use: "Luxury & gifting",
		label: "Rigid box",
		description: "Premium boxes with a luxury feel, incl. magnetic closure"
	},
	{
		id: "display",
		use: "Counter retail",
		label: "Display / counter box",
		description: "Retail counter and shelf-ready displays"
	},
	{
		id: "gift",
		use: "Hampers",
		label: "Gift box",
		description: "Hampers and gifting with inserts"
	},
	{
		id: "unsure",
		label: "Others",
		description: "We’ll suggest the right box"
	}
];
var MATERIALS = {
	corrugated: ["Corrugated board", "Kraft / recycled board"],
	mailer: ["Corrugated board", "Kraft / recycled board"],
	product: ["Duplex / folding carton board", "Kraft / recycled board"],
	rigid: ["Rigid board"],
	display: ["Corrugated board", "Duplex / folding carton board"],
	gift: ["Rigid board", "Duplex / folding carton board"],
	unsure: [
		"Kraft / recycled board",
		"Duplex / folding carton board",
		"Rigid board",
		"Corrugated board"
	]
};
var ALL_MATERIALS = [
	"Kraft / recycled board",
	"Duplex / folding carton board",
	"Rigid board",
	"Corrugated board"
];
var relevant = (types, map, order) => {
	const picked = new Set((types.length ? types : ["unsure"]).flatMap((t) => map[t]));
	return order.filter((o) => picked.has(o));
};
var materialOptions = (types) => [
	...relevant(types, MATERIALS, ALL_MATERIALS),
	"Not sure — recommend for me",
	"Other"
];
var needsWall = (types) => types.some((t) => t === "corrugated" || t === "mailer" || t === "display");
var emptyEnquiry = () => ({
	boxTypes: [],
	products: [],
	productOther: "",
	quantityExact: "",
	length: "",
	width: "",
	height: "",
	sizeUnknown: false,
	unit: "in",
	material: "",
	materialOther: "",
	wall: "",
	message: "",
	pincode: "",
	brand: "",
	phone: ""
});
/** Normalise unsent drafts only; historical saved briefs remain unchanged. */
function singleChoiceEnquiry(e) {
	const known = e.boxTypes.filter((t) => BOX_TYPES.some((b) => b.id === t));
	return pruneForTypes({
		...e,
		boxTypes: known.slice(0, 1),
		products: [],
		productOther: "",
		length: "",
		width: "",
		height: "",
		sizeInput: "",
		sizeUnknown: false
	});
}
/** Drops material choices that no longer apply after box types change. */
function pruneForTypes(e) {
	const materials = materialOptions(e.boxTypes);
	return {
		...e,
		material: materials.includes(e.material) ? e.material : "",
		wall: needsWall(e.boxTypes) ? e.wall : ""
	};
}
var validPincode = (pin) => /^[1-9]\d{5}$/.test(pin.trim());
var dim = (v) => /^\d{1,4}(\.\d{1,2})?$/.test(v.trim()) && Number(v) > 0;
var qty = (v) => /^\d{1,7}$/.test(v.replace(/[,\s]/g, ""));
/** The first problem on a step, tagged with the field the message belongs to. */
function stepFieldError(e, step) {
	if (step === 0 && e.boxTypes.length !== 1) return {
		field: "boxTypes",
		message: "Choose one box type, or pick “Others”."
	};
	if (step === 1 && !qty(e.quantityExact)) return {
		field: "quantityExact",
		message: "Enter the number of boxes you need, e.g. 12000."
	};
	if (step === 2) {
		if (!indianMobile(e.phone)) return {
			field: "phone",
			message: "Enter a 10-digit Indian WhatsApp number, e.g. 98765 43210."
		};
		if (e.pincode.trim() && !validPincode(e.pincode)) return {
			field: "pincode",
			message: "Enter a 6-digit Indian PIN code, e.g. 400001."
		};
	}
	return null;
}
var label = (id) => BOX_TYPES.find((b) => b.id === id)?.label ?? id;
function enquirySummary(e) {
	const products = e.products.map((p) => p === "Other" && e.productOther.trim() ? `Other: ${e.productOther.trim()}` : p);
	const material = e.material === "Other" && e.materialOther.trim() ? `Other: ${e.materialOther.trim()}` : e.material;
	return [
		["Box type", e.boxTypes.map(label).join(", ")],
		["Product inside", products.join(", ")],
		["Quantity", e.quantityExact.trim()],
		["Material", material],
		["Corrugated wall", e.wall],
		["Delivery PIN code", e.pincode.trim()],
		["Message / Project Details", e.message.trim()]
	].filter(([, v]) => v);
}
function enquiryBrief(e) {
	const s = Object.fromEntries(enquirySummary(e));
	return [
		["format", s["Box type"] && `Boxes — ${s["Box type"]}`],
		["product", s["Product inside"]],
		["quantity", s["Quantity"]],
		["material", s["Material"]],
		["wall", s["Corrugated wall"]],
		["delivery", s["Delivery PIN code"] && `PIN ${s["Delivery PIN code"]}`]
	].filter((m) => Boolean(m[1])).map(([topic, value]) => ({
		topic,
		value,
		source: "buyer"
	}));
}
function enquiryDetails(e, variant, designPhotos = 0) {
	return {
		form_variant: variant,
		box_types: e.boxTypes,
		products: e.products,
		product_other: e.productOther.trim() || null,
		quantity_exact: e.quantityExact.trim() || null,
		design_photos: designPhotos > 0 ? designPhotos : null,
		dimensions_cm: !e.sizeUnknown && [
			e.length,
			e.width,
			e.height
		].every(dim) ? [
			e.length,
			e.width,
			e.height
		].map((v) => e.unit === "cm" ? Number(v) : Math.round(Number(v) * 2.54 * 10) / 10) : null,
		dimensions_unit_entered: e.unit === "cm" ? "cm" : "in",
		size_unknown: e.sizeUnknown,
		material: e.material || null,
		wall: e.wall || null,
		message: e.message.trim().slice(0, 500) || null,
		pincode: e.pincode.trim() || null,
		brand: e.brand.trim().slice(0, 120) || null
	};
}
function enquiryText(e, designPhotos = 0) {
	return [
		"Premium box enquiry (new form)",
		...enquirySummary(e).map(([k, v]) => `${k}: ${v}`),
		designPhotos > 0 && `Design reference: ${designPhotos} photo${designPhotos > 1 ? "s" : ""} attached`,
		e.brand.trim() && `Brand: ${e.brand.trim()}`
	].filter(Boolean).join("\n");
}
/** New form for everyone; only an explicit ?form=classic shows the old form, and it does not stick. */
function formVariant(search, storage, _random = Math.random) {
	const v = new URLSearchParams(search).get("form") === "classic" ? "classic" : "v2";
	try {
		storage?.setItem("snaplogo.form.variant", "v2");
	} catch {}
	return v;
}
var STEPS = ["Box type", "Details & contact"];
var STEP_ICONS = [Box, Pencil];
var KEY = "snaplogo.form.v2.draft";
function PremiumBoxForm({ onActive }) {
	const navigate = useNavigate$1();
	const hydrated = useHydrated();
	const hydratedAtMount = (0, import_react.useRef)(hydrated).current;
	const saved = (0, import_react.useRef)(null);
	const readDraft = () => {
		try {
			saved.current = JSON.parse(localStorage.getItem(KEY) ?? "{}") ?? {};
		} catch {
			saved.current = {};
		}
		return saved.current ?? {};
	};
	if (saved.current === null && hydratedAtMount) readDraft();
	const [step, setStep] = (0, import_react.useState)(() => Math.min(1, Math.max(0, saved.current?.step ?? 0)));
	const [e, setE] = (0, import_react.useState)(() => singleChoiceEnquiry({
		...emptyEnquiry(),
		...saved.current?.e
	}));
	const [error, setError] = (0, import_react.useState)(null);
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [photos, setPhotos] = (0, import_react.useState)([]);
	const [adding, setAdding] = (0, import_react.useState)(false);
	const file = (0, import_react.useRef)(null);
	const id = (0, import_react.useRef)(saved.current?.id ?? crypto.randomUUID());
	const savedId = (0, import_react.useRef)(crypto.randomUUID());
	const earlySaved = (0, import_react.useRef)("");
	const heading = (0, import_react.useRef)(null);
	const first = (0, import_react.useRef)(true);
	(0, import_react.useEffect)(() => {
		if (!hydrated || saved.current !== null) return;
		const draft = readDraft();
		if (draft.id) id.current = draft.id;
		if (draft.e) setE(singleChoiceEnquiry({
			...emptyEnquiry(),
			...draft.e
		}));
		const restoredStep = Math.min(1, Math.max(0, draft.step ?? 0));
		if (restoredStep) {
			first.current = true;
			setStep(restoredStep);
		}
	}, [hydrated]);
	(0, import_react.useEffect)(() => {
		if (saved.current === null) return;
		try {
			localStorage.setItem(KEY, JSON.stringify({
				step,
				e,
				id: id.current
			}));
		} catch {}
	}, [step, e]);
	(0, import_react.useEffect)(() => {
		trackJourney({
			kind: "form_step",
			step: String(step + 1),
			category: "form-v2-2step"
		});
		if (step === 1) trackFunnel("contact_shown");
		if (first.current) {
			first.current = false;
			return;
		}
		heading.current?.focus({ preventScroll: true });
		const form = heading.current?.closest("form");
		if (form && form.getBoundingClientRect().top < 64) form.scrollIntoView({
			block: "start",
			behavior: "smooth"
		});
	}, [step]);
	const set = (key, value) => {
		onActive();
		setError(null);
		setE((prev) => key === "boxTypes" ? pruneForTypes({
			...prev,
			[key]: value
		}) : {
			...prev,
			[key]: value
		});
	};
	const chooseBox = (type) => set("boxTypes", [type]);
	const addPhotos = async (files) => {
		if (!files.length || photos.length >= 3) return;
		setAdding(true);
		setError(null);
		try {
			const added = await Promise.all(files.slice(0, 3 - photos.length).map((f) => imageFileToDataUrl(f)));
			setPhotos((p) => [...p, ...added].slice(0, 3));
		} catch (err) {
			setError({ message: err instanceof Error ? err.message : "Couldn’t add that photo." });
		} finally {
			setAdding(false);
			if (file.current) file.current.value = "";
		}
	};
	const saveEarlyContact = () => {
		const number = indianMobile(e.phone);
		if (!number || earlySaved.current === number) return;
		earlySaved.current = number;
		syncSourcingChat({
			id: id.current,
			title: "Premium box enquiry",
			brief: enquiryBrief(e),
			submitted: false,
			phone: number,
			turns: [{
				query: "Premium box enquiry (in progress)",
				matches: [],
				images: []
			}]
		}).catch(() => {
			earlySaved.current = "";
		});
	};
	(0, import_react.useEffect)(() => {
		if (indianMobile(e.phone)) saveEarlyContact();
	}, [e.phone]);
	const next = () => {
		const problem = stepFieldError(e, step);
		if (problem) {
			setError(problem);
			trackJourney({
				kind: "form_error",
				step: String(step + 1),
				reason: step === 0 ? "format_required" : "details_invalid"
			});
			return;
		}
		if (step === 0) {
			trackFormField("format", true, 0);
			trackFunnel("brief_shown");
		}
		setStep((s) => s + 1);
	};
	const submit = async () => {
		if (busy) return;
		trackFormField("quantity", Boolean(e.quantityExact), 1);
		trackFormField("message", Boolean(e.message.trim()), 1);
		trackFormField("photos", photos.length > 0, 1);
		const detailsProblem = stepFieldError(e, 1);
		if (detailsProblem) {
			setStep(1);
			setError(detailsProblem);
			trackJourney({
				kind: "form_error",
				step: "2",
				reason: "details_invalid"
			});
			return;
		}
		const contactProblem = stepFieldError(e, 2);
		if (contactProblem) {
			setError(contactProblem);
			trackJourney({
				kind: "form_error",
				step: "2",
				reason: "phone_invalid"
			});
			return;
		}
		const number = indianMobile(e.phone);
		if (!number) return;
		trackFormField("phone", true, 1);
		trackFormField("delivery", Boolean(e.pincode.trim()), 1);
		const brief = enquiryBrief(e);
		const payload = formSubmission(brief, number, enquiryText(e, photos.length), photos);
		if (!payload) return;
		setBusy(true);
		setError(null);
		trackFunnel("contact_submitted");
		try {
			const { error: insertError } = await supabase.from("requirement_submissions").insert({
				...payload,
				id: savedId.current,
				details: enquiryDetails(e, "v2", photos.length),
				attribution: {
					...readAttribution(),
					enquiry_id: savedId.current,
					submitted_at: (/* @__PURE__ */ new Date()).toISOString(),
					form_variant: "v2"
				}
			});
			if (insertError) throw new Error("Your enquiry couldn’t be sent. Please try again.");
			trackFunnel("request_saved");
			window.__lovableEvents?.track?.("project.sourcing_request_submitted", { channel: "form" });
			flushVisitorTracking();
			await syncSourcingChat({
				id: id.current,
				title: "Premium box enquiry",
				brief,
				submitted: true,
				submissionId: savedId.current,
				phone: number,
				turns: [{
					query: payload.requirement,
					matches: [],
					images: photos
				}]
			}).catch(() => {});
			markConversionPending(id.current);
			try {
				localStorage.removeItem(KEY);
				localStorage.setItem("snaplogo.sourcing.thankyou", JSON.stringify({
					leadId: id.current,
					submissionId: savedId.current,
					phone: number,
					brief
				}));
			} catch {}
			navigate("/sourcing/thank-you");
		} catch (err) {
			trackJourney({
				kind: "form_error",
				step: "2",
				reason: "save_failed"
			});
			setError({ message: err instanceof Error ? err.message : "Please try again." });
		} finally {
			setBusy(false);
		}
	};
	(0, import_react.useEffect)(() => {
		if (!error?.field) return;
		const input = document.getElementById(`v2-${error.field}`);
		input?.focus({ preventScroll: true });
		input?.scrollIntoView({
			block: "nearest",
			behavior: "smooth"
		});
	}, [error]);
	const fieldError = (field) => error?.field === field ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
		role: "alert",
		className: "mt-1 text-xs font-medium text-destructive",
		children: error.message
	}) : null;
	const group = (title, children, hint, required) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
		className: "min-w-0 space-y-1.5",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("legend", {
			className: `mb-1.5 flex flex-wrap items-baseline gap-1.5 ${required ? "text-sm font-semibold" : "text-[13px] font-medium text-muted-foreground"}`,
			children: [
				title,
				required && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					"aria-hidden": "true",
					className: "text-primary",
					children: "*"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "sr-only",
					children: "required"
				})] }),
				hint && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "text-xs font-normal text-muted-foreground",
					children: hint
				})
			]
		}), children]
	});
	const text = (key, labelText, props = {}, optional) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "min-w-0",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
				htmlFor: `v2-${key}`,
				className: `mb-1.5 block ${optional ? "text-[13px] font-medium text-muted-foreground" : "text-sm font-semibold"}`,
				children: labelText
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
				id: `v2-${key}`,
				className: `h-11 rounded-lg bg-card text-base ${optional ? "border-border/60" : ""} ${error?.field === String(key) ? "border-destructive" : ""}`,
				value: String(e[key] ?? ""),
				onChange: (ev) => set(key, ev.target.value),
				...props
			}),
			fieldError(String(key))
		]
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
		"aria-label": "Box enquiry form",
		noValidate: true,
		onSubmit: (ev) => {
			ev.preventDefault();
			if (step === 1) submit();
			else next();
		},
		className: "enquiry-form mt-2 sm:mt-3 scroll-mt-20 overflow-hidden rounded-2xl border border-border/70 bg-card text-left sm:rounded-[24px]",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "border-b border-border px-4 pb-2.5 pt-3 sm:px-6 sm:pb-3 sm:pt-4",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
						"aria-label": "Enquiry progress",
						className: "-mx-4 -mt-3 mb-2.5 grid grid-cols-2 border-b border-border bg-muted/40 sm:mx-0 sm:mt-0 sm:mb-2.5 sm:grid-cols-2 sm:gap-2 sm:border-0 sm:bg-transparent",
						children: STEPS.map((l, i) => {
							const Icon = STEP_ICONS[i];
							return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("li", {
								"aria-current": step === i ? "step" : void 0,
								className: `min-w-0 border-b-2 px-1 py-2.5 sm:border-b-0 sm:border-t-2 sm:px-0 sm:py-0 sm:pt-1.5 ${step === i ? "border-primary bg-card sm:bg-transparent" : "border-transparent sm:border-border"}`,
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: `flex min-w-0 items-center justify-center gap-1.5 text-[11px] font-semibold sm:justify-start sm:text-xs ${step === i ? "text-primary" : i < step ? "text-foreground" : "text-muted-foreground"}`,
									children: [
										Icon && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Icon, { className: "h-4 w-4 shrink-0 sm:hidden" }),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "hidden sm:inline-flex",
											children: i < step ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-3.5 w-3.5 shrink-0" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", { children: [i + 1, "."] })
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "truncate",
											children: l
										})
									]
								})
							}, l);
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid grid-cols-[auto_minmax(0,1fr)] items-center gap-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							"aria-hidden": "true",
							className: "h-7 w-1 rounded-full bg-primary"
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
							ref: heading,
							tabIndex: -1,
							className: "min-w-0 text-base font-semibold leading-tight outline-hidden sm:text-2xl",
							children: ["What kind of packaging are you looking for?", "Tell us about your project"][step]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "mt-1 pl-4 text-[13px] leading-5 text-muted-foreground sm:text-sm",
						children: ["Choose the closest option. Not sure? We’ll help you figure it out.", "Approximate details are absolutely fine. Our team can help you finalise the specifications."][step]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("fieldset", {
				disabled: busy,
				className: `min-w-0 px-4 sm:px-6 ${step === 1 ? "space-y-2.5 py-3" : step === 0 ? "space-y-3 py-3 sm:space-y-4 sm:py-5" : "space-y-4 py-4 sm:py-5"}`,
				children: [step === 0 && group("Box type", /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "grid grid-cols-2 gap-2 sm:grid-cols-4",
						children: BOX_TYPES.map((b) => {
							const on = e.boxTypes.includes(b.id);
							const desktopOnly = ["display"].includes(b.id);
							return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								type: "button",
								variant: "ghost",
								"aria-pressed": on,
								onClick: () => chooseBox(b.id),
								className: `relative h-auto min-w-0 flex-col items-center justify-start gap-1 whitespace-normal rounded-xl border p-1.5 text-center shadow-xs transition-colors sm:p-2 sm:pb-2.5 ${desktopOnly ? "hidden sm:flex" : "flex"} ${on ? "border-primary bg-accent/60 text-foreground ring-1 ring-primary hover:bg-accent" : "border-border bg-card hover:border-primary/50 active:border-primary"}`,
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										"aria-hidden": "true",
										className: `absolute right-1.5 top-1.5 z-10 flex h-4 w-4 items-center justify-center rounded-full border-2 bg-card ${on ? "border-primary" : "border-muted-foreground/40"}`,
										children: on && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-2 w-2 rounded-full bg-primary" })
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "flex h-20 w-full items-center justify-center overflow-hidden rounded-lg photo-frame isolate sm:h-28",
										children: BOX_STYLE_IMAGES[b.id] ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
											src: BOX_STYLE_IMAGES[b.id]?.src,
											srcSet: BOX_STYLE_IMAGES[b.id]?.srcSet,
											sizes: "(max-width: 639px) 120px, 260px",
											alt: "",
											loading: desktopOnly ? "lazy" : "eager",
											decoding: "async",
											width: 160,
											height: 160,
											className: `h-full w-full object-contain mix-blend-multiply ${b.id === "corrugated" ? "translate-y-1 scale-[1.35]" : ""}`
										}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleQuestionMark, { className: "h-8 w-8 text-muted-foreground sm:h-10 sm:w-10" })
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: `text-xs font-semibold leading-4 ${on ? "text-primary" : ""}`,
										children: b.label
									}),
									b.use && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "-mt-0.5 hidden text-[10px] leading-3 text-muted-foreground sm:block",
										children: b.use
									})
								]
							}, b.id);
						})
					}),
					fieldError("boxTypes"),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-xs leading-4 text-muted-foreground",
						children: "Don’t know the exact box type? That’s okay. We’ll help you find the right packaging."
					})
				] }), void 0, true), step === 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid min-w-0 gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] sm:gap-x-5 sm:gap-y-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "order-1 min-w-0 sm:col-start-1 sm:row-start-1",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								ref: file,
								type: "file",
								accept: "image/*",
								multiple: true,
								hidden: true,
								onChange: (ev) => void addPhotos(Array.from(ev.target.files ?? []))
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: `grid h-full min-w-0 items-center gap-2 rounded-lg border border-dashed border-primary/60 bg-accent/50 p-2 sm:flex sm:flex-col sm:p-3 ${photos.length ? "grid-cols-[minmax(0,1fr)_auto]" : "grid-cols-1"}`,
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									type: "button",
									variant: "ghost",
									disabled: adding || photos.length >= 3,
									onClick: () => file.current?.click(),
									"aria-label": "Upload your design or reference image, optional, up to 3",
									className: "group h-auto min-h-12 w-full flex-1 justify-start gap-2.5 whitespace-normal rounded-md px-1 py-1 text-left text-foreground hover:bg-accent hover:text-foreground sm:flex-col sm:justify-center sm:gap-2 sm:py-3 sm:text-center",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-accent text-primary sm:h-12 sm:w-12",
										children: adding ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "h-5 w-5 animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-5 w-5 sm:h-7 sm:w-7" })
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "min-w-0 break-words leading-5",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "block text-sm font-semibold",
												children: adding ? "Uploading…" : photos.length >= 3 ? "3 images attached" : photos.length ? "Add another image" : "Upload box reference images"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "block text-xs font-normal leading-4 text-muted-foreground",
												children: photos.length ? `${photos.length} of 3 attached` : "Logo, dieline or reference photo"
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "hidden pt-1 text-xs font-normal text-muted-foreground sm:block",
												children: "Optional · Up to 3 images"
											})
										]
									})]
								}), photos.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									"aria-label": "Attached design images",
									className: `flex flex-wrap items-center gap-3 px-1 pb-1 pt-2 sm:justify-center ${photos.length > 1 ? "col-span-2" : ""}`,
									children: [photos.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "relative inline-flex",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
											src,
											alt: `Design reference ${i + 1}`,
											className: "h-11 w-11 rounded-md border border-border object-cover sm:h-16 sm:w-16"
										}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
											type: "button",
											variant: "outline",
											size: "icon",
											"aria-label": `Remove photo ${i + 1}`,
											onClick: () => setPhotos((p) => p.filter((_, j) => j !== i)),
											className: "absolute -right-2 -top-2 h-7 w-7 rounded-full bg-card",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-3.5 w-3.5" })
										})]
									}, i)), photos.length < 3 && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
										type: "button",
										variant: "outline",
										disabled: adding,
										"aria-label": "Add more reference images",
										onClick: () => file.current?.click(),
										className: "hidden h-16 w-16 flex-col gap-0.5 rounded-md border-dashed bg-transparent p-1 text-muted-foreground sm:flex",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-5 w-5" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "text-[10px]",
											children: "Add more"
										})]
									})]
								})]
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "order-2 min-w-0 sm:col-start-2 sm:row-start-1",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
									htmlFor: "v2-quantityExact",
									className: "mb-1.5 flex h-6 items-center gap-1 text-sm font-semibold",
									children: [
										"Quantity",
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											"aria-hidden": "true",
											className: "text-primary",
											children: "*"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "sr-only",
											children: "required"
										})
									]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: "relative",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
										id: "v2-quantityExact",
										className: `h-11 rounded-lg bg-card pr-16 text-base ${error?.field === "quantityExact" ? "border-destructive" : ""}`,
										inputMode: "numeric",
										placeholder: "e.g. 1,000",
										maxLength: 12,
										value: e.quantityExact,
										onChange: (ev) => set("quantityExact", ev.target.value),
										"aria-required": "true"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "pointer-events-none absolute inset-y-0 right-3 flex items-center text-xs text-muted-foreground",
										children: "boxes"
									})]
								}),
								fieldError("quantityExact")
							]
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "min-w-0",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
								htmlFor: "v2-message",
								className: "mb-1.5 flex h-6 items-center gap-1 text-[13px] font-medium text-muted-foreground",
								children: "Message / Project Details"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
								id: "v2-message",
								rows: 2,
								maxLength: 500,
								placeholder: "e.g. printing, finish, material, board strength",
								value: e.message,
								onChange: (ev) => set("message", ev.target.value),
								className: `w-full resize-none rounded-lg bg-card px-3 py-2.5 text-base leading-5 outline-none focus-visible:ring-2 focus-visible:ring-ring ${error?.field === "message" ? "border-destructive" : "border-border/60"} border`
							}),
							fieldError("message")
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "grid gap-3 sm:grid-cols-2",
						children: [text("brand", "Brand / company name (optional)", {
							autoComplete: "organization",
							maxLength: 120
						}, true), text("pincode", "Delivery city / PIN code", {
							inputMode: "numeric",
							maxLength: 6,
							placeholder: "e.g. 400001",
							autoComplete: "postal-code"
						}, true)]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("label", {
							htmlFor: "v2-phone",
							className: "mb-1.5 flex items-center gap-1 text-sm font-semibold",
							children: [
								"WhatsApp number",
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									"aria-hidden": "true",
									className: "text-primary",
									children: "*"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "sr-only",
									children: "required"
								})
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: `flex h-11 items-center overflow-hidden rounded-lg border bg-card focus-within:ring-2 focus-within:ring-ring ${error?.field === "phone" ? "border-destructive" : "border-input"}`,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "border-r border-border px-3 text-base text-muted-foreground",
								children: "+91"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Input, {
								id: "v2-phone",
								type: "tel",
								inputMode: "numeric",
								autoComplete: "tel-national",
								maxLength: 16,
								value: e.phone,
								onChange: (ev) => set("phone", ev.target.value),
								placeholder: "98765 43210",
								"aria-required": "true",
								className: "h-11 rounded-none border-0 bg-transparent text-base focus-visible:ring-0 focus-visible:ring-offset-0"
							})]
						}),
						error?.field === "phone" ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							role: "alert",
							className: "mt-1 text-xs font-medium text-destructive",
							children: error.message
						}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "mt-1 text-xs text-muted-foreground",
							children: "Used only to send your quotes on WhatsApp — no spam."
						})
					] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "text-xs font-medium text-foreground",
						children: "Free sourcing · No commission · No obligation to purchase"
					})
				] })]
			}),
			error && !error.field && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				role: "alert",
				className: "px-4 pb-4 text-sm text-destructive sm:px-7",
				children: error.message
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "sticky bottom-0 z-10 flex items-center justify-between gap-3 border-t border-border bg-card px-4 pt-3 pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:px-7",
				children: [step > 0 ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
					type: "button",
					variant: "ghost",
					disabled: busy,
					className: "h-12 rounded-full px-3",
					onClick: () => {
						setStep((s) => s - 1);
						setError(null);
					},
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "Back"]
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: "text-xs text-muted-foreground",
					children: [
						"Free · No commission · ",
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							"aria-hidden": "true",
							className: "text-primary",
							children: "*"
						}),
						" Required"
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					type: "submit",
					disabled: busy,
					className: "h-12 rounded-full px-5 text-sm font-semibold",
					children: busy ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "sm:hidden",
							children: step === 1 ? "Get My Free Quotes" : "Continue"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "hidden sm:inline",
							children: ["Continue to project details", "Get My Free Quotes"][step]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})
					] })
				})]
			})
		]
	});
}
function sourcingLandingFamily(category, search = "") {
	if (category) return category === "flexible-pouches" || category === "sachets" ? "pouches" : "boxes";
	const params = new URLSearchParams(search);
	const requested = params.get("category");
	if (requested === "pouches" || requested === "flexible-pouches" || requested === "sachets") return "pouches";
	if (requested === "boxes" || requested === "corrugated-boxes" || requested === "mailer-boxes") return "boxes";
	const keyword = (params.get("keyword") ?? params.get("utm_term") ?? "").slice(0, 500).toLowerCase();
	const pouch = /\b(?:pouch(?:es)?|sachets?|stick[\s-]*packs?)\b/.test(keyword);
	const box = /\b(?:box(?:es)?|corrugated|mailers?)\b/.test(keyword);
	return pouch && !box ? "pouches" : "boxes";
}
/** Preserve every selected reference in one chat attachment, leaving room for buyer uploads. */
async function designReferenceImage(designs) {
	const images = (await Promise.all(designs.map(async (design) => {
		try {
			const response = await fetch(design.image);
			return response.ok ? await createImageBitmap(await response.blob()) : null;
		} catch {
			return null;
		}
	}))).filter((image) => image !== null);
	if (!images.length) throw new Error("This design’s photo couldn’t be attached, but its name and ID are in your request.");
	try {
		const columns = Math.ceil(Math.sqrt(images.length));
		const cell = images.length === 1 ? 600 : 240;
		const canvas = document.createElement("canvas");
		canvas.width = columns * cell;
		canvas.height = Math.ceil(images.length / columns) * cell;
		const ctx = canvas.getContext("2d");
		if (!ctx) throw new Error("Couldn’t prepare the design reference.");
		ctx.fillStyle = "white";
		ctx.fillRect(0, 0, canvas.width, canvas.height);
		images.forEach((image, index) => {
			const scale = Math.min((cell - 16) / image.width, (cell - 32) / image.height);
			const x = index % columns * cell;
			const y = Math.floor(index / columns) * cell;
			ctx.drawImage(image, x + (cell - image.width * scale) / 2, y + 8, image.width * scale, image.height * scale);
			if (images.length > 1) {
				ctx.fillStyle = "black";
				ctx.font = "12px sans-serif";
				ctx.fillText(`Reference ${index + 1}`, x + 8, y + cell - 8);
			}
		});
		return canvas.toDataURL("image/jpeg", .85);
	} finally {
		images.forEach((image) => image.close());
	}
}
var cat_labels_default = "/assets/cat-labels-BaiGa1uU.webp";
var box_photo_phone_webp_asset_default = {
	version: 1,
	asset_id: "febb34d1-25a1-4332-87af-0583c7b7c45b",
	project_id: "32a9328d-4c2e-444c-97d4-986aae3d7f9a",
	url: "/__l5e/assets-v1/febb34d1-25a1-4332-87af-0583c7b7c45b/box-photo-phone.webp",
	r2_key: "a/v1/32a9328d-4c2e-444c-97d4-986aae3d7f9a/febb34d1-25a1-4332-87af-0583c7b7c45b/box-photo-phone.webp",
	original_filename: "box-photo-phone.webp",
	size: 1636,
	content_type: "image/webp",
	created_at: "2026-11-27T05:28:30Z"
};
var DESIGN_PREFILL_KEY = "snaplogo.design-prefill";
var ManufacturerNetwork = (0, import_react.lazy)(() => import("./ManufacturerNetwork-D5D84sSZ.mjs").then((m) => ({ default: m.ManufacturerNetwork })));
var CorrugatedDesigns = (0, import_react.lazy)(() => import("./CorrugatedDesigns-B4EUMJmx.mjs").then((n) => n.n).then((n) => n.n).then((m) => ({ default: m.CorrugatedDesigns })));
var PROJECTS_KEY = "snaplogo.sourcing.projects";
function readProjects() {
	const saved = readSaved(PROJECTS_KEY, []);
	return Array.isArray(saved) ? saved.filter((p) => p && typeof p.id === "string" && typeof p.title === "string" && Array.isArray(p.turns)) : [];
}
var TEAM_WHATSAPP = "https://wa.me/917424960090?text=" + encodeURIComponent("Hi Snaplogo! I'd like to talk to a sourcing expert about my packaging requirement.");
var LANDINGS = {
	"corrugated-boxes": {
		headline: "Find Corrugated Box Manufacturers for Your Business",
		copy: "Get matched with vetted manufacturers for your required box size, board grade, printing and order quantity.",
		cta: "Get Corrugated Box Quotes"
	},
	"flexible-pouches": {
		headline: "Find Flexible Pouch Manufacturers for Your Brand",
		copy: "Source custom printed stand-up pouches, zipper pouches and other flexible packaging formats.",
		cta: "Get Pouch Quotes"
	},
	"sachets": {
		headline: "Find Sachet & Stick Pack Manufacturers for Your Brand",
		copy: "Source custom printed sachets, stick packs and single-serve flexible packaging from vetted manufacturers.",
		cta: "Get Sachet Quotes"
	},
	"cosmetic-packaging": {
		headline: "Find Cosmetic Packaging Manufacturers for Your Brand",
		copy: "Source bottles, jars, tubes and boxes for skincare and beauty products from vetted manufacturers.",
		cta: "Get Cosmetic Packaging Quotes"
	},
	"mailer-boxes": {
		headline: "Find Mailer Box Manufacturers for Your Brand",
		copy: "Get matched with vetted manufacturers for custom printed mailer and e-commerce shipping boxes.",
		cta: "Get Mailer Box Quotes"
	}
};
var SOURCE_CATEGORIES = [
	{
		id: "boxes",
		label: "Corrugated Boxes",
		image: design_ship_kraft_default,
		context: "Corrugated boxes",
		placeholder: "I need 5,000 kraft shipping boxes, approximately 12 x 10 x 8 inches…",
		suggestions: [
			"Shipping boxes",
			"E-commerce mailers",
			"Product boxes",
			"Die-cut boxes",
			"Printed boxes"
		]
	},
	{
		id: "pouches",
		label: "Flexible Pouches",
		image: category_stand_up_pouches_default,
		context: "Flexible pouches",
		placeholder: "I need 5,000 stand-up zipper pouches for my snack brand…",
		suggestions: [
			"Stand-up pouches",
			"Flat pouches",
			"Pillow pouches",
			"Flat-bottom pouches",
			"Spout pouches",
			"Sachets & stick packs"
		]
	},
	{
		id: "labels",
		label: "Labels & Stickers",
		image: cat_labels_default,
		context: "Labels and stickers",
		placeholder: "I need 1,000 waterproof labels for my skincare bottles…",
		suggestions: []
	}
];
function SourcingAgent({ category, requirementMode = "chat", initialFormVariant } = {}) {
	const location = useLocation$1();
	const boxesOnly = (location.pathname === "/" || category === "mailer-boxes" || category === "corrugated-boxes") && requirementMode === "form";
	const [variant] = (0, import_react.useState)(() => {
		if (initialFormVariant) return initialFormVariant;
		try {
			return formVariant(location.search, localStorage);
		} catch {
			return "v2";
		}
	});
	(0, import_react.useEffect)(() => {
		if (boxesOnly) rememberFormVariant(variant);
	}, [boxesOnly, variant]);
	const newBoxForm = boxesOnly && variant === "v2";
	(0, import_react.useEffect)(() => {
		if (boxesOnly) trackJourney({
			kind: "form_step",
			step: "1",
			category: `form-${variant}`
		});
	}, [boxesOnly, variant]);
	const landingFamily = boxesOnly ? "boxes" : sourcingLandingFamily(category, location.search);
	const [packagingFamily, setPackagingFamily] = (0, import_react.useState)(landingFamily);
	(0, import_react.useEffect)(() => {
		setPackagingFamily(landingFamily);
	}, [landingFamily]);
	const [formKey, setFormKey] = (0, import_react.useState)(0);
	const [formActive, setFormActive] = (0, import_react.useState)(false);
	const [designFormOpen, setDesignFormOpen] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		if (!designFormOpen) return;
		const overflow = document.body.style.overflow;
		document.body.style.overflow = "hidden";
		const dialog = document.querySelector("[aria-label=\"Request quotes for selected design\"]");
		const before = document.activeElement;
		dialog?.querySelector("button")?.focus({ preventScroll: true });
		const dismiss = (event) => {
			if (event.key === "Escape") setDesignFormOpen(false);
			if (event.key !== "Tab" || !dialog) return;
			const controls = Array.from(dialog.querySelectorAll("button:not(:disabled), input:not(:disabled):not([type=\"hidden\"]), textarea:not(:disabled), summary, [tabindex=\"0\"]")).filter((node) => node.getClientRects().length > 0);
			const first = controls[0];
			const last = controls.at(-1);
			if (event.shiftKey && document.activeElement === first) {
				event.preventDefault();
				last?.focus();
			} else if (!event.shiftKey && document.activeElement === last) {
				event.preventDefault();
				first?.focus();
			}
		};
		window.addEventListener("keydown", dismiss);
		return () => {
			document.body.style.overflow = overflow;
			window.removeEventListener("keydown", dismiss);
			if (before instanceof HTMLElement) before.focus({ preventScroll: true });
		};
	}, [designFormOpen]);
	const [formDesigns, setFormDesigns] = (0, import_react.useState)([]);
	const [designFamily, setDesignFamily] = (0, import_react.useState)(landingFamily);
	const [designReference, setDesignReference] = (0, import_react.useState)("");
	const [designPhotos, setDesignPhotos] = (0, import_react.useState)([]);
	const landing = category ? LANDINGS[category] : void 0;
	const navigate = useNavigate$1();
	const hydrated = useHydrated();
	const projectsLoaded = (0, import_react.useRef)(hydrated);
	const [projects, setProjects] = (0, import_react.useState)(() => hydrated ? readProjects() : []);
	(0, import_react.useEffect)(() => {
		if (hydrated && !projectsLoaded.current) {
			projectsLoaded.current = true;
			setProjects(readProjects());
		}
	}, [hydrated]);
	const [activeId, setActiveId] = (0, import_react.useState)(null);
	const [query, setQuery] = (0, import_react.useState)("");
	const [photos, setPhotos] = (0, import_react.useState)([]);
	const [sourceCategory, setSourceCategory] = (0, import_react.useState)(null);
	const selectedSource = SOURCE_CATEGORIES.find((c) => c.id === sourceCategory);
	const fileInput = (0, import_react.useRef)(null);
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [submitting, setSubmitting] = (0, import_react.useState)(false);
	const [error, setError] = (0, import_react.useState)("");
	const [pendingQuery, setPendingQuery] = (0, import_react.useState)("");
	const [liveQuestions, setLiveQuestions] = (0, import_react.useState)([]);
	const [liveMessage, setLiveMessage] = (0, import_react.useState)("");
	const input = (0, import_react.useRef)(null);
	const project = projects.find((p) => p.id === activeId);
	(0, import_react.useEffect)(() => {
		if (!project) return;
		syncSourcingChat(project).catch(() => {});
		const retry = window.setInterval(() => void syncSourcingChat(project).catch(() => {}), 15e3);
		return () => window.clearInterval(retry);
	}, [project]);
	const turns = project?.turns ?? [];
	const current = turns.at(-1);
	const hasQuestions = !current?.questionsSkipped && (current?.questions?.length ?? 0) > 0;
	const askingPhone = !!current && !hasQuestions && !project?.submitted && (current.stage ? current.stage === "phone" || current.stage === "design" : true);
	const designStep = askingPhone && !!project && needsSourcingDesign(project);
	(0, import_react.useEffect)(() => {
		if (!current || busy || submitting || project?.submitted) return;
		if (hasQuestions) trackFunnel("questions_shown");
		if (designStep) trackFunnel("design_shown");
		if (askingPhone && !designStep) {
			trackFunnel("brief_shown");
			trackFunnel("contact_shown");
		}
	}, [
		current,
		busy,
		submitting,
		project?.submitted,
		hasQuestions,
		designStep,
		askingPhone
	]);
	const addPhotos = async (files) => {
		if (!files) return;
		try {
			const next = await Promise.all(Array.from(files).slice(0, 4 - photos.length).map((f) => imageFileToDataUrl(f)));
			setPhotos((prev) => [...prev, ...next].slice(0, 4));
		} catch (e) {
			setError(e instanceof Error ? e.message : "Couldn’t add that photo.");
		}
		if (fileInput.current) fileInput.current.value = "";
	};
	(0, import_react.useEffect)(() => {
		if (!projectsLoaded.current) return;
		try {
			localStorage.setItem(PROJECTS_KEY, JSON.stringify(projects));
		} catch {}
	}, [projects]);
	(0, import_react.useEffect)(() => {
		let raw = null;
		try {
			raw = sessionStorage.getItem(DESIGN_PREFILL_KEY);
			sessionStorage.removeItem(DESIGN_PREFILL_KEY);
		} catch {}
		if (!raw) return;
		try {
			const saved = JSON.parse(raw);
			if (saved.designs?.length) setFormDesigns(saved.designs);
			if (saved.prefill) {
				setQuery((previous) => previous.trim() ? `${previous}\n\n${saved.prefill}` : saved.prefill ?? "");
				setError("");
			}
			if (saved.designs?.length) designReferenceImage(saved.designs).then((image) => setPhotos((previous) => [...previous, image].slice(0, 4))).catch((e) => setError(e instanceof Error ? e.message : "Couldn’t attach the design reference."));
			input.current?.focus();
		} catch {}
	}, []);
	(0, import_react.useEffect)(() => {
		if (!project || busy || submitting) return;
		const updated = recordSourcingFollowUp(project);
		if (updated !== project) setProjects((prev) => prev.map((p) => p.id === project.id ? updated : p));
	}, [
		project,
		busy,
		submitting
	]);
	const intro = (0, import_react.useRef)(null);
	const transcript = (0, import_react.useRef)(null);
	const [introHeight, setIntroHeight] = (0, import_react.useState)();
	(0, import_react.useLayoutEffect)(() => {
		if (current || busy || !intro.current) return;
		const element = intro.current;
		const observer = new ResizeObserver(() => setIntroHeight(element.getBoundingClientRect().height));
		setIntroHeight(element.getBoundingClientRect().height);
		observer.observe(element);
		return () => observer.disconnect();
	}, [current, busy]);
	(0, import_react.useLayoutEffect)(() => {
		const el = transcript.current;
		if (!el) return;
		let frame = 0;
		const scrollToLatest = () => {
			window.cancelAnimationFrame(frame);
			frame = window.requestAnimationFrame(() => {
				el.scrollTop = el.scrollHeight;
			});
		};
		const resizeObserver = new ResizeObserver(scrollToLatest);
		const observeContent = () => {
			resizeObserver.disconnect();
			resizeObserver.observe(el);
			Array.from(el.children).forEach((child) => resizeObserver.observe(child));
			scrollToLatest();
		};
		const mutationObserver = new MutationObserver(observeContent);
		mutationObserver.observe(el, {
			childList: true,
			subtree: true,
			characterData: true
		});
		observeContent();
		const viewport = window.visualViewport;
		viewport?.addEventListener("resize", scrollToLatest);
		return () => {
			window.cancelAnimationFrame(frame);
			resizeObserver.disconnect();
			mutationObserver.disconnect();
			viewport?.removeEventListener("resize", scrollToLatest);
		};
	}, [!!(current || busy)]);
	const startNew = () => {
		if (busy || submitting) return;
		setFormKey((k) => k + 1);
		setFormActive(false);
		setActiveId(null);
		setQuery("");
		setPhotos([]);
		setError("");
		navigate("/");
	};
	const search = async (text = query) => {
		const trimmed = text.trim() || (photos.length ? "Photos attached" : "");
		if (askingPhone && !designStep && validSourcingPhone(trimmed)) {
			submitPhone(trimmed);
			return;
		}
		if (askingPhone && !designStep && looksLikeSourcingPhone(trimmed)) {
			setError("That doesn’t look like a valid WhatsApp number. Please share a 10-digit number, e.g. 98765 43210.");
			return;
		}
		if (!trimmed || busy || submitting || project?.submitted) return;
		if (!turns.length) trackFunnel("first_message");
		const outgoing = !turns.length && selectedSource ? `${selectedSource.context}: ${trimmed}` : trimmed;
		setBusy(true);
		setError("");
		setPendingQuery(trimmed);
		setLiveQuestions([]);
		setLiveMessage("");
		const id = activeId ?? crypto.randomUUID();
		syncSourcingChat({
			...project ?? {
				id,
				title: trimmed.slice(0, 65),
				turns: []
			},
			turns: [...turns, {
				query: trimmed,
				matches: [],
				images: photos
			}]
		}).catch(() => {});
		try {
			let questions = [];
			let reply;
			{
				const response = await fetch("/api/directory-search", {
					method: "POST",
					headers: { "Content-Type": "application/json" },
					body: JSON.stringify({
						query: sourcingRequest(turns, outgoing),
						latest: outgoing,
						images: photos,
						brief: project?.brief ?? [],
						mode: "intake",
						stream: true,
						conversational: true,
						quotationAsked: turns.some((t) => t.stage === "quotation" || (t.questions?.length ?? 0) > 0),
						currentStage: current?.stage ?? (hasQuestions ? "quotation" : designStep ? "design" : askingPhone ? "phone" : "clarify"),
						conversation: turns.map((t) => ({
							request: t.query,
							response: t.assistantMessage,
							stage: t.stage,
							questions: t.questions ?? [],
							followUp: t.followUp,
							hasImages: (t.images?.length ?? 0) > 0,
							skipped: t.questionsSkipped ?? false
						}))
					})
				});
				questions = await readSourcingStream(response, (value) => setLiveQuestions(turns.some((t) => t.stage === "quotation" || (t.questions?.length ?? 0) > 0) ? [] : validatedQuestions(value, turns)), (value) => {
					reply = value;
				}, setLiveMessage);
			}
			const turn = {
				query: trimmed,
				matches: [],
				questions: turns.some((t) => t.stage === "quotation" || (t.questions?.length ?? 0) > 0) ? [] : validatedQuestions(questions, turns),
				images: photos,
				assistantMessage: reply?.message,
				stage: reply?.stage ?? "clarify",
				hasRequirement: reply?.hasRequirement ?? false
			};
			if (hasQuestions && reply?.stage && reply.stage !== "quotation" && reply.stage !== "clarify") trackFunnel(trimmed === "Skip the optional quotation details for now; use my packaging requirement." ? "questions_skipped" : "questions_answered");
			if (designStep && reply?.stage === "phone") trackFunnel("design_answered");
			setProjects((prev) => prev.some((p) => p.id === id) ? prev.map((p) => p.id === id ? {
				...p,
				brief: mergeSourcingBrief(p.brief, reply?.brief),
				designDone: p.designDone || reply?.stage === "phone",
				turns: [...p.turns, turn]
			} : p) : [{
				id,
				title: trimmed.slice(0, 65),
				createdAt: (/* @__PURE__ */ new Date()).toISOString(),
				brief: mergeSourcingBrief([], reply?.brief),
				turns: [turn]
			}, ...prev]);
			setActiveId(id);
			setQuery("");
			setPhotos([]);
		} catch (e) {
			setError(e instanceof Error ? e.message : "Something went wrong. Please try again.");
		} finally {
			setBusy(false);
			setPendingQuery("");
			setLiveQuestions([]);
			setLiveMessage("");
		}
	};
	const submitPhone = async (phone) => {
		const draft = {
			query: validSourcingPhone(query.trim()) ? "" : query,
			images: photos
		};
		const payload = sourcingSubmission(turns, phone, draft, project?.brief);
		if (!payload || busy || submitting || project?.submitted) return;
		trackFunnel("contact_submitted");
		setSubmitting(true);
		setError("");
		try {
			const submissionId = crypto.randomUUID();
			const { error: insertError } = await supabase.from("requirement_submissions").insert({
				...payload,
				id: submissionId,
				attribution: {
					...readAttribution(),
					enquiry_id: submissionId,
					submitted_at: (/* @__PURE__ */ new Date()).toISOString()
				}
			});
			if (insertError) throw new Error("Your request couldn’t be sent. Please try again.");
			trackFunnel("request_saved");
			window.__lovableEvents?.track?.("project.sourcing_request_submitted", { channel: "chat" });
			flushVisitorTracking();
			const phoneDisplay = phone.trim().startsWith("+") ? phone.trim() : `+91 ${phone.trim()}`;
			if (project) {
				const submittedProject = {
					...project,
					submitted: true,
					submissionId,
					phone: phone.trim(),
					turns: [
						...project.turns,
						{
							query: phoneDisplay,
							matches: [],
							images: draft.images
						},
						...draft.query.trim() ? [{
							query: draft.query.trim(),
							matches: []
						}] : []
					]
				};
				await syncSourcingChat(submittedProject).catch(() => {});
				setProjects((prev) => prev.map((p) => p.id === activeId ? submittedProject : p));
			}
			setQuery("");
			setPhotos([]);
			markConversionPending(activeId ?? submissionId);
			try {
				localStorage.setItem("snaplogo.sourcing.thankyou", JSON.stringify({
					leadId: activeId ?? submissionId,
					submissionId,
					phone: phone.trim(),
					brief: project?.brief ?? []
				}));
			} catch {}
			navigate("/sourcing/thank-you");
		} catch (e) {
			setError(e instanceof Error ? e.message : "Please try again.");
		} finally {
			setSubmitting(false);
		}
	};
	(0, import_react.useLayoutEffect)(() => {
		const element = input.current;
		if (!element) return;
		element.style.height = "auto";
		element.style.height = `${Math.min(192, Math.max(128, element.scrollHeight))}px`;
	}, [query, !!(current || busy)]);
	const composer = (compact = false) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("form", {
		onSubmit: (e) => {
			e.preventDefault();
			search();
		},
		className: `sourcing-composer border border-border bg-card shadow-sm p-2 sm:p-3 focus-within:border-primary/50 focus-within:ring-2 focus-within:ring-primary/10 ${compact ? "rounded-b-2xl rounded-t-none" : "rounded-2xl mt-3 md:mt-5"}`,
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("label", {
				htmlFor: "sourcing-query",
				className: "sr-only",
				children: compact ? "Your answer" : "Packaging requirement"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("textarea", {
				ref: input,
				id: "sourcing-query",
				value: query,
				onChange: (e) => setQuery(e.target.value),
				onFocus: () => trackFunnel("composer_focused"),
				maxLength: 500,
				disabled: busy || submitting,
				rows: 1,
				placeholder: designStep ? "Share a design or photo, or say you don’t have one…" : askingPhone ? "Your WhatsApp number, e.g. 98765 43210" : compact ? "Message Snaplogo…" : selectedSource?.placeholder ?? "I need 5,000 printed stand-up pouches for my snack brand…",
				className: "block min-h-32 max-h-48 w-full resize-none bg-transparent px-2 py-2.5 text-base leading-6 text-foreground outline-hidden placeholder:text-muted-foreground",
				onKeyDown: (e) => {
					if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing && !window.matchMedia("(pointer: coarse)").matches) {
						e.preventDefault();
						search();
					}
				}
			}),
			photos.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
				className: "flex flex-wrap gap-2 px-2 pt-2",
				children: photos.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "relative",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
						src,
						alt: `Attached photo ${i + 1}`,
						className: "h-16 w-16 rounded-lg border border-border object-cover"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
						type: "button",
						"aria-label": "Remove photo",
						onClick: () => setPhotos((prev) => prev.filter((_, j) => j !== i)),
						className: "absolute -right-1.5 -top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-foreground text-background",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-3 w-3" })
					})]
				}, i))
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mt-1 flex items-center justify-between gap-2",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "flex items-center gap-1",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
						ref: fileInput,
						type: "file",
						accept: "image/*",
						multiple: true,
						hidden: true,
						onChange: (e) => void addPhotos(e.target.files)
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
						type: "button",
						variant: "ghost",
						size: "sm",
						disabled: busy || submitting || photos.length >= 4,
						onClick: () => fileInput.current?.click(),
						className: "h-11 rounded-full px-2 text-xs text-muted-foreground sm:text-sm",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, {}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "sm:hidden",
								children: "Upload design"
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "hidden sm:inline",
								children: ["Add design / photos ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "font-normal text-muted-foreground/70",
									children: "(optional)"
								})]
							})
						]
					})]
				}), compact ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					type: "submit",
					size: "icon",
					disabled: busy || submitting || !query.trim() && !photos.length,
					"aria-label": "Send answer",
					className: "h-11 w-11 shrink-0 rounded-full shadow-sm disabled:opacity-100 disabled:bg-primary/70",
					children: busy || submitting ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowUp, {})
				}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					type: "submit",
					disabled: busy || submitting || !query.trim() && !photos.length,
					className: "h-11 shrink-0 rounded-full px-3 text-[11px] font-bold uppercase tracking-wide shadow-sm disabled:opacity-100 disabled:bg-primary/70 sm:px-5 sm:text-[13px]",
					children: busy || submitting ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "animate-spin" }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "sm:hidden",
							children: "Free quotes"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
							className: "hidden sm:inline",
							children: landing?.cta ?? "Get Free Quotes"
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})
					] })
				})]
			})
		]
	});
	const designGallery = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_react.Suspense, {
		fallback: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "min-h-[60vh]",
			"aria-hidden": true
		}),
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CorrugatedDesigns, {
			onlyFamily: boxesOnly ? "boxes" : void 0,
			selectedFamily: requirementMode === "form" ? packagingFamily : void 0,
			onFamilyChange: requirementMode === "form" ? setPackagingFamily : void 0,
			onUseDesign: (prefill, designs) => {
				if (requirementMode === "form") {
					setFormDesigns(designs);
					setDesignFamily(designs[0]?.family ?? packagingFamily);
					setDesignReference(prefill);
					setDesignPhotos([]);
					setFormActive(true);
					setDesignFormOpen(true);
					setError("");
					designReferenceImage(designs).then((image) => setDesignPhotos([image])).catch((e) => setError(e instanceof Error ? e.message : "Couldn’t attach the design reference."));
					return;
				}
				setQuery((previous) => previous.trim() ? `${previous}\n\n${prefill}` : prefill);
				setError("");
				input.current?.focus();
				input.current?.scrollIntoView({
					behavior: "smooth",
					block: "center"
				});
				designReferenceImage(designs).then((image) => setPhotos((previous) => [...previous, image].slice(0, 4))).catch((e) => setError(e instanceof Error ? e.message : "Couldn’t attach the design reference."));
			}
		})
	});
	const sourcingQuestions = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
		"aria-labelledby": "manufacturer-sourcing-questions",
		className: "mx-auto mt-10 max-w-[860px] border-t border-border pt-6 text-left",
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
			id: "manufacturer-sourcing-questions",
			className: "text-xl font-semibold",
			children: "Finding your packaging manufacturer"
		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
			className: "mt-4 divide-y divide-border",
			children: [
				["How do I find a corrugated box manufacturer?", "Share your box style, length × width × height, quantity and printing needs. If known, include the corrugated wall grade, such as 3-ply or 5-ply. Snaplogo’s sourcing team reviews your brief and sends matched manufacturer details and quotations on WhatsApp."],
				["How do I find stand-up pouch or sachet manufacturers?", "Describe the product you will pack, pouch or sachet format, size, quantity and printing. Include any known material, barrier or closure requirements and attach a design if you have one. Leave uncertain specifications open for confirmation rather than guessing."],
				["What is the minimum order quantity and price?", "MOQ and price need to be confirmed for your specific design and manufacturer. Share your target quantity and budget so the sourcing team can look for a suitable fit. Catalogue photos are references, not fixed-price offers."],
				["Can I request a manufacturer in Ahmedabad or another city?", "Yes—include your preferred city in your brief. The team will review location preferences alongside your packaging needs; availability in a particular city must be confirmed. Snaplogo connects brands with manufacturers and does not manufacture packaging itself."]
			].map(([question, answer]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("details", {
				className: "group py-4",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("summary", {
					className: "flex cursor-pointer list-none items-center justify-between gap-4 text-sm font-semibold text-foreground focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-primary [&::-webkit-details-marker]:hidden",
					children: [question, /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ChevronRight, { className: "h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-90" })]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground",
					children: answer
				})]
			}, question))
		})]
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: `theme-sourcing min-h-screen text-foreground ${newBoxForm ? "bg-enquiry-page" : "bg-background"}`,
		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("header", {
				className: "sticky top-0 z-10 border-b border-border bg-card/95 backdrop-blur",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mx-auto grid h-14 max-w-[1200px] grid-cols-[minmax(0,1fr)_auto] items-center gap-3 px-4 md:flex md:h-16 md:justify-between md:px-8",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/",
							className: "flex shrink-0 items-center",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Logo, {})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
							"aria-label": "Main",
							className: "hidden items-center gap-1 text-sm font-medium md:flex",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
									to: "/designs",
									className: "rounded-full px-3 py-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
									children: "Designs"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
									to: "/blog",
									className: "rounded-full px-3 py-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
									children: "Guides"
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
									to: "/about",
									className: "rounded-full px-3 py-2 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground",
									children: "About"
								})
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "flex shrink-0 items-center gap-2",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								onClick: startNew,
								disabled: busy || submitting,
								size: "sm",
								"aria-label": "New Request — new sourcing request",
								className: "h-9 rounded-full px-4 text-sm",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "New Request" })]
							})
						})
					]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
				className: "mx-auto max-w-[1280px] px-4 pb-12 md:px-8",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "mx-auto pb-4 text-center",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("section", {
							"aria-label": requirementMode === "form" ? "Guided sourcing request" : "Sourcing chat",
							className: `mx-auto flex max-w-[820px] flex-col text-left ${requirementMode === "form" ? "pt-2 pb-1 sm:pt-4 sm:pb-3" : "pt-4 pb-3 sm:pt-6 sm:pb-4"}`,
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "text-center",
								children: [
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: `relative mx-auto w-full max-w-[820px] `,
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											ref: intro,
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "relative text-center",
												children: [newBoxForm && !landing ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
													className: "relative isolate overflow-hidden text-left sm:-mx-4 sm:min-h-[200px] sm:px-6 sm:py-6",
													children: [
														/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("picture", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("source", {
															media: "(min-width: 640px)",
															srcSet: snaplogo_box_photo_webp_asset_default.url
														}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
															src: box_photo_phone_webp_asset_default.url,
															alt: "Open kraft cardboard box",
															width: 256,
															height: 256,
															fetchPriority: "high",
															decoding: "async",
															className: "absolute bottom-0 right-0 -z-10 h-14 w-14 rounded-lg object-cover object-right sm:inset-0 sm:h-full sm:w-full sm:rounded-none sm:object-center"
														})] }),
														/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("h1", {
															className: "max-w-[520px] text-[28px] font-bold leading-8 tracking-tight text-foreground sm:max-w-[60%] sm:text-[40px] sm:leading-[1.15]",
															children: ["Find the right ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																className: "text-primary",
																children: "box manufacturer."
															})]
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
															className: "mt-1.5 max-w-[80%] text-sm leading-5 text-foreground sm:max-w-[52%] sm:text-base sm:leading-6",
															children: ["Compare multiple quotes on WhatsApp ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																className: "font-semibold text-primary",
																children: "within 6 hours."
															})]
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
															className: "mt-1 max-w-[80%] text-xs font-medium leading-4 text-muted-foreground sm:max-w-[52%] sm:text-sm",
															children: "40+ vetted factories · No middlemen · No commission"
														})
													]
												}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
													landing && requirementMode === "chat" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
														className: "inline-flex items-center gap-2 rounded-full border border-primary/20 bg-accent px-3 py-1 text-[11px] font-semibold text-primary sm:text-xs",
														children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-1.5 w-1.5 rounded-full bg-primary" }), "40+ vetted manufacturers across India"]
													}),
													/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
														className: `mx-auto max-w-[720px] font-bold tracking-normal text-foreground ${requirementMode === "form" ? "mt-3 text-[28px] leading-[32px] sm:mt-3 sm:text-[32px] sm:leading-[1.15]" : "mt-3 text-[28px] leading-[32px] sm:mt-4 sm:text-[48px] sm:leading-[1.15]"}`,
														children: landing ? landing.headline : requirementMode === "chat" ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: ["Compare Quotes from 40+ Vetted Factories\xA0", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
															className: "text-primary",
															children: "on WhatsApp\xA0in 6 Hours"
														})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: ["Custom Boxes from ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
															className: "text-primary",
															children: "40+ Vetted Factories"
														})] })
													}),
													!landing && requirementMode === "form" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
														className: "mx-auto mt-2 max-w-[620px] text-sm text-muted-foreground sm:text-base",
														children: [
															"Compare multiple quotes on WhatsApp ",
															/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																className: "font-semibold text-primary",
																children: "within 6 hours"
															}),
															" — no commission, free."
														]
													}),
													landing && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
														className: "mx-auto mt-3 max-w-[580px] text-sm leading-relaxed text-muted-foreground sm:text-base",
														children: landing.copy
													})
												] }), !(newBoxForm && !landing) && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
													className: `mx-auto grid max-w-[720px] grid-cols-3 text-center ${requirementMode === "form" ? "mb-2 mt-3 sm:mb-5 sm:mt-5" : "mb-3 mt-4 sm:mb-4"}`,
													"aria-label": "How it works",
													children: [
														"Tell us your needs",
														"We find manufacturers",
														"Compare multiple quotes within 6 hours"
													].map((t, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
														className: "relative px-1",
														children: [
															i < 2 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																"aria-hidden": "true",
																className: `absolute left-1/2 h-px w-full bg-border ${requirementMode === "form" ? "top-3" : "top-4"}`
															}),
															/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																className: `relative mx-auto flex items-center justify-center rounded-full border border-primary/30 bg-card font-bold text-primary ${requirementMode === "form" ? "h-6 w-6 text-xs" : "h-8 w-8 text-sm"}`,
																children: i + 1
															}),
															/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																className: `font-semibold text-foreground ${requirementMode === "form" ? "mt-1 text-xs leading-4" : "mt-1 text-xs sm:text-sm"}`,
																children: t
															})
														]
													}, t))
												})]
											})
										}), requirementMode === "chat" && (current || busy) && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											ref: transcript,
											role: "region",
											"aria-label": "Conversation",
											className: "mt-3 max-h-[min(38dvh,320px)] overflow-y-auto overscroll-contain rounded-t-2xl border border-b-0 border-border bg-card px-4 py-4 text-left [overflow-anchor:none] sm:px-6 sm:py-5 sm:max-h-[min(48dvh,480px)]",
											children: [
												/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
													className: "space-y-5",
													children: [turns.map((turn, index) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
														className: "space-y-3",
														children: [
															/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																className: "flex justify-end gap-2 sm:gap-3",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
																	className: "max-w-[85%] whitespace-pre-wrap [overflow-wrap:anywhere] rounded-[20px] rounded-br-md bg-muted px-4 py-2.5 text-[15px] leading-relaxed md:text-base text-foreground",
																	children: [turn.query, (turn.images?.length ?? 0) > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																		className: "mt-2 flex flex-wrap gap-2",
																		children: turn.images?.map((src, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
																			src,
																			alt: `Photo ${i + 1}`,
																			className: "h-24 w-24 rounded-lg object-cover"
																		}, i))
																	})]
																})
															}),
															turn.assistantMessage && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
																className: "flex items-center gap-2 pt-2 text-xs font-semibold text-foreground",
																children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
																	src: "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAGAAAABgCAYAAADimHc4AAALfElEQVR42u2cbXBU1RnH/8855967eSEkSkDQimPtF6SjY2yRF7PBVFBbnU47y0xbEFosKtUyzrTWcZxZMh2d0U5fvmgL1Sgk2E7otGDVWhVD6ATE4usoDrQOCpoYQghJluzLvec8/bB7ySYkQVDZtTm/mZ1sJpvs3v9zznOe8z/PDWCxWCwWi8VisVgsFovFYrFYLBaLxWKxWCwWi8VisXzm0Bflg8bjEHXbIQCgeyr4nVlgNACIAye+ng4N4R8GGhpg7FAYg5YYZDyeFf7zG4YEjsdFIa5PFavwDNDmGMSSzdAA8Nqt538llU5HjaavaWMuMOByZiICg0FEYAaBAQAGuScn5jkRgzn3XApAMxEDOiJQwlLt68CrtzGQzKUFntApKB6HCNNC+83n1TIHP9OGF3kKHhjQDDADRCdfDJ86sCAAgWGUOoRBHz2eK+qverz7zfz3nbAB4DgENcDsWVVTmkp+8FtmXiUJGAwYzAhyAlIuc4wp8HhowzqiyCUS7ychr1nc3HUgfN8JvQi3xCCXbIbevbz6PJ95iyd4Tm/SGCJiEAQBxHwibZ90EfwJ8poBdESRZMZHgefV1zd27OMYJOVS3dlGFJv47bddPNU35gUFntObZF8IEkSQ+aOe6MxGkwG0K1kC3OWDF9U3duxrjUIVSvyimQHh9H99zczKxNHBbQ6ZK/ozHAj6jIoEBgxYu5KkIBzxIb9R39z9ZmsUamEbgkJeuygW8VtXzypP9CSedcSnF59GjCzNMI4gSUR9Rrk3FIv4BZ8BYSGz/85L3M5jfc9EhKnvS5+Z+DTKYgwAxsA4EkISBnyS19U3d+8sFvELOgMYIMRBvK5GdR7t/eunET8UnEeIrw0bJSEU4Tiz+FaxiQ8AslBvfGkMcvYjMNHJflO5g+8cS7EvBJxx9B1bfB6aBpx9NTHDOAJCCUoxOTdGN3VvLzbxC5aCwrJvx7LqZSXSbDyWZJ9GEZ8ZBpQtfMbdVY0IEwNQAiBBGUPuTdc0df6zGMUvSAA495677rogkuoa3CsJMzMaTDQ8HRoGlygi3zC0yQaCefwLyMWDhQC7ghIpUkuvbep6el0NnFtfhV+Mu/6z7gWF/s72rlSdJ+miQZ/NKOKbUgURGLwcUc6apA76PA9Iw4OXBozI5ELhwgOQRgaAC+GAjA+OOKBjg+mBRX/u6shVWUUpfkECUH04O2gNeK4jwNn9UV4AGMaToIBpf3TTHfOJGs7YHmiNQlFD8aWdggbgxOov+CIG0cgEzwTSBiwFz9i54g+/3LOqZu2V61/1W2JwY7NOLeb27RBhrl/YhoBjkNgMczYdzi9EAERoLYyS1g1AbFBeRsG9fvr9BTtXVq+c91j3f1tikLFxxAwX2rblM1aUK/9yrZ1f0xMdh/IX/mILQMH2AQHooCQMW1fzqkkwgN4UB2xQq9Nmd/sPp39vyWZoArgldnL5HIr/0tLq70qTbjTarEn66bfab57y4O7VM88Lxed48fhfBQlA3dSszpJoV2BAzBA8otA/EQiCOh6w9g2fI3TmyZdXTFu3Z1VN6ZLN0K3Rodkbit9+ywWLXTJ/ygTMvSn2NXOlI/hufyDxRvvyKT9ticUkNcBwrHD7n6IoQwnA26ury7p69X8kYVpgwMirhEbay4bBgmAqXJIpQ2+UlpSuvHL9wddaYpAXV0FcuR7+tqUz5nlIvRAwSnwNFgTBADNDKwFV5hAC0C6W7k/mN3a8PqG9oDAfb/v+lLsqPf5Nz+DQLpjG2f5qg6DMgQJRkoX6+dUbuh4GgJ0rpn7VaL090HyOb2DEiLI2DESZS8owBgMSt9dt7N5YDEEolBlHHAfh0hht+9u2l8ocqk1k2BcEh8eyGbIpCcwwRBCVHqE/EM3lJSW/H0gMtHiSzk9paACSxp59WgBykieQYnnH1Ru6Hi704lwwNzQOiLUAP790WnUEutUhnpXws0EYzevJP4RhgMEwJQ7JjMm+IDBgQWNWVsP2eUTgEkWSXPfbVz3auTU8DJpQAQgrEmqAef5HX5oRyQw+40lcnnNE5XifjRlMBDAIkpgEARkNnfu9U14YM4wrQRrUC1V+ad2GD7rWAtSAs38mXNCSjBpgWmKQixoPdZSWTq5LB7y1KkJhdTPqiDRZ8XW5Q+Q5aqXnOvUC+HiSS5J5KJ/zKGtIXnUlUhq6TOEcxwzeQwDXRQujRVEdSQLAjh9MuRcwawWRkww4yFasQ0acYQ4me6QyRv6itrn7IQB4Ydn0C0vgN7qC6/vSbEKRx1vUGWBHABmNo1TBX752fW9fLtPxhJkB+TOBAYoDonbTkQdYYoFhvFLhkRIEMgwNgA1zUBkRKs3qwdrm7odao1CtUahrmzoPzm/qvjapcX+JIuEICObcxmvskUeZAFzu0rllaW9uaBROqBQ0QhBuAExrFCq68egr+pLZ81MB7nYEHZvkkgRgJntCDQT4Y7Tp8D2tUai6NuiFbQiyrYuEaHPPfQHUTULQx+UuSZPrIxq5y86rqowisG/8y/ONwgkZgJCFbQg4DrGwoS2Ibur5FZO6wmc8VuaSTDNt+camnlUtMci6tqwtAWSbawng1ihUXXPX31l5X88YvFjhkQLDaB6aCHzymkIBqykTzgs6VUoCQByDjDZ3Haht6rkFwq05d9LUZQAwliEXup/RJzoORZt7FqU17i91SHgSZPjk1w/NCvZtAEZZm2kzNMchWqNQ857ofG32I3sTYac0AzTaA5uzlRXHQdHmnvuSmm4gQQcckds/jAw2AQr64ITbiJ2Gb/SpqhJugdzx1JTdAuaKdDB09Mm5/YQSBFd6NfObOl4vRH9o0banx/PEeOv2C6sG+xM68IiTA0ZUVQG9AKryXj+QriAAmOT1czJhRB+AqZGyqTueSj8eEVzTl4YRIuu8hvuMiILwDb817+Ifv8looAnfnBsSWgP/uv3CKiQSfwHTZRnNATMoTJtE4Nz3IIHsthgAE5gYxIAhoNKT5KQCNvluK2fb2/0Kj5w0yaXRDYc3FcqYK9r29NY1l1Wqox3PecLMSWQYQoxt0I1m3hEB2mQP+HPW9AkCk93MDQb0XP2TPdcX0gsSxSj+nlU1k52jHf9wyczpS7OvAQ4M2NfZR2DAvgEHnH2e/9Ccffg6O9BH6bjQZQ6pjKb9VZ5zMwP0zqzCnRdTsYn/8p2XVPh9x55ziOf2j9KqSHk+D32CC+AR4kckJBF9RKI0umDjofcKdWNGUc2AUIS3V88qD/p6n3HHEP90R05+4xwztCchIcRhREoXL9h46L2WGCQV+A5JKhbx31g6rWyAgmddgdpjaQ7kaTTp0imCYAyMKyGkoF5NXn1dU/EcSYpiEH/Pquml/fCf9gRq+3Li5yqVMxY97zw5254uKUGu981iEr+gAQjFP7B8ZiQ5mH4qIqnuWC7tcK6BdLRbkfLzPo0jfJjzHQHhEFIQ6sYFjR27iq1JtyABCDdZ+++8zvvQJLa6kupPiB8KT6eXfkYIz8bA9xSkEkgEhJuu3tBl29Pz7QVet8pp37llqwN9fX+GMwAc5I4aT1KUhvkSw+yJ3P0AyAWODQOSIMtdQkbTu5rV8rpNH//btqdjqDX9ndWzyo4MdG+pUKa+J8lw5QlvZnjaYQy/+5pGTzthulKUvZc1Y3BECXrUqHMfWNC4b6CQG63iCkAcAntB7ZEpvxPgpcd90w+GYgJLGgpQrmxkUDZHGgMCgYmGfp57wib7nwoCRdRHhHddRS+SEk/PfexwV/5aU6ye11lPQfE4xOIPKyqnB1WDfTolq0sFd+Z+Nj33tRPA1DLJh4/rYZ9v+oi/1QkgUya5oqJCz27YmxnpJ8WKuCv6/5KWGGRrFCo06b4IFKY18XN4XzvSLRaLxWKxWCwWi8VisVgsFovFYrFYLBaLxWKxWCwWS7HwP9uIu00BgXrDAAAAAElFTkSuQmCC",
																	alt: "",
																	className: "h-5 w-5 object-contain"
																}), "Snaplogo"]
															}),
															turn.assistantMessage && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																className: "flex max-w-full",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																	className: "min-w-0 max-w-full rounded-lg bg-accent/60 px-3 py-2 text-[15px] leading-7 [overflow-wrap:anywhere] md:text-base",
																	children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LazyMessageResponse, { children: turn.assistantMessage })
																})
															}),
															(turn.questions?.length ?? 0) > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																className: "flex max-w-full",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
																	className: "min-w-0 max-w-full rounded-lg bg-accent/60 px-3 py-2 text-[15px] leading-7 [overflow-wrap:anywhere] md:text-base",
																	children: [
																		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																			className: "mb-2 font-medium text-foreground",
																			children: "A few quick details would help"
																		}),
																		/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ul", {
																			className: "space-y-3",
																			children: turn.questions?.map((q, qi) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
																				className: "flex items-start gap-2.5",
																				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																					className: "shrink-0 text-sm font-medium text-muted-foreground",
																					children: qi + 1
																				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: q.question })]
																			}, q.topic))
																		}),
																		turn.questionsSkipped && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																			className: "mt-2 text-xs text-muted-foreground",
																			children: "Skipped"
																		})
																	]
																})
															}),
															turn.followUp && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																className: "flex max-w-full",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																	className: "min-w-0 max-w-full rounded-lg bg-accent/60 px-3 py-2 text-[15px] leading-7 [overflow-wrap:anywhere] md:text-base",
																	children: turn.followUp === "design" ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																		className: "font-semibold text-foreground",
																		children: "Do you have any design with you?"
																	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																		className: "mt-1 text-muted-foreground",
																		children: "Helps manufacturers quote accurately — totally optional."
																	})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [askingPhone && !designStep && index === turns.length - 1 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(SourcingBrief, {
																		fields: project?.brief ?? [],
																		onSave: (fields) => setProjects((prev) => prev.map((p) => p.id === activeId ? {
																			...p,
																			brief: fields.filter((f) => f.value.trim())
																		} : p))
																	}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
																		className: "mt-1",
																		children: ["We’ll now take your packaging requirements to our manufacturer network and share quotations from multiple manufacturers within 6 hours. ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("strong", {
																			className: "font-semibold text-foreground",
																			children: "Kindly share your phone number to keep you updated."
																		})]
																	})] })
																})
															})
														]
													}, index)), busy && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
														className: "ml-auto max-w-[85%] whitespace-pre-wrap [overflow-wrap:anywhere] rounded-[20px] rounded-br-md bg-muted px-4 py-2.5 text-[15px] leading-relaxed md:text-base text-foreground",
														children: pendingQuery
													})]
												}),
												busy && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
													className: "py-3",
													role: "status",
													"aria-label": "Snaplogo is reviewing your request",
													children: [
														liveMessage && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
															className: "mb-4 flex max-w-full gap-2 sm:max-w-full sm:gap-3",
															children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
																className: "min-w-0 max-w-full rounded-lg bg-accent/60 px-3 py-2 text-[15px] leading-7 [overflow-wrap:anywhere] md:text-base",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LazyMessageResponse, { children: liveMessage })
															})
														}),
														liveQuestions.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
															className: "mb-4 flex max-w-full gap-2 sm:max-w-full sm:gap-3",
															children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
																className: "min-w-0 max-w-full rounded-lg bg-accent/60 px-3 py-2 text-[15px] leading-7 [overflow-wrap:anywhere] md:text-base",
																children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
																	className: "mb-3 font-semibold",
																	children: "A few quick details would help"
																}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
																	className: "space-y-3",
																	children: liveQuestions.map((q, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
																		className: "flex items-start gap-2.5",
																		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																			className: "shrink-0 text-sm font-medium text-muted-foreground",
																			children: i + 1
																		}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: q.question })]
																	}, q.topic))
																})]
															})
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
															className: "flex items-center gap-2 rounded-lg bg-muted/50 px-3 py-2.5 text-xs text-muted-foreground",
															children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "h-5 w-5 animate-spin text-primary" }), "Reviewing your packaging details…"]
														})
													]
												}),
												project?.submitted ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
													role: "status",
													className: "sourcing-composer mt-8 rounded-2xl border border-border bg-card p-6 md:p-8",
													children: [
														/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
															className: "flex items-start gap-4",
															children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																className: "flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[hsl(var(--sourcing-success))] text-white shadow-sm",
																children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-6 w-6" })
															}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
																className: "min-w-0 flex-1",
																children: [
																	/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
																		className: "text-2xl font-semibold tracking-tight",
																		children: "Your sourcing brief is submitted"
																	}),
																	project.phone && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
																		className: "mt-3 flex flex-wrap items-center gap-2 text-sm text-muted-foreground",
																		children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "We’ll message you on" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
																			className: "inline-flex items-center gap-1.5 rounded-full border border-border bg-background px-3 py-1 text-sm font-semibold text-foreground",
																			children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-3.5 w-3.5 text-[hsl(var(--sourcing-success))]" }), project.phone.trim().startsWith("+") ? project.phone.trim() : `+91 ${project.phone.trim()}`]
																		})]
																	}),
																	/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
																		className: "mt-3 max-w-xl text-sm leading-relaxed text-muted-foreground",
																		children: [
																			"Shortlisting from ",
																			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																				className: "font-semibold text-foreground",
																				children: "40+ vetted manufacturers"
																			}),
																			" — quotations ",
																			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																				className: "font-semibold text-foreground",
																				children: "within 6 hours"
																			}),
																			"."
																		]
																	})
																]
															})]
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
															"aria-label": "What happens next",
															className: "mt-8 grid gap-4 rounded-xl border border-border/70 bg-background/60 p-4 sm:grid-cols-3 md:p-5",
															children: [
																[
																	true,
																	"Brief received",
																	"With our sourcing team"
																],
																[
																	false,
																	"Manufacturer matching",
																	"From 40+ vetted makers"
																],
																[
																	false,
																	"Quote on WhatsApp",
																	"Details & pricing in 6 hrs"
																]
															].map(([done, label, sub], i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
																className: "flex items-start gap-2.5",
																children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																	className: `flex h-8 w-8 shrink-0 items-center justify-center rounded-full border text-xs font-semibold ${done ? "border-transparent bg-[hsl(var(--sourcing-success))] text-white" : "border-border bg-card text-muted-foreground"}`,
																	children: done ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Check, { className: "h-4 w-4" }) : i + 1
																}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
																	className: "min-w-0",
																	children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																		className: "block text-sm font-semibold",
																		children: label
																	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																		className: "mt-0.5 block text-xs leading-relaxed text-muted-foreground",
																		children: sub
																	})]
																})]
															}, label))
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)(SourcingBrief, {
															fields: project.brief ?? [],
															submitted: true,
															onSave: (fields) => setProjects((prev) => prev.map((p) => p.id === activeId ? {
																...p,
																brief: fields.filter((f) => f.value.trim())
															} : p))
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
															className: "mt-6 flex flex-col gap-3 sm:flex-row",
															children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
																onClick: startNew,
																className: "rounded-full sm:flex-none",
																children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Plus, {}), "New sourcing request"]
															})
														})
													]
												}) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [submitting && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("p", {
													role: "status",
													className: "mt-2 flex items-center gap-2 text-xs text-muted-foreground",
													children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, { className: "h-3.5 w-3.5 animate-spin" }), "Sending your request…"]
												}), hasQuestions && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
													className: "mt-1 flex justify-start",
													children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
														variant: "ghost",
														size: "sm",
														disabled: busy || submitting,
														className: "h-9 px-1 text-xs text-muted-foreground",
														onClick: () => void search("Skip the optional quotation details for now; use my packaging requirement."),
														children: ["Skip for now", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
													})
												})] })
											]
										})]
									}),
									requirementMode === "chat" && !(current || busy) && !landing && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: "mx-auto w-full max-w-[820px]",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "mt-3 grid grid-cols-3 gap-2 sm:gap-3",
											children: SOURCE_CATEGORIES.map((c) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "overflow-hidden rounded-lg border border-border bg-card text-left",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
													src: c.image,
													alt: "",
													loading: "lazy",
													className: "h-14 w-full object-cover sm:h-20"
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
													className: `flex min-h-11 w-full items-center px-2 py-1.5 text-[11px] font-semibold leading-snug sm:min-h-10 sm:px-3 sm:text-sm ${sourceCategory === c.id ? "text-primary" : "text-foreground"}`,
													children: c.label
												})]
											}, c.id))
										}), selectedSource && selectedSource.suggestions.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "mt-3 flex flex-wrap justify-center gap-2",
											children: selectedSource.suggestions.map((s) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
												type: "button",
												onClick: () => {
													setQuery((prev) => prev.trim() ? prev : `I need ${s.toLowerCase()} for my brand — `);
													input.current?.focus();
												},
												className: "rounded-full border border-border bg-card px-3.5 py-1.5 text-xs font-medium text-muted-foreground transition-colors hover:border-primary/40 hover:text-primary",
												children: s
											}, s))
										})]
									}),
									requirementMode === "form" ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [newBoxForm ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PremiumBoxForm, { onActive: () => setFormActive(true) }, formKey) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RequirementForm, {
										family: packagingFamily,
										onFamilyChange: setPackagingFamily,
										onlyFamily: boxesOnly ? "boxes" : void 0,
										reference: query,
										referencePhotos: photos,
										referenceDesigns: [],
										onActive: () => setFormActive(true)
									}, `${formKey}-${landingFamily}`), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
										role: designFormOpen ? "dialog" : void 0,
										"aria-modal": designFormOpen || void 0,
										"aria-label": designFormOpen ? "Request quotes for selected design" : void 0,
										onClick: (event) => {
											if (designFormOpen && event.target === event.currentTarget) setDesignFormOpen(false);
										},
										className: designFormOpen ? "fixed inset-0 z-50 flex justify-end bg-foreground/20 motion-safe:animate-in motion-safe:fade-in-0 motion-safe:duration-200" : "hidden",
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											className: "h-dvh w-full min-w-0 overflow-y-auto overscroll-contain bg-card text-left shadow-xl motion-safe:animate-in motion-safe:slide-in-from-right motion-safe:duration-300 sm:max-w-[560px] [&>form]:mt-0 [&>form]:rounded-none [&>form]:border-0",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-border bg-card px-4 py-2",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
													className: "text-base font-semibold sm:text-lg",
													children: "Request quotes"
												}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
													type: "button",
													variant: "ghost",
													size: "sm",
													className: "h-11 rounded-full px-3",
													onClick: () => setDesignFormOpen(false),
													children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "Back to designs"]
												})]
											}), formDesigns.length > 0 && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(RequirementForm, {
												family: designFamily,
												onFamilyChange: setDesignFamily,
												reference: designReference,
												referencePhotos: designPhotos,
												referenceDesigns: formDesigns,
												panelOpen: designFormOpen,
												onActive: () => setFormActive(true)
											})]
										})
									})] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
										className: `mx-auto w-full max-w-[820px] text-left `,
										children: [composer(!!(current || busy)), error && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
											role: "alert",
											className: "mt-2 flex items-center gap-2 rounded-lg border border-destructive/30 bg-card px-3 py-2 text-sm text-destructive",
											children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "min-w-0 flex-1",
												children: error
											}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
												variant: "ghost",
												size: "icon",
												className: "h-11 w-11 shrink-0",
												"aria-label": "Dismiss error",
												onClick: () => setError(""),
												children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {})
											})]
										})]
									}),
									!(current || busy) && !newBoxForm && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
										className: "mx-auto mt-4 max-w-[820px] text-center text-xs font-medium text-muted-foreground sm:text-sm",
										children: "Free to request · No commission · Confidential designs"
									})
								]
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(TrustStory, {}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "mx-auto mt-5 grid max-w-[1120px] items-start gap-6 pt-6 text-left sm:mt-8 sm:grid-cols-2 sm:gap-8 sm:pt-8",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: requirementMode === "form" ? "order-2" : "",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(DeferredSection, {
									className: "min-h-80",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(import_react.Suspense, {
										fallback: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
											className: "min-h-80",
											"aria-hidden": true
										}),
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ManufacturerNetwork, {})
									})
								})
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: `min-w-0 ${requirementMode === "form" ? "order-1" : ""}`,
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
									className: "text-xl font-semibold text-foreground sm:text-2xl",
									children: "Compare manufacturer quotes."
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("figure", {
									className: "mx-auto mt-4 w-full overflow-hidden rounded-lg border border-border bg-card text-left",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("figcaption", {
										className: "flex items-center justify-between border-b border-border px-4 py-2.5 text-xs",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "font-semibold text-foreground",
											children: "What you receive"
										}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "rounded-full bg-muted px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-muted-foreground",
											children: "Illustrative example"
										})]
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("table", {
										className: "w-full text-xs sm:text-sm",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("thead", {
											className: "text-muted-foreground",
											children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", { children: [
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
													className: "px-4 py-2 text-left font-medium",
													children: "Manufacturer"
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
													className: "px-2 py-2 text-right font-medium whitespace-nowrap",
													children: "Per unit"
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("th", {
													className: "px-2 py-2 text-right font-medium",
													children: "MOQ"
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("th", {
													className: "px-4 py-2 text-right font-medium whitespace-nowrap",
													children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
														className: "sm:hidden",
														children: "Lead"
													}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
														className: "hidden sm:inline",
														children: "Lead time"
													})]
												})
											] })
										}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("tbody", { children: [
											[
												"Maker A",
												"₹—",
												"1,000",
												"10 days",
												true
											],
											[
												"Maker B",
												"₹—",
												"2,000",
												"14 days",
												false
											],
											[
												"Maker C",
												"₹—",
												"500",
												"1 day",
												false
											]
										].map(([m, pr, moq, lt, best]) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("tr", {
											className: "border-t border-border",
											children: [
												/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("td", {
													className: "px-4 py-2.5 font-medium text-foreground",
													children: [m, best && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
														className: "ml-2 rounded-full bg-accent px-1.5 py-0.5 text-[10px] font-semibold text-primary",
														children: "Best fit"
													})]
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
													className: "px-2 py-2.5 text-right text-muted-foreground",
													children: pr
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
													className: "px-2 py-2.5 text-right",
													children: moq
												}),
												/* @__PURE__ */ (0, import_jsx_runtime.jsx)("td", {
													className: "px-4 py-2.5 text-right",
													children: lt
												})
											]
										}, m)) })]
									})]
								})]
							})]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
							href: "https://chat.whatsapp.com/I0vypMLz6bEKIeViw8rwh6",
							target: "_blank",
							rel: "noopener noreferrer",
							onClick: () => window.__lovableEvents?.track?.("project.whatsapp_group_opened", { placement: "card" }),
							className: "group mx-auto mt-4 flex max-w-[820px] items-center gap-3 rounded-2xl border border-[hsl(var(--sourcing-success)/0.25)] bg-[hsl(var(--sourcing-success)/0.06)] px-3.5 py-3 text-left transition-colors hover:bg-[hsl(var(--sourcing-success)/0.1)] sm:px-5",
							children: [
								/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[hsl(var(--sourcing-success))] text-white",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-5 w-5" })
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "min-w-0 flex-1",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: "block text-sm font-semibold leading-snug text-foreground sm:text-[15px]",
										children: "Brands and Manufacturers Group"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "mt-0.5 flex items-center gap-1.5 text-xs text-muted-foreground",
										children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "h-1.5 w-1.5 rounded-full bg-[hsl(var(--sourcing-success))]" }), "100+ Brands · 20+ Manufacturers"]
									})]
								}),
								/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
									className: "flex h-9 shrink-0 items-center gap-1 rounded-full bg-[hsl(var(--sourcing-success))] px-4 text-xs font-bold uppercase tracking-wide text-white",
									children: [
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "sm:hidden",
											children: "Join"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
											className: "hidden sm:inline",
											children: "Join WhatsApp community"
										}),
										/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" })
									]
								})
							]
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(DeferredSection, {
							className: "min-h-[60vh]",
							children: designGallery
						}),
						requirementMode === "chat" && sourcingQuestions
					]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("footer", {
				className: "mx-auto flex max-w-[900px] flex-wrap items-center justify-between gap-2 border-t border-border/60 px-5 py-6 text-xs text-muted-foreground md:px-10",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
					className: "flex items-center gap-3",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
							to: "/",
							"aria-label": "Snaplogo home",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Logo, { className: "h-6 md:h-6" })
						}),
						"© ",
						(/* @__PURE__ */ new Date()).getFullYear(),
						" Snaplogo · India"
					]
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("nav", {
					className: "flex flex-wrap items-center gap-1",
					"aria-label": "Site",
					children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/about",
								children: "About"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/designs",
								children: "Designs"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/blog",
								children: "Packaging guides"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/team",
								children: "Team"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Link$1, {
								to: "/privacy-policy",
								children: "Privacy"
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "ghost",
							size: "sm",
							className: "text-muted-foreground",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
								href: TEAM_WHATSAPP,
								target: "_blank",
								rel: "noopener noreferrer",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, {}), "Talk to our team"]
							})
						})
					]
				})]
			})
		] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CommunityPopup, { hidden: !!activeId || busy || formActive })]
	});
}
function CommunityPopup({ hidden }) {
	const [open, setOpen] = (0, import_react.useState)(false);
	(0, import_react.useEffect)(() => {
		if (sessionStorage.getItem("snaplogo-community-popup")) return;
		const show = () => {
			if (!sessionStorage.getItem("snaplogo-community-popup")) {
				sessionStorage.setItem("snaplogo-community-popup", "1");
				setOpen(true);
			}
		};
		const timer = window.setTimeout(show, 25e3);
		const onScroll = () => {
			const h = document.documentElement;
			if ((h.scrollTop + h.clientHeight) / h.scrollHeight > .6) show();
		};
		window.addEventListener("scroll", onScroll, { passive: true });
		return () => {
			window.clearTimeout(timer);
			window.removeEventListener("scroll", onScroll);
		};
	}, []);
	if (!open || hidden) return null;
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		role: "dialog",
		"aria-label": "Join the Snaplogo WhatsApp community",
		className: "fixed inset-x-3 bottom-3 z-50 mx-auto max-w-[320px] animate-in fade-in slide-in-from-bottom-4 rounded-2xl border border-border bg-card p-3 shadow-xl md:inset-x-auto md:right-6 md:bottom-6",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("button", {
				type: "button",
				"aria-label": "Close",
				onClick: () => {
					window.__lovableEvents?.track?.("project.whatsapp_group_opened", { placement: "popup" });
					setOpen(false);
				},
				className: "absolute right-2.5 top-2.5 rounded-full p-1 text-muted-foreground hover:bg-muted",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "h-4 w-4" })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "flex items-center gap-3 pr-6",
				children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
					className: "flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[hsl(var(--sourcing-success))] text-white",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageSquare, { className: "h-4 w-4" })
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-sm font-semibold text-foreground",
					children: "Brands and Manufacturers Group"
				}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "text-xs text-muted-foreground",
					children: "Connect with the packaging community on WhatsApp"
				})] })]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
				href: "https://chat.whatsapp.com/I0vypMLz6bEKIeViw8rwh6",
				target: "_blank",
				rel: "noopener noreferrer",
				onClick: () => setOpen(false),
				className: "mt-2.5 flex h-9 w-full items-center justify-center gap-2 rounded-full bg-[hsl(var(--sourcing-success))] text-[13px] font-bold uppercase tracking-wide text-white hover:opacity-90",
				children: ["Join free on WhatsApp ", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, { className: "h-4 w-4" })]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
				className: "mt-1.5 text-center text-[11px] text-muted-foreground",
				children: "Free · No spam · Leave anytime"
			})
		]
	});
}
//#endregion
export { SourcingAgent as t };
