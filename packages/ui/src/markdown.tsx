import Markdown, { defaultUrlTransform } from "react-markdown";
import gfm from "remark-gfm";

/** Text from the admin panel. Raw HTML is never drawn. */
export const Prose = ({ children }: { children?: string | null }) => <div className="prose"><Markdown remarkPlugins={[gfm]} urlTransform={(u) => /^tel:\+?\d+$/.test(u) ? u : defaultUrlTransform(u)} components={{ a: ({ href, children }) => <a href={href} className={href?.startsWith("tel:") ? "whitespace-nowrap" : undefined} {...(href?.startsWith("http") ? { target: "_blank", rel: "noopener noreferrer" } : {})}>{children}</a>, img: () => null, h1: ({ children }) => <h2>{children}</h2> }}>{children ?? ""}</Markdown></div>;
