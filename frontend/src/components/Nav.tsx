"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const LINKS = [
  { href: "/", label: "Runs" },
  { href: "/playground", label: "Playground" },
  { href: "/targets", label: "Targets" },
  { href: "/suite", label: "Test suite" },
  { href: "/judge", label: "Judge accuracy" },
];

export function Nav() {
  const pathname = usePathname();
  return (
    <nav aria-label="Main">
      <ul className="-mx-3 flex flex-wrap">
        {LINKS.map(({ href, label }) => {
          const active = href === "/" ? pathname === "/" || pathname.startsWith("/runs") || pathname.startsWith("/compare") : pathname.startsWith(href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`relative inline-flex min-h-11 items-center px-3 font-semibold transition-colors after:absolute after:inset-x-3 after:bottom-1 after:h-[3px] after:rounded-full ${
                  active ? "text-white after:bg-hazard" : "text-fog after:bg-transparent hover:text-white hover:after:bg-ink-line"
                }`}
              >
                {label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
