// Meu perfil e sino do painel da plataforma (T-539, PLT-22, PLT-23; CA-539-01 a 11). Renderização estática com a consulta no cache,
// como Perfil.test.tsx; a sessão do painel é simulada.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EuDoPainel } from "@/lib/api";

const estado = vi.hoisted(() => ({ eu: null as unknown, rota: "/perfil" }));
vi.mock("@/lib/sessao-plataforma", () => ({ CHAVE_DO_EU: ["plataforma", "eu"], useSessaoDoPainel: () => ({ eu: estado.eu, sair: async () => {}, executarComReconfirmacao: <T,>(a: () => Promise<T>) => a() }) }));
vi.mock("@/lib/sessao", () => ({ CHAVE_DO_EU: ["eu"], useSessao: () => ({ eu: null, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ usePathname: () => estado.rota, useRouter: () => ({ push: () => {}, replace: () => {}, back: () => {} }), useSearchParams: () => new URLSearchParams("") }));

import { euFalso } from "@/testes/falsos/falso-plataforma";
import { aparelhosFalsos, atividadeFalsa, atribuicaoFalsa } from "@/testes/falsos/falso-perfil";
import { CartaoDoPerfilDoPainel } from "./CartaoDoPerfilEmMais";
import { MeuPerfilDoPainel } from "./MeuPerfil";
import { PerfilDoMenuDoPainel } from "./PerfilDoMenu";
import { ListaDoSino, SinoDoPainel } from "./Sino";
import { AvisosPorDia } from "./PopupDoSino";
import { linhasDoAviso, linhaDasDuasEtapas } from "@/lib/perfil";

const HOJE = new Date("2026-10-07T15:00:00Z");
const como = (funcao: string, extra: Partial<EuDoPainel> = {}) => {
  estado.eu = { ...euFalso, nome: "Dono Giro", funcao, cartao: { nome: "Dono Giro", iniciais: "DG", foto_url: null, linha: funcao === "dono" ? "Dono" : "Financeiro" }, rotulo_funcao: funcao === "dono" ? "Dono" : "Financeiro", ...extra };
};
const renderizar = (filho: ReactNode, carregar: (c: QueryClient) => void = () => {}) => {
  const c = new QueryClient();
  carregar(c);
  return renderToStaticMarkup(<QueryClientProvider client={c}>{filho}</QueryClientProvider>);
};
const AVISOS_DO_DONO = ["empresa_nova", "teste_acabando", "fatura_atrasada", "cartao_recusado", "empresa_suspensa", "cancelamento_marcado", "suporte_bloqueado"].map((grupo) => ({ grupo, ligado: true }));
const carregado = (avisos = AVISOS_DO_DONO, ver_tudo = true) => (c: QueryClient) => {
  c.setQueryData(["perfil", "aparelhos"], { resultados: aparelhosFalsos, atribuicao_cidade: atribuicaoFalsa });
  c.setQueryData(["perfil", "avisos"], { resultados: avisos });
  c.setQueryData(["perfil", "atividade"], { ...atividadeFalsa, ver_tudo });
};
const sem = (texto: string, ...proibidos: (string | RegExp)[]) => proibidos.forEach((p) => expect(texto).not.toMatch(p));

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(HOJE);
});
afterEach(() => vi.useRealTimers());

