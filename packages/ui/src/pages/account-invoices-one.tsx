import { InvoicePage } from "../invoices";
export default async function Page({ params }: { params: Promise<{ id: string }> }) { return <InvoicePage id={(await params).id} back="/account/invoices" />; }
