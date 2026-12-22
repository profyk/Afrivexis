import type { Row } from "@afrivexis/shared";
/** The other side of a conversation, without this person and their own organisations. */
export function others(c: Row, me: Row) {
  const mine = me.organisations.map((o: Row) => o.id), rest = c.parties.filter((p: Row) => p.user_id !== me.id && !mine.includes(p.organisation_id));
  return (rest.length ? rest : c.parties).map((p: Row) => p.organisation ?? p.name ?? p.display_name).filter(Boolean).join(", ") || c.subject || "Conversation";
}
