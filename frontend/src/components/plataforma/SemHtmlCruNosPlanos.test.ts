// T-525, rodada de planos (parecer da Segurança no #836, B-1): `nome`, `descricao`, `inclui` e `a_mais` do plano são texto da equipe
// e vão à compra, à Admin-Assinatura e ao painel de planos. Saem como texto puro: o React escapa, e nada aqui pode entrar como HTML.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";

const src = fileURLToPath(new URL("../..", import.meta.url));

function arquivos(pasta: string): string[] {
  return readdirSync(pasta).flatMap((n) => {
    const caminho = join(pasta, n);
    return statSync(caminho).isDirectory() ? arquivos(caminho) : [caminho];
  });
}
const codigo = (a: string) => /\.(tsx?|jsx?)$/.test(a) && !/\.test\./.test(a);

const COMPRA = ["app/(publico)/compra", "components/compra", "lib/compra.ts"];
const ASSINATURA = arquivos(join(src, "components/admin")).filter((a) => codigo(a) && /Assinatura|Plano/i.test(a));
const PLANOS_DO_PAINEL = arquivos(join(src, "components/plataforma")).filter((a) => codigo(a) && /Plano|MudarPlano|CriarEmpresa/.test(a));

describe("texto do plano sem HTML cru", () => {
  const compra = COMPRA.flatMap((p) => (statSync(join(src, p)).isDirectory() ? arquivos(join(src, p)) : [join(src, p)])).filter(codigo);
  const todos = [...compra, ...ASSINATURA, ...PLANOS_DO_PAINEL];

  it("test_plt_11_encontra_os_arquivos_da_compra_da_assinatura_e_dos_planos", () => {
    expect(compra.length).toBeGreaterThan(3);
    expect(ASSINATURA.length).toBeGreaterThan(0);
    expect(PLANOS_DO_PAINEL.length).toBeGreaterThan(3);
  });

  it("test_plt_11_nenhum_arquivo_usa_dangerouslysetinnerhtml_nem_innerhtml", () => {
    const com = todos.filter((a) => /dangerouslySetInnerHTML|\.innerHTML\s*=/.test(readFileSync(a, "utf8"))).map((a) => a.replace(src, ""));
    expect(com).toEqual([]);
  });
});
