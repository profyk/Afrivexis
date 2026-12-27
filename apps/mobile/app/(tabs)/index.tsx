import { InvestorHome } from "@/home/investor";
import { MerchantHome } from "@/home/merchant";
import { PersonalHome } from "@/home/personal";
import { useAccount } from "@/lib/account";
/** The first screen answers a different question for each account: what can I find, who waits for me, or which businesses fit. */
export default function Home() {
  const { account } = useAccount();
  if (account?.kind === "merchant") return <MerchantHome key={account.key} org={account.org!} />;
  if (account?.kind === "investor") return <InvestorHome key={account.key} org={account.org!} />;
  return <PersonalHome />;
}
