"use client";

import { FormEvent } from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { ApiError, publicApi, type ShayariFilters } from "@/lib/api";
import { useApiData } from "@/lib/use-api-data";
import { Pagination, ShayariCard } from "@/components/poetry-components";
import { EmptyState, ErrorState, LoadingState } from "@/components/async-state";

const PAGE_SIZE = 20;

type ListingProps = {
  title?: string;
  eyebrow?: string;
  intro?: string;
  fixedCategory?: number;
  fixedTag?: number;
};

export function ShayariListing({
  title = "The collection",
  eyebrow = "Read at your own pace",
  intro = "A page for every mood. Search a phrase, follow a theme, or let the next poem find you.",
  fixedCategory,
  fixedTag,
}: ListingProps) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const queryKey = searchParams.toString();
  const selectedTags = fixedTag ? [String(fixedTag)] : searchParams.getAll("tag");
  const search = searchParams.get("search") ?? "";
  const category = fixedCategory?.toString() ?? searchParams.get("category") ?? "";
  const language = searchParams.get("language") ?? "";
  const ordering = searchParams.get("ordering") === "oldest" ? "oldest" : "newest";
  const page = Math.max(1, Number(searchParams.get("page") ?? 1) || 1);

  const items = useApiData(() => {
    const filters: ShayariFilters = {
      search,
      category: category || undefined,
      tags: selectedTags,
      language,
      ordering,
      page,
      page_size: PAGE_SIZE,
    };
    return publicApi.listShayari(filters);
  }, [queryKey, search, category, language, ordering, page, fixedTag, selectedTags.join(",")]);

  const taxonomies = useApiData(
    () => Promise.all([publicApi.listCategories(1, 100), publicApi.listTags(1, 100)]),
    [],
  );

  function updateUrl(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formData = new FormData(event.currentTarget);
    const query = new URLSearchParams();
    const nextSearch = String(formData.get("search") ?? "").trim();
    const nextCategory = fixedCategory?.toString() ?? String(formData.get("category") ?? "");
    const nextLanguage = String(formData.get("language") ?? "").trim();
    const nextOrdering = String(formData.get("ordering") ?? "newest");
    const nextTags = fixedTag ? [String(fixedTag)] : formData.getAll("tag").map(String);

    if (nextSearch) query.set("search", nextSearch);
    if (nextCategory) query.set("category", nextCategory);
    nextTags.forEach((tag) => query.append("tag", tag));
    if (nextLanguage) query.set("language", nextLanguage);
    if (nextOrdering !== "newest") query.set("ordering", nextOrdering);
    const serialized = query.toString();
    router.push(serialized ? `${pathname}?${serialized}` : pathname);
  }

  function hrefForPage(nextPage: number) {
    const query = new URLSearchParams(queryKey);
    query.set("page", String(nextPage));
    return `${pathname}?${query.toString()}`;
  }

  const categoryNames = taxonomies.status === "success"
    ? new Map(taxonomies.data[0].results.map((item) => [item.id, item.name]))
    : new Map<number, string>();
  return (
    <div className="public-page listing-page">
      <section className="page-intro">
        <p className="eyebrow">{eyebrow}</p>
        <h1>{title}</h1>
        <p className="intro-copy">{intro}</p>
      </section>

      <form className="filter-sheet" onSubmit={updateUrl}>
        <div className="filter-search">
          <label htmlFor="poem-search">Search the words</label>
          <input id="poem-search" name="search" type="search" placeholder="A line, a feeling, a title" defaultValue={search} />
        </div>
        <div className="filter-grid">
          <div className="filter-field">
            <label htmlFor="category-filter">Theme</label>
              <select id="category-filter" name="category" key={queryKey} defaultValue={category} disabled={Boolean(fixedCategory)}>
              <option value="">All themes</option>
              {taxonomies.status === "success" ? taxonomies.data[0].results.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              )) : null}
            </select>
            {fixedCategory ? <input type="hidden" name="category" value={fixedCategory} /> : null}
          </div>
          <div className="filter-field">
            <label htmlFor="tag-filter">Tags <span>(choose more than one)</span></label>
            <select
              id="tag-filter"
              name="tag"
              multiple
              key={queryKey}
              defaultValue={selectedTags}
              disabled={Boolean(fixedTag)}
            >
              {taxonomies.status === "success" ? taxonomies.data[1].results.map((item) => (
                <option key={item.id} value={item.id}>{item.name}</option>
              )) : null}
            </select>
            {fixedTag ? <input type="hidden" name="tag" value={fixedTag} /> : null}
          </div>
          <div className="filter-field">
            <label htmlFor="language-filter">Language</label>
            <input id="language-filter" name="language" placeholder="e.g. ur, en-US" defaultValue={language} />
          </div>
          <div className="filter-field">
            <label htmlFor="ordering-filter">Order</label>
            <select id="ordering-filter" name="ordering" defaultValue={ordering}>
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
            </select>
          </div>
        </div>
        <div className="filter-actions">
          <button className="button-ink" type="submit">Find poems <span aria-hidden="true">↗</span></button>
          <Link className="text-link" href={fixedCategory || fixedTag ? "/shayari" : pathname}>Clear filters</Link>
        </div>
      </form>

      <div className="listing-heading-row">
        <p className="eyebrow">{items.status === "success" ? `${items.data.count} poems` : "The reading room"}</p>
        {taxonomies.status === "success" ? <span className="result-note">Themes and tags open a smaller path through the collection.</span> : null}
      </div>

      {items.status === "loading" ? <LoadingState label="Loading poems" /> : null}
      {items.status === "error" ? (
        items.error instanceof ApiError && items.error.status === 404
          ? <EmptyState title="No poems on this page" message="Try another page or clear a filter." />
          : <ErrorState message={items.error.message} />
      ) : null}
      {items.status === "success" && items.data.results.length === 0 ? (
        <EmptyState title="No poems found" message="Try a different search or loosen one of the filters." />
      ) : null}
      {items.status === "success" && items.data.results.length ? (
        <>
          <div className="poem-grid listing-grid">
            {items.data.results.map((item, index) => (
              <ShayariCard
                item={item}
                index={index}
                key={item.id}
                categoryName={item.category ? categoryNames.get(item.category) : undefined}
                relatedTags={item.tags.map((id) => taxonomies.status === "success" ? taxonomies.data[1].results.find((tag) => tag.id === id) : undefined).filter((tag) => tag !== undefined)}
              />
            ))}
          </div>
          <Pagination
            page={page}
            count={items.data.count}
            pageSize={PAGE_SIZE}
            hrefForPage={hrefForPage}
          />
        </>
      ) : null}
    </div>
  );
}
