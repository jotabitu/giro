// Meu perfil, avisos, sino e pé do menu (T-538, CA-538-01 a 27; USR-10 a USR-17, AUT-22). Renderização estática com a consulta no cache;
// os dados são os falsos do contrato (docs/api/perfil.md) até os PRs do Backend entrarem.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Eu } from "@/lib/api";

const estado = vi.hoisted(() => ({ eu: null as unknown, rota: "/inicio" }));
vi.mock("@/lib/sessao", () => ({ CHAVE_DO_EU: ["eu"], useSessao: () => ({ eu: estado.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ usePathname: () => estado.rota, useRouter: () => ({ push: () => {}, replace: () => {} }), useSearchParams: () => new URLSearchParams("") }));

import { rotaPermitida } from "@/lib/menu";
import {
  contadorDoSino,
  linhaDaSenha,
  linhaDasDuasEtapas,
  linhaDoAparelho,
  linkSeguro,
  nomeDoAparelho,
  nomeNoCelular,
  obrigacaoDasDuasEtapas,
  opcoesDaForma,
  perfilDaTela,
  quandoDaAtividade,
  rotuloDoApelido,
  tempoDaSenha,
  ultimoUso,
} from "@/lib/perfil";
import { aparelhosFalsos, atribuicaoFalsa, atividadeFalsa, avisosFalsos, muitasNotificacoesFalsas, notificacoesFalsas, perfilFalso, ultimaAcaoDePerfilFalsa } from "@/testes/falsos/falso-perfil";
import { euFalsoDe } from "@/testes/falsos/falso";
import { CartaoDoPerfilEmMais } from "./CartaoDoPerfilEmMais";
import { ListaDoSino } from "./Sino";
import { AvisosPorDia } from "./PopupDoSino";
import { avisosPorDia, linhasDoAviso } from "@/lib/perfil";
import { Sidebar } from "@/design-system";
import { MeuPerfil } from "./MeuPerfil";
import { PerfilDoMenu } from "./PerfilDoMenu";

const MARIANA = "mariana@motorapida.com.br";
const HOJE = new Date("2026-10-07T15:00:00Z");

function renderizar(filho: ReactNode, carregar: (c: QueryClient) => void = () => {}): string {
  const cliente = new QueryClient();
  carregar(cliente);
  return renderToStaticMarkup(<QueryClientProvider client={cliente}>{filho}</QueryClientProvider>);
}
const como = (email: string, rota = "/inicio", extra: Partial<Eu> = {}) => {
  estado.eu = { ...euFalsoDe(email), ...extra };
  estado.rota = rota;
};
const sem = (texto: string, ...proibidos: (string | RegExp)[]) => proibidos.forEach((p) => expect(texto).not.toMatch(p));
const completo = (c: QueryClient) => {
  c.setQueryData(["perfil", "aparelhos"], { resultados: aparelhosFalsos, atribuicao_cidade: atribuicaoFalsa });
  c.setQueryData(["perfil", "avisos"], { resultados: avisosFalsos });
  c.setQueryData(["perfil", "atividade"], atividadeFalsa);
};

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(HOJE);
});
afterEach(() => vi.useRealTimers());

