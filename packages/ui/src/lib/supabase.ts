"use client";
import { createBrowserClient } from "@supabase/ssr";
import { SUPABASE_KEY, SUPABASE_URL } from "./env";

let client: ReturnType<typeof createBrowserClient> | undefined;
export const supabase = () => (client ??= createBrowserClient(SUPABASE_URL, SUPABASE_KEY));
/** The authenticator to ask for a code, for someone who turned on two-step sign-in and gave only the password so far. */
export async function secondStep(): Promise<string | null> {
  const { mfa } = supabase().auth, { data } = await mfa.getAuthenticatorAssuranceLevel();
  return data?.nextLevel === "aal2" && data.currentLevel !== "aal2" ? (await mfa.listFactors()).data?.totp[0]?.id ?? null : null;
}
