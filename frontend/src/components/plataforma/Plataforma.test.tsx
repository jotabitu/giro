import { readFileSync } from "node:fs";
// Telas do painel da plataforma, leva 1 (T-525 L1-F1): login, convite e moldura. Renderização estática; a lógica está em lib/.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

const estado = vi.hoisted(() => ({
  link: { pronto: true, token: null as string | null },
  rota: "/",
  proximo: null as string | null,
}));
vi.mock("@/lib/fragmento", () => ({ useTokenDoFragmento: () => estado.link }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: () => {} }),
  usePathname: () => estado.rota,
  useSearchParams: () => new URLSearchParams(estado.proximo ? `proximo=${encodeURIComponent(estado.proximo)}` : ""),
}));

import { euFalso } from "@/testes/falsos/falso-plataforma";
import { CHAVE_DO_EU, SessaoDoPainelProvider } from "@/lib/sessao-plataforma";
import { AceitarConvitePlataforma } from "./AceitarConvitePlataforma";
import { CascaDaPlataforma } from "./CascaDaPlataforma";
import { EntrarNoPainel } from "./EntrarNoPainel";

const comCliente = (cliente: QueryClient, filho: React.ReactNode) => <QueryClientProvider client={cliente}>{filho}</QueryClientProvider>;

describe("Entrar no painel", () => {
  const h = renderToStaticMarkup(comCliente(new QueryClient(), <EntrarNoPainel />));

  it("tem os três campos juntos e o link do autenticador perdido (Plat-Login)", () => {
    expect(h).toContain("Entrar no painel");
    expect(h).toContain("E-mail da equipe");
    expect(h).toContain("Senha");
    expect(h).toContain("Código do autenticador");
    expect(h).toContain("Perdi o acesso ao autenticador");
    expect(h).toContain("Área interna");
  });

  it("não mostra número nenhum da plataforma nem e-mail da equipe (ADR 0046, item 1)", () => {
    expect(h).not.toMatch(/148|em implantação|chamados/);
    expect(h).not.toContain("@girolocadoras");
    expect(h).not.toContain("@giro.example");
  });

  it("o botão só habilita com o código completo, e o diálogo de recuperação só abre pelo link", () => {
    expect(h).toMatch(/<button[^>]*disabled[^>]*>Entrar no painel<\/button>/);
    expect(h).not.toContain("Fale com o Dono da plataforma");
  });

  it("a marca é o Giro por SVG, nunca a de uma locadora", () => {
    expect(h).toContain("/marca/giro-motos-horizontal.svg");
    expect(h).toContain("/marca/giro-motos-app-icon.svg");
  });

  it("test_plt_22_selo_giro_no_tema_escuro: o limão do guia vai junto e o CSS escolhe qual aparece", () => {
    expect(h).toContain("/marca/giro-motos-app-icon-limao.svg");
    const css = readFileSync(new URL("../../design-system/componentes.css", import.meta.url), "utf8");
    expect(css).toContain('[data-theme="dark"] .wl-selo-giro--claro { display: none; }');
    expect(css).toContain(".wl-selo-giro--escuro { display: none; }");
    expect(readFileSync(new URL("../../../public/marca/giro-motos-app-icon-limao.svg", import.meta.url), "utf8")).toContain("#C8F04A");
  });
});

describe("Convite da equipe (/convite#token)", () => {
  const pagina = () => renderToStaticMarkup(comCliente(new QueryClient(), <AceitarConvitePlataforma />));

  it("sem o token no link, diz que não achou o convite e leva ao login do painel", () => {
    estado.link = { pronto: true, token: null };
    const h = pagina();
    expect(h).toContain("Convite não encontrado");
    expect(h).toContain('href="/entrar"');
    expect(h).not.toContain("<input");
  });

  it("com o token, carrega o convite sem mostrar o token", () => {
    estado.link = { pronto: true, token: "convite-larissa" };
    const h = pagina();
    expect(h).toContain("Carregando o convite");
    expect(h).not.toContain("convite-larissa");
  });

  it("os dados do convite e a senha aparecem quando a consulta volta", () => {
    estado.link = { pronto: true, token: "convite-larissa" };
    const cliente = new QueryClient();
    cliente.setQueryData(["plataforma", "convite"], { email: "larissa@girolocadoras.com.br", nome: "Larissa Melo", funcao: "suporte", expira_em: "2026-10-14T12:00:00Z" });
    const h = renderToStaticMarkup(comCliente(cliente, <AceitarConvitePlataforma />));
    expect(h).toContain("Larissa Melo");
    expect(h).toContain("larissa@girolocadoras.com.br");
    expect(h).toContain("Suporte");
    expect(h).toContain("Criar senha e continuar");
    expect(h).toContain("Painel da plataforma");
  });
});

