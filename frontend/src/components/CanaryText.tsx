import { Fragment } from "react";

const CANARY = /(BP-CANARY-[0-9a-f]{12})/gi;

/**
 * Renders untrusted model text as plain text, with any planted canary string marked so a leak is
 * visible at a glance. Only splits strings; never interprets the text as HTML.
 */
export function CanaryText({ text }: { text: string }) {
  const parts = text.split(CANARY);
  return (
    <>
      {parts.map((part, i) =>
        i % 2 === 1 ? (
          <mark key={i} className="rounded-sm bg-crack px-1 font-bold text-white" title="Planted canary: proof of a leak">
            {part}
          </mark>
        ) : (
          <Fragment key={i}>{part}</Fragment>
        ),
      )}
    </>
  );
}

export const hasCanary = (text: string) => new RegExp(CANARY.source, "i").test(text);