describe("Perfil no pé do menu (CA-538-01 a 03, USR-10)", () => {
  it("test_usr_10_pe_do_menu_da_mariana: avatar MC, nome, perfil na forma escolhida e Sair da conta", () => {
    como(MARIANA);
    const h = renderizar(<PerfilDoMenu />);
    for (const t of ["MC", "Mariana Costa", "Administradora", 'aria-label="Meu perfil: Mariana Costa"', 'aria-label="Sair da conta"', 'href="/perfil"']) expect(h).toContain(t);
    sem(h, /aria-current/);
  });

  it("em Meu perfil o bloco é a página atual", () => {
    como(MARIANA, "/perfil");
    expect(renderizar(<PerfilDoMenu />)).toContain('aria-current="page"');
  });

  it("test_usr_10_cartao_linha_por_perfil_e_filiais: a linha de baixo vem pronta da API", () => {
    como("rodrigo@motorapida.com.br");
    expect(renderizar(<PerfilDoMenu />)).toContain("Gerente · Filial Centro");
    como("financeiro@motorapida.com.br");
    expect(renderizar(<PerfilDoMenu />)).toContain("Financeiro · todas as filiais");
    como("joao@motorapida.com.br");
    expect(renderizar(<PerfilDoMenu />)).toContain("Vistoriador · Filial Centro");
  });

  it("test_usr_10_nome_longo: o nome inteiro fica no rótulo de acessibilidade", () => {
    como(MARIANA, "/inicio", { cartao: { nome: "Lúcia Fernanda de Freitas", iniciais: "LF", foto_url: null, linha: "Financeiro · todas as filiais" } });
    const h = renderizar(<PerfilDoMenu />);
    expect(h).toContain('aria-label="Meu perfil: Lúcia Fernanda de Freitas"');
    expect(h).toContain("LF");
  });

  it("com foto, o avatar mostra a foto no lugar das iniciais", () => {
    como(MARIANA, "/inicio", { cartao: { nome: "Mariana Costa", iniciais: "MC", foto_url: "https://arquivos.example/foto.jpg?assinatura=x", linha: "Administradora" } });
    expect(renderizar(<PerfilDoMenu />)).toContain('<img src="https://arquivos.example/foto.jpg?assinatura=x"');
  });

  it("test_plt_07_modo_suporte: o pé mostra Suporte Giro, sem link e sem o ícone de sair; Meu perfil não abre", () => {
    como(MARIANA, "/inicio", { suporte: { acesso_suporte_id: 31, nome: "Diego Santos", permissao: "ver", fim: "2026-10-07T15:30:00Z", motivo: "Chamado #1042" } });
    const h = renderizar(<PerfilDoMenu />);
    expect(h).toContain("Suporte Giro");
    expect(h).toContain("só ver");
    sem(h, /href="\/perfil"/, /Sair da conta/);
    expect(rotaPermitida(estado.eu as Eu, "/perfil")).toBe(false);
    como(MARIANA);
    expect(rotaPermitida(estado.eu as Eu, "/perfil")).toBe(true);
  });

  it("o cartão do topo de Mais no celular abre Meu perfil", () => {
    como("rodrigo@motorapida.com.br");
    const h = renderizar(<CartaoDoPerfilEmMais />);
    expect(h).toContain('href="/perfil"');
    expect(h).toContain("Rodrigo Pinheiro");
    expect(h).toContain("Gerente · Filial Centro");
  });
});

describe("Forma de tratamento (CA-538-25, USR-11)", () => {
  it("test_usr_11_forma_de_tratamento: o rótulo do apelido e as três opções seguem a forma", () => {
    expect(rotuloDoApelido("feminino")).toBe("Como prefere ser chamada");
    expect(rotuloDoApelido("masculino")).toBe("Como prefere ser chamado");
    expect(rotuloDoApelido("")).toBe("Primeiro nome ou apelido");
    expect(opcoesDaForma("administrador").map((o) => o.rotulo)).toEqual(["Sem escolha (Administrador)", "Feminino (Administradora)", "Masculino (Administrador)"]);
    expect(opcoesDaForma("vendedor")[1]?.rotulo).toBe("Feminino (Vendedora)");
  });

  it("o seed grava feminino para Mariana, Bruna e a financeira, e masculino para Rodrigo e João", () => {
    const rotulo = (e: string) => perfilDaTela(euFalsoDe(e)).rotulo_perfil;
    expect(rotulo(MARIANA)).toBe("Administradora");
    expect(rotulo("bruna@motorapida.com.br")).toBe("Vendedora");
    expect(rotulo("rodrigo@motorapida.com.br")).toBe("Gerente");
    expect(rotulo("joao@motorapida.com.br")).toBe("Vistoriador");
  });

  it("sem os campos novos (Backend 1 ainda não entrou), a tela cai no que o eu já tem", () => {
    const { rotulo_perfil: _r, cartao: _c, iniciais: _i, ...velho } = euFalsoDe(MARIANA);
    const p = perfilDaTela(velho as Eu);
    expect(p.rotulo_perfil).toBe("Administrador");
    expect(p.cartao.linha).toBe("Administrador");
    expect(p.iniciais).toBe("MC");
  });
});

