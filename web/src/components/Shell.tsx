"use client";
import Link from "next/link";
import type { ReactNode } from "react";

export function Shell({ where, tab, children }: { where: string; tab?: "route" | "tracker"; children: ReactNode }) {
  return (
    <div className="phone">
      <div className="topbar">
        <div className="brand">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src="/pathway-logo.webp" width={30} height={30} alt="Pathway logo" />
          Pathway
        </div>
        <div className="where">{where}</div>
      </div>
      <div className="screen">{children}</div>
      {tab && (
        <nav className="tabbar" aria-label="Main">
          <Link href="/route" style={{ flex: 1, textDecoration: "none" }}>
            <button aria-current={tab === "route" ? "page" : undefined} style={{ width: "100%" }}>Route</button>
          </Link>
          <Link href="/tracker" style={{ flex: 1, textDecoration: "none" }}>
            <button aria-current={tab === "tracker" ? "page" : undefined} style={{ width: "100%" }}>Tracker</button>
          </Link>
          <Link href="/" style={{ flex: 1, textDecoration: "none" }}>
            <button style={{ width: "100%" }}>Ask</button>
          </Link>
        </nav>
      )}
    </div>
  );
}
