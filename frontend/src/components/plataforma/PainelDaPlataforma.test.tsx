// Telas de leitura do painel da plataforma, leva 1 (T-525 L1-F2): Visão geral, Empresas, Detalhe, Entrar como suporte e Auditoria.
// Renderização estática com os dados da consulta já no cache; os números são os do caso da PLT-10 (docs/regras/dados-de-teste.md).
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const estado = vi.hoisted(() => ({ busca: "" }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: () => {}, push: () => {} }),
  usePathname: () => "/plataforma",
  useSearchParams: () => new URLSearchParams(estado.busca),
}));

import { apagadaFalsa, auditoriaFalsa, detalheFalso, euFalso, listaDeEmpresasFalsa, ultimoPedidoDeSuporteFalso, visaoGeralFalsa } from "@/testes/falsos/falso-plataforma";
import { plataforma } from "@/lib/api";
import { CHAVE_DO_EU, SessaoDoPainelProvider } from "@/lib/sessao-plataforma";
import { AuditoriaDaPlataforma } from "./AuditoriaDaPlataforma";
import { DetalheEmpresa } from "./DetalheEmpresa";
import { EntrarComoSuporte } from "./EntrarComoSuporte";
import { ListaEmpresas } from "./ListaEmpresas";
import { VisaoGeral } from "./VisaoGeral";

function renderizar(filho: ReactNode, carregar: (c: QueryClient) => void = () => {}): string {
  const cliente = new QueryClient();
  cliente.setQueryData(CHAVE_DO_EU, euFalso);
  carregar(cliente);
  return renderToStaticMarkup(
    <QueryClientProvider client={cliente}>
      <SessaoDoPainelProvider>{filho}</SessaoDoPainelProvider>
    </QueryClientProvider>,
  );
}

const sem = (texto: string, ...proibidos: (string | RegExp)[]) => proibidos.forEach((p) => expect(texto).not.toMatch(p));

