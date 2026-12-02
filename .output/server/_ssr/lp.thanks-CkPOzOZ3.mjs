import { i as __toESM } from "../_runtime.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { O as MessageCircle, X as Download, gt as ArrowRight, rt as CircleCheck } from "../_libs/lucide-react.mjs";
import { c as useLpTracking, s as lpTrack } from "./lp-tracking-Dyj6bb6L.mjs";
import { f as storeLpReceipt, i as LP_PHONE, l as lpWhatsAppUrl, r as LP_DISPLAY_PHONE, t as LP_BOXES } from "./lp-model-DeS5IjCc.mjs";
import { t as LpHeader } from "./LpHeader-CIuzxhND.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/lp.thanks-CkPOzOZ3.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
/** Conversion labels are trusted deployment configuration, never search terms or URL inputs. */
function canFireLpConversion(receipt, sendTo) {
	return Boolean(receipt.leadId && receipt.pending && !receipt.internal && /^AW-\d+\/[A-Za-z0-9_-]+$/.test(sendTo));
}
function LpThanksPage() {
	const [receipt, setReceipt] = (0, import_react.useState)(null);
	const [loaded, setLoaded] = (0, import_react.useState)(false);
	const consumed = (0, import_react.useRef)(false);
	const lastStep = () => "saved";
	useLpTracking(receipt?.version ?? "a", "/lp/thanks", lastStep);
	(0, import_react.useEffect)(() => {
		if (consumed.current) return;
		consumed.current = true;
		let saved = null;
		try {
			saved = JSON.parse(sessionStorage.getItem("snaplogo.lp.thanks") ?? "null");
		} catch {}
		if (saved && saved.leadId && saved.draft && (saved.version === "a" || saved.version === "b")) {
			setReceipt(saved);
			const sendTo = {
				"BASE_URL": "/",
				"DEV": false,
				"MODE": "production",
				"PROD": true,
				"SSR": true,
				"TSS_DEV_SERVER": "false",
				"TSS_DEV_SSR_STYLES_BASEPATH": "/",
				"TSS_DEV_SSR_STYLES_ENABLED": "true",
				"TSS_DISABLE_CSRF_MIDDLEWARE_WARNING": "false",
				"TSS_INLINE_CSS_ENABLED": "false",
				"TSS_ROUTER_BASEPATH": "",
				"TSS_SERVER_FN_BASE": "/_serverFn/",
				"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_BROWSER_KEY": "AIzaSyBmvJph4LmrbtW7skeczzpBIyb9WWzFKo4",
				"VITE_LOVABLE_CONNECTOR_GOOGLE_MAPS_TRACKING_ID": "ba8e6e1c5074aad4b30333923137374d",
				"VITE_SUPABASE_PROJECT_ID": "hzuyphifvqlvthkglwpn",
				"VITE_SUPABASE_PUBLISHABLE_KEY": "sb_publishable_U3075pNJOsxNTzNfxkp_Iw_qiKgBv3j",
				"VITE_SUPABASE_URL": "https://c--183821e8-8ea2-441b-a704-3bab9c0246e6-prod.lovable.cloud"
			}["VITE_LP_GOOGLE_ADS_SEND_TO"] ?? "";
			if (canFireLpConversion(saved, sendTo)) {
				const w = window;
				(w.gtag ?? ((...args) => {
					w.dataLayer ??= [];
					w.dataLayer.push(args);
				}))("event", "conversion", {
					send_to: sendTo,
					transaction_id: saved.leadId
				});
			}
			try {
				storeLpReceipt({
					...saved,
					pending: false
				});
			} catch {}
		}
		setLoaded(true);
	}, []);
	const saveNumber = () => {
		const vcard = `BEGIN:VCARD\r\nVERSION:3.0\r\nFN:Snaplogo\r\nORG:Snaplogo\r\nTEL;TYPE=CELL:+${LP_PHONE}\r\nEND:VCARD\r\n`;
		const url = URL.createObjectURL(new Blob([vcard], { type: "text/vcard" }));
		const a = document.createElement("a");
		a.href = url;
		a.download = "Snaplogo.vcf";
		a.click();
		URL.revokeObjectURL(url);
		lpTrack("cta_click", {
			location: "thanks",
			action: "save_number"
		});
	};
	const chosen = LP_BOXES.find((b) => b.id === receipt?.draft.box);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		className: "lp-page",
		id: "top",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(LpHeader, {}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("main", {
				className: "lp-inner lp-thanks-main",
				children: !receipt ? /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", { children: loaded ? "Your box quotes start here" : "Checking your request…" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Submit your box type, quantity and WhatsApp number to request quotes." }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						asChild: true,
						className: "lp-primary",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
							href: "/lp/a",
							children: ["Get quotes", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
						})
					})
				] }) : /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
						className: "lp-received",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(CircleCheck, { size: 20 }), "Saved"]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", { children: "Request received" }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: "Your request is received. We will contact you soon. First quotes in about 6 hours." }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
						asChild: true,
						className: "lp-primary",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
							href: lpWhatsAppUrl(receipt.draft),
							target: "_blank",
							rel: "noreferrer",
							onClick: () => lpTrack("whatsapp_click", { location: "thanks_confirm" }),
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {}), "Chat With Our Team"]
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "lp-note lp-centred",
						children: "Sends your request ID. Takes about 10 seconds."
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						className: "lp-thanks-summary",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "Your request" }),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-summary-row",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Box type" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: chosen?.title })]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-summary-row",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Quantity" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("b", { children: receipt.draft.quantity })]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-summary-row",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "WhatsApp" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("b", { children: ["+91 ", receipt.draft.phone] })]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-summary-row",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Request ID" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("b", { children: ["SL-", receipt.leadId.slice(0, 8).toUpperCase()] })]
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "What happens next" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "lp-how-grid lp-thanks-steps",
							children: [
								["Snaplogo shares your quotes on WhatsApp", `Questions? Our number is ${LP_DISPLAY_PHONE}.`],
								["We confirm your request", "Keep ready: box size, print/design and budget."],
								["Quotes arrive on WhatsApp", "Quotes reach your WhatsApp within 6 hours of the call."]
							].map(([title, text], i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "lp-how-item",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: "lp-number",
									children: i + 1
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h3", { children: title }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: text })] })]
							}, title))
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "lp-note",
							children: "Keep our number handy for questions about your request."
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
							variant: "outline",
							className: "lp-save-contact",
							onClick: saveNumber,
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Download, {}), "Save our number"]
						})
					] }),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", { children: [
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", { children: "While you wait" }),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "link",
							className: "lp-link",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
								href: "/manufacturer-network",
								target: "_blank",
								rel: "noreferrer",
								children: ["Browse listed manufacturers", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "lp-note",
							children: "Factories across India, by city and box type."
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "link",
							className: "lp-link",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
								href: "/designs",
								target: "_blank",
								rel: "noreferrer",
								children: ["Explore box designs", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowRight, {})]
							})
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
							className: "lp-note",
							children: "Save ideas to send with your request."
						}),
						/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							asChild: true,
							variant: "link",
							className: "lp-link",
							children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("a", {
								href: lpWhatsAppUrl(receipt.draft),
								target: "_blank",
								rel: "noreferrer",
								onClick: () => lpTrack("whatsapp_click", { location: "thanks_photos" }),
								children: ["Send box photos on WhatsApp", /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageCircle, {})]
							})
						})
					] })
				] })
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("footer", {
				className: "lp-footer",
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
					className: "lp-inner",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
						className: "lp-note",
						children: "© 2026 Snaplogo · India"
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("a", {
						href: "/privacy-policy",
						target: "_blank",
						rel: "noreferrer",
						children: "Privacy"
					})]
				})
			})
		]
	});
}
var SplitComponent = LpThanksPage;
//#endregion
export { SplitComponent as component };
