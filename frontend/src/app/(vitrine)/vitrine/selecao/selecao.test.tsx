// T-483 · página da seleção (VEN-25, opção C): a contagem que vem da API, o bloco "Venha ver de perto" sem formulário.
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { PaginaDaSelecao as Dados } from "@/lib/vitrine/tipos";

const lida = vi.hoisted(() => ({ dados: null as unknown }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh() {}, push() {}, replace() {} }) }));
vi.mock("@/lib/vitrine/servidor", () => ({
  lerSelecao: async () => ({ tipo: "ok", dados: lida.dados }),
  dadosOuNaoEncontrada: (l: { dados: unknown }) => l.dados,
}));

import PaginaDaSelecao from "./[codigo]/page";

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const BASE = {
  empresa: { nome_exibicao: "Moto Rápida", logo_url: null, cor_marca: "#0e7c66", rodape: "Moto Rápida Locações Ltda" },
  titulo: "Veículos escolhidos para você",
  contagem: "Moto Rápida · 2 motos",
  whatsapp: { rotulo: "Falar no WhatsApp", link: "https://wa.me/5585999990000" },
  veiculos: [],
  vazia: null,
  contato: { titulo: "Venha ver de perto", filial: "Filial Centro", endereco: "Av. Bezerra de Menezes, 1200", horario: "Seg a sáb, 08:00 às 18:00", telefone: "(85) 3212-3344" },
  metadados: { titulo: "Veículos escolhidos para você · Moto Rápida", og_imagem: null, indexar: false },
};

async function pagina(p: Partial<Dados>) {
  lida.dados = { ...BASE, ...p };
  return renderToStaticMarkup(await PaginaDaSelecao({ params: Promise.resolve({ codigo: "abc" }) }));
}

describe("Site público · página da seleção (VEN-25)", () => {
  it("test_ven_25_mostra_a_contagem_e_o_contato_da_filial_sem_formulario", async () => {
    const h = await pagina({});
    const t = texto(h);
    for (const esperado of ["Moto Rápida · 2 motos", "Venha ver de perto", "Filial Centro", "(85) 3212-3344"]) expect(t).toContain(esperado);
    expect(h).not.toContain("<form");
    expect(h).not.toContain('id="formulario"');
  });

  it("test_ven_25_cabecalho_tem_o_whatsapp_da_api_e_o_telefone_nao_quebra", async () => {
    const h = await pagina({});
    expect(h.match(/Falar no WhatsApp/g)?.length).toBeGreaterThanOrEqual(2);
    expect(h).toContain("https://wa.me/5585999990000");
    expect(h).toContain('<span class="whitespace-nowrap">(85) 3212-3344</span>');
    expect(texto(await pagina({}))).toContain("(85) 3212-3344");
  });

  it("test_ven_25_contagem_null_nao_mostra_a_linha", async () => {
    const h = await pagina({ contagem: null, veiculos: [], vazia: { texto: "Estes veículos não estão mais à venda.", botao: "Ver veículos à venda", caminho: "/vitrine" } });
    expect(texto(h)).toContain("Estes veículos não estão mais à venda.");
    expect(texto(h)).not.toContain("motos");
    expect(h).not.toContain('class="lbl"');
  });

  it("test_ven_25_sem_contato_nao_mostra_o_bloco", async () => {
    expect(texto(await pagina({ contato: null }))).not.toContain("Venha ver de perto");
  });
});
