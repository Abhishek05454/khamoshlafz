"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ApiError, publicApi, type ApiPage, type Category, type Tag } from "@/lib/api";
import { useApiData } from "@/lib/use-api-data";
import { EmptyState, ErrorState, LoadingState } from "@/components/async-state";
import { Pagination } from "@/components/poetry-components";
import { ShayariListing } from "@/components/shayari-listing";

const PAGE_SIZE = 20;
type TaxonomyKind = "categories" | "tags";

export function TaxonomyIndex({ kind }: { kind: TaxonomyKind }) {
  const searchParams = useSearchParams();
  const query = searchParams.toString();
  const page = Math.max(1, Number(searchParams.get("page") ?? 1) || 1);
  const isCategory = kind === "categories";
  const items = useApiData<ApiPage<Category> | ApiPage<Tag>>(
    () => isCategory ? publicApi.listCategories(page) : publicApi.listTags(page),
    [kind, page, query],
  );
  const title = isCategory ? "Browse by feeling" : "Words that return";
  const noun = isCategory ? "themes" : "tags";
  const itemPath = isCategory ? "/categories" : "/tags";

  function hrefForPage(nextPage: number) {
    return `${itemPath}?page=${nextPage}`;
  }

  return (
    <div className="public-page taxonomy-index">
      <section className="page-intro">
        <p className="eyebrow">A small map of the collection</p>
        <h1>{title}</h1>
        <p className="intro-copy">Follow one thread into the poems. Choose among {noun} gathered by readers and writers.</p>
      </section>
      {items.status === "loading" ? <LoadingState /> : null}
      {items.status === "error" ? <ErrorState /> : null}
      {items.status === "success" && items.data.results.length === 0 ? <EmptyState title={`No ${noun} yet`} /> : null}
      {items.status === "success" && items.data.results.length ? (
        <>
          <div className="taxonomy-list">
            {items.data.results.map((item) => (
              <Link className="taxonomy-row" href={`${itemPath}/${item.id}`} key={item.id}>
                <span className="taxonomy-index-number">{String(item.id).padStart(2, "0")}</span>
                <span>{item.name}</span>
                <span className="taxonomy-arrow" aria-hidden="true">↗</span>
              </Link>
            ))}
          </div>
          <Pagination page={page} count={items.data.count} pageSize={PAGE_SIZE} hrefForPage={hrefForPage} />
        </>
      ) : null}
    </div>
  );
}

export function TaxonomyDetail({ kind, id }: { kind: TaxonomyKind; id: string }) {
  const isCategory = kind === "categories";
  const item = useApiData<Category | Tag>(
    () => isCategory ? publicApi.getCategory(id) : publicApi.getTag(id),
    [kind, id],
  );

  if (item.status === "loading") return <div className="public-page"><LoadingState /></div>;
  if (item.status === "error") {
    if (item.error instanceof ApiError && item.error.status === 404) {
      return (
        <div className="public-page detail-page">
          <Link className="back-link" href={`/${kind}`}>← Back to {kind}</Link>
          <div className="quiet-state"><span className="state-mark">∴</span><h1>This page is not here</h1><p>The {isCategory ? "theme" : "tag"} may have been removed.</p></div>
        </div>
      );
    }
    return <div className="public-page"><ErrorState message={item.error.message} /></div>;
  }

  const title = item.data.name;
  return (
    <ShayariListing
      title={title}
      eyebrow={isCategory ? "A theme in the collection" : "A word across poems"}
      intro={isCategory ? `Published shayari gathered under ${title}.` : `Published shayari connected by ${title}.`}
      fixedCategory={isCategory ? Number(id) : undefined}
      fixedTag={!isCategory ? Number(id) : undefined}
    />
  );
}
