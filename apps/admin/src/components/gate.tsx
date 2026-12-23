"use client";
import type { ReactNode } from "react";
import { Gate as SignedIn } from "@afrivexis/ui/area";
export const Gate = ({ children }: { children: ReactNode }) => <SignedIn>{() => <div className="wrap max-w-4xl py-8">{children}</div>}</SignedIn>;
