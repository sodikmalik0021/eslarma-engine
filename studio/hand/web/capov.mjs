// caption frames (transparent PNG) for a planned reel, on the runner: node capov.mjs <id> <outdir> <timeline.json>
import { createRequire } from "module"; import fs from "fs"; import path from "path";
const require = createRequire("/tmp/pw/node_modules/"); const { chromium } = require("playwright-core");
const [id, dir, tlf] = process.argv.slice(2), FPS = 30; fs.mkdirSync(dir, { recursive: true });
const tl = JSON.parse(fs.readFileSync(tlf)); const to = JSON.stringify(tl.tl.filter(s => s.v === "t").map(s => [s.t0, s.t1]));
const here = path.dirname(new URL(import.meta.url).pathname);
const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome", args: ["--allow-file-access-from-files"] });
const pg = await b.newPage({ viewport: { width: 1080, height: 1920 } }); pg.on("pageerror", e => { console.error("PAGEERR", e.message); process.exit(1); });
await pg.goto(`file://${here}/v.html?id=${id}&s=overlay&to=${encodeURIComponent(to)}`); await pg.waitForFunction(() => window.READY === true);
const N = Math.round(tl.dur * FPS);
for (let i = 0; i < N; i++) { const d = await pg.evaluate(t => { window.render(t); return document.getElementById("c").toDataURL("image/png"); }, i / FPS); fs.writeFileSync(`${dir}/o${String(i).padStart(5, "0")}.png`, Buffer.from(d.split(",")[1], "base64")); }
await b.close(); console.log("overlay frames", N);
