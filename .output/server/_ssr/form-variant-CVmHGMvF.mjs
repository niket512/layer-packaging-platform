import { i as getRequestUrl, s as setCookie$1, t as getCookie } from "./request-response-B_saQ_Op.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/form-variant-CVmHGMvF.js
/** Cookie mirror of the sticky homepage form split, so the server renders the same version the browser shows. */
var FORM_VARIANT_COOKIE = "snaplogo_form_variant";
var ONE_YEAR = 31536e3;
var asVariant = (value) => value === "v2" || value === "classic" ? value : null;
var initialFormVariant = () => {
	const variant = new URL(getRequestUrl()).searchParams.get("form") === "classic" ? "classic" : "v2";
	if (asVariant(getCookie("snaplogo_form_variant")) !== "v2") setCookie$1(FORM_VARIANT_COOKIE, "v2", {
		path: "/",
		maxAge: ONE_YEAR,
		sameSite: "lax"
	});
	return variant;
};
/** Keeps the browser copies (localStorage and cookie) aligned with the version shown. */
function rememberFormVariant(variant) {
	try {
		localStorage.setItem("snaplogo.form.variant", "v2");
	} catch {}
	document.cookie = `${FORM_VARIANT_COOKIE}=v2; path=/; max-age=${ONE_YEAR}; samesite=lax`;
}
//#endregion
export { rememberFormVariant as n, initialFormVariant as t };
