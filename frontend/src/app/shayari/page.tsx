import { Suspense } from "react";
import { LoadingState } from "@/components/async-state";
import { ShayariListing } from "@/components/shayari-listing";

export default function ShayariPage() {
  return (
    <Suspense fallback={<div className="public-page"><LoadingState /></div>}>
      <ShayariListing />
    </Suspense>
  );
}