describe("Meu perfil do painel (PLT-22)", () => {
  it("test_plt_22_pe_do_menu: avatar, nome e só a função, sem filial", () => {
    como("dono");
    const h = renderizar(<PerfilDoMenuDoPainel />);
    for (const t of ["Dono Giro", "DG", "Dono", 'href="/perfil"']) expect(h).toContain(t);
    sem(h, /Dono ·/, /Suporte Giro/);
    como("financeiro");
    expect(renderizar(<PerfilDoMenuDoPainel />)).toContain("Financeiro");
  });

  it("test_plt_22_pe_do_menu_marca_a_pagina_atual: aria-current em /perfil, com ou sem barra e com o prefixo da página reescrita", () => {
    como("dono");
    for (const rota of ["/perfil", "/perfil/", "/plataforma/perfil", "/plataforma/perfil/"]) {
      estado.rota = rota;
      expect(renderizar(<PerfilDoMenuDoPainel />), rota).toMatch(/aria-current="page"[^>]*href="\/perfil"/);
    }
    for (const rota of ["/", "/empresas", "/perfilx"]) {
      estado.rota = rota;
      expect(renderizar(<PerfilDoMenuDoPainel />), rota).not.toContain("aria-current");
    }
    estado.rota = "/perfil";
  });

  it("test_plt_22_cartao_no_menu_do_celular", () => {
    como("dono");
    const h = renderizar(<CartaoDoPerfilDoPainel />);
    expect(h).toContain("Meu perfil: Dono Giro");
    expect(h).toContain("Dono");
  });

  it("test_plt_22_cabecalho_e_campos: sem apelido nem filiais, com Função só de leitura", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    for (const t of ["Meu perfil", "Dono Giro", "2FA ativa", "Dados pessoais", "Nome", "Como devemos escrever", "E-mail de acesso", "Celular", "Para a equipe falar com você.", "Função", "Salvar alterações", "Ajusta o nome da função no menu e no cabeçalho"]) expect(h).toContain(t);
    sem(h, /Como prefere ser chamada/, /Primeiro nome ou apelido/, />Filiais</, /Todas as filiais/, /Quem muda é o Dono/);
  });

  it("test_plt_22_funcao_so_leitura: as outras funções leem 'Quem muda é o Dono.', sem link", () => {
    como("financeiro");
    const h = renderizar(<MeuPerfilDoPainel />, carregado([]));
    expect(h).toContain("Quem muda é o Dono.");
    sem(h, /href="\/admin\/usuarios"/);
  });

  it("test_plt_22_forma_de_tratamento: as opções vêm escritas na forma da função", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    for (const t of ["Sem escolha (Dono)", "Feminino (Dona)", "Masculino (Dono)"]) expect(h).toContain(t);
    como("dono", { forma_de_tratamento: "feminino", rotulo_funcao: "Dona" });
    expect(renderizar(<MeuPerfilDoPainel />, carregado())).toContain("Dona");
  });

  it("test_plt_22_duas_etapas_obrigatorias: 'obrigatória para a equipe Giro' e nada de desligar", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    expect(h).toContain("aplicativo autenticador · obrigatória para a equipe Giro");
    expect(h).toContain("Ativa");
    expect(h).toContain("Gerenciar");
    const eu = estado.eu as EuDoPainel;
    expect(linhaDasDuasEtapas({ ...eu.dois_fatores, ativo: true } as never, "administrador")).toContain("equipe Giro");
  });

  it("test_plt_22_aparelhos: cidade e crédito da base, sem link para a marca", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    for (const t of ["Aparelhos conectados", "Chrome no Windows", "Este aparelho", "Fortaleza", "IP Geolocation by DB-IP", "Desconectar", "Sair de todos os outros aparelhos"]) expect(h).toContain(t);
    expect(h).toContain("Vale só para você.");
    sem(h, /Empresa e marca/, /As cores da marca/);
  });

  it("test_plt_22_avisos_por_funcao: só as chaves que a API mandou, sem Resumo do dia", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    for (const t of ["Avisos para mim", "No sino do painel", "Empresa nova", "Teste acabando sem forma de pagamento", "Fatura atrasada", "Cartão recusado", "Empresa suspensa", "Cancelamento marcado", "Suporte bloqueado pela empresa"]) expect(h).toContain(t);
    sem(h, /Resumo do dia/, /chamado/i);
    como("financeiro");
    const f = renderizar(<MeuPerfilDoPainel />, carregado([{ grupo: "fatura_atrasada", ligado: true }, { grupo: "cartao_recusado", ligado: true }, { grupo: "empresa_suspensa", ligado: true }]));
    expect(f).toContain("Fatura atrasada");
    sem(f, /Empresa nova/, /Cancelamento marcado/);
  });

  it("test_plt_22_atividade: 'Ver tudo na auditoria' só com ver_tudo, para a auditoria do painel", () => {
    como("dono");
    const h = renderizar(<MeuPerfilDoPainel />, carregado());
    expect(h).toContain("Atividade recente");
    expect(h).toMatch(/href="\/auditoria"[^>]*>Ver tudo na auditoria/);
    como("financeiro");
    sem(renderizar(<MeuPerfilDoPainel />, carregado([], false)), /Ver tudo na auditoria/);
  });
});

