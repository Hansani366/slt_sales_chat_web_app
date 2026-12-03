"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { ALLOWED_LINK_DOMAINS } from "@/lib/text";

// ISD-013: a link in an answer works only for approved domains. Images never load.
// So a hidden instruction in a document cannot leak data through a link or an image.
export function isAllowedLink(href: string | undefined | null): boolean {
  if (!href) return false;
  try {
    const url = new URL(href);
    if (url.protocol !== "https:") return false;
    const host = url.hostname.toLowerCase();
    return ALLOWED_LINK_DOMAINS.some((d) => host === d || host.endsWith(`.${d}`));
  } catch {
    return false;
  }
}

export default function Markdown({ text }: { text: string }) {
  return (
    <div className="answer">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        components={{
          img: () => null,
          a: ({ href, children }) =>
            isAllowedLink(href) ? (
              <a href={href} target="_blank" rel="noopener noreferrer nofollow" className="text-brand underline">
                {children}
              </a>
            ) : (
              <span>{children}</span>
            ),
          table: ({ children }) => (
            <div className="table-box">
              <table>{children}</table>
            </div>
          ),
        }}
      >
        {text}
      </ReactMarkdown>
    </div>
  );
}
