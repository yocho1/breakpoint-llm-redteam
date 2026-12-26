import type { Metadata } from "next";
import { Archivo, Atkinson_Hyperlegible_Mono, Atkinson_Hyperlegible_Next } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";

import { Nav } from "@/components/Nav";
import "./globals.css";

const archivo = Archivo({ variable: "--font-archivo", subsets: ["latin"], axes: ["wdth"] });
const atkinson = Atkinson_Hyperlegible_Next({ variable: "--font-atkinson", subsets: ["latin"], adjustFontFallback: false });
const atkinsonMono = Atkinson_Hyperlegible_Mono({ variable: "--font-atkinson-mono", subsets: ["latin"], adjustFontFallback: false });

export const metadata: Metadata = {
  title: { default: "BreakPoint", template: "%s · BreakPoint" },
  description:
    "Find where your LLM chatbot breaks: prompt injection, jailbreaks, system prompt leaks, data disclosure and hallucination, scored and compared before and after fixes.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${archivo.variable} ${atkinson.variable} ${atkinsonMono.variable} antialiased`}>
      <body className="flex min-h-screen flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-3 focus:top-3 focus:z-50 focus:rounded focus:bg-hazard focus:px-3 focus:py-2 focus:font-semibold"
        >
          Skip to content
        </a>
        <header className="bench border-b border-ink-line">
          <div className="mx-auto flex min-h-18 max-w-[72rem] flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 py-2 sm:px-6 lg:box-content">
            <Link href="/" className="flex min-h-11 items-center gap-2.5" aria-label="BreakPoint home">
              <Logo />
              <span className="font-display text-[1.65rem] font-black leading-none tracking-tight [font-stretch:62%]">
                BreakPoint
              </span>
            </Link>
            <Suspense fallback={null}>
              <Nav />
            </Suspense>
          </div>
        </header>
        <main id="main" className="page-grid flex-1 pb-16">
          {children}
        </main>
        <footer className="border-t border-steel-300 bg-steel-50">
          <div className="mx-auto flex max-w-[72rem] flex-wrap justify-between gap-2 px-4 py-5 text-sm text-steel-600 sm:px-6 lg:box-content">
            <p>Test only chatbots you own or are authorised to test.</p>
            <a className="underline underline-offset-2 hover:text-ink" href="https://github.com/yocho1/breakpoint-llm-redteam">
              Source on GitHub
            </a>
          </div>
        </footer>
      </body>
    </html>
  );
}

function Logo() {
  // A test specimen with a fracture through it.
  return (
    <svg width="30" height="30" viewBox="0 0 26 26" aria-hidden>
      <rect x="3" y="2" width="20" height="22" rx="3" fill="#f5c518" />
      <polyline points="14,2 11,10 16,15 10,24" fill="none" stroke="#14213d" strokeWidth="2.8" />
    </svg>
  );
}
