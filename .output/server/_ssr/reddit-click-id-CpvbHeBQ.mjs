//#region node_modules/.nitro/vite/services/ssr/assets/reddit-click-id-CpvbHeBQ.js
/** Reddit IDs are opaque: preserve genuine URL values, never fabricate a match key. */
function usableRedditClickId(value) {
	if (typeof value !== "string" || !value || value.length > 500 || /\s/.test(value)) return void 0;
	if (value.toLowerCase() === "lovable_test_click") return void 0;
	return value;
}
function redditClickMatch(value) {
	const clickId = usableRedditClickId(value);
	return clickId ? { click_id: clickId } : {};
}
//#endregion
export { usableRedditClickId as n, redditClickMatch as t };
