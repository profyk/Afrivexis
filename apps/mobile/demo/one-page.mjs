// Turns the web export of the test version into one HTML file that opens from any address, also inside another page.
// EXPO_PUBLIC_DEMO=1 pnpm exec expo export --platform web --output-dir /tmp/demo-web && node demo/one-page.mjs /tmp/demo-web /tmp/afrivexis-test.html
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
const [from, to] = process.argv.slice(2), dir = join(from, "_expo/static/js/web"), all = readdirSync(dir), first = (p) => all.find((f) => f.startsWith(p));
const order = [first("__expo-metro-runtime"), first("__common"), ...all.filter((f) => !/^(__expo-metro-runtime|__common|entry)-/.test(f)), first("entry")];
const files = (d) => readdirSync(join(from, d)).flatMap((f) => statSync(join(from, d, f)).isDirectory() ? files(`${d}/${f}`) : [`${d}/${f}`]);
const TYPE = { ttf: "font/ttf", png: "image/png", jpg: "image/jpeg" };
let code = order.map((f) => readFileSync(join(dir, f), "utf8"));
for (const f of files("assets")) { const uri = () => `data:${TYPE[f.split(".").at(-1)] ?? "application/octet-stream"};base64,${readFileSync(join(from, f)).toString("base64")}`; code = code.map((c) => c.includes(`/${f}`) ? c.replaceAll(`/${f}`, uri()) : c); }
code = code.map((c) => c.replace(/\b(?:window|globalThis|document|self)\.(location|history)\b/g, "$1").replaceAll("</script", "<\\/script"));
// The app keeps its own address, because the page around it may refuse changes to the real one. The phone's back button still works.
const shim = `const __real=window.history,__loc=new URL("https://app.test/"),__go=(u)=>{if(u!=null)__loc.href=new URL(u,__loc).href};
Object.defineProperty(globalThis,"__loadBundleAsync",{get:()=>()=>Promise.resolve(),set(){}});
window.addEventListener("popstate",(e)=>__go(e.state?.__url??"/"),true);
var __history={get state(){return __real.state},get length(){return __real.length},pushState(s,t,u){__go(u);__real.pushState({...s,__url:__loc.href},"")},replaceState(s,t,u){__go(u);__real.replaceState({...s,__url:__loc.href},"")},go:(n)=>__real.go(n),back:()=>__real.back(),forward:()=>__real.forward()};
Object.assign(__loc,{assign:__go,replace:__go,reload:()=>window.location.reload()});`;
writeFileSync(to, `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Afrivexis test app</title>
<meta name="claude:search" content="A try-out version of the Afrivexis phone app with made-up records. A person searches opportunities and companies, signs in with a made-up account, saves notices, reads lessons, follows a ten-step business plan and answers messages. White screens with navy and gold, and tabs along the bottom like a phone app.">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>:root{color-scheme:light dark}html,body{height:100%;margin:0;background:#fff}body{overflow:hidden}#root{display:flex;height:100%;flex:1}#wait{margin:auto;font:600 17px/1.5 system-ui,sans-serif;color:#06225a}@media(prefers-color-scheme:dark){html,body{background:#0a1428}#wait{color:#cfdcfb}}</style></head>
<body><div id="root"><p id="wait">Opening Afrivexis…</p></div>
<script>(function(){${shim}
(function(location,history){
${code.join("\n;\n")}
})(__loc,__history)})();</script></body></html>`);
