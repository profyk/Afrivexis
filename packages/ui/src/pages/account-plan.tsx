"use client";
import { Suspense } from "react";
import { Loading } from "../client";
import { PlanPage } from "../plan";
export default function Page() { return <Suspense fallback={<Loading />}><PlanPage from="/me/plan" act="/me/plan" invoices="/account/invoices" /></Suspense>; }
