// Monta a apresentação em slides (apresentacao.html) a partir de template_slides.html.
//
// Uso (a partir da raiz do repositório):  node projeto_final_rq8/web/build_slides.mjs
//
// Os números NÃO são digitados: o objeto D (tabelas, pontos SHAP, desvios) é lido de web/index.html,
// que o build_web.py gera a partir dos CSV de resultados. Rode build_web.py antes se os CSV mudarem.
// O arquivo final é único e funciona offline (sem fontes nem bibliotecas externas).
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const index = readFileSync(join(here, "index.html"), "utf8");
const m = index.match(/const D = (\{.*\});\r?\n/);
if (!m) throw new Error("não achei o objeto D em web/index.html (rode build_web.py)");
JSON.parse(m[1]); // garante que é JSON válido

let html = readFileSync(join(here, "template_slides.html"), "utf8");
if (!html.includes("/*__DATA__*/null")) throw new Error("marcadores ausentes no template");
html = html.replace("/*__DATA__*/null", () => m[1]);

for (const out of [join(here, "apresentacao.html"), join(root, "docs", "rq8", "apresentacao.html")]) {
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, html, "utf8");
  console.log("escrito:", out, Math.round(html.length / 1024), "KB");
}
