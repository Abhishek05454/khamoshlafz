import { ShayariDetail } from "@/components/shayari-detail";

export default async function ShayariDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ShayariDetail id={id} />;
}
