import { describe, expect, it } from "vitest";
import type { GrupoMenuPlataforma } from "@/lib/api";
import { gruposDoEu, iniciaisDoNome, montarMenuDaPlataforma, rotuloDaFuncao } from "./menu-plataforma";

const MENU: GrupoMenuPlataforma[] = [
  {
    grupo: null,
    itens: [
      { chave: "visao_geral", rotulo: "Visão geral", contador: null },
      { chave: "empresas", rotulo: "Empresas", contador: "empresas" },
    ],
  },
  { grupo: "Configurar", itens: [{ chave: "auditoria", rotulo: "Auditoria de acessos", contador: null }] },
];

describe("menu da plataforma (PLT-09)", () => {
  it("liga cada chave à rota e mostra o contador que a API pediu", () => {
    const grupos = montarMenuDaPlataforma(MENU, "/plataforma", { empresas: 148 });
    expect(grupos.map((g) => g.rotulo)).toEqual([undefined, "Configurar"]);
    expect(grupos[0]!.itens.map((i) => [i.rotulo, i.href, i.total])).toEqual([
      ["Visão geral", "/plataforma", undefined],
      ["Empresas", "/plataforma/empresas", 148],
    ]);
    expect(grupos[1]!.itens[0]!.href).toBe("/plataforma/auditoria");
  });

  it("a Visão geral só fica ativa na própria rota; as outras, também nas telas abaixo delas", () => {
    const ativos = (rota: string) => montarMenuDaPlataforma(MENU, rota).flatMap((g) => g.itens.filter((i) => i.ativo).map((i) => i.chave));
    expect(ativos("/plataforma")).toEqual(["visao_geral"]);
    expect(ativos("/plataforma/empresas")).toEqual(["empresas"]);
    expect(ativos("/plataforma/empresas/12")).toEqual(["empresas"]);
    expect(ativos("/plataforma/auditoria")).toEqual(["auditoria"]);
  });

  it("contador zero ou ausente some", () => {
    expect(montarMenuDaPlataforma(MENU, "/plataforma", { empresas: 0 })[0]!.itens[1]!.total).toBeUndefined();
    expect(montarMenuDaPlataforma(MENU, "/plataforma")[0]!.itens[1]!.total).toBeUndefined();
  });

  it("chave que a tela não conhece fica de fora, e o grupo vazio some", () => {
    const grupos = montarMenuDaPlataforma([{ grupo: "Novo", itens: [{ chave: "inexistente", rotulo: "X", contador: null }] }, ...MENU], "/plataforma");
    expect(grupos.map((g) => g.rotulo)).toEqual([undefined, "Configurar"]);
  });

  it("sem navegacao na resposta, o menu é vazio", () => {
    expect(gruposDoEu(undefined)).toEqual([]);
  });

  it("rótulo da função e iniciais", () => {
    expect(rotuloDaFuncao("dono")).toBe("Dono · acesso total");
    expect(rotuloDaFuncao("sucesso")).toBe("Sucesso do cliente");
    expect(iniciaisDoNome("Larissa Melo Souza")).toBe("LM");
    expect(iniciaisDoNome("Você")).toBe("V");
  });
});
