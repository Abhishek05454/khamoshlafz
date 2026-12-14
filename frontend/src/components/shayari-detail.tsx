"use client";

import Image from "next/image";
import Link from "next/link";
import { ApiError, imageUrl, publicApi } from "@/lib/api";
import { useApiData } from "@/lib/use-api-data";
import { ErrorState, LoadingState } from "@/components/async-state";
import { TagLinks, formatDate } from "@/components/poetry-components";

export function ShayariDetail({ id }: { id: string }) {
  const detail = useApiData(async () => {
    const shayari = await publicApi.getShayari(id);
    const [category, tags] = await Promise.all([
      shayari.category ? publicApi.getCategory(shayari.category).catch(() => null) : Promise.resolve(null),
      Promise.all(shayari.tags.map((tagId) => publicApi.getTag(tagId).catch(() => null))),
    ]);
    return { shayari, category, tags: tags.filter((tag) => tag !== null) };
  }, [id]);

  if (detail.status === "loading") return <div className="public-page"><LoadingState label="Opening poem" /></div>;
  if (detail.status === "error") {
    if (detail.error instanceof ApiError && detail.error.status === 404) {
      return (
        <div className="public-page detail-page">
          <Link className="back-link" href="/shayari">← Back to the collection</Link>
          <div className="quiet-state"><span className="state-mark">∴</span><h1>This poem is not here</h1><p>It may be private, or the page may have moved.</p></div>
        </div>
      );
    }
    return <div className="public-page"><ErrorState message={detail.error.message} /></div>;
  }

  const { shayari, category, tags } = detail.data;
  const image = imageUrl(shayari.featured_image);

  return (
    <article className="public-page detail-page">
      <Link className="back-link" href="/shayari">← Back to the collection</Link>
      <header className="detail-heading">
        <p className="eyebrow">A poem in {shayari.language}</p>
        <h1>{shayari.title}</h1>
        <div className="detail-meta">
          {category ? <Link href={`/categories/${category.id}`}>{category.name}</Link> : null}
          {shayari.published_at ? <time dateTime={shayari.published_at}>{formatDate(shayari.published_at)}</time> : null}
        </div>
      </header>
      {image ? (
        <figure className="detail-image-wrap">
          <Image
            className="detail-image"
            src={image}
            alt={shayari.image_alt_text || ""}
            width={1440}
            height={960}
            unoptimized
            priority
          />
          {shayari.image_alt_text ? <figcaption>{shayari.image_alt_text}</figcaption> : null}
        </figure>
      ) : null}
      <div className="poem-reading">
        <p>{shayari.content}</p>
      </div>
      {tags.length ? (
        <aside className="detail-tags" aria-label="Poem tags">
          <p className="eyebrow">Words nearby</p>
          <TagLinks tags={tags} />
        </aside>
      ) : null}
      <div className="detail-endmark" aria-hidden="true">✳</div>
    </article>
  );
}
