import Image from "next/image";
import Link from "next/link";
import { imageUrl, type Category, type Shayari, type Tag } from "@/lib/api";

export function ShayariCard({
  item,
  index = 0,
  categoryName,
  relatedTags = [],
}: {
  item: Shayari;
  index?: number;
  categoryName?: string;
  relatedTags?: Tag[];
}) {
  const image = imageUrl(item.featured_image);
  return (
    <article className={`poem-card ${index === 0 ? "poem-card-first" : ""}`}>
      {image ? (
        <Link className="poem-image-link" href={`/shayari/${item.id}`} tabIndex={-1} aria-hidden="true">
          <Image
            className="poem-image"
            src={image}
            alt=""
            width={760}
            height={480}
            unoptimized
          />
        </Link>
      ) : null}
      <div className="poem-card-body">
        <div className="poem-meta">
          <span>{item.language}</span>
          {categoryName ? <span>Filed under {categoryName}</span> : null}
          {item.published_at ? <time dateTime={item.published_at}>{formatDate(item.published_at)}</time> : null}
        </div>
        <h3><Link href={`/shayari/${item.id}`}>{item.title}</Link></h3>
        <p className="poem-excerpt">{excerpt(item.content)}</p>
        <div className="poem-card-bottom">
          <Link className="read-link" href={`/shayari/${item.id}`}>Read the poem <span aria-hidden="true">↗</span></Link>
          {relatedTags.length ? <TagLinks tags={relatedTags} compact /> : null}
        </div>
      </div>
    </article>
  );
}

export function CategoryLinks({ categories, compact = false }: { categories: Category[]; compact?: boolean }) {
  if (!categories.length) return null;
  return (
    <div className={`link-cloud ${compact ? "link-cloud-compact" : ""}`}>
      {categories.map((category) => (
        <Link className="category-link" href={`/categories/${category.id}`} key={category.id}>
          {category.name}
        </Link>
      ))}
    </div>
  );
}

export function TagLinks({ tags, compact = false }: { tags: Tag[]; compact?: boolean }) {
  if (!tags.length) return null;
  return (
    <div className={`link-cloud ${compact ? "link-cloud-compact" : ""}`}>
      {tags.map((tag) => (
        <Link className="tag-link" href={`/tags/${tag.id}`} key={tag.id}>
          <span aria-hidden="true">#</span>{tag.name}
        </Link>
      ))}
    </div>
  );
}

export function Pagination({
  page,
  count,
  pageSize,
  hrefForPage,
}: {
  page: number;
  count: number;
  pageSize: number;
  hrefForPage: (page: number) => string;
}) {
  const pageCount = Math.max(1, Math.ceil(count / pageSize));
  if (pageCount <= 1) return null;
  return (
    <nav className="pagination" aria-label="Pagination">
      {page > 1 ? <Link href={hrefForPage(page - 1)} rel="prev">← Previous</Link> : <span />}
      <span className="page-count">{page} <i>/</i> {pageCount}</span>
      {page < pageCount ? <Link href={hrefForPage(page + 1)} rel="next">Next →</Link> : <span />}
    </nav>
  );
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat("en", { dateStyle: "medium" }).format(new Date(value));
}

function excerpt(value: string, limit = 220) {
  const normalized = value.replace(/\s+/g, " ").trim();
  return normalized.length > limit ? `${normalized.slice(0, limit).trimEnd()}…` : normalized;
}
