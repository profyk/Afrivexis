"use client";
import { Suspense } from "react";
import { Loading } from "../client";
import { PlanDone } from "../plan";
export default function Page() { return <Suspense fallback={<Loading />}><PlanDone plan="/account/plan" invoices="/account/invoices" /></Suspense>; }