describe("Visão geral (PLT-10, IMP-05)", () => {
  const com = (v = visaoGeralFalsa) =>
    renderizar(<VisaoGeral />, (c) => {
      c.setQueryData(["plataforma", "visao-geral"], v);
      c.setQueryData(["plataforma", "empresas", "visao-geral", "todas"], listaDeEmpresasFalsa);
    });

  it("mostra os números do caso da PLT-10 como a API mandou", () => {
    const h = com();
    expect(h).toContain("Outubro de 2026");
    expect(h).toContain("R$ 290,00");
    expect(h).toContain("2 empresas pagantes");
    expect(h).toContain("Em teste grátis");
    expect(h).toContain("1 já fez a 1ª locação");
    expect(h).toContain("Inadimplentes");
    expect(h).toContain("no mês · 0,00%");
  });

  it("o funil tem as 5 etapas em ordem, 3-1-1-1-1, com a 1ª locação em solid", () => {
    const h = com();
    expect(h).toContain("Implantação das 3 empresas em teste");
    const ordem = ["Conta", "Marca", "Filial", "Dados", "1ª locação"].map((r) => h.indexOf(`wl-pipe__label">${r}<`));
    expect(ordem.every((i) => i > 0)).toBe(true);
    expect([...ordem].sort((a, b) => a - b)).toEqual(ordem);
    expect([...h.matchAll(/wl-pipe__num">(\d+)</g)].map((m) => m[1])).toEqual(["3", "1", "1", "1", "1"]);
    expect(h).toMatch(/wl-pipe__col wl-pipe__col--solid[^>]*>.*?1ª locação/s);
  });

  it("os três cartões de Precisam de você levam à lista filtrada, e não há cartão de chamados (PLT-07)", () => {
    const h = com();
    expect(h).toContain('href="/plataforma/empresas?codigo=implantacao_parada"');
    expect(h).toContain('href="/plataforma/empresas?codigo=fatura_atrasada"');
    expect(h).toContain('href="/plataforma/empresas?codigo=perto_do_limite"');
    expect(h).toContain("Há 3 dias ou mais no mesmo passo");
    sem(h, /[Cc]hamados de suporte/, /Oferecer upgrade/, /Ligar/, /Exportar/);
  });

  it("o rodapé de Precisam de você avisa que entrar na conta do cliente fica na auditoria dele (PLT-07)", () => {
    expect(com()).toContain("Entrar na conta de um cliente para dar suporte exige o motivo e fica registrado na auditoria dele.");
  });

  it("a coluna Abrir da lista fica fixa à direita na rolagem horizontal", () => {
    const h = com();
    expect(h).toContain("[&amp;_td:last-child]:sticky");
    expect(h).not.toContain("min-w-[720px]");
  });

  it("sem cobranca_e_faturas a API manda os números financeiros nulos e a tela não mostra o cartão (PLT-09)", () => {
    const h = com({ ...visaoGeralFalsa, receita_recorrente: null, inadimplentes: null, cancelamentos: null, precisam_de_voce: visaoGeralFalsa.precisam_de_voce.filter((c) => c.codigo !== "fatura_atrasada") });
    sem(h, /Receita recorrente/, /Inadimplentes/, /Cancelamentos/, /R\$ 290/, /Assinaturas atrasadas/);
    expect(h).toContain("Em teste grátis");
  });

  it("a lista de empresas só tem Abrir na linha", () => {
    const h = com();
    expect(h).toContain("Moto Rápida");
    expect(h).toContain('aria-label="Abrir Moto Rápida"');
    sem(h, /Cobrar/);
  });

  it("carregando e erro não derrubam a tela", () => {
    expect(renderizar(<VisaoGeral />)).toContain("Carregando os números");
  });
});

describe("Empresas (Plat-Empresas)", () => {
  it("mostra as contagens da API nos cartões e nas abas, sem Exportar nem Criar empresa", () => {
    estado.busca = "";
    const h = renderizar(<ListaEmpresas />, (c) => c.setQueryData(["plataforma", "empresas", { ordem: "-ultimo_acesso_em" }], listaDeEmpresasFalsa));
    expect(h).toContain("5 assinantes · 2 pagantes · 3 em teste");
    expect(h).toContain("pagando em dia");
    expect(h).toContain("cancelamento marcado");
    expect(h).toContain("Estado: todos");
    for (const aba of ["Todas 5", "Em teste 3", "Com problema 4", "Saindo 0"]) expect(h).toContain(aba);
    expect(h).toContain("Mostrando 5 de 5");
    expect(h).toContain("Parada no passo 2");
    expect(h).toContain("Fatura 12 dias atrasada");
    expect(h).toContain("86 de 150");
    sem(h, /Exportar/, /Criar empresa/);
  });

  it("a empresa apagada mostra o CNPJ no lugar do nome e Dados apagados (AUD-08)", () => {
    estado.busca = "";
    const h = renderizar(<ListaEmpresas />, (c) => c.setQueryData(["plataforma", "empresas", { ordem: "-ultimo_acesso_em" }], { ...listaDeEmpresasFalsa, resultados: [apagadaFalsa] }));
    expect(h).toContain("98.765.432/0001-10");
    expect(h).toContain("Dados apagados");
  });

  it("o filtro vindo do cartão aparece como chip que se tira", () => {
    estado.busca = "codigo=fatura_atrasada";
    const h = renderizar(<ListaEmpresas />, (c) => c.setQueryData(["plataforma", "empresas", { codigo: "fatura_atrasada", ordem: "-ultimo_acesso_em" }], listaDeEmpresasFalsa));
    expect(h).toContain("Assinaturas atrasadas");
    expect(h).toContain('aria-label="Tirar o filtro"');
    // com filtro além da aba, a API não manda o total do recorte
    expect(h).toContain("Mostrando 5<");
  });
});

describe("Detalhe da empresa (Plat-Empresa-Detalhe)", () => {
  const com = (d = detalheFalso) => renderizar(<DetalheEmpresa id={12} />, (c) => c.setQueryData(["plataforma", "empresa", 12], d));

  it("telefone vazio do responsável mostra o travessão", () => {
    const h = com({ ...detalheFalso, responsavel: { ...detalheFalso.responsavel!, telefone: "" } });
    expect(h).toMatch(/Telefone<\/[^>]+>\s*<[^>]+>—</);
  });

  it("mostra teste, implantação, dados, uso e a fatura como a API mandou", () => {
    const h = com();
    expect(h).toContain("14 dias");
    expect(h).toContain("termina em 21 out");
    expect(h).toContain("5 de 9");
    expect(h).toContain("Conta e acesso");
    expect(h).toContain("4 convites");
    expect(h).toContain("pendente");
    expect(h).toContain("12.345.678/0001-95");
    expect(h).toContain("(85) 99812-4410");
    expect(h).toContain("86 de 150");
    expect(h).toContain("FAT-0001");
    expect(h).toContain("R$ 160,00");
    expect(h).toContain("1ª cobrança após o teste");
    sem(h, /Chamados/);
  });

  it("o botão Entrar como suporte só vem com acoes.entrar_como_suporte", () => {
    expect(com()).toContain('href="/plataforma/empresas/12/suporte"');
    const h = com({ ...detalheFalso, acoes: { ...detalheFalso.acoes, entrar_como_suporte: false } });
    sem(h, /Entrar como suporte/);
  });

  it("com o suporte bloqueado pela empresa, a frase da recusa no lugar do botão (PLT-07)", () => {
    const h = com({ ...detalheFalso, suporte_bloqueado: true, acoes: { ...detalheFalso.acoes, entrar_como_suporte: false } });
    expect(h).toContain("O administrador da empresa bloqueou o acesso do suporte");
    sem(h, /Entrar como suporte/);
  });

  it("não mostra ações da leva 2 (estender, mudar plano, suspender) enquanto a API manda false", () => {
    sem(com(), /Estender teste/, /Mudar plano/, /Suspender/);
  });

  it("empresa apagada: CNPJ no lugar do nome, sem responsável, uso nem implantação (AUD-08)", () => {
    const h = com({ ...detalheFalso, apagada: true, razao_social: null, nome_exibicao: null, responsavel: null, uso: null, implantacao: null, acoes: { entrar_como_suporte: false, estender_teste: false, mudar_plano: false, suspender: false, reativar: false } });
    expect(h).toContain("12.345.678/0001-95");
    sem(h, /Responsável/, /Uso do plano/, /Implantação/, /Entrar como suporte/);
  });

  it("empresa que já foi cliente leva o aviso com a data (PLT-16)", () => {
    const h = com({ ...detalheFalso, ja_foi_cliente: { empresa_id: 3, apagada_em: "2027-01-20" } });
    expect(h).toContain("Já foi cliente");
    expect(h).toContain("20/01/2027");
  });

  it("o Ver auditoria leva à auditoria filtrada pela empresa", () => {
    expect(com()).toContain('href="/plataforma/auditoria?empresa=12"');
  });
});

describe("Entrar como suporte (Plat-Suporte-Acesso, PLT-07)", () => {
  const com = (d = detalheFalso) => renderizar(<EntrarComoSuporte id={12} />, (c) => c.setQueryData(["plataforma", "empresa", 12], d));

  it("tem o motivo em texto livre, a duração, a permissão e os avisos", () => {
    const h = com();
    expect(h).toContain("Entrar como suporte");
    expect(h).toContain("na conta da Moto Rápida");
    expect(h).toContain("Se houver, o número do chamado.");
    expect(h).toContain('maxLength="500"');
    for (const t of ["15 min", "30 min", "1 hora", "Só ver", "Ver e editar"]) expect(h).toContain(t);
    expect(h).toContain("Os administradores da empresa recebem um aviso por e-mail agora.");
    expect(h).toContain("O link vale para uma entrada só.");
    sem(h, /Chamado #1042/, /Detalhe \(opcional\)/);
  });

  it("o botão só habilita com o motivo e diz a duração; o padrão é 30 min só ver", () => {
    const h = com();
    expect(h).toMatch(/<button[^>]*disabled[^>]*>Entrar por 30 min<\/button>/);
    expect(h).toMatch(/aria-pressed="true"[^>]*>30 min</);
    expect(h).toMatch(/aria-pressed="true"[^>]*>Só ver</);
  });

  it("a página não mostra nem guarda link nenhum antes do pedido", () => {
    sem(com(), /url_entrada/, /suporte\/entrar#/, /https:\/\//);
  });

  it("a API devolve o link uma vez, e o corpo do pedido é motivo, duração e permissão sem chamado_id", async () => {
    const r = await plataforma.abrirAcessoDeSuporte(12, { motivo: "Chamado #1042", duracao_minutos: 30, permissao: "ver" });
    expect(r.url_entrada).toContain("/suporte/entrar#");
    expect(ultimoPedidoDeSuporteFalso()).toEqual({ id: 12, corpo: { motivo: "Chamado #1042", duracao_minutos: 30, permissao: "ver" } });
  });
});

describe("Auditoria de acessos (Plat-Auditoria, AUD-03)", () => {
  const com = () => {
    estado.busca = "";
    return renderizar(<AuditoriaDaPlataforma />, (c) => c.setQueryData(["plataforma", "auditoria", { periodo: "7d" }], auditoriaFalsa));
  };

  it("mostra os quatro cartões, com a linha de apoio de quando foi", () => {
    const h = com();
    expect(h).toContain("Acessos de suporte");
    expect(h).toContain("nos últimos 30 dias");
    expect(h).toContain("Logins bloqueados");
    expect(h).toContain("Mudanças de preço");
    expect(h).toContain("Com edição");
  });

  it("tem as cinco abas e o período, sem Exportar CSV, sem Pessoa e sem chamado (PLT-07, AUD-07)", () => {
    const h = com();
    for (const aba of ["Tudo", "Acessos de suporte", "Cobrança", "Configurações", "Segurança"]) expect(h).toContain(aba);
    expect(h).toContain("Últimos 7 dias");
    sem(h, /Exportar/, /Pessoa/, /chamado/i);
  });

  it("as linhas trazem o texto pronto da API: quem, o que, onde e detalhe", () => {
    const h = com();
    expect(h).toContain("Diego Santos");
    expect(h).toContain("Entrou como suporte");
    expect(h).toContain("só ver · 30 min");
    expect(h).toContain("Moto Rápida");
    expect(h).toContain("Login bloqueado");
    expect(h).toContain("Os registros não podem ser apagados nem editados");
  });
});
