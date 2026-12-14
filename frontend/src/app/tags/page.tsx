import { Suspense } from "react";
import { LoadingState } from "@/components/async-state";
import { TaxonomyIndex } from "@/components/taxonomy-pages";

export default function TagsPage() {
  return (
    <Suspense fallback={<div className="public-page"><LoadingState /></div>}>
      <TaxonomyIndex kind="tags" />
    </Suspense>
  );
}
