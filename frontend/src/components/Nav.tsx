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
      <ul className="flex flex-wrap gap-1">
        {LINKS.map(({ href, label }) => {
          const active = href === "/" ? pathname === "/" || pathname.startsWith("/runs") || pathname.startsWith("/compare") : pathname.startsWith(href);
          return (
            <li key={href}>
              <Link
                href={href}
                aria-current={active ? "page" : undefined}
                className={`inline-flex min-h-11 items-center rounded-md px-3 font-semibold ${
                  active ? "bg-ink text-white" : "text-ink hover:bg-steel-200"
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
