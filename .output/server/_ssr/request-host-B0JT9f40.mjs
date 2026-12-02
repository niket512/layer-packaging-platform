import { r as getRequestHost$1 } from "./request-response-B_saQ_Op.mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/request-host-B0JT9f40.js
/** Hostname of the current request: read from the request on the server, from the address bar in the browser. */
var currentHost = () => getRequestHost$1();
var isAppHostname = (host) => host.startsWith("app.");
//#endregion
export { isAppHostname as n, currentHost as t };
