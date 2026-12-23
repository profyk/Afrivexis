"use client";
import { PaperDesk } from "./admin-papers";

const MODE: Record<string, string> = { road: "Trucks", rail: "Trains", both: "Trucks and trains" };
export const Transport = () => <PaperDesk title="Transport papers" path="/desk/transport" about={(p) => MODE[p.mode]} />;
