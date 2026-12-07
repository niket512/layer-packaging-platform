import { lazy, Suspense } from "react";
import { createFileRoute } from "@tanstack/react-router";

// Marketplace home is only for the app. subdomain; keep it out of the box-form bundle.
const AppHome = lazy(() => import("@/pages/AppHome"));
import Index from "@/pages/Index";
import { currentHost, isAppHostname } from "@/lib/request-host";
import { seoHead } from "@/lib/seo-metadata";

// The marketplace stays on the app. subdomain; other hosts show the public brand homepage.
export const Route = createFileRoute("/")({
  head: ({ loaderData }) => seoHead("/", Boolean(loaderData?.appHost)),
  loader: () => {
    const appHost = isAppHostname(currentHost());
    return { appHost };
  },
  component: HomeRoute,
});

function HomeRoute() {
  const { appHost } = Route.useLoaderData();
  return appHost ? <Suspense fallback={null}><AppHome /></Suspense> : <Index />;
}
