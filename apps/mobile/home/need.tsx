import type { ReactNode } from "react";
import type { AccountKind, Row } from "@afrivexis/shared";
import { AccountList, useAccount } from "@/lib/account";
import { useApp } from "@/lib/app";
import { P, Screen, SignInFirst } from "@/lib/ui";
/** Screens for one kind of account. Someone who arrives by a link with another account can change it here. */
export function Need({ kind, title, why, children }: { kind: Exclude<AccountKind, "personal">; title: string; why: string; children: (org: Row) => ReactNode }) {
  const { signedIn, me } = useApp(), { account } = useAccount();
  if (signedIn === false) return <Screen title={title}><SignInFirst why={why} /></Screen>;
  if (!me) return null;
  if (account?.kind !== kind) return <Screen title={title}><P>{`This screen is for ${kind === "merchant" ? "a merchant" : "an investor"} account. Choose one to go on.`}</P><AccountList /></Screen>;
  return children(account.org!);
}
