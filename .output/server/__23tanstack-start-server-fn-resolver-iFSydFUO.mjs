//#region node_modules/.nitro/vite/services/ssr/assets/__23tanstack-start-server-fn-resolver-iFSydFUO.js
var manifest = {
	"4576f70be9091ecc765eeb0fb46002a6a3a5e9440f775d4d9744de1c9f1244cc": {
		functionName: "procureAi_createServerFn_handler",
		importer: () => import("./_ssr/procure-ai.functions-CculC6_f.mjs")
	},
	"d48d827af9139b71ed0cb791321cabb8d0f981b5cb82c314650eba154262403b": {
		functionName: "extractCatalogue_createServerFn_handler",
		importer: () => import("./_ssr/extract-catalogue.functions-BK3NoCxJ.mjs")
	},
	"d4a92b4f19cd1811dd9af5a22da135bf8d97d754fbfade114cf25f10b8e47f78": {
		functionName: "reportRedditLead_createServerFn_handler",
		importer: () => import("./_ssr/reddit-capi.functions-D5UIJbnE.mjs")
	}
};
async function getServerFnById(id, access) {
	const serverFnInfo = manifest[id];
	if (!serverFnInfo) throw new Error("Server function info not found for " + id);
	const fnModule = serverFnInfo.module ??= await serverFnInfo.importer();
	if (!fnModule) throw new Error("Server function module not resolved for " + id);
	const action = fnModule[serverFnInfo.functionName];
	if (!action) throw new Error("Server function module export not resolved for serverFn ID: " + id);
	return action;
}
//#endregion
export { getServerFnById as t };