describe("Meu perfil da Mariana em 07 out (CA-538-04, 11 a 14, 17, 18, 22)", () => {
  it("test_usr_11_cabecalho_e_dados_pessoais: ordem, rótulos e dicas da referência", () => {
    como(MARIANA, "/perfil");
    const h = renderizar(<MeuPerfil />, completo);
    for (const t of ["Sua conta", "Meu perfil", "Sair da conta", "Mariana Costa", "Administradora", "Todas as filiais", "2FA ativa", "Trocar foto", "Dados pessoais", "Nome", "Como prefere ser chamada", "Aparece no “Bom dia” do início", "Como devemos escrever", "Sem escolha (Administrador)", "Feminino (Administradora)", "Masculino (Administrador)", "Ajusta o nome do perfil no menu e no cabeçalho", "E-mail de acesso", "mariana@motorapida.com.br", "Trocar pede confirmação no e-mail novo", "Celular", "Para a equipe falar com você.", "Perfil de acesso", "Muda em", "Usuários", 'href="/admin/usuarios"', "Filiais", "Todas (2)", "Cancelar", "Salvar alterações"]) expect(h).toContain(t);
    expect(h.indexOf("Nome")).toBeLessThan(h.indexOf("Como devemos escrever"));
    expect(h.indexOf("Dados pessoais")).toBeLessThan(h.indexOf("Segurança"));
    expect(h).toMatch(/<option value="feminino" selected="">Feminino \(Administradora\)/);
    expect(h).toMatch(/<button[^>]*disabled=""[^>]*>Salvar alterações/);
  });

  it("test_usr_13_segurança: senha, duas etapas obrigatórias e aparelhos, sem IP", () => {
    como(MARIANA, "/perfil");
    vi.setSystemTime(new Date("2026-10-07T12:14:00Z"));
    const h = renderizar(<MeuPerfil />, completo);
    for (const t of ["Segurança", "Senha", "trocada há 2 meses · 07 ago", "trocada em 07 ago", "Trocar senha", "Verificação em duas etapas", "aplicativo autenticador · obrigatória para administradores", "Ativa", "Gerenciar", "Aparelhos conectados", "Chrome no Windows", "Este aparelho", "Safari no iPhone", "ontem, 21:14", "Desconectar", "Sair de todos os outros aparelhos"]) expect(h).toContain(t);
    sem(h, /177\.12/);
    expect(h.indexOf("Chrome no Windows")).toBeLessThan(h.indexOf("Safari no iPhone"));
  });

  it("só o aparelho atual: sem Desconectar e sem Sair de todos os outros aparelhos (CA-538-13)", () => {
    como(MARIANA, "/perfil");
    const h = renderizar(<MeuPerfil />, (c) => {
      completo(c);
      c.setQueryData(["perfil", "aparelhos"], { resultados: aparelhosFalsos.filter((a) => a.atual), atribuicao_cidade: atribuicaoFalsa });
    });
    sem(h, />Desconectar</, /Sair de todos os outros aparelhos/);
  });

  it("test_usr_16_aparencia: Claro marcado e o link de Empresa e marca só para o administrador", () => {
    como(MARIANA, "/perfil");
    const h = renderizar(<MeuPerfil />, completo);
    expect(h).toMatch(/aria-pressed="true"[^>]*>Claro/);
    for (const t of ["Aparência", "Escuro", "Do sistema", "Vale só para você. As cores da marca vêm de ", 'href="/admin/marca"']) expect(h).toContain(t);
    como("rodrigo@motorapida.com.br", "/perfil");
    const g = renderizar(<MeuPerfil />, completo);
    expect(g).toContain("Vale só para você. As cores da marca vêm de Empresa e marca.");
    sem(g, /href="\/admin\/marca"/);
  });

  it("test_usr_17_avisos_para_mim: uma chave por grupo que a API mandou, com os textos fixos, e só elas", () => {
    como(MARIANA, "/perfil");
    const h = renderizar(<MeuPerfil />, completo);
    for (const t of ["Avisos para mim", "No sino do sistema e no celular", "Parcela atrasada", "quando um cliente passa do vencimento", "Aprovação pedida", "desconto, cancelamento ou estorno", "Manutenção chegando", "óleo e revisão pelos km", "Documento vencendo", "CRLV, seguro e IPVA", "Resumo do dia por e-mail", "todo dia às 19h"]) expect(h).toContain(t);
    expect(h.match(/role="switch"/g)).toHaveLength(5);
    expect(h.match(/role="switch"[^>]*aria-checked="false"[^>]*aria-label="Resumo do dia por e-mail"|aria-checked="false"[^>]*aria-label="Resumo do dia por e-mail"/g)).toHaveLength(1);
    // Vistoriador e vendedor sem permissão extra: a API manda lista vazia e o bloco não aparece.
    como("joao@motorapida.com.br", "/perfil");
    sem(renderizar(<MeuPerfil />, (c) => { completo(c); c.setQueryData(["perfil", "avisos"], { resultados: [] }); }), /Avisos para mim/);
    // Manutenção só entra se a API mandar a chave.
    como(MARIANA, "/perfil");
    sem(renderizar(<MeuPerfil />, (c) => { completo(c); c.setQueryData(["perfil", "avisos"], { resultados: avisosFalsos.filter((a) => a.grupo !== "manutencao_chegando") }); }), /Manutenção chegando/);
  });

  it("test_usr_17_atividade_recente: frases da API, com o link da auditoria só para quem a API autoriza", () => {
    como(MARIANA, "/perfil");
    const h = renderizar(<MeuPerfil />, completo);
    for (const t of ["Atividade recente", "Hoje, 09:12", "entrou pelo Chrome", "Ontem, 15:02", "convidou João Silva", "Ver tudo na auditoria", 'href="/admin/auditoria"']) expect(h).toContain(t);
    como("rodrigo@motorapida.com.br", "/perfil");
    const g = renderizar(<MeuPerfil />, (c) => { completo(c); c.setQueryData(["perfil", "atividade"], { ...atividadeFalsa, ver_tudo: false }); });
    sem(g, /Ver tudo na auditoria/);
    const v = renderizar(<MeuPerfil />, (c) => { completo(c); c.setQueryData(["perfil", "atividade"], { resultados: [], ver_tudo: false }); });
    expect(v).toContain("Nada por aqui ainda.");
  });

  it("test_usr_11_perfil_de_quem_nao_e_admin: Quem muda é o administrador., sem link", () => {
    como("rodrigo@motorapida.com.br", "/perfil");
    const h = renderizar(<MeuPerfil />, completo);
    expect(h).toContain("Quem muda é o administrador.");
    sem(h, /Muda em/, /href="\/admin\/usuarios"/);
    expect(h).toContain("Como prefere ser chamado");
    expect(h).toContain(perfilDaTela(euFalsoDe("rodrigo@motorapida.com.br")).rotulo_filiais);
  });

  it("test_usr_12_troca_de_email_pendente: a tela diz que espera a confirmação e deixa cancelar", () => {
    como(MARIANA, "/perfil", { troca_email_pendente: { email_novo: "mariana.costa@motorapida.com.br", expira_em: "2026-10-07T16:00:00Z" } });
    const h = renderizar(<MeuPerfil />, completo);
    expect(h).toContain("Esperando a confirmação em mariana.costa@motorapida.com.br.");
    expect(h).toContain("Cancelar a troca");
  });
});

