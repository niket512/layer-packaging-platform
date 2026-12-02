import { i as __toESM } from "../_runtime.mjs";
import { t as cva } from "../_libs/class-variance-authority+clsx.mjs";
import { t as cn } from "./utils-C_uf36nf.mjs";
import { a as AlertDialogDescription$1, c as AlertDialogTitle$1, i as AlertDialogContent$1, n as AlertDialogAction$1, o as AlertDialogOverlay$1, r as AlertDialogCancel$1, s as AlertDialogPortal$1, t as AlertDialog$1 } from "../_libs/@radix-ui/react-alert-dialog+[...].mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
import { y as require_jsx_runtime } from "../_libs/@radix-ui/react-accordion+[...].mjs";
import { n as buttonVariants, t as Button } from "./button-DOI87J5g.mjs";
import { H as ImagePlus, K as FileText, N as LoaderCircle, Q as CornerDownLeft, mt as ArrowUp, t as X, u as Square } from "../_libs/lucide-react.mjs";
import { t as Textarea } from "./textarea-C03-A3RU.mjs";
import { n as MessageContent, r as MessageResponse, t as Message } from "./message-BNe84pO-.mjs";
import { t as nanoid } from "../_libs/nanoid.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/request-B-e5BERM.js
var import_react = /* @__PURE__ */ __toESM(require_react());
var import_jsx_runtime = require_jsx_runtime();
var AlertDialog = AlertDialog$1;
var AlertDialogPortal = AlertDialogPortal$1;
var AlertDialogOverlay = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogOverlay$1, {
	className: cn("fixed inset-0 z-50 bg-black/80 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0", className),
	...props,
	ref
}));
AlertDialogOverlay.displayName = AlertDialogOverlay$1.displayName;
var AlertDialogContent = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogPortal, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogOverlay, {}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogContent$1, {
	ref,
	className: cn("fixed left-[50%] top-[50%] z-50 grid w-full max-w-lg translate-x-[-50%] translate-y-[-50%] gap-4 border bg-background p-6 shadow-lg duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[state=closed]:slide-out-to-left-1/2 data-[state=closed]:slide-out-to-top-[48%] data-[state=open]:slide-in-from-left-1/2 data-[state=open]:slide-in-from-top-[48%] sm:rounded-lg", className),
	...props
})] }));
AlertDialogContent.displayName = AlertDialogContent$1.displayName;
var AlertDialogHeader = ({ className, ...props }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
	className: cn("flex flex-col space-y-2 text-center sm:text-left", className),
	...props
});
AlertDialogHeader.displayName = "AlertDialogHeader";
var AlertDialogFooter = ({ className, ...props }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
	className: cn("flex flex-col-reverse sm:flex-row sm:justify-end sm:space-x-2", className),
	...props
});
AlertDialogFooter.displayName = "AlertDialogFooter";
var AlertDialogTitle = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogTitle$1, {
	ref,
	className: cn("text-lg font-semibold", className),
	...props
}));
AlertDialogTitle.displayName = AlertDialogTitle$1.displayName;
var AlertDialogDescription = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogDescription$1, {
	ref,
	className: cn("text-sm text-muted-foreground", className),
	...props
}));
AlertDialogDescription.displayName = AlertDialogDescription$1.displayName;
var AlertDialogAction = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogAction$1, {
	ref,
	className: cn(buttonVariants(), className),
	...props
}));
AlertDialogAction.displayName = AlertDialogAction$1.displayName;
var AlertDialogCancel = import_react.forwardRef(({ className, ...props }, ref) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogCancel$1, {
	ref,
	className: cn(buttonVariants({ variant: "outline" }), "mt-2 sm:mt-0", className),
	...props
}));
AlertDialogCancel.displayName = AlertDialogCancel$1.displayName;
function InputGroup({ className, ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		"data-slot": "input-group",
		role: "group",
		className: cn("group/input-group border-input dark:bg-input/30 shadow-xs relative flex w-full items-center rounded-md border outline-hidden transition-[color,box-shadow]", "h-9 has-[>textarea]:h-auto", "has-[>[data-align=inline-start]]:[&>input]:pl-2", "has-[>[data-align=inline-end]]:[&>input]:pr-2", "has-[>[data-align=block-start]]:h-auto has-[>[data-align=block-start]]:flex-col has-[>[data-align=block-start]]:[&>input]:pb-3", "has-[>[data-align=block-end]]:h-auto has-[>[data-align=block-end]]:flex-col has-[>[data-align=block-end]]:[&>input]:pt-3", "has-[[data-slot=input-group-control]:focus-visible]:ring-ring has-[[data-slot=input-group-control]:focus-visible]:ring-1", "has-[[data-slot][aria-invalid=true]]:ring-destructive/20 has-[[data-slot][aria-invalid=true]]:border-destructive dark:has-[[data-slot][aria-invalid=true]]:ring-destructive/40", className),
		...props
	});
}
var inputGroupAddonVariants = cva("text-muted-foreground flex h-auto cursor-text select-none items-center justify-center gap-2 py-1.5 text-sm font-medium group-data-[disabled=true]/input-group:opacity-50 [&>kbd]:rounded-[calc(var(--radius)-5px)] [&>svg:not([class*='size-'])]:size-4", {
	variants: { align: {
		"inline-start": "order-first pl-3 has-[>button]:ml-[-0.45rem] has-[>kbd]:ml-[-0.35rem]",
		"inline-end": "order-last pr-3 has-[>button]:mr-[-0.4rem] has-[>kbd]:mr-[-0.35rem]",
		"block-start": "[.border-b]:pb-3 order-first w-full justify-start px-3 pt-3 group-has-[>input]/input-group:pt-2.5",
		"block-end": "[.border-t]:pt-3 order-last w-full justify-start px-3 pb-3 group-has-[>input]/input-group:pb-2.5"
	} },
	defaultVariants: { align: "inline-start" }
});
function InputGroupAddon({ className, align = "inline-start", ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
		role: "group",
		"data-slot": "input-group-addon",
		"data-align": align,
		className: cn(inputGroupAddonVariants({ align }), className),
		onClick: (e) => {
			if (e.target.closest("button")) return;
			e.currentTarget.parentElement?.querySelector("input")?.focus();
		},
		...props
	});
}
var inputGroupButtonVariants = cva("flex items-center gap-2 text-sm shadow-none", {
	variants: { size: {
		xs: "h-6 gap-1 rounded-[calc(var(--radius)-5px)] px-2 has-[>svg]:px-2 [&>svg:not([class*='size-'])]:size-3.5",
		sm: "h-8 gap-1.5 rounded-md px-2.5 has-[>svg]:px-2.5",
		"icon-xs": "size-6 rounded-[calc(var(--radius)-5px)] p-0 has-[>svg]:p-0",
		"icon-sm": "size-8 p-0 has-[>svg]:p-0"
	} },
	defaultVariants: { size: "xs" }
});
function InputGroupButton({ className, type = "button", variant = "ghost", size = "xs", ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
		type,
		"data-size": size,
		variant,
		className: cn(inputGroupButtonVariants({ size }), className),
		...props
	});
}
function InputGroupTextarea({ className, ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Textarea, {
		"data-slot": "input-group-control",
		className: cn("flex-1 resize-none rounded-none border-0 bg-transparent py-3 shadow-none focus-visible:ring-0 dark:bg-transparent", className),
		...props
	});
}
function Spinner({ className, ...props }) {
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LoaderCircle, {
		role: "status",
		"aria-label": "Loading",
		className: cn("size-4 animate-spin", className),
		...props
	});
}
var convertBlobUrlToDataUrl = async (url) => {
	try {
		const blob = await (await fetch(url)).blob();
		return new Promise((resolve) => {
			const reader = new FileReader();
			reader.onloadend = () => resolve(reader.result);
			reader.onerror = () => resolve(null);
			reader.readAsDataURL(blob);
		});
	} catch {
		return null;
	}
};
var PromptInputController = (0, import_react.createContext)(null);
var ProviderAttachmentsContext = (0, import_react.createContext)(null);
var useOptionalPromptInputController = () => (0, import_react.useContext)(PromptInputController);
var useOptionalProviderAttachments = () => (0, import_react.useContext)(ProviderAttachmentsContext);
var LocalAttachmentsContext = (0, import_react.createContext)(null);
var usePromptInputAttachments = () => {
	const provider = useOptionalProviderAttachments();
	const context = (0, import_react.useContext)(LocalAttachmentsContext) ?? provider;
	if (!context) throw new Error("usePromptInputAttachments must be used within a PromptInput or PromptInputProvider");
	return context;
};
var LocalReferencedSourcesContext = (0, import_react.createContext)(null);
var PromptInput = ({ className, accept, multiple, globalDrop, syncHiddenInput, maxFiles, maxFileSize, onError, onSubmit, children, ...props }) => {
	const controller = useOptionalPromptInputController();
	const usingProvider = !!controller;
	const inputRef = (0, import_react.useRef)(null);
	const formRef = (0, import_react.useRef)(null);
	const [items, setItems] = (0, import_react.useState)([]);
	const files = usingProvider ? controller.attachments.files : items;
	const [referencedSources, setReferencedSources] = (0, import_react.useState)([]);
	const filesRef = (0, import_react.useRef)(files);
	(0, import_react.useEffect)(() => {
		filesRef.current = files;
	}, [files]);
	const openFileDialogLocal = (0, import_react.useCallback)(() => {
		inputRef.current?.click();
	}, []);
	const matchesAccept = (0, import_react.useCallback)((f) => {
		if (!accept || accept.trim() === "") return true;
		return accept.split(",").map((s) => s.trim()).filter(Boolean).some((pattern) => {
			if (pattern.endsWith("/*")) {
				const prefix = pattern.slice(0, -1);
				return f.type.startsWith(prefix);
			}
			return f.type === pattern;
		});
	}, [accept]);
	const addLocal = (0, import_react.useCallback)((fileList) => {
		const incoming = [...fileList];
		const accepted = incoming.filter((f) => matchesAccept(f));
		if (incoming.length && accepted.length === 0) {
			onError?.({
				code: "accept",
				message: "No files match the accepted types."
			});
			return;
		}
		const withinSize = (f) => maxFileSize ? f.size <= maxFileSize : true;
		const sized = accepted.filter(withinSize);
		if (accepted.length > 0 && sized.length === 0) {
			onError?.({
				code: "max_file_size",
				message: "All files exceed the maximum size."
			});
			return;
		}
		setItems((prev) => {
			const capacity = typeof maxFiles === "number" ? Math.max(0, maxFiles - prev.length) : void 0;
			const capped = typeof capacity === "number" ? sized.slice(0, capacity) : sized;
			if (typeof capacity === "number" && sized.length > capacity) onError?.({
				code: "max_files",
				message: "Too many files. Some were not added."
			});
			const next = [];
			for (const file of capped) next.push({
				filename: file.name,
				id: nanoid(),
				mediaType: file.type,
				type: "file",
				url: URL.createObjectURL(file)
			});
			return [...prev, ...next];
		});
	}, [
		matchesAccept,
		maxFiles,
		maxFileSize,
		onError
	]);
	const removeLocal = (0, import_react.useCallback)((id) => setItems((prev) => {
		const found = prev.find((file) => file.id === id);
		if (found?.url) URL.revokeObjectURL(found.url);
		return prev.filter((file) => file.id !== id);
	}), []);
	const addWithProviderValidation = (0, import_react.useCallback)((fileList) => {
		const incoming = [...fileList];
		const accepted = incoming.filter((f) => matchesAccept(f));
		if (incoming.length && accepted.length === 0) {
			onError?.({
				code: "accept",
				message: "No files match the accepted types."
			});
			return;
		}
		const withinSize = (f) => maxFileSize ? f.size <= maxFileSize : true;
		const sized = accepted.filter(withinSize);
		if (accepted.length > 0 && sized.length === 0) {
			onError?.({
				code: "max_file_size",
				message: "All files exceed the maximum size."
			});
			return;
		}
		const currentCount = files.length;
		const capacity = typeof maxFiles === "number" ? Math.max(0, maxFiles - currentCount) : void 0;
		const capped = typeof capacity === "number" ? sized.slice(0, capacity) : sized;
		if (typeof capacity === "number" && sized.length > capacity) onError?.({
			code: "max_files",
			message: "Too many files. Some were not added."
		});
		if (capped.length > 0) controller?.attachments.add(capped);
	}, [
		matchesAccept,
		maxFileSize,
		maxFiles,
		onError,
		files.length,
		controller
	]);
	const clearAttachments = (0, import_react.useCallback)(() => usingProvider ? controller?.attachments.clear() : setItems((prev) => {
		for (const file of prev) if (file.url) URL.revokeObjectURL(file.url);
		return [];
	}), [usingProvider, controller]);
	const clearReferencedSources = (0, import_react.useCallback)(() => setReferencedSources([]), []);
	const add = usingProvider ? addWithProviderValidation : addLocal;
	const remove = usingProvider ? controller.attachments.remove : removeLocal;
	const openFileDialog = usingProvider ? controller.attachments.openFileDialog : openFileDialogLocal;
	const clear = (0, import_react.useCallback)(() => {
		clearAttachments();
		clearReferencedSources();
	}, [clearAttachments, clearReferencedSources]);
	(0, import_react.useEffect)(() => {
		if (!usingProvider) return;
		controller.__registerFileInput(inputRef, () => inputRef.current?.click());
	}, [usingProvider, controller]);
	(0, import_react.useEffect)(() => {
		if (syncHiddenInput && inputRef.current && files.length === 0) inputRef.current.value = "";
	}, [files, syncHiddenInput]);
	(0, import_react.useEffect)(() => {
		const form = formRef.current;
		if (!form) return;
		if (globalDrop) return;
		const onDragOver = (e) => {
			if (e.dataTransfer?.types?.includes("Files")) e.preventDefault();
		};
		const onDrop = (e) => {
			if (e.dataTransfer?.types?.includes("Files")) e.preventDefault();
			if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) add(e.dataTransfer.files);
		};
		form.addEventListener("dragover", onDragOver);
		form.addEventListener("drop", onDrop);
		return () => {
			form.removeEventListener("dragover", onDragOver);
			form.removeEventListener("drop", onDrop);
		};
	}, [add, globalDrop]);
	(0, import_react.useEffect)(() => {
		if (!globalDrop) return;
		const onDragOver = (e) => {
			if (e.dataTransfer?.types?.includes("Files")) e.preventDefault();
		};
		const onDrop = (e) => {
			if (e.dataTransfer?.types?.includes("Files")) e.preventDefault();
			if (e.dataTransfer?.files && e.dataTransfer.files.length > 0) add(e.dataTransfer.files);
		};
		document.addEventListener("dragover", onDragOver);
		document.addEventListener("drop", onDrop);
		return () => {
			document.removeEventListener("dragover", onDragOver);
			document.removeEventListener("drop", onDrop);
		};
	}, [add, globalDrop]);
	(0, import_react.useEffect)(() => () => {
		if (!usingProvider) {
			for (const f of filesRef.current) if (f.url) URL.revokeObjectURL(f.url);
		}
	}, [usingProvider]);
	const handleChange = (0, import_react.useCallback)((event) => {
		if (event.currentTarget.files) add(event.currentTarget.files);
		event.currentTarget.value = "";
	}, [add]);
	const attachmentsCtx = (0, import_react.useMemo)(() => ({
		add,
		clear: clearAttachments,
		fileInputRef: inputRef,
		files: files.map((item) => ({
			...item,
			id: item.id
		})),
		openFileDialog,
		remove
	}), [
		files,
		add,
		remove,
		clearAttachments,
		openFileDialog
	]);
	const refsCtx = (0, import_react.useMemo)(() => ({
		add: (incoming) => {
			const array = Array.isArray(incoming) ? incoming : [incoming];
			setReferencedSources((prev) => [...prev, ...array.map((s) => ({
				...s,
				id: nanoid()
			}))]);
		},
		clear: clearReferencedSources,
		remove: (id) => {
			setReferencedSources((prev) => prev.filter((s) => s.id !== id));
		},
		sources: referencedSources
	}), [referencedSources, clearReferencedSources]);
	const handleSubmit = (0, import_react.useCallback)(async (event) => {
		event.preventDefault();
		const form = event.currentTarget;
		const text = usingProvider ? controller.textInput.value : (() => {
			return new FormData(form).get("message") || "";
		})();
		if (!usingProvider) form.reset();
		try {
			const result = onSubmit({
				files: await Promise.all(files.map(async ({ id: _id, ...item }) => {
					if (item.url?.startsWith("blob:")) {
						const dataUrl = await convertBlobUrlToDataUrl(item.url);
						return {
							...item,
							url: dataUrl ?? item.url
						};
					}
					return item;
				})),
				text
			}, event);
			if (result instanceof Promise) try {
				await result;
				clear();
				if (usingProvider) controller.textInput.clear();
			} catch {}
			else {
				clear();
				if (usingProvider) controller.textInput.clear();
			}
		} catch {}
	}, [
		usingProvider,
		controller,
		files,
		onSubmit,
		clear
	]);
	const inner = /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(import_jsx_runtime.Fragment, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
		accept,
		"aria-label": "Upload files",
		className: "hidden",
		multiple,
		onChange: handleChange,
		ref: inputRef,
		title: "Upload files",
		type: "file"
	}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("form", {
		className: cn("w-full", className),
		onSubmit: handleSubmit,
		ref: formRef,
		...props,
		children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InputGroup, {
			className: "overflow-hidden",
			children
		})
	})] });
	const withReferencedSources = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LocalReferencedSourcesContext.Provider, {
		value: refsCtx,
		children: inner
	});
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(LocalAttachmentsContext.Provider, {
		value: attachmentsCtx,
		children: withReferencedSources
	});
};
var PromptInputTextarea = ({ onChange, onKeyDown, className, placeholder = "What would you like to know?", ...props }) => {
	const controller = useOptionalPromptInputController();
	const attachments = usePromptInputAttachments();
	const [isComposing, setIsComposing] = (0, import_react.useState)(false);
	const handleKeyDown = (0, import_react.useCallback)((e) => {
		onKeyDown?.(e);
		if (e.defaultPrevented) return;
		if (e.key === "Enter") {
			if (isComposing || e.nativeEvent.isComposing) return;
			if (e.shiftKey) return;
			e.preventDefault();
			const { form } = e.currentTarget;
			if ((form?.querySelector("button[type=\"submit\"]"))?.disabled) return;
			form?.requestSubmit();
		}
		if (e.key === "Backspace" && e.currentTarget.value === "" && attachments.files.length > 0) {
			e.preventDefault();
			const lastAttachment = attachments.files.at(-1);
			if (lastAttachment) attachments.remove(lastAttachment.id);
		}
	}, [
		onKeyDown,
		isComposing,
		attachments
	]);
	const handlePaste = (0, import_react.useCallback)((event) => {
		const items = event.clipboardData?.items;
		if (!items) return;
		const files = [];
		for (const item of items) if (item.kind === "file") {
			const file = item.getAsFile();
			if (file) files.push(file);
		}
		if (files.length > 0) {
			event.preventDefault();
			attachments.add(files);
		}
	}, [attachments]);
	const handleCompositionEnd = (0, import_react.useCallback)(() => setIsComposing(false), []);
	const handleCompositionStart = (0, import_react.useCallback)(() => setIsComposing(true), []);
	const controlledProps = controller ? {
		onChange: (e) => {
			controller.textInput.setInput(e.currentTarget.value);
			onChange?.(e);
		},
		value: controller.textInput.value
	} : { onChange };
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InputGroupTextarea, {
		className: cn("field-sizing-content max-h-48 min-h-16", className),
		name: "message",
		onCompositionEnd: handleCompositionEnd,
		onCompositionStart: handleCompositionStart,
		onKeyDown: handleKeyDown,
		onPaste: handlePaste,
		placeholder,
		...props,
		...controlledProps
	});
};
var PromptInputFooter = ({ className, ...props }) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InputGroupAddon, {
	align: "block-end",
	className: cn("justify-between gap-1", className),
	...props
});
var PromptInputSubmit = ({ className, variant = "default", size = "icon-sm", status, onStop, onClick, children, ...props }) => {
	const isGenerating = status === "submitted" || status === "streaming";
	let Icon = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(CornerDownLeft, { className: "size-4" });
	if (status === "submitted") Icon = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Spinner, {});
	else if (status === "streaming") Icon = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Square, { className: "size-4" });
	else if (status === "error") Icon = /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, { className: "size-4" });
	const handleClick = (0, import_react.useCallback)((e) => {
		if (isGenerating && onStop) {
			e.preventDefault();
			onStop();
			return;
		}
		onClick?.(e);
	}, [
		isGenerating,
		onStop,
		onClick
	]);
	return /* @__PURE__ */ (0, import_jsx_runtime.jsx)(InputGroupButton, {
		"aria-label": isGenerating ? "Stop" : "Submit",
		className: cn(className),
		onClick: handleClick,
		size,
		type: isGenerating && onStop ? "button" : "submit",
		variant,
		...props,
		children: children ?? Icon
	});
};
var briefFields = [
	"product",
	"quantity",
	"material",
	"city"
];
var fieldLabels = {
	product: "Product",
	quantity: "Quantity",
	material: "Material",
	city: "Delivery city"
};
var questions = {
	product: "What are you packaging?",
	quantity: "How many would you like to order?",
	material: "Which material do you prefer?",
	city: "Which city should we deliver to?"
};
var choices = {
	product: [
		"Mono cartons",
		"Corrugated boxes",
		"Pouches",
		"Rigid boxes",
		"Labels"
	],
	quantity: [
		"1,000",
		"5,000",
		"10,000",
		"25,000+"
	],
	material: [
		"Kraft",
		"Duplex board",
		"Corrugated",
		"Not sure yet"
	],
	city: [
		"Mumbai",
		"Delhi NCR",
		"Pune",
		"Chennai"
	]
};
function parseBrief(text, field) {
	const result = {};
	const lower = text.toLowerCase().trim();
	result.product = [
		[/mono\s*cartons?/, "Mono cartons"],
		[/corrugated\s*box(?:es)?|shipping\s*box(?:es)?|mailer\s*box(?:es)?/, "Corrugated boxes"],
		[/pouch(?:es)?|sachets?/, "Pouches"],
		[/rigid\s*box(?:es)?/, "Rigid boxes"],
		[/labels?|stickers?/, "Labels"]
	].find(([pattern]) => pattern.test(lower))?.[1];
	const number = lower.match(/\b(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|k)?\s*(\+)?/);
	if (number) {
		const value = Number((number[1] ?? "").replace(/,/g, "")) * (number[2]?.startsWith("lakh") ? 1e5 : number[2] === "k" ? 1e3 : 1);
		if (value > 0 && Number.isFinite(value)) result.quantity = value.toLocaleString("en-IN") + (number[3] ? "+" : "");
	}
	result.city = [
		[/\bmumbai\b/, "Mumbai"],
		[/\b(delhi(?: ncr)?|noida|gurugram|ghaziabad)\b/, "Delhi NCR"],
		[/\bpune\b/, "Pune"],
		[/\bchennai\b/, "Chennai"],
		[/\b(bengaluru|bangalore)\b/, "Bengaluru"],
		[/\bhyderabad\b/, "Hyderabad"],
		[/\bkolkata\b/, "Kolkata"],
		[/\bahmedabad\b/, "Ahmedabad"]
	].find(([pattern]) => pattern.test(lower))?.[1];
	if (/\bkraft\b/.test(lower)) result.material = "Kraft";
	else if (/\bduplex(?: board)?\b/.test(lower)) result.material = "Duplex board";
	else if (/not sure|unsure|don't know/.test(lower)) result.material = "Not sure yet";
	else if (field === "material" && /^corrugated$/i.test(text.trim())) result.material = "Corrugated";
	if (field === "city" && !result.city && /^[a-zA-Z][a-zA-Z .'-]{2,59}$/.test(text.trim()) && !/^(ww+|nothing|no|hello|hi|test|asdf|unknown)$/i.test(text.trim())) result.city = text.trim();
	return Object.fromEntries(Object.entries(result).filter(([, value]) => value));
}
function validateRequestFile(file) {
	if (file.size > 10485760) return "File is too large. The limit is 10 MB.";
	if (!/\.(png|jpe?g|webp|gif|pdf|ai)$/i.test(file.name)) return "This format isn't supported. Use PNG, JPG, PDF or AI.";
}
async function sendMessage(_history, input) {
	await new Promise((resolve) => setTimeout(resolve, 800));
	const parsed = parseBrief(input.text, input.field);
	const brief = {
		...input.brief,
		...parsed
	};
	const field = briefFields.find((key) => !brief[key]);
	const understood = Object.keys(parsed).length > 0;
	const unclear = understood || input.file ? 0 : input.unclear + 1;
	const reflection = [
		parsed.quantity,
		parsed.product?.toLowerCase(),
		parsed.material ? `in ${parsed.material.toLowerCase()}` : "",
		parsed.city ? `delivered to ${parsed.city}` : ""
	].filter(Boolean).join(", ");
	return {
		brief,
		field,
		text: `${input.file ? "Thanks. I'll share your design with the makers." : understood ? `Got it: ${reflection}.` : `I couldn't tell what "${input.text}" means.`}${field ? ` ${questions[field]}` : " Your brief is ready."}`,
		unclear,
		callback: unclear >= 2,
		complete: !field
	};
}
var REQUEST_KEY = "snaplogo.request.preview.v1";
function messageBase(role) {
	return {
		id: crypto.randomUUID(),
		role,
		createdAt: Date.now(),
		state: "sent"
	};
}
function freshRequest() {
	return {
		messages: [{
			...messageBase("assistant"),
			kind: "chips",
			field: "product",
			text: "Tell me what you’re packaging. I’ll match you with manufacturers who quote within 6 hours."
		}],
		brief: {},
		draft: "",
		field: "product",
		unclear: 0,
		step: 0
	};
}
function restoreRequest() {
	try {
		const value = JSON.parse(localStorage.getItem("snaplogo.request.preview.v1") ?? "null");
		if (value && Array.isArray(value.messages) && value.brief && typeof value.draft === "string") return {
			...value,
			messages: value.messages.filter((m) => m.kind !== "typing").map((m) => m.state === "sending" ? {
				...m,
				state: "failed"
			} : m)
		};
	} catch {}
	return freshRequest();
}
function requestReducer(state, action) {
	switch (action.type) {
		case "draft": return {
			...state,
			draft: action.text
		};
		case "reset": return freshRequest();
		case "message": return {
			...state,
			messages: [...state.messages, action.message],
			draft: ""
		};
		case "sent":
		case "failed": return {
			...state,
			messages: state.messages.map((m) => m.id === action.id ? {
				...m,
				state: action.type,
				...m.kind === "file" && action.type === "sent" ? { progress: 100 } : {}
			} : m)
		};
		case "reply": return {
			...state,
			...action.reply,
			messages: [
				...state.messages,
				action.reply.complete ? {
					...messageBase("assistant"),
					kind: "text",
					text: action.reply.text
				} : {
					...messageBase("assistant"),
					kind: "chips",
					text: action.reply.text,
					field: action.reply.field ?? "product",
					callback: action.reply.callback
				},
				...action.reply.complete ? [{
					...messageBase("assistant"),
					kind: "summary",
					brief: action.reply.brief
				}] : []
			]
		};
		case "edit": {
			const brief = { ...state.brief };
			delete brief[action.field];
			return {
				...state,
				brief,
				field: action.field,
				step: 0,
				messages: [...state.messages, {
					...messageBase("assistant"),
					kind: "chips",
					text: questions[action.field],
					field: action.field
				}]
			};
		}
		case "step": return {
			...state,
			step: action.step
		};
		case "matched": return {
			...state,
			step: 2,
			messages: state.messages.map((m) => m.id === action.id && m.kind === "status" ? {
				...m,
				complete: true,
				text: "3 manufacturers matched. Quotes arrive within 6 hours."
			} : m)
		};
	}
}
function RequestPreview() {
	const [state, dispatch] = (0, import_react.useReducer)(requestReducer, void 0, restoreRequest);
	const stateRef = (0, import_react.useRef)(state);
	stateRef.current = state;
	const [busy, setBusy] = (0, import_react.useState)(false);
	const [typing, setTyping] = (0, import_react.useState)(false);
	const [online, setOnline] = (0, import_react.useState)(true);
	const [error, setError] = (0, import_react.useState)("");
	const [attachment, setAttachment] = (0, import_react.useState)();
	const [confirm, setConfirm] = (0, import_react.useState)(false);
	const [newMessage, setNewMessage] = (0, import_react.useState)(false);
	const [selectedTime, setSelectedTime] = (0, import_react.useState)("");
	const [quotesNotice, setQuotesNotice] = (0, import_react.useState)(false);
	const shell = (0, import_react.useRef)(null);
	const thread = (0, import_react.useRef)(null);
	const input = (0, import_react.useRef)(null);
	const upload = (0, import_react.useRef)(null);
	const bottom = (0, import_react.useRef)(true);
	const failUsed = (0, import_react.useRef)(false);
	const locked = (0, import_react.useRef)(false);
	const initialIds = (0, import_react.useRef)(new Set(state.messages.map((m) => m.id)));
	const timers = (0, import_react.useRef)([]);
	const queue = (0, import_react.useRef)([]);
	const latest = state.messages.at(-1);
	const count = briefFields.filter((f) => state.brief[f]).length;
	const focus = () => input.current?.focus({ preventScroll: true });
	const schedule = (fn, delay) => {
		const timer = setTimeout(fn, delay);
		timers.current.push(timer);
		return timer;
	};
	const scrollDown = () => {
		if (thread.current) thread.current.scrollTop = thread.current.scrollHeight;
		bottom.current = true;
		setNewMessage(false);
	};
	(0, import_react.useEffect)(() => {
		try {
			localStorage.setItem(REQUEST_KEY, JSON.stringify(state));
		} catch {
			setError("This browser cannot save your chat. Keep this tab open to retain it.");
		}
	}, [state]);
	(0, import_react.useEffect)(() => {
		focus();
		const viewport = window.visualViewport;
		const resize = () => {
			shell.current?.style.setProperty("--request-height", `${viewport?.height ?? window.innerHeight}px`);
			if (bottom.current) scrollDown();
		};
		resize();
		viewport?.addEventListener("resize", resize);
		setOnline(navigator.onLine);
		const onOnline = () => setOnline(true);
		const onOffline = () => setOnline(false);
		window.addEventListener("online", onOnline);
		window.addEventListener("offline", onOffline);
		return () => {
			viewport?.removeEventListener("resize", resize);
			window.removeEventListener("online", onOnline);
			window.removeEventListener("offline", onOffline);
			timers.current.forEach(clearTimeout);
		};
	}, []);
	(0, import_react.useLayoutEffect)(() => {
		if (bottom.current) scrollDown();
		else setNewMessage(true);
	}, [state.messages, typing]);
	(0, import_react.useLayoutEffect)(() => {
		if (input.current) {
			input.current.style.height = "auto";
			input.current.style.height = `${Math.min(140, input.current.scrollHeight)}px`;
		}
	}, [state.draft]);
	const process = async (message) => {
		if (locked.current) return;
		locked.current = true;
		setBusy(true);
		const typingTimer = schedule(() => setTyping(true), 250);
		try {
			const current = stateRef.current;
			const companion = message.kind === "file" ? [...current.messages].reverse().find((m) => m.role === "user" && m.kind === "text" && m.createdAt >= message.createdAt) : void 0;
			const reply = await sendMessage(current.messages, {
				text: message.kind === "text" ? message.text : companion?.kind === "text" ? companion.text : "",
				brief: current.brief,
				field: current.field,
				unclear: current.unclear,
				file: message.kind === "file" ? message.file : void 0
			});
			dispatch({
				type: "sent",
				id: message.id
			});
			dispatch({
				type: "reply",
				reply
			});
		} catch {
			dispatch({
				type: "failed",
				id: message.id
			});
		} finally {
			clearTimeout(typingTimer);
			setTyping(false);
			setBusy(false);
			locked.current = false;
			focus();
		}
	};
	(0, import_react.useEffect)(() => {
		if (!online || busy || locked.current || queue.current.length === 0) return;
		const next = queue.current.shift();
		if (next) process(next);
	}, [online, busy]);
	const send = (text = state.draft) => {
		if (busy || !text.trim() && !attachment) return;
		const message = attachment ? {
			...messageBase("user"),
			kind: "file",
			file: attachment,
			progress: 0,
			state: "sending"
		} : {
			...messageBase("user"),
			kind: "text",
			text: text.trim(),
			state: "sending"
		};
		dispatch({
			type: "message",
			message
		});
		setAttachment(void 0);
		setError("");
		if (attachment && text.trim()) dispatch({
			type: "message",
			message: {
				...messageBase("user"),
				kind: "text",
				text: text.trim()
			}
		});
		if (!online) queue.current.push(message);
		else process(message);
		focus();
	};
	const attach = async (file) => {
		if (!file) return;
		const invalid = validateRequestFile(file);
		if (invalid) {
			setError(invalid);
			return;
		}
		let url;
		if (file.type.startsWith("image/")) url = await new Promise((resolve, reject) => {
			const reader = new FileReader();
			reader.onload = () => typeof reader.result === "string" ? resolve(reader.result) : reject();
			reader.onerror = reject;
			reader.readAsDataURL(file);
		}).catch(() => void 0);
		setAttachment({
			name: file.name,
			size: file.size,
			type: file.type,
			url
		});
		setError("");
	};
	const find = () => {
		if (state.step !== 0 || count !== 4) return;
		const message = {
			...messageBase("assistant"),
			kind: "status",
			text: "Matching your brief with manufacturers...",
			complete: false
		};
		dispatch({
			type: "message",
			message
		});
		dispatch({
			type: "step",
			step: 1
		});
		schedule(() => dispatch({
			type: "matched",
			id: message.id
		}), 3e3);
	};
	const reset = () => {
		timers.current.forEach(clearTimeout);
		queue.current = [];
		dispatch({ type: "reset" });
		setConfirm(false);
		setAttachment(void 0);
		setError("");
		setTyping(false);
		failUsed.current = false;
		focus();
	};
	return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
		ref: shell,
		className: "request-preview bg-background text-foreground",
		children: [
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)("link", {
				rel: "stylesheet",
				href: "https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:wght@700&family=Figtree:wght@400;500;600&display=swap",
				precedence: "default"
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
				className: "mx-auto flex h-full max-w-[480px] flex-col border-x border-border",
				children: [
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("header", {
						className: "flex shrink-0 items-center justify-between border-b border-border px-4 py-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
							className: "request-wordmark text-xl font-bold",
							children: ["snaplogo", /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
								className: "text-primary",
								children: "."
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
							variant: "outline",
							disabled: busy,
							onClick: () => count ? setConfirm(true) : reset(),
							className: "h-11 rounded-full text-sm",
							children: "New request"
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
						className: "shrink-0 px-4 py-3",
						"aria-label": "Request progress",
						children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)("ol", {
							className: "grid grid-cols-3 gap-2",
							children: [
								"Tell us your needs",
								"We match makers",
								"Compare quotes"
							].map((label, i) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("li", {
								"aria-current": state.step === i ? "step" : void 0,
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", { className: `mb-1.5 h-1 rounded-full ${i < state.step ? "progress-done" : i === state.step ? "bg-primary" : "bg-border"}` }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
									className: `text-[11px] font-medium ${i === state.step ? "text-foreground" : "text-muted-foreground"}`,
									children: label
								})]
							}, label))
						})
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("section", {
						"aria-label": "Your brief",
						className: "shrink-0 border-b border-border px-4 pb-3",
						children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
							className: "mb-2 flex justify-between text-xs",
							children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
								className: "font-semibold",
								children: "Your brief"
							}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
								className: "text-muted-foreground",
								children: [count, " of 4"]
							})]
						}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
							className: "grid grid-cols-2 gap-2",
							children: briefFields.map((field) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
								variant: "outline",
								disabled: !state.brief[field] || busy || state.step === 1,
								onClick: () => {
									dispatch({
										type: "edit",
										field
									});
									focus();
								},
								className: `h-auto min-h-11 justify-start whitespace-normal rounded-full px-3 py-2 text-left text-xs ${state.brief[field] ? "brief-pop border-primary/20 bg-accent text-foreground" : "brief-empty border-dashed text-muted-foreground disabled:opacity-100"}`,
								children: [fieldLabels[field], state.brief[field] ? `: ${state.brief[field]}` : ""]
							}, `${field}-${state.brief[field] ?? ""}`))
						})]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						ref: thread,
						role: "log",
						"aria-live": "polite",
						"aria-relevant": "additions",
						onScroll: () => {
							const el = thread.current;
							if (el) {
								bottom.current = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
								if (bottom.current) setNewMessage(false);
							}
						},
						className: "min-h-0 flex-1 overflow-y-auto overscroll-contain px-3 py-4",
						children: [
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								className: "mb-3 text-xs text-muted-foreground",
								children: "Snaplogo assistant"
							}),
							state.messages.map((message, index) => {
								const previous = state.messages[index - 1];
								const next = state.messages[index + 1];
								const first = previous?.role !== message.role;
								const last = next?.role !== message.role;
								return /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
									className: `message-wrapper flex items-start gap-2 ${first ? "mt-4" : "mt-1"} ${initialIds.current.has(message.id) ? "" : "new-bubble"} ${selectedTime === message.id ? "show-time" : ""}`,
									onClick: () => setSelectedTime(selectedTime === message.id ? "" : message.id),
									children: [message.role === "assistant" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
										className: `mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent text-sm font-bold text-primary ${first ? "" : "invisible"}`,
										"aria-hidden": "true",
										children: "s"
									}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Message, {
										from: message.role,
										className: "max-w-[85%] min-w-0",
										children: [
											/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(MessageContent, {
												className: `w-fit max-w-full rounded-[18px] px-3.5 py-3 text-base leading-relaxed [overflow-wrap:anywhere] ${message.role === "user" ? `user-content group-[.is-user]:rounded-[18px] group-[.is-user]:bg-foreground group-[.is-user]:text-background ${last ? "rounded-br-md" : ""}` : `border border-border bg-card ${last ? "rounded-bl-md" : ""}`}`,
												children: [
													(message.kind === "text" || message.kind === "chips" || message.kind === "error") && /* @__PURE__ */ (0, import_jsx_runtime.jsx)(MessageResponse, { children: message.text }),
													message.kind === "chips" && latest?.id === message.id && !busy && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
														role: "group",
														"aria-label": questions[message.field],
														className: "mt-2 flex flex-wrap gap-2",
														children: [
															...choices[message.field],
															...message.callback ? ["Request a callback"] : [],
															"Other"
														].map((choice) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
															variant: "outline",
															onClick: (e) => {
																e.stopPropagation();
																if (choice === "Other") focus();
																else if (choice === "Request a callback") dispatch({
																	type: "message",
																	message: {
																		...messageBase("assistant"),
																		kind: "text",
																		text: "Share your phone number in the live sourcing chat to request a callback."
																	}
																});
																else send(choice);
															},
															className: "min-h-11 rounded-full border-border bg-background px-3 text-sm font-medium",
															children: choice
														}, choice))
													}),
													message.kind === "file" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
														className: "flex min-w-0 items-center gap-2",
														children: [message.file.url ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
															src: message.file.url,
															alt: message.file.name,
															className: "h-12 w-12 rounded-lg object-cover"
														}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(FileText, { className: "h-6 w-6 shrink-0" }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
															className: "min-w-0",
															children: [
																/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
																	className: "block break-all text-sm",
																	children: message.file.name
																}),
																/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
																	className: "text-xs",
																	children: [(message.file.size / 1024 / 1024).toFixed(1), " MB"]
																}),
																message.state === "sending" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("progress", {
																	"aria-label": "Upload progress",
																	value: message.progress,
																	max: 100,
																	className: "mt-1 block h-1 w-full"
																})
															]
														})]
													}),
													message.kind === "summary" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)("h2", {
															className: "mb-2 font-bold",
															children: "Your packaging brief"
														}),
														/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dl", {
															className: "divide-y divide-border",
															children: briefFields.map((field) => /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
																className: "py-2",
																children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("dt", {
																	className: "text-xs text-muted-foreground",
																	children: fieldLabels[field]
																}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)("dd", {
																	className: "text-sm font-medium",
																	children: message.brief[field]
																})]
															}, field))
														}),
														latest?.id === message.id && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
															className: "mt-3 flex flex-wrap gap-2",
															children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
																variant: "outline",
																className: "min-h-11 rounded-full",
																onClick: () => dispatch({
																	type: "edit",
																	field: "product"
																}),
																children: "Edit brief"
															}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
																onClick: find,
																className: "min-h-11 rounded-full",
																children: "Find manufacturers"
															})]
														})
													] }),
													message.kind === "status" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", { children: message.text }), !message.complete ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("progress", {
														"aria-label": "Matching progress",
														className: "mt-3 h-1 w-full"
													}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
														variant: "outline",
														onClick: () => setQuotesNotice(true),
														className: "mt-3 min-h-11 rounded-full",
														children: "Preview sample quotes"
													})] })
												]
											}),
											message.state === "sending" && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "text-xs text-muted-foreground",
												children: "Sending..."
											}),
											message.state === "failed" && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
												className: "flex items-center gap-2 text-xs text-destructive",
												children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { children: "Message not sent" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
													variant: "outline",
													disabled: busy || !online,
													onClick: () => void process(message),
													className: "min-h-11 rounded-full",
													children: "Retry"
												})]
											}),
											/* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", {
												className: "message-time text-[10px] text-muted-foreground",
												children: new Date(message.createdAt).toLocaleTimeString("en-IN", {
													hour: "numeric",
													minute: "2-digit"
												})
											})
										]
									})]
								}, message.id);
							}),
							typing && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								role: "status",
								"aria-label": "Snaplogo is typing",
								className: "ml-9 mt-4 flex w-fit gap-1.5 rounded-[18px] rounded-bl-md border border-border bg-card px-4 py-4",
								children: [
									1,
									2,
									3
								].map((n) => /* @__PURE__ */ (0, import_jsx_runtime.jsx)("span", { className: "typing-dot h-1.5 w-1.5 rounded-full bg-muted-foreground" }, n))
							})
						]
					}),
					/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
						className: "shrink-0 border-t border-border bg-card p-3 pb-[max(12px,env(safe-area-inset-bottom))]",
						children: [
							newMessage && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("div", {
								className: "mb-2 text-center",
								children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
									variant: "outline",
									onClick: scrollDown,
									className: "min-h-11 rounded-full",
									children: "New message"
								})
							}),
							!online && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								role: "status",
								className: "mb-2 text-xs text-muted-foreground",
								children: "You're offline. Messages will send when you reconnect."
							}),
							error && /* @__PURE__ */ (0, import_jsx_runtime.jsx)("p", {
								role: "alert",
								className: "mb-2 text-sm text-destructive",
								children: error
							}),
							attachment && /* @__PURE__ */ (0, import_jsx_runtime.jsxs)("div", {
								className: "mb-2 flex items-center gap-2 rounded-lg border border-border p-2",
								children: [
									attachment.url ? /* @__PURE__ */ (0, import_jsx_runtime.jsx)("img", {
										src: attachment.url,
										alt: "Attachment preview",
										className: "h-10 w-10 rounded object-cover"
									}) : /* @__PURE__ */ (0, import_jsx_runtime.jsx)(FileText, { className: "h-5 w-5" }),
									/* @__PURE__ */ (0, import_jsx_runtime.jsxs)("span", {
										className: "min-w-0 flex-1 truncate text-xs",
										children: [
											attachment.name,
											" · ",
											(attachment.size / 1048576).toFixed(1),
											" MB"
										]
									}),
									/* @__PURE__ */ (0, import_jsx_runtime.jsx)(Button, {
										variant: "ghost",
										size: "icon",
										"aria-label": "Remove attachment",
										className: "h-11 w-11",
										onClick: () => setAttachment(void 0),
										children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(X, {})
									})
								]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(PromptInput, {
								onSubmit: () => send(),
								className: "[&>[data-slot=input-group]]:rounded-[18px] [&>[data-slot=input-group]]:bg-background",
								children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(PromptInputTextarea, {
									ref: input,
									value: state.draft,
									rows: 1,
									onChange: (e) => dispatch({
										type: "draft",
										text: e.target.value
									}),
									onKeyDown: (e) => {
										if (e.key === "Enter" && matchMedia("(pointer: coarse)").matches) {
											e.preventDefault();
											const node = e.currentTarget;
											const start = node.selectionStart;
											dispatch({
												type: "draft",
												text: state.draft.slice(0, start) + "\n" + state.draft.slice(node.selectionEnd)
											});
											requestAnimationFrame(() => node.setSelectionRange(start + 1, start + 1));
										}
									},
									placeholder: "Describe your packaging, or tap an option above",
									className: "min-h-11 max-h-[140px] resize-none text-base",
									"aria-label": "Packaging message"
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(PromptInputFooter, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(Button, {
									variant: "ghost",
									type: "button",
									disabled: busy,
									onClick: () => upload.current?.click(),
									className: "h-11 px-2 text-sm text-muted-foreground",
									children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(ImagePlus, { className: "h-4 w-4" }), "Upload design"]
								}), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(PromptInputSubmit, {
									"aria-label": "Send message",
									status: busy ? "submitted" : "ready",
									disabled: busy || !state.draft.trim() && !attachment,
									className: "h-11 w-11 rounded-full",
									children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(ArrowUp, { className: "h-5 w-5" })
								})] })]
							}),
							/* @__PURE__ */ (0, import_jsx_runtime.jsx)("input", {
								type: "file",
								ref: upload,
								hidden: true,
								accept: ".png,.jpg,.jpeg,.webp,.gif,.pdf,.ai",
								onChange: (e) => {
									attach(e.target.files?.[0]);
									e.target.value = "";
								}
							})
						]
					})
				]
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialog, {
				open: confirm,
				onOpenChange: setConfirm,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogContent, {
					className: "request-preview h-auto bg-card text-foreground",
					children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogHeader, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogTitle, { children: "Start a new request?" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogDescription, { children: "Your current conversation and brief will be cleared." })] }), /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogFooter, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogCancel, { children: "Keep request" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogAction, {
						onClick: reset,
						children: "New request"
					})] })]
				})
			}),
			/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialog, {
				open: quotesNotice,
				onOpenChange: setQuotesNotice,
				children: /* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogContent, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsxs)(AlertDialogHeader, { children: [/* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogTitle, { children: "Quotes coming next" }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogDescription, { children: "The quote preview will be added after your chat feedback." })] }), /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogFooter, { children: /* @__PURE__ */ (0, import_jsx_runtime.jsx)(AlertDialogAction, { children: "Continue" }) })] })
			})
		]
	});
}
var SplitComponent = RequestPreview;
//#endregion
export { SplitComponent as component };
