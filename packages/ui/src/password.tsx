"use client";
import { useEffect, useRef, useState, type ComponentProps } from "react";
import { Icon } from "./icon";

/** A password field with a button that shows or hides what was typed. The label and the help stay with the page. */
export function Password(props: Omit<ComponentProps<"input">, "type">) {
  const [shown, show] = useState(false), box = useRef<HTMLInputElement>(null);
  // Hidden again when the form is sent, so it never stays on the screen and the browser still offers to save it.
  useEffect(() => { const form = box.current?.form, hide = () => show(false); form?.addEventListener("submit", hide); return () => form?.removeEventListener("submit", hide); }, []);
  return <span className="relative block"><input autoCapitalize="none" autoCorrect="off" spellCheck={false} {...props} ref={box} type={shown ? "text" : "password"} className="field pr-24" />
    <button type="button" aria-controls={props.id} onClick={() => show(!shown)} className="absolute inset-y-0 right-0 flex min-w-11 items-center gap-1.5 rounded-[8px] px-3 text-[.925rem] font-semibold text-blue hover:underline"><Icon name={shown ? "eye-off-outline" : "eye-outline"} className="size-5" />{shown ? "Hide" : "Show"}<span className="sr-only"> password</span></button></span>;
}
