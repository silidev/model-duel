import { build } from "esbuild";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const result = await build({
  entryPoints: [resolve(here, "src/main.ts")],
  bundle: true,
  format: "iife",
  platform: "browser",
  target: "es2022",
  minify: true,
  write: false,
});

const js = result.outputFiles[0].text;
const css = readFileSync(resolve(here, "src/styles.css"), "utf8");

const html = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Model Duel</title>
<style>${css}</style>
</head>
<body>
<div id="app">Loading Model Duel...</div>
<script>${js}</script>
</body>
</html>
`;

const outDir = resolve(here, "dist");
mkdirSync(outDir, { recursive: true });
writeFileSync(resolve(outDir, "app.html"), html, "utf8");
console.log(`Built ${resolve(outDir, "app.html")} (${Buffer.byteLength(html, "utf8")} bytes)`);
