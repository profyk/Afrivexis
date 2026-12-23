"use client";
import { InvoiceList } from "../invoices";
export default function Page() { return <InvoiceList api="/me" at="/account/invoices" />; }