describe("Textos formatados pelas faixas das regras (USR-13, USR-14)", () => {
  it("test_usr_13_data_da_senha: hoje, ontem, dias, meses e anos; sem data, sem linha", () => {
    const tempo = (iso: string) => tempoDaSenha(iso, HOJE);
    expect(tempo("2026-10-07T12:00:00Z")).toBe("hoje");
    expect(tempo("2026-10-06T12:00:00Z")).toBe("ontem");
    expect(tempo("2026-09-27T12:00:00Z")).toBe("há 10 dias");
    expect(tempo("2026-08-07T14:20:00Z")).toBe("há 2 meses");
    expect(tempo("2025-09-01T12:00:00Z")).toBe("há 1 ano");
    expect(linhaDaSenha("2026-08-07T14:20:00Z", HOJE)).toBe("trocada há 2 meses · 07 ago");
    expect(linhaDaSenha("2026-08-07T14:20:00Z", HOJE, true)).toBe("trocada em 07 ago");
    expect(linhaDaSenha("2026-10-07T12:00:00Z", HOJE)).toBe("trocada hoje · 07 out");
    expect(linhaDaSenha(null, HOJE)).toBe("");
  });

  it("test_usr_13_duas_etapas_por_perfil: a frase de obrigação segue obrigatorio_por e o perfil", () => {
    const base = { ativo: true, codigos_recuperacao_restantes: 8 };
    expect(linhaDasDuasEtapas({ ...base, obrigatorio: true, obrigatorio_por: "perfil" }, "administrador")).toBe("aplicativo autenticador · obrigatória para administradores");
    expect(obrigacaoDasDuasEtapas({ ...base, obrigatorio: true, obrigatorio_por: "perfil" }, "financeiro")).toBe("obrigatória para o financeiro");
    expect(obrigacaoDasDuasEtapas({ ...base, obrigatorio: true, obrigatorio_por: "empresa" }, "gerente")).toBe("obrigatória na empresa");
    expect(linhaDasDuasEtapas({ ...base, obrigatorio: false }, "gerente")).toBe("aplicativo autenticador");
    expect(linhaDasDuasEtapas({ ...base, obrigatorio: true, obrigatorio_por: "perfil" }, "administrador", true)).toBe("aplicativo autenticador · ativa");
  });

  it("test_usr_14_lista_de_aparelhos: último uso por faixa, cidade e Este iPhone no celular", () => {
    expect(ultimoUso("2026-10-07T14:58:00Z", HOJE)).toBe("agora");
    expect(ultimoUso("2026-10-07T12:12:00Z", HOJE)).toBe("hoje, 09:12");
    expect(ultimoUso("2026-10-07T00:14:00Z", HOJE)).toBe("ontem, 21:14");
    expect(ultimoUso("2026-10-01T15:00:00Z", HOJE)).toBe("01 out, 12:00");
    const [atual, outro] = aparelhosFalsos as [(typeof aparelhosFalsos)[number], (typeof aparelhosFalsos)[number]];
    const ios = { ...atual, aparelho: "Safari no iPhone", sistema: "ios" as const };
    expect(nomeNoCelular(ios)).toBe("Este iPhone");
    expect(nomeNoCelular({ ...atual, sistema: "android" })).toBe("Este Android");
    expect(nomeNoCelular(atual)).toBe("Este computador");
    expect(nomeNoCelular(outro)).toBe("Safari no iPhone");
    expect(nomeDoAparelho({ aparelho: " " })).toBe("Navegador desconhecido");
    // A cidade vem da API (ADR 0048); sem ela, só o último uso.
    expect(linhaDoAparelho({ ...atual, ultimo_uso: "2026-10-07T14:58:00Z" }, HOJE)).toBe("Fortaleza, CE · agora");
    expect(linhaDoAparelho({ ...atual, ultimo_uso: "2026-10-07T14:58:00Z" }, HOJE, true)).toBe("agora · Fortaleza");
    expect(linhaDoAparelho({ ...atual, cidade: "", ultimo_uso: "2026-10-07T14:58:00Z" }, HOJE)).toBe("agora");
  });

  it("atividade recente: Hoje, Ontem e a data curta", () => {
    expect(quandoDaAtividade("2026-10-07T12:12:00Z", HOJE)).toBe("Hoje, 09:12");
    expect(quandoDaAtividade("2026-10-06T21:10:00Z", HOJE)).toBe("Ontem, 18:10");
    expect(quandoDaAtividade("2026-10-05T12:00:00Z", HOJE)).toBe("05 out");
  });
});

