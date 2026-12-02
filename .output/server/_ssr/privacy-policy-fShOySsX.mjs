import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { t as Button } from "./button-DOI87J5g.mjs";
import { t as Link$1 } from "./router-compat-CAufiT0y.mjs";
import { _t as ArrowLeft } from "../_libs/lucide-react.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/privacy-policy-fShOySsX.js
var import_jsx_runtime = require_jsx_runtime();
var sections = [
	{
		heading: "What we collect",
		body: [
			"When you submit a sourcing request, we collect the details you share with us: your packaging requirements, any design files or photos you upload, and your WhatsApp number so our team can reach you.",
			"If you sign in to our procurement dashboard, we also store your account details (such as your email address) and the procurement records you create, such as enquiries, quotes and purchase orders.",
			"Your sourcing conversations are stored on your device and securely saved as you send messages, including before you share a contact number. Only authorised Snaplogo administrators can review these chats to coordinate sourcing and improve support; other visitors cannot see them.",
			"We measure sourcing steps reached, scroll depth and catalogue designs viewed, opened or selected using a random browser-session identifier. These measurements include broad device and traffic-source categories, but exclude messages, photos, phone numbers, full referring URLs and advertising click identifiers. Only authorised administrators can view these measurements; we use them to understand incomplete visits and improve the sourcing experience."
		]
	},
	{
		heading: "How we use it",
		body: [
			"We use your brief and contact details to match you with suitable packaging manufacturers and to share quotations with you on WhatsApp.",
			"We may share your requirements with relevant manufacturers so they can prepare a quotation. We do not sell your personal information to anyone.",
			"We may use your contact details to follow up on your request and to tell you about Snaplogo services that are relevant to you."
		]
	},
	{
		heading: "Advertising tags",
		body: ["Our pages load the Google tag (Google Ads) and the Reddit Pixel so we can tell which ads lead to saved enquiries. These tools may set cookies and receive page visits and a lead event when an enquiry is saved, which may include a one-way hashed form of your phone number; we do not send them your messages or photos."]
	},
	{
		heading: "How long we keep it",
		body: ["We keep your sourcing requests and account records for as long as needed to serve you and to run our business. You can ask us to delete your information at any time."]
	},
	{
		heading: "Your choices",
		body: ["You can clear your on-device conversation history from your browser at any time.", "You can ask us to correct or delete the information we hold about you by writing to us using the contact details below."]
	},
	{
		heading: "Contact",
		body: ["Snaplogo is operated from India. For any privacy question or request, email us at contact@snapit.club or message us on WhatsApp at +91 74249 60090."]
	}
];
function PrivacyPolicy() {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		className: "min-h-screen bg-background text-foreground",
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("main", {
			className: "mx-auto max-w-[720px] px-5 py-10 md:py-16",
			children: [
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
					asChild: true,
					variant: "ghost",
					size: "sm",
					className: "mb-6 -ml-2 text-muted-foreground",
					children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Link$1, {
						to: "/",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowLeft, {}), "Back to Snaplogo"]
					})
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h1", {
					className: "text-3xl font-bold tracking-tight md:text-4xl",
					children: "Privacy Policy"
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-3 text-sm text-muted-foreground",
					children: "This policy explains what information Snaplogo collects when you use our packaging sourcing platform, and how we use it."
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
					className: "mt-10 space-y-8",
					children: sections.map((section) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
						className: "text-lg font-semibold",
						children: section.heading
					}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "mt-2 space-y-2 text-[15px] leading-relaxed text-muted-foreground",
						children: section.body.map((paragraph) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: paragraph }, paragraph))
					})] }, section.heading))
				}),
				/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
					className: "mt-12 border-t border-border/60 pt-6 text-xs text-muted-foreground",
					children: "We may update this policy from time to time. The latest version is always available on this page."
				})
			]
		})
	});
}
var SplitComponent = PrivacyPolicy;
//#endregion
export { SplitComponent as component };
