// T-418 · Veículos à venda (VEN-20 a VEN-23, ADR 0044). Contrato: docs/api/vendas.md, "Veículos à venda".
// A tela mostra o que a API manda: o perfil e o plano decidem o que vem em `acoes` e `vitrine`.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import type { ReactElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import type { CartaoDoMostruario, Eu, FaixaDaVitrine as DadosDaFaixa, Mostruario } from "@/lib/api";
import { contagemDeCaracteres, linkDosEscolhidos, pdfDosEscolhidos, textoDosEscolhidos } from "@/lib/mostruario";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push() {}, replace() {} }), usePathname: () => "/vendas/vitrine", useSearchParams: () => new URLSearchParams() }));

import { CartaoDoMostruario as CartaoNaGrade } from "./CartaoDoMostruario";
import { FaixaDaVitrine } from "./FaixaDaVitrine";
import { VeiculosAVenda } from "./VeiculosAVenda";

sessao.eu = { filiais: [{ id: 1, nome: "Filial Centro" }], pode: {} };

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
function html(el: ReactElement, semear?: (c: QueryClient) => void) {
  const c = new QueryClient();
  semear?.(c);
  return renderToStaticMarkup(<QueryClientProvider client={c}>{el}</QueryClientProvider>);
}

const LINK = "https://motorapida.girolocadoras.com.br/vitrine/honda-biz-125-2023-k7q2mx4p";

const BIZ: CartaoDoMostruario = {
  id: 41,
  marca_modelo: "Honda Biz 125",
  placa: "PVE-1A07",
  ano_modelo: 2023,
  km_atual: 9120,
  km_texto: "9.120 km",
  valor_venda_centavos: 1290000,
  capa: { url: "https://fotos/biz.jpg", largura: null, altura: null },
  vitrine: { no_site: true, destaque: false },
  acoes: {
    mostrar_ao_cliente: true,
    pdf: true,
    enviar_link: { permitido: true, motivo: null, link: LINK },
    no_site: { permitido: true, motivo: null },
    destacar: { permitido: true, motivo: null },
  },
};
const CG: CartaoDoMostruario = {
  ...BIZ,
  id: 42,
  marca_modelo: "Honda CG 160 Fan",
  placa: "PVF-2B18",
  valor_venda_centavos: 1550000,
  capa: null,
  vitrine: { no_site: false, destaque: false },
  acoes: {
    ...BIZ.acoes,
    enviar_link: { permitido: false, motivo: "Este veículo não está no site.", link: null },
    destacar: { permitido: false, motivo: "Envie uma foto do veículo antes de colocá-lo no site." },
  },
};
const FAIXA: DadosDaFaixa = {
  publicada: true,
  titulo_faixa: "Vitrine publicada",
  endereco: "motorapida.girolocadoras.com.br/vitrine",
  url: "https://motorapida.girolocadoras.com.br/vitrine",
  aparecem: 2,
  total: 12,
  contatos_7_dias: 0,
  texto: "2 de 12 veículos à venda aparecem no site · 0 contatos nos últimos 7 dias",
  acoes: { publicar: true, configurar: true },
};
const TOPO = "Entram aqui os veículos com status à venda. Mostre ao cliente, mande o link ou o PDF.";
const PDF_DE_VARIOS = { maximo: 24, motivo_acima: "Escolha até 24 veículos para o PDF." };

const GERENTE: Mostruario = { texto_topo: TOPO, vazio: null, pdf_de_varios: PDF_DE_VARIOS, veiculos: [{ ...BIZ, vitrine: { no_site: true, destaque: true } }, CG], vitrine: FAIXA };
// Vendedor com o Completo: sem a faixa, sem `no_site` e `destacar`; o cartão traz só `vitrine.no_site`.
const VENDEDOR: Mostruario = {
  texto_topo: TOPO,
  vazio: null,
  pdf_de_varios: PDF_DE_VARIOS,
  veiculos: [BIZ, CG].map((c) => ({ ...c, vitrine: { no_site: c.vitrine!.no_site }, acoes: { mostrar_ao_cliente: true, pdf: true, enviar_link: c.acoes.enviar_link } })),
};
// Sem o plano Completo: só "Mostrar ao cliente" e PDF (VEN-23).
const SEM_COMPLETO: Mostruario = { texto_topo: TOPO, vazio: null, pdf_de_varios: PDF_DE_VARIOS, veiculos: [BIZ, CG].map((c) => ({ ...c, vitrine: undefined, acoes: { mostrar_ao_cliente: true, pdf: true } })) };

