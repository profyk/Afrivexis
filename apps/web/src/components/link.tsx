"use client";
import NextLink from "next/link";
import { useRouter } from "next/navigation";
import type { ComponentProps } from "react";
import { address } from "@/lib/places";
import { useApp } from "./client";

/** Use this for every link. It opens the page at the address it belongs to: website, admin panel or merchant portal. */
export default function Link({ href, ...rest }: Omit<ComponentProps<"a">, "href"> & { href: string }) {
  const to = address(href, useApp().place);
  return to === href ? <NextLink href={href} {...rest} /> : <a href={to} {...rest} />;
}
/** The same for a page we open ourselves, for example after a form is sent. */
export function useGo() {
  const router = useRouter(), { place } = useApp();
  return (path: string, how: "push" | "replace" = "push") => { const to = address(path, place); if (to === path) router[how](path); else if (how === "push") location.assign(to); else location.replace(to); };
}