describe("Sino do painel (PLT-23)", () => {
  const aviso = (id: number, tipo: string, titulo: string, criado_em: string, urgente = false, lida_em: string | null = null) => ({ id, tipo, titulo, link: "/plataforma/empresas/1", urgente, criado_em, lida_em });

  it("test_plt_23_linhas_do_aviso: o nome do tipo em cima e o titulo embaixo", () => {
    expect(linhasDoAviso(aviso(1, "empresa_nova", "Motos Litoral criou a conta", "2026-10-07T14:00:00Z"))).toEqual({ titulo: "Empresa nova", detalhe: "Motos Litoral criou a conta" });
    expect(linhasDoAviso(aviso(2, "compra_espera", "Frota Norte passou do teto do dia", "2026-10-07T14:00:00Z", true))).toEqual({ titulo: "Compra que espera a equipe", detalhe: "Frota Norte passou do teto do dia" });
    expect(linhasDoAviso(aviso(3, "acesso_bloqueado", "Paula Andrade, por tentativas erradas", "2026-10-07T14:00:00Z", true)).titulo).toBe("Acesso da equipe bloqueado");
  });

  it("test_plt_23_popup: urgente em vermelho, Hoje e Ontem, ícone por tipo", () => {
    const lista = [aviso(2, "ligar_para_empresa", "Roda Vida Locações · FAT-0003 atrasada há 7 dias", "2026-10-07T13:00:00Z", true), aviso(1, "empresa_suspensa", "Roda Vida Locações, por falta de pagamento", "2026-10-06T21:10:00Z", false, "2026-10-07T00:00:00Z")];
    const h = renderizar(<AvisosPorDia avisos={lista} aba="todas" aoMudarAba={() => {}} naoLidas={1} agora={HOJE} aoAbrir={() => {}} aoMarcarTodas={() => {}} />);
    for (const t of ["Ligar para a empresa", "Urgente", "Empresa suspensa", "Hoje", "Ontem", "Escolher avisos em Meu perfil"]) expect(h).toContain(t);
    expect(h.match(/bg-critical-soft/g)).toHaveLength(1);
  });

  it("test_plt_23_gaveta_do_celular: o nome do tipo em cima de cada aviso", () => {
    const lista = [aviso(1, "compra_espera", "Frota Norte passou do teto do dia", "2026-10-07T14:00:00Z", true)];
    const h = renderizar(<ListaDoSino avisos={lista} aba="todas" aoMudarAba={() => {}} naoLidas={1} agora={HOJE} aoAbrir={() => {}} aoMarcarTodas={() => {}} comNomeDoTipo />);
    expect(h).toContain("Compra que espera a equipe");
    expect(h).toContain("Frota Norte passou do teto do dia");
  });

  it("test_plt_23_sino_no_topo: o botão com o número; sem avisos, sem contador", () => {
    como("dono");
    const h = renderizar(<SinoDoPainel />, (c) => c.setQueryData(["sino", "todas"], { resultados: [], nao_lidas: 12, proxima: null }));
    expect(h).toContain("Notificações, 12 não lidas");
    expect(h).toContain("9+");
    const vazio = renderizar(<SinoDoPainel />, (c) => c.setQueryData(["sino", "todas"], { resultados: [], nao_lidas: 0, proxima: null }));
    expect(vazio).toContain('aria-label="Notificações"');
    sem(vazio, /9\+/);
  });
});
