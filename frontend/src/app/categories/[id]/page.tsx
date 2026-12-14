import { TaxonomyDetail } from "@/components/taxonomy-pages";

export default async function CategoryDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <TaxonomyDetail kind="categories" id={id} />;
}
