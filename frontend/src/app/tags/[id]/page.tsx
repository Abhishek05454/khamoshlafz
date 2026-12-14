import { TaxonomyDetail } from "@/components/taxonomy-pages";

export default async function TagDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <TaxonomyDetail kind="tags" id={id} />;
}
