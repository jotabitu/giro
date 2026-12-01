import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { Eu } from "@/lib/api";

const sessao = vi.hoisted(() => ({ veiculos: "editar" as string }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: () => {}, replace: () => {} }), usePathname: () => "/veiculos", useSearchParams: () => new URLSearchParams() }));
vi.mock("@/lib/sessao", () => ({
  useSessao: () => ({ eu: { filiais: [{ id: 1, nome: "Filial Centro" }], pode: { veiculos: sessao.veiculos } } as unknown as Eu, sair: async () => {} }),
}));

import { ListaVeiculos } from "./ListaVeiculos";
import { NovoVeiculoForm } from "./NovoVeiculoForm";

const html = (el: React.ReactElement) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}>{el}</QueryClientProvider>);

describe("botão Cadastrar veículo na Frota", () => {
  it("aparece uma vez só, como botão preto com texto, para quem pode editar veículos", () => {
    sessao.veiculos = "editar";
    const h = html(<ListaVeiculos />);
    expect(h).toContain('href="/veiculos/novo"');
    expect(h).toContain("Cadastrar veículo");
    expect(h.match(/href="\/veiculos\/novo"/g)).toHaveLength(1);
    expect(h).toContain("wl-btn wl-btn--solid");
    expect(h).not.toContain("wl-icon-btn");
    expect(h).not.toContain('aria-label="Cadastrar veículo"');
  });

  it("não aparece para quem só vê ou só registra km", () => {
    for (const p of ["nao", "km_e_avarias"]) {
      sessao.veiculos = p;
      expect(html(<ListaVeiculos />)).not.toContain("/veiculos/novo");
    }
  });
});

describe("tela Cadastrar veículo", () => {
  it("mostra os campos do contrato e as filiais da pessoa", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    for (const t of ["Placa", "Marca", "Modelo", "Chassi", "Renavam", "Km atual", "Veículo", "Salvar veículo", "Salvar e cadastrar outro"]) expect(h).toContain(t);
    expect(h).toContain("Nunca diminui depois de salvo");
    expect(h).toContain(">Filial Centro</option>");
  });

  it("test_vei_09_cadastro_mostra_combustivel_dados_do_documento_rastreador_e_anotacoes_todos_opcionais (CA-421-06, CA-421-08)", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    for (const t of ["Combustível", "Espécie", "Tipo", "Carroceria", "Potência (cv)", "Cilindrada (cc)", "Lotação (pessoas)", "Peso bruto total (kg)", "Número do motor", "Observações do CRLV-e", "Rastreador · número ou IMEI", "Rastreador · empresa", "Anotações"]) expect(h).toContain(t);
    // Opcionais: nenhum campo da VEI-09 é obrigatório na tela.
    expect(h).not.toMatch(/(Combustível|Potência|Lotação|Anotações)[^<]*<[^>]*required/);
    for (const flex of ['<option value="flex">Flex</option>', '<option value="gasolina">Gasolina</option>']) expect(h).toContain(flex);
  });

  it("test_vei_11_tipo_do_veiculo_com_moto_marcado_e_sem_tipo_de_plano (CA-438-01, ADR 0043)", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    const tipo = h.indexOf(">Veículo</label>");
    expect(tipo).toBeGreaterThan(h.indexOf(">Filial</label>"));
    expect(h).toMatch(/<option value="moto" selected="">Moto<\/option>/);
    expect(h).toContain('<option value="carro">Carro</option>');
    // ADR 0043: o tipo de plano e a prévia dos preços da categoria saíram do cadastro.
    expect(h).not.toContain("Tipo de plano");
    expect(h).not.toContain("Preços da categoria");
  });

  it("test_vei_12_rodape_do_cadastro_diz_indisponivel_sem_preco (T-522)", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    expect(h).toContain(
      "O veículo entra na frota como Indisponível, sem preço. Ele passa a Disponível quando tiver um plano ligado em Planos e preços. Placa e chassi não podem repetir, nem de veículo vendido ou baixado.",
    );
    expect(h).not.toContain("entra na frota como Disponível");
  });

  it("a leitura do CRLV-e está ligada e a FIPE segue desativada (VEI-08)", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    expect(h).toMatch(/<button(?![^>]*disabled)[^>]*>Enviar CRLV-e/);
    expect(h).toContain('accept=".pdf,application/pdf"');
    expect(h).toContain("Envie o PDF do CRLV-e e preenchemos placa");
    // T-521 (CA-521-04): o modelo usa a lista de sugestões do design system, não o datalist do navegador.
    expect(h).not.toContain("<datalist");
    expect(h).not.toContain('list="modelos-do-catalogo"');
    expect(h).toMatch(/<input[^>]*role="combobox"[^>]*name="modelo"/);
    expect(h).toContain('role="listbox" aria-label="Da lista FIPE"');
    expect(h).toContain("Escolha da lista ou digite");
    expect(h).not.toContain("Validade do CRLV");
    expect(h).toContain("A consulta FIPE ainda não está disponível");
  });

  it("T-519: o bloco do painel lateral e a barra flutuante submetem o mesmo form; a barra nasce escondida até o bloco sair da tela", () => {
    sessao.veiculos = "editar";
    const h = html(<NovoVeiculoForm />);
    const formulario = h.slice(h.indexOf("<form"), h.indexOf("</form>"));
    // Os dois botões principais estão dentro do mesmo <form>: Enter e clique salvam do mesmo jeito.
    expect(formulario.match(/<button type="submit"[^>]*>Salvar veículo<\/button>/g)).toHaveLength(2);
    expect(formulario.match(/>Salvar e cadastrar outro</g)).toHaveLength(1);
    expect(formulario.match(/>Cancelar</g)).toHaveLength(2);
    expect(formulario.indexOf("Salvar e cadastrar outro")).toBeLessThan(formulario.indexOf("sticky bottom-[88px]"));
    // Antes da primeira medida o bloco conta como visível: a barra fica inerte e invisível.
    expect(formulario).toMatch(/aria-hidden="true"[^>]*inert=""[^>]*class="sticky bottom-\[88px\][^"]*opacity-0/);
  });

  it("perfil sem permissão não vê o formulário", () => {
    sessao.veiculos = "nao";
    const h = html(<NovoVeiculoForm />);
    expect(h).toContain("Seu perfil não cadastra veículos");
    expect(h).not.toContain("Chassi");
  });
});