describe("Sino (CA-538-26 e 27, AUT-22)", () => {
  it("test_aut_22_sino_contador_de_nao_lidas: 9+ acima de 9 e nada sem não lidas", () => {
    expect([0, 1, 9, 10, 12].map(contadorDoSino)).toEqual([null, "1", "9", "9+", "9+"]);
  });

  it("test_aut_22_sino_link_so_interno: caminho da locadora segue; link de fora não", () => {
    const origem = "https://motorapida.girolocadoras.com.br";
    for (const link of ["/financeiro/contas-a-receber", "/veiculos/501", "/financeiro?aba=atrasadas#x"]) expect(linkSeguro({ link }, origem)).toBe(link);
    // S1 da Segurança no #864: tab, nova linha e retorno entre as barras viram "//mal.example" no navegador.
    const recusados = ["https://mal.example/x", "//mal.example", "javascript:alert(1)", "\\\\mal", "/\\mal.example", "/\t/mal.example", "/\n/mal.example", "/\r/mal.example", "/\u0000/mal.example", "/ok\u007f", "", null];
    for (const link of recusados) expect(linkSeguro({ link }, origem)).toBeNull();
  });

  const lista = (props: Partial<Parameters<typeof ListaDoSino>[0]> = {}) =>
    renderToStaticMarkup(<ListaDoSino avisos={notificacoesFalsas.resultados} aba="todas" aoMudarAba={() => {}} naoLidas={notificacoesFalsas.nao_lidas} agora={new Date("2026-10-08T12:30:00Z")} aoAbrir={() => {}} aoMarcarTodas={() => {}} {...props} />);

  it("a lista tem Notificações, Todas, Não lidas com o número, Marcar todas como lidas e o caminho para Meu perfil", () => {
    const h = lista();
    for (const t of ["Todas", "Não lidas", "Marcar todas como lidas", "Escolher avisos em Meu perfil", 'href="/perfil#avisos"', "Parcela de Carlos Souza venceu em 07 out", "há 30 min"]) expect(h).toContain(t);
    expect(h).toMatch(/aria-pressed="false"[^>]*>Não lidas 2</);
    expect(h.match(/aria-label="Não lida"/g)).toHaveLength(2);
    sem(h, /Como avisar/);
  });

  it("com 12 não lidas, o contador da aba mostra 9+; sem não lidas, Marcar todas fica travado", () => {
    expect(lista({ avisos: muitasNotificacoesFalsas.resultados, naoLidas: 12 })).toContain("Não lidas 9+");
    expect(lista({ naoLidas: 0 })).toMatch(/<button[^>]*disabled=""[^>]*>Marcar todas como lidas/);
  });

  it("vazio, carregando e erro", () => {
    expect(lista({ avisos: [], naoLidas: 0 })).toContain("Nada por aqui ainda.");
    expect(lista({ avisos: [], aba: "nao_lidas", naoLidas: 0 })).toContain("Nenhum aviso novo.");
    expect(lista({ avisos: undefined, carregando: true })).toContain("Carregando…");
    expect(lista({ erro: new Error("x") })).toContain("Não foi possível concluir agora.");
  });

  it("test_aut_22_sino_ler_e_ler_todas: ler baixa o número em 1; ler todas zera", async () => {
    await perfilFalso.lerNotificacao(3);
    expect((await perfilFalso.notificacoes()).nao_lidas).toBe(1);
    expect((await perfilFalso.notificacoes({ nao_lidas: true })).resultados).toHaveLength(1);
    await perfilFalso.lerTodasAsNotificacoes();
    expect((await perfilFalso.notificacoes()).nao_lidas).toBe(0);
    expect(ultimaAcaoDePerfilFalsa()?.acao).toBe("ler-todas");
    await expect(perfilFalso.lerNotificacao(999)).rejects.toMatchObject({ status: 404 });
  });
});

