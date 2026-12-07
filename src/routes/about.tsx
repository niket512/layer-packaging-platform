import { createFileRoute } from "@tanstack/react-router";
import SourcingAgent from "@/pages/SourcingAgent";
import { initialFormVariant } from "@/lib/form-variant";
import { seoHead } from "@/lib/seo-metadata";

export const Route = createFileRoute("/about")({
  head: () => seoHead("/about"),
  loader: () => ({ formVariant: initialFormVariant() }),
  component: AboutRoute,
});

function AboutRoute() {
  const { formVariant } = Route.useLoaderData();
  return <SourcingAgent requirementMode="form" initialFormVariant={formVariant} />;
}
