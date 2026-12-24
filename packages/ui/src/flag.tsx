import { countryName } from "@afrivexis/shared";
/** A country's flag from `public/brand/flags`. Windows does not draw flag emoji, so these are pictures. It only decorates: the name must stand beside it. */
export const Flag = ({ code, className = "" }: { code: string; className?: string }) => /^[A-Z]{2}$/.test(code) ? <img src={`/brand/flags/${code}.svg`} alt="" width={24} height={18} loading="lazy" decoding="async" className={`flag ${className}`} /> : null;
export const Nation = ({ code, children }: { code: string; children?: React.ReactNode }) => <span className="inline-flex items-center gap-1.5"><Flag code={code} />{children ?? countryName(code)}</span>;
/** Several countries in a row, each with its flag. */
export const Nations = ({ codes }: { codes: string[] }) => <span className="flex flex-wrap gap-x-3.5 gap-y-1">{codes.map((c) => <Nation key={c} code={c} />)}</span>;