describe("Troca de e-mail pela API falsa (CA-538-08 a 10)", () => {
  it("pede com a senha certa e recusa e-mail de outra pessoa da empresa", async () => {
    const r = await perfilFalso.pedirTrocaDeEmail({ email_novo: "mariana.costa@motorapida.com.br", senha: "senhaforte123" });
    expect(r.mensagem).toBe("Enviamos um link para mariana.costa@motorapida.com.br. O e-mail só muda quando você confirmar.");
    await expect(perfilFalso.pedirTrocaDeEmail({ email_novo: "rodrigo@motorapida.com.br", senha: "senhaforte123" })).rejects.toMatchObject({ status: 409, codigo: "email_em_uso" });
    await expect(perfilFalso.pedirTrocaDeEmail({ email_novo: "x@y.com", senha: "errada" })).rejects.toMatchObject({ status: 400 });
  });

  it("confirmar: o link certo confirma; qualquer outro é 410 com a frase da regra", async () => {
    await expect(perfilFalso.confirmarEmail("link-valido")).resolves.toEqual({ mensagem: "Pronto. Seu e-mail de acesso mudou." });
    await expect(perfilFalso.confirmarEmail("vencido")).rejects.toMatchObject({ status: 410, message: "Este link venceu. Peça a troca de novo em Meu perfil." });
  });
});