const tela = (m: Mostruario) => html(<VeiculosAVenda />, (c) => c.setQueryData(["vendas", "mostruario"], m));

describe("Veículos à venda · gerente com a vitrine publicada (VEN-20, VEN-22)", () => {
  const h = tela(GERENTE);
  const t = texto(h);

  it("mostra o título, o texto do topo da API e a faixa do site", () => {
    expect(t).toContain("Vitrine");
    expect(t).toContain(TOPO);
    expect(t).toContain("Vitrine publicada");
    expect(t).toContain("motorapida.girolocadoras.com.br/vitrine");
    expect(t).toContain("2 de 12 veículos à venda aparecem no site · 0 contatos nos últimos 7 dias");
    expect(h).toContain('role="switch"');
    expect(h).toContain('aria-label="Site publicado"');
    expect(t).toContain("Configurar vitrine");
    expect(h).toContain('href="https://motorapida.girolocadoras.com.br/vitrine"');
  });

  it("cada cartão traz marca, placa, ano, km, preço, as ações e a linha do gerente", () => {
    expect(t).toContain("Honda Biz 125");
    expect(t).toContain("9.120 km");
    expect(t).toContain("R$");
    for (const rotulo of ["Mostrar ao cliente", "Enviar link", "PDF", "Escolher", "No site"]) expect(t).toContain(rotulo);
    expect(t).toContain("Em destaque");
    expect(t).toContain("Destacar");
    expect(t).toContain("Destaque");
  });

  it("sem foto mostra 'Sem foto' e o veículo fora do site, a marca 'Fora do site'", () => {
    expect(t).toContain("Sem foto");
    expect(t).toContain("Fora do site");
  });

  it("o motivo do link travado e o de destacar sem foto ficam visíveis", () => {
    expect(t).toContain("Este veículo não está no site.");
    expect(t).toContain("Envie uma foto do veículo antes de colocá-lo no site.");
  });

  it("a barra dos escolhidos começa travada, sem ninguém escolhido", () => {
    expect(t).toContain("Escolha veículos para mandar juntos");
    expect(h).toMatch(/<button[^>]*disabled[^>]*>Baixar PDF<\/button>/);
  });
});

describe("Veículos à venda · vendedor (VEN-22: sem os controles)", () => {
  const h = tela(VENDEDOR);
  const t = texto(h);

  it("não tem a faixa, 'Configurar vitrine', 'No site' nem 'Destacar'", () => {
    expect(h).not.toContain('aria-label="Site publicado"');
    for (const proibido of ["Configurar vitrine", "No site", "Destacar", "Fora do site", "Vitrine publicada"]) expect(t).not.toContain(proibido);
  });

  it("mostra o mostruário com Mostrar ao cliente, Enviar link e PDF", () => {
    for (const rotulo of ["Mostrar ao cliente", "Enviar link", "PDF", "Escolher"]) expect(t).toContain(rotulo);
  });
});

describe("Veículos à venda · sem o plano Completo (VEN-23)", () => {
  const h = tela(SEM_COMPLETO);
  const t = texto(h);
  it("só Mostrar ao cliente e PDF: sem link, sem faixa e sem controles", () => {
    expect(t).toContain("Mostrar ao cliente");
    expect(t).toContain("PDF");
    for (const proibido of ["Enviar link", "Ver site", "Configurar vitrine", "No site", "Destacar"]) expect(t).not.toContain(proibido);
    expect(h).not.toContain('role="switch"');
  });
});

describe("Veículos à venda · mostruário vazio e carregando", () => {
  it("sem veículos mostra o texto que a API mandou", () => {
    const t = texto(tela({ texto_topo: TOPO, pdf_de_varios: PDF_DE_VARIOS, vazio: "Nenhum veículo à venda agora. Coloque um veículo à venda pela ficha dele.", veiculos: [] }));
    expect(t).toContain("Nenhum veículo à venda agora. Coloque um veículo à venda pela ficha dele.");
  });
  it("antes da resposta mostra o carregando", () => {
    expect(texto(html(<VeiculosAVenda />))).toContain("Carregando os veículos…");
  });
});

