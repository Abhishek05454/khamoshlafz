import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header">
      <Link className="brand" href="/" aria-label="Khamosh Lafz home">
        <span className="brand-mark" aria-hidden="true">خ</span>
        <span className="brand-name">Khamosh Lafz</span>
      </Link>
      <nav className="main-nav" aria-label="Main navigation">
        <Link href="/shayari">Read</Link>
        <Link href="/categories">Themes</Link>
        <Link href="/tags">Tags</Link>
      </nav>
      <span className="header-note">A quiet place for words</span>
    </header>
  );
}
