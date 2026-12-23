// Copies the logo, icons and offline page into the app that is about to start or build. They are kept once, in packages/ui/public.
import { cpSync } from "node:fs";
cpSync(new URL("./public/", import.meta.url), "public", { recursive: true });
