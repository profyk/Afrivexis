import type { CSSProperties } from "react";
import { LOOK, LOOK_DARK, type Look } from "@afrivexis/shared";
/** A picture from `public/brand/icons.svg`. It only decorates, so the words beside it must say the same. */
export const Icon = ({ name, className = "size-6" }: { name: string; className?: string }) => <svg aria-hidden="true" focusable="false" className={`shrink-0 ${className}`}><use href={`/brand/icons.svg#${name}`} /></svg>;
/** The coloured square behind an icon or initials. */
export const Tile = ({ icon, text, look = "navy", big }: { icon?: string; text?: string; look?: Look; big?: boolean }) => <span aria-hidden="true" className={`tile font-head flex shrink-0 items-center justify-center rounded-[10px] font-semibold ${big ? "size-14" : "size-11"}`} style={{ "--ink": LOOK[look][0], "--paper": LOOK[look][1], "--ink-dark": LOOK_DARK[look][0], "--paper-dark": LOOK_DARK[look][1] } as CSSProperties}>{icon ? <Icon name={icon} className={big ? "size-7" : "size-[1.4rem]"} /> : text}</span>;
