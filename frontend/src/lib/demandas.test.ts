import { describe, expect, it } from "vitest";
import type { ResumoDaDemanda } from "@/lib/api";
import { branchSugerida, dataDaVersao, problemaDaImagem, tamanhoLegivel, daVersao, dicaDaColuna, escolhaDaUrl, filtrarDemandas, haQuanto, moverNoQuadro, porColuna, progressoDaVersao, recebeDemanda, visaoDaUrl } from "./demandas";

function demanda(parcial: Partial<ResumoDaDemanda>): ResumoDaDemanda {
  return {
    id: 1,
    codigo: "DEM-001",
    titulo: "Importar planilha",
    tipo: "melhoria",
    prioridade: "media",
    status: "ideias",
    area: "",
    prazo: null,
    pontos: null,
    versao_id: null,
    responsavel: null,
    empresa: null,
    criterios: { total: 0, feitos: 0 },
    git: { branch: "", pr_numero: null, pr_estado: "" },
    commits: 0,
    imagens: 0,
    atualizado_em: "2026-10-07T12:00:00Z",
    ...parcial,
  };
}

describe("demandas do Giro (PLT-24 a PLT-28)", () => {
  it("abre no kanban com todas as demandas", () => {
    expect(visaoDaUrl(null)).toBe("kanban");
    expect(visaoDaUrl("lista")).toBe("lista");
    expect(escolhaDaUrl(null, [])).toBe("todas");
    expect(escolhaDaUrl("backlog", [])).toBe("backlog");
  });

  it("filtra por responsável e busca também pela branch", () => {
    const lista = [demanda({ id: 1, responsavel: { id: 7, nome: "Diego Santos", iniciais: "DS" } }), demanda({ id: 2, codigo: "DEM-002", git: { branch: "fix/DEM-002-placa", pr_numero: null, pr_estado: "" } })];
    expect(filtrarDemandas(lista, "minhas", 7, "").map((d) => d.id)).toEqual([1]);
    expect(filtrarDemandas(lista, "sem", 7, "").map((d) => d.id)).toEqual([2]);
    expect(filtrarDemandas(lista, "todas", 7, "fix/").map((d) => d.id)).toEqual([2]);
  });

  it("separa por versão e por coluna e move antes da resposta", () => {
    const lista = [demanda({ id: 1, versao_id: 3 }), demanda({ id: 2, status: "entregue" })];
    expect(daVersao(lista, 3).map((d) => d.id)).toEqual([1]);
    expect(daVersao(lista, "backlog").map((d) => d.id)).toEqual([2]);
    expect(daVersao(lista, "todas")).toHaveLength(2);
    const colunas = porColuna(moverNoQuadro(lista, 1, "em_revisao"), ["ideias", "em_revisao", "entregue"]);
    expect(colunas.em_revisao?.map((d) => d.id)).toEqual([1]);
    expect(colunas.ideias).toEqual([]);
  });

  it("resume o progresso e a data da versão", () => {
    expect(progressoDaVersao({ demandas: 0, entregues: 0, pontos: 0, pontos_entregues: 0 })).toBe("Nenhuma demanda");
    expect(progressoDaVersao({ demandas: 5, entregues: 1, pontos: 13, pontos_entregues: 3 })).toBe("1 de 5 entregues · 3 de 13 pontos");
    expect(dataDaVersao({ status: "lancada", previsao: "2026-12-20", lancada_em: "2026-12-18" })).toBe("lançada em 18 dez");
    expect(dataDaVersao({ status: "planejada", previsao: null, lancada_em: null })).toBe("");
  });

  it("só versão planejada ou em desenvolvimento recebe demanda", () => {
    expect(recebeDemanda(null)).toBe(true);
    expect(recebeDemanda({ status: "em_desenvolvimento" })).toBe(true);
    expect(recebeDemanda({ status: "lancada" })).toBe(false);
  });

  it("sugere a branch como o backend (PLT-28)", () => {
    expect(branchSugerida("ajuste", "DEM-152", "Placa Mercosul com hífen opcional na importação")).toBe("ajuste/DEM-152-placa-mercosul-com-hifen-opcional");
    expect(branchSugerida("fix", "DEM-003", "  ")).toBe("fix/DEM-003");
  });

  it("mostra a dica das colunas só com o GitHub ligado", () => {
    expect(dicaDaColuna("entregue", { ligada: true, branch_de_entrega: "main" })).toBe("Entra sozinha no merge na main");
    expect(dicaDaColuna("ideias", { ligada: true, branch_de_entrega: "main" })).toBeNull();
    expect(dicaDaColuna("em_revisao", { ligada: false, branch_de_entrega: "main" })).toBeNull();
  });

  it("diz há quanto tempo", () => {
    const agora = new Date("2026-10-07T12:00:00Z");
    expect(haQuanto("2026-10-07T11:55:00Z", agora)).toBe("há 5 min");
    expect(haQuanto("2026-10-07T09:00:00Z", agora)).toBe("há 3 h");
    expect(haQuanto("2026-10-06T09:00:00Z", agora)).toBe("ontem");
  });

  it("confere a imagem antes de enviar", () => {
    expect(problemaDaImagem({ type: "image/png", size: 1000 })).toBeNull();
    expect(problemaDaImagem({ type: "application/pdf", size: 1000 })).toBe("Envie uma imagem PNG, JPG ou WebP.");
    expect(problemaDaImagem({ type: "image/jpeg", size: 11 * 1024 * 1024 })).toBe("A imagem passa de 10 MB.");
    expect(tamanhoLegivel(240 * 1024)).toBe("240 KB");
    expect(tamanhoLegivel(1.25 * 1024 * 1024)).toBe("1,3 MB");
  });
});
