import { i as __toESM } from "../_runtime.mjs";
import { n as supabase } from "./client-C_2YsBK2.mjs";
import { u as require_react } from "../_libs/@floating-ui/react-dom+[...].mjs";
//#region node_modules/.nitro/vite/services/ssr/assets/use-auth-CTqkpoEB.js
var import_react = /* @__PURE__ */ __toESM(require_react());
function useAuth() {
	const [user, setUser] = (0, import_react.useState)(null);
	const [role, setRole] = (0, import_react.useState)(null);
	const [loading, setLoading] = (0, import_react.useState)(true);
	const loadRole = (0, import_react.useCallback)(async (u) => {
		if (!u) {
			setRole(null);
			return;
		}
		const { data } = await supabase.from("user_roles").select("role").eq("user_id", u.id).in("role", ["founder", "supplier"]).maybeSingle();
		setRole(data?.role ?? null);
	}, []);
	(0, import_react.useEffect)(() => {
		const { data: sub } = supabase.auth.onAuthStateChange((_e, session) => {
			const u = session?.user ?? null;
			setUser(u);
			setTimeout(() => void loadRole(u).finally(() => setLoading(false)), 0);
		});
		supabase.auth.getSession().then(({ data }) => {
			const u = data.session?.user ?? null;
			setUser(u);
			loadRole(u).finally(() => setLoading(false));
		});
		return () => sub.subscription.unsubscribe();
	}, [loadRole]);
	const chooseRole = async (r, company) => {
		if (!user) return;
		const { error } = await supabase.from("user_roles").insert({
			user_id: user.id,
			role: r
		});
		if (error) throw error;
		await supabase.from("profiles").upsert({
			id: user.id,
			company: company || null,
			display_name: user.email
		});
		setRole(r);
	};
	return {
		user,
		role,
		loading,
		chooseRole,
		refreshRole: () => loadRole(user)
	};
}
//#endregion
export { useAuth as t };
