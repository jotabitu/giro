// T-483, segurança ponto 6 (CA-483-07): os textos da locadora (etiqueta, título, texto de apoio) saem como texto puro.
// Proibido `dangerouslySetInnerHTML` no site público da vitrine: o React escapa, e nada mais pode entrar como HTML.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const src = fileURLToPath(new URL("../..", import.meta.url));
const PASTAS = ["app/(vitrine)", "components/vitrine", "lib/vitrine"];

function arquivos(pasta: string): string[] {
  return readdirSync(pasta).flatMap((n) => {
    const caminho = join(pasta, n);
    return statSync(caminho).isDirectory() ? arquivos(caminho) : [caminho];
  });
}

describe("grupo (vitrine)", () => {
  const todos = PASTAS.flatMap((p) => arquivos(join(src, p))).filter((a) => /\.(tsx?|jsx?)$/.test(a) && !/\.test\./.test(a));

  it("test_ven_25_encontra_os_arquivos_do_grupo", () => {
    expect(todos.length).toBeGreaterThan(10);
  });

  it("test_ven_25_nenhum_arquivo_do_grupo_usa_dangerouslysetinnerhtml", () => {
    const com = todos.filter((a) => readFileSync(a, "utf8").includes("dangerouslySetInnerHTML"));
    expect(com).toEqual([]);
  });

  it("test_ven_24_so_o_modulo_do_servidor_chama_a_api_publica_da_vitrine_a_partir_do_servidor", () => {
    const chamam = todos.filter((a) => /api\/publico\/vitrine/.test(readFileSync(a, "utf8"))).map((a) => a.replace(src, "").replace(/\\/g, "/"));
    // O servidor (GET) e o navegador (POST do contato); nenhum outro arquivo monta endereço da API pública.
    expect(chamam.sort()).toEqual(["lib/vitrine/contato.ts", "lib/vitrine/servidor.ts"]);
  });
});
