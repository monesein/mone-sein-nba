"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const links = [
  { href: "/", label: "Games" },
  { href: "/ratings", label: "Team ratings" },
  { href: "/performance", label: "Performance" },
  { href: "/how-it-works", label: "How it works" },
];

export default function Nav() {
  const path = usePathname();
  return (
    <nav className="nav">
      {links.map((l) => (
        <Link key={l.href} href={l.href} className={(l.href === "/" ? path === "/" || path.startsWith("/game") : path.startsWith(l.href)) ? "active" : ""}>
          {l.label}
        </Link>
      ))}
    </nav>
  );
}
