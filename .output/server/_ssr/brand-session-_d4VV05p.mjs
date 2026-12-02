//#region node_modules/.nitro/vite/services/ssr/assets/brand-session-_d4VV05p.js
var KEY = "snaplogo.brand";
function getBrand() {
	try {
		return localStorage.getItem(KEY);
	} catch {
		return null;
	}
}
function setBrand(brand) {
	try {
		localStorage.setItem(KEY, brand);
	} catch {}
}
function clearBrand() {
	try {
		localStorage.removeItem(KEY);
	} catch {}
}
//#endregion
export { getBrand as n, setBrand as r, clearBrand as t };
