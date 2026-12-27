/** Ends a long text. The first line is bold, and each part after an empty line stands out as a closing line. */
export function Signature({ children }: { children?: string }) {
  if (!children) return null;
  const [first, ...closing] = children.split(/\n\s*\n/), [name, ...lines] = first.split("\n");
  return <footer className="mt-10 max-w-[42rem] border-t border-line pt-6"><p className="whitespace-pre-line"><strong className="font-head block text-[1.2rem] font-semibold text-head">{name}</strong>{lines.join("\n")}</p>{closing.map((x) => <p key={x} className="font-head mt-4 text-[1.1rem] font-medium text-head">{x}</p>)}</footer>;
}
