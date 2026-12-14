"use client";

import Link from "next/link";
import { useApiData } from "@/lib/use-api-data";
import { publicApi } from "@/lib/api";
import { CategoryLinks, ShayariCard, TagLinks } from "@/components/poetry-components";
import { EmptyState, ErrorState, LoadingState } from "@/components/async-state";

export function PublicHome() {
  const content = useApiData(
    () => Promise.all([
      publicApi.listShayari({ page_size: 4, ordering: "newest" }),
      publicApi.listFeaturedShayari({ page_size: 2, ordering: "newest" }),
      publicApi.listCategories(1, 100),
      publicApi.listTags(1, 100),
    ]),
    [],
  );

  return (
    <div className="public-page home-page">
      <section className="home-opening">
        <div className="opening-copy-column">
          <p className="eyebrow">A gathering of quiet words</p>
          <h1>Read slowly.<br /><em>Feel deeply.</em></h1>
          <p className="opening-deck">A home for shayari, small truths, and the feelings that find their voice in verse.</p>
        </div>
        <form className="home-search" action="/shayari" role="search">
          <label htmlFor="home-search">Find a feeling, a line, a word</label>
          <div className="search-line">
            <input id="home-search" name="search" type="search" placeholder="Try ‘moonlight’" />
            <button type="submit" aria-label="Search poems">↗</button>
          </div>
          <span className="search-caption">Search the words, not just the titles.</span>
        </form>
        <span className="opening-side-note" aria-hidden="true">A place between silence and song</span>
      </section>

      {content.status === "loading" ? <LoadingState /> : null}
      {content.status === "error" ? <ErrorState /> : null}
      {content.status === "success" ? (
        <>
          {(() => {
            const categoryNames = new Map(content.data[2].results.map((item) => [item.id, item.name]));
            const tagNames = new Map(content.data[3].results.map((item) => [item.id, item]));
            return (
              <>
          {content.data[1].results.length ? (
            <section className="featured-band" aria-labelledby="featured-heading">
              <div className="section-heading section-heading-split">
                <div>
                  <p className="eyebrow">Kept close</p>
                  <h2 id="featured-heading">Featured words</h2>
                </div>
                <Link className="text-link" href="/shayari">Read the collection <span aria-hidden="true">↗</span></Link>
              </div>
              <div className="poem-grid featured-grid">
                {content.data[1].results.map((item, index) => (
                  <ShayariCard
                    item={item}
                    index={index}
                    key={item.id}
                    categoryName={item.category ? categoryNames.get(item.category) : undefined}
                    relatedTags={item.tags.map((id) => tagNames.get(id)).filter((tag) => tag !== undefined)}
                  />
                ))}
              </div>
            </section>
          ) : null}

          <section className="latest-section" aria-labelledby="latest-heading">
            <div className="section-heading section-heading-split">
              <div>
                <p className="eyebrow">Fresh from the page</p>
                <h2 id="latest-heading">Recent shayari</h2>
              </div>
              <Link className="text-link" href="/shayari">Browse all <span aria-hidden="true">↗</span></Link>
            </div>
            {content.data[0].results.length ? (
              <div className="poem-grid latest-grid">
                {content.data[0].results.map((item, index) => (
                  <ShayariCard
                    item={item}
                    index={index}
                    key={item.id}
                    categoryName={item.category ? categoryNames.get(item.category) : undefined}
                    relatedTags={item.tags.map((id) => tagNames.get(id)).filter((tag) => tag !== undefined)}
                  />
                ))}
              </div>
            ) : <EmptyState title="The first verse is still waiting" message="There are no published poems here yet." />}
          </section>

          <section className="discovery-band">
            <div className="discovery-section" aria-labelledby="categories-heading">
              <p className="eyebrow">Follow a thread</p>
              <h2 id="categories-heading">Browse by feeling</h2>
              <CategoryLinks categories={content.data[2].results} />
              {!content.data[2].results.length ? <p className="muted-copy">Themes will appear as the collection grows.</p> : null}
            </div>
            <div className="discovery-section discovery-tags" aria-labelledby="tags-heading">
              <p className="eyebrow">Small constellations</p>
              <h2 id="tags-heading">Words that return</h2>
              <TagLinks tags={content.data[3].results} />
              {!content.data[3].results.length ? <p className="muted-copy">Tags will gather here over time.</p> : null}
            </div>
          </section>
              </>
            );
          })()}
        </>
      ) : null}
    </div>
  );
}