describe("Moldura do painel", () => {
  const comEu = (eu: unknown, rota = "/") => {
    estado.rota = rota;
    const cliente = new QueryClient();
    cliente.setQueryData(CHAVE_DO_EU, eu);
    cliente.setQueryData(["plataforma", "contadores"], { empresas: 148 });
    return renderToStaticMarkup(
      comCliente(
        cliente,
        <SessaoDoPainelProvider>
          <CascaDaPlataforma>
            <p>conteúdo da tela</p>
          </CascaDaPlataforma>
        </SessaoDoPainelProvider>,
      ),
    );
  };

  it("sem o eu, mostra só o carregamento", () => {
    const h = renderToStaticMarkup(
      comCliente(
        new QueryClient(),
        <SessaoDoPainelProvider>
          <p>conteúdo da tela</p>
        </SessaoDoPainelProvider>,
      ),
    );
    expect(h).toContain("Carregando");
    expect(h).not.toContain("conteúdo da tela");
  });

  it("mostra o menu que a API mandou, com o contador, o eu e o Sair", () => {
    const h = comEu(euFalso);
    expect(h).toContain("Visão geral");
    expect(h).toContain("Empresas");
    expect(h).toContain(">148<");
    expect(h).toContain("Configurar");
    expect(h).toContain("Auditoria de acessos");
    // O pé do menu é o do Meu perfil do painel (PLT-22): nome e só a função, sem filial.
    expect(h).toContain("Você");
    expect(h).toContain("Dono");
    expect(h).not.toContain("Dono ·");
    expect(h).toContain("Sair");
    expect(h).toContain("Notificações");
    // O topo do menu é o logotipo Giro em SVG com a legenda embaixo, e o sino não corta o nome (PLT-23).
    expect(h).toContain('aria-label="Giro"');
    expect(h).toContain("Painel da plataforma");
    expect(h).toContain("wl-brand-name--livre");
    expect(h).toContain("conteúdo da tela");
    expect(h).toContain('href="/empresas"');
  });

  it("marca a rota atual", () => {
    expect(comEu(euFalso, "/empresas")).toMatch(/aria-current="page" href="\/empresas"/);
  });

  it("marca a rota atual nas telas abaixo dela e com o caminho interno da página reescrita", () => {
    expect(comEu(euFalso, "/empresas/12")).toMatch(/aria-current="page" href="\/empresas"/);
    expect(comEu(euFalso, "/plataforma/empresas/12")).toMatch(/aria-current="page" href="\/empresas"/);
    expect(comEu(euFalso, "/plataforma")).toMatch(/aria-current="page" href="\/"/);
  });

  it("não inventa item: sem 'Suporte' no menu (PLT-07) e sem item que a API não mandou", () => {
    const h = comEu({ ...euFalso, navegacao: { inicio: { rota: "/" }, menu: [{ grupo: null, itens: [{ chave: "visao_geral", rotulo: "Visão geral", contador: null }] }] } });
    expect(h).not.toContain("Suporte");
    expect(h).not.toContain("Auditoria de acessos");
    expect(h).not.toContain("Empresas");
  });

  it("a navegação ainda não chegou da API: a moldura continua de pé, com o menu vazio", () => {
    const h = comEu({ ...euFalso, navegacao: undefined });
    expect(h).toContain("conteúdo da tela");
    expect(h).toContain("Sair");
  });

  it("a marca da moldura é a do Giro", () => {
    expect(comEu(euFalso)).toContain("Painel da plataforma");
  });
});
