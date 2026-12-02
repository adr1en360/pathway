"use client";
import Link from "next/link";
import type { ReactNode } from "react";

// The desktop shell: sheet-white ground (the designer removed the green
// backdrop), a pinned header nav, no footer anywhere. On the chat page
// the shell locks to the viewport and the thread owns the scroll.
export function SiteShell({
  current,
  children,
}: {
  current?: "route" | "programmes" | "how" | "help";
  children: ReactNode;
}) {
  return (
    <div className="site">
      <header className="site-header">
        <Link href="/" className="site-brand">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/pathway-logo.webp" alt="Pathway logo" />
          Pathway
        </Link>
        <nav className="site-nav" aria-label="Main">
          <Link href="/route" aria-current={current === "route" ? "page" : undefined}>Your route</Link>
          <Link href="/programmes" aria-current={current === "programmes" ? "page" : undefined}>Programmes</Link>
          <Link href="/how-it-works" aria-current={current === "how" ? "page" : undefined}>How it works</Link>
          <Link href="/help" aria-current={current === "help" ? "page" : undefined}>Help</Link>
          <Link href="/ask" className="site-cta">Start your route</Link>
        </nav>
      </header>
      {children}
    </div>
  );
}

export function PageHead({ eyebrow, title, sub }: { eyebrow: string; title: string; sub?: string }) {
  return (
    <>
      <div className="eyebrow">{eyebrow}</div>
      <h1 className="page-title">{title}</h1>
      {sub && <p className="page-sub">{sub}</p>}
    </>
  );
}