describe("Faixa do site (VEN-22)", () => {
  it("fora do ar: o texto e a chave vêm da API", () => {
    const h = html(<FaixaDaVitrine faixa={{ ...FAIXA, publicada: false, titulo_faixa: "Vitrine fora do ar" }} ocupado={false} aoPublicar={() => {}} />);
    expect(texto(h)).toContain("Vitrine fora do ar");
    expect(h).toContain('aria-checked="false"');
  });
  it("sem permissão de publicar a chave fica travada", () => {
    const h = html(<FaixaDaVitrine faixa={{ ...FAIXA, acoes: { publicar: false, configurar: false } }} ocupado={false} aoPublicar={() => {}} />);
    expect(h).toMatch(/<button[^>]*disabled/);
  });
});

describe("Cartão escolhido", () => {
  it("fica com o contorno e a caixa marcada", () => {
    const base = { c: BIZ, ocupado: false, aoEscolher() {}, aoMostrar() {}, aoEnviarLink() {}, aoBaixarPdf() {}, aoLigarNoSite() {}, aoDestacar() {} };
    const h = html(<CartaoNaGrade {...base} escolhido />);
    expect(h).toContain("checked");
    expect(h).toContain("shadow-[0_0_0_2px_var(--ink)]");
    expect(html(<CartaoNaGrade {...base} escolhido={false} />)).not.toContain("shadow-[0_0_0_2px_var(--ink)]");
  });
});

describe("Barra dos escolhidos (VEN-21)", () => {
  it("textos de 0, 1 e vários escolhidos", () => {
    expect(textoDosEscolhidos(0)).toBe("Escolha veículos para mandar juntos");
    expect(textoDosEscolhidos(1)).toBe("1 escolhido");
    expect(textoDosEscolhidos(3)).toBe("3 escolhidos");
  });

  it("o link liga se algum escolhido pode ter link", () => {
    expect(linkDosEscolhidos([BIZ, CG])).toEqual({ permitido: true, motivo: null });
  });

  it("nenhum escolhido no site: travado com o motivo", () => {
    expect(linkDosEscolhidos([CG])).toEqual({ permitido: false, motivo: "Nenhum dos escolhidos está no site." });
    const outro = { ...CG, id: 43 };
    expect(linkDosEscolhidos([CG, outro])?.permitido).toBe(false);
  });

  it("vitrine fora do ar: o motivo é o da API, igual em todos", () => {
    const fora = (c: CartaoDoMostruario): CartaoDoMostruario => ({ ...c, acoes: { ...c.acoes, enviar_link: { permitido: false, motivo: "A vitrine está fora do ar.", link: null } } });
    expect(linkDosEscolhidos([fora(BIZ), fora(CG)])).toEqual({ permitido: false, motivo: "A vitrine está fora do ar." });
  });

  it("motivos diferentes viram 'Nenhum dos escolhidos está no site.'", () => {
    const fora: CartaoDoMostruario = { ...BIZ, acoes: { ...BIZ.acoes, enviar_link: { permitido: false, motivo: "A vitrine está fora do ar.", link: null } } };
    expect(linkDosEscolhidos([fora, CG])).toEqual({ permitido: false, motivo: "Nenhum dos escolhidos está no site." });
  });

  it("sem o plano Completo o botão nem existe, e sem escolhidos fica travado", () => {
    expect(linkDosEscolhidos([], SEM_COMPLETO.veiculos)).toBeNull();
    expect(linkDosEscolhidos([SEM_COMPLETO.veiculos[0]!], SEM_COMPLETO.veiculos)).toBeNull();
    expect(linkDosEscolhidos([], [BIZ, CG])).toEqual({ permitido: false, motivo: null });
  });

  it("PDF de vários: 24 escolhidos libera, 25 trava com o motivo da API; sem escolhidos trava sem motivo (CA-418-24)", () => {
    expect(pdfDosEscolhidos(24, PDF_DE_VARIOS)).toEqual({ permitido: true, motivo: null });
    expect(pdfDosEscolhidos(25, PDF_DE_VARIOS)).toEqual({ permitido: false, motivo: PDF_DE_VARIOS.motivo_acima });
    expect(pdfDosEscolhidos(0, PDF_DE_VARIOS)).toEqual({ permitido: false, motivo: null });
  });

  it("contagem de caracteres", () => {
    expect(contagemDeCaracteres("Seminovas revisadas da nossa frota", 40)).toBe("34 de 40 caracteres.");
  });
});
