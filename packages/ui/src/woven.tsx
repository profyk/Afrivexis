/** Patches made only of split squares that mirror each other, like the weave in the brand. Each path is one colour on a 4 by 4 grid. */
const PATCH = [
  ["M2 0 4 2 2 4 0 2z", "M2 1 3 2 2 3 1 2z"],
  ["M0 0h4L2 2zM0 4h4L2 2z", "M1 0h2L2 1zM1 4h2L2 3z"],
  ["M0 2 2 0l2 2v1L2 1 0 3z", "M0 4l2-2 2 2z"],
  ["M0 0v4l2-2zM4 0v4L2 2z", "M0 1v2l1-1zM4 1v2L3 2z"],
];
/** Ground, large shape and small shape of the eight patches. */
const THREAD = [["#e0a11b", "#06225a", "#ffd872"], ["#0a2f74", "#4c80cf", "#e0a11b"], ["#fbe8bd", "#8f3a17", "#06225a"], ["#06225a", "#e0a11b", "#0b4fb3"], ["#0b4fb3", "#dbe8fb", "#e0a11b"], ["#8f3a17", "#fbe8bd", "#06225a"], ["#d6eef0", "#0b5c66", "#e0a11b"], ["#e0a11b", "#0a2f74", "#fbe8bd"]];
export const Woven = ({ n, className = "size-full" }: { n: number; className?: string }) => { const [ground, large, small] = THREAD[n % THREAD.length], [a, b] = PATCH[n % PATCH.length]; return <svg aria-hidden="true" viewBox="0 0 4 4" preserveAspectRatio="none" className={className}><path fill={ground} d="M0 0h4v4H0z" /><path fill={large} d={a} /><path fill={small} d={b} /></svg>; };
