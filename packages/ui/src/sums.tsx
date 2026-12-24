"use client";
import { useId, useState } from "react";
import { count, salesNeeded, typed } from "@afrivexis/shared";

const BOXES = [["price", "What one customer pays"], ["cost", "What it costs you to make or buy one"], ["fixed", "Costs every month, even with no sales"], ["pay", "What you need to live on each month"]] as const;
const rand = (n: number) => `R${count(Math.round(n * 100) / 100)}`;
/** Works out how many sales a month a small business needs. Nothing leaves the page. */
export function Sums({ level = 2 }: { level?: 2 | 3 }) {
  const id = useId(), H = `h${level}` as const, [v, set] = useState<Record<string, string>>({ price: "", cost: "", fixed: "", pay: "" });
  const n = (k: string) => typed(v[k]), ready = BOXES.every(([k]) => v[k].trim() !== "") && n("price") > 0, r = salesNeeded({ price: n("price"), cost: n("cost"), fixed: n("fixed"), pay: n("pay") });
  return <section className="rounded-[14px] bg-mist p-5 md:p-7" aria-labelledby={`${id}h`}><H id={`${id}h`}>Work out your own numbers</H><p className="mt-1 text-soft">Type your own amounts in rand. We do not save them.</p>
    <div className="mt-5 grid gap-x-8 gap-y-5 md:grid-cols-2"><div className="space-y-4">{BOXES.map(([k, l]) => <div key={k}><label htmlFor={id + k} className="block font-semibold">{l}</label><input id={id + k} className="field mt-1" inputMode="decimal" autoComplete="off" value={v[k]} onChange={(e) => set({ ...v, [k]: e.target.value })} /></div>)}</div>
      <div className="flex flex-col justify-center rounded-[10px] bg-surface p-5" role="status">{!ready ? <p className="text-soft">Fill in all four, and we show how many sales you need.</p> : r.month === null ? <><p className="font-head text-[1.4rem] font-semibold">{r.left === 0 ? "Each sale leaves nothing" : "Each sale loses money"}</p><p className="mt-2">{r.left === 0 ? "The price only covers what it costs you." : `You lose ${rand(-r.left)} on every sale.`} Raise the price, lower the cost or change the product.</p></>
        : <><p>Each sale leaves you {rand(r.left)}. To pay for everything you need</p><p className="font-head my-2 text-[2rem] font-semibold leading-tight">{count(r.month)} {r.month === 1 ? "sale" : "sales"} a month</p><p>That is about {count(r.day!)} on each of 24 working days. Can you make that many, and do you know who would buy them?</p></>}</div></div></section>;
}