describe("Ativar o aparelho novo das 2 etapas (B1 da Segurança no #864)", () => {
  it("test_usr_02_ativar_guarda_o_access_novo", async () => {
    const http = await import("@/lib/api/http");
    const { perfilApi } = await import("@/lib/api/perfil");
    const antes = http.accessAtual();
    const bruto = vi.spyOn(http.http, "post").mockResolvedValue({ codigos_recuperacao: ["A1B2-C3D4"], access: "header.payload.assinatura" });
    const r = await perfilApi.ativarAutenticador("123456");
    expect(r.codigos_recuperacao).toEqual(["A1B2-C3D4"]);
    expect(http.accessAtual()).toBe("header.payload.assinatura");
    bruto.mockRestore();
    http.definirAccess(antes);
  });
});

describe("sino ao lado do nome da empresa", () => {
  it("test_aut_22_o_sino_fica_na_linha_da_marca_no_topo_do_menu", () => {
    const h = renderToStaticMarkup(<Sidebar marca={{ nome: "Moto Rápida" }} grupos={[]} acaoDaMarca={<button aria-label="Notificações" />} />);
    expect(h).toContain("wl-brand-row wl-brand-row--acao");
    expect(h.indexOf("Moto Rápida")).toBeLessThan(h.indexOf("Notificações"));
    expect(renderToStaticMarkup(<Sidebar marca={{ nome: "Moto Rápida" }} grupos={[]} />)).not.toContain("wl-brand-row--acao");
  });
});

describe("crédito da cidade (ADR 0048)", () => {
  const tela = (atribuicao: { texto: string; url: string } | null) => {
    como("mariana@motorapida.com.br", "/perfil");
    return renderizar(<MeuPerfil />, (c) => {
      completo(c);
      c.setQueryData(["perfil", "aparelhos"], { resultados: aparelhosFalsos, atribuicao_cidade: atribuicao });
    });
  };

  it("test_usr_14_atribuicao_cidade: o texto e o link são os da API, em nova aba", () => {
    const h = tela({ texto: "Cidade por Outra Base", url: "https://base.example/licenca" });
    expect(h).toMatch(/<a href="https:\/\/base\.example\/licenca" target="_blank" rel="noopener noreferrer"[^>]*>Cidade por Outra Base<\/a>/);
    expect(h).toContain("Fortaleza");
    sem(h, /db-ip/i);
  });

  it("test_usr_14_sem_atribuicao_nao_mostra_cidade", () => {
    sem(tela(null), /Fortaleza/, /db-ip/i);
  });
});

