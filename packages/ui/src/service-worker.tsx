"use client";
import { useEffect } from "react";
/** Keeps the site opening when the connection drops. */
export function ServiceWorker() {
  useEffect(() => { if ("serviceWorker" in navigator && process.env.NODE_ENV === "production") navigator.serviceWorker.register("/sw.js").catch(() => {}); }, []);
  return null;
}