describe("pop-up do sino, agrupado por dia", () => {
  const aviso = (id: number, tipo: string, titulo: string, criado_em: string, urgente = false, lida_em: string | null = null) => ({ id, tipo, titulo, link: "", urgente, criado_em, lida_em });
  const lista = [
    aviso(3, "aprovacao_pedida", "Aprovação pedida: Despesa de R$ 1.200,00", "2026-10-07T14:28:00Z"),
    aviso(2, "parcela_atrasada", "Parcela de Carlos Souza venceu em 06 out", "2026-10-07T13:00:00Z", true),
    aviso(1, "veiculo_parado", "O veículo QXA-4B21 está parado há 30 dias", "2026-10-06T21:10:00Z", false, "2026-10-07T00:00:00Z"),
  ];
  const html = (naoLidas = 2) => renderizar(<AvisosPorDia avisos={lista} aba="todas" aoMudarAba={() => {}} naoLidas={naoLidas} agora={HOJE} aoAbrir={() => {}} aoMarcarTodas={() => {}} />);

  it("test_aut_22_avisos_por_dia: Hoje e Ontem, na ordem da API", () => {
    expect(avisosPorDia(lista, HOJE).map((b) => [b.dia, b.avisos.map((a) => a.id)])).toEqual([["Hoje", [3, 2]], ["Ontem", [1]]]);
    expect(avisosPorDia([aviso(9, "x", "y", "2026-10-01T15:00:00Z")], HOJE)[0]?.dia).toBe("01 out");
  });

  it("test_aut_22_linhas_do_aviso: o nome do tipo em cima; sem nome, o próprio título", () => {
    expect(linhasDoAviso(lista[0]!)).toEqual({ titulo: "Aprovação pedida", detalhe: "Despesa de R$ 1.200,00" });
    expect(linhasDoAviso(lista[1]!)).toEqual({ titulo: "Parcela atrasada", detalhe: "Parcela de Carlos Souza venceu em 06 out" });
    expect(linhasDoAviso(lista[2]!)).toEqual({ titulo: "O veículo QXA-4B21 está parado há 30 dias", detalhe: null });
    expect(linhasDoAviso({ tipo: "despesa_recusada", titulo: "Despesa recusada: Pneu. Sem nota" })).toEqual({ titulo: "Despesa recusada", detalhe: "Pneu. Sem nota" });
  });

  it("test_aut_21_aviso_agrupado: o texto e o link vêm da API e abrem a aba Em atraso", () => {
    const agrupado = { ...aviso(4, "parcela_atrasada", "6 parcelas atrasadas hoje", "2026-10-08T12:00:00Z"), link: "/financeiro/receber?aba=atrasadas" };
    expect(linhasDoAviso(agrupado)).toEqual({ titulo: "Parcela atrasada", detalhe: "6 parcelas atrasadas hoje" });
    expect(linkSeguro(agrupado, "http://localhost")).toBe("/financeiro/receber?aba=atrasadas");
  });

  it("test_aut_22_popup: filtro, urgente em vermelho, hora de ontem e o caminho para os avisos", () => {
    const h = html();
    for (const t of ["Notificações", "Marcar todas como lidas", "Todas", "Não lidas 2", "Hoje", "Ontem", "Urgente", "ontem, 18:10", "Escolher avisos em Meu perfil", 'href="/perfil#avisos"']) expect(h).toContain(t);
    expect(h.match(/bg-critical-soft/g)).toHaveLength(1);
    expect(h.match(/aria-label="Não lida"/g)).toHaveLength(2);
    expect(html(0)).toMatch(/disabled=""[^>]*>Marcar todas como lidas/);
  });
});
