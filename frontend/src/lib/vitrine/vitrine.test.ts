// T-483 · site público da vitrine: host da empresa, endereço do veículo, chamada do servidor e metadados (VEN-24, VEN-25).
import { describe, expect, it, vi } from "vitest";

vi.mock("next/headers", () => ({ headers: async () => new Headers() }));
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import { origemDoHost, subdominioDaEmpresa } from "./host";
import { metadadosDaPagina } from "./metadados";
import { cabecalhosDaChamada, chamarVitrine, dadosOuNaoEncontrada } from "./servidor";
import { codigoDoSlug, ehCaminhoCanonico } from "./slug";

describe("host da empresa", () => {
  it("test_ven_24_so_o_subdominio_da_empresa_abre_o_site", () => {
    expect(subdominioDaEmpresa("motorapida.giro.ceo", "giro.ceo", "admin")).toBe("motorapida");
    expect(subdominioDaEmpresa("MotoRapida.Giro.ceo:443", "giro.ceo", "admin")).toBe("motorapida");
    expect(subdominioDaEmpresa("motorapida.localhost:3000", "localhost", "admin")).toBe("motorapida");
  });

  it("test_ven_24_landing_plataforma_e_hosts_de_fora_caem_na_nao_encontrada", () => {
    for (const host of ["giro.ceo", "www.giro.ceo", "admin.giro.ceo", "localhost:3000", "outro.exemplo.com", "a.b.giro.ceo", "giro.ceo.mal.com", "", null, undefined]) {
      expect(subdominioDaEmpresa(host, "giro.ceo", "admin"), String(host)).toBeNull();
    }
  });

  it("test_ven_24_origem_do_sitemap_e_https_fora_do_desenvolvimento", () => {
    expect(origemDoHost("motorapida.giro.ceo", null)).toBe("https://motorapida.giro.ceo");
    expect(origemDoHost("motorapida.localhost:3000", "http")).toBe("http://motorapida.localhost:3000");
  });
});

describe("endereço do veículo", () => {
  it("test_ven_24_o_codigo_e_o_ultimo_trecho_depois_do_hifen", () => {
    expect(codigoDoSlug("honda-biz-125-2023-k7q2mx4p")).toBe("k7q2mx4p");
    expect(codigoDoSlug("qualquer-coisa-k7q2mx4p")).toBe("k7q2mx4p");
    expect(codigoDoSlug("k7q2mx4p")).toBe("k7q2mx4p");
    expect(codigoDoSlug("honda-")).toBe("honda-");
  });

  it("test_ven_24_prefixo_diferente_do_canonico_pede_o_308", () => {
    const caminho = "/vitrine/honda-biz-125-2023-k7q2mx4p";
    expect(ehCaminhoCanonico("honda-biz-125-2023-k7q2mx4p", caminho)).toBe(true);
    expect(ehCaminhoCanonico("qualquer-coisa-k7q2mx4p", caminho)).toBe(false);
    expect(ehCaminhoCanonico("honda-biz-125-es-2023-k7q2mx4p", caminho)).toBe(false);
  });
});

describe("chamada do servidor à API pública", () => {
  const pedido = { host: "motorapida.giro.ceo", xff: "203.0.113.7" };

  it("test_ven_24_so_o_host_e_o_ip_do_visitante_seguem_para_a_api", () => {
    // O X-Forwarded-Proto é nosso e fixo: o backend de produção redireciona para https sem ele (T-540).
    expect(cabecalhosDaChamada(pedido)).toEqual({ Accept: "application/json", "X-Forwarded-Host": "motorapida.giro.ceo", "X-Forwarded-Proto": "https", "X-Forwarded-For": "203.0.113.7" });
    expect(cabecalhosDaChamada({ ...pedido, host: "outra.giro.ceo" })["X-Forwarded-Proto"]).toBe("https");
    // Valor que não parece IP não vira cabeçalho.
    expect(cabecalhosDaChamada({ ...pedido, xff: "1.2.3.4\r\nCookie: x" })).not.toHaveProperty("X-Forwarded-For");
    expect(cabecalhosDaChamada({ ...pedido, xff: null })).not.toHaveProperty("X-Forwarded-For");
  });

  it("test_ven_24_a_chamada_nao_leva_cookie_nem_authorization_e_nao_usa_cache", async () => {
    const buscar = vi.fn(async () => new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    const r = await chamarVitrine("veiculos/k7q2mx4p/", pedido, buscar as unknown as typeof fetch);
    expect(r).toEqual({ tipo: "ok", dados: { ok: 1 } });
    const [url, init] = buscar.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toMatch(/\/api\/publico\/vitrine\/veiculos\/k7q2mx4p\/$/);
    expect(init.cache).toBe("no-store");
    const nomes = Object.keys(init.headers as Record<string, string>).map((n) => n.toLowerCase());
    // Os dois do pedido (host e IP) e o nosso (proto); nada do visitante além disso.
    expect(nomes.sort()).toEqual(["accept", "x-forwarded-for", "x-forwarded-host", "x-forwarded-proto"]);
  });

  it("test_ven_24_404_da_api_e_a_nao_encontrada_com_o_aberta_dela", async () => {
    const com = (corpo: string, status = 404) => (async () => new Response(corpo, { status })) as unknown as typeof fetch;
    expect(await chamarVitrine("", pedido, com(JSON.stringify({ codigo: "nao_encontrada", aberta: true })))).toEqual({ tipo: "nao_encontrada", aberta: true });
    expect(await chamarVitrine("", pedido, com(JSON.stringify({ codigo: "nao_encontrada", aberta: false })))).toEqual({ tipo: "nao_encontrada", aberta: false });
    expect(await chamarVitrine("", pedido, com("<html>404</html>"))).toEqual({ tipo: "nao_encontrada", aberta: false });
    expect(await chamarVitrine("", pedido, com("{}", 403))).toEqual({ tipo: "fechada" });
  });

  it("test_ven_24_limite_e_erro_do_servidor_nao_viram_nao_encontrada", async () => {
    for (const status of [429, 500, 502]) {
      const buscar = (async () => new Response("{}", { status })) as unknown as typeof fetch;
      await expect(chamarVitrine("", pedido, buscar)).rejects.toThrow(String(status));
    }
  });

  it("test_ven_24_so_a_resposta_200_mostra_dados", () => {
    expect(dadosOuNaoEncontrada({ tipo: "ok", dados: 1 })).toBe(1);
    expect(() => dadosOuNaoEncontrada({ tipo: "nao_encontrada", aberta: true })).toThrow("NEXT_NOT_FOUND");
    expect(() => dadosOuNaoEncontrada({ tipo: "fechada" })).toThrow("NEXT_NOT_FOUND");
  });
});

describe("metadados das páginas", () => {
  const base = { titulo: "Honda Biz 125 2023 · Moto Rápida", descricao: "d", og_titulo: "Honda Biz 125 2023 · R$ 12.900,00", og_descricao: "od", og_imagem: "https://motorapida.giro.ceo/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/", canonico: "https://motorapida.giro.ceo/vitrine/honda-biz-125-2023-k7q2mx4p", indexar: true };

  it("test_ven_25_veiculo_indexa_com_canonico_e_imagem", () => {
    const m = metadadosDaPagina(base);
    expect(m.title).toEqual({ absolute: "Honda Biz 125 2023 · Moto Rápida" });
    expect(m.robots).toEqual({ index: true, follow: true });
    expect(m.alternates?.canonical).toBe(base.canonico);
    expect(m.openGraph?.images).toEqual([{ url: base.og_imagem }]);
  });

  it("test_ven_24_selecao_sai_noindex_e_sem_imagem", () => {
    const m = metadadosDaPagina({ ...base, titulo: "Veículos escolhidos para você · Moto Rápida", og_imagem: null, canonico: null, indexar: false });
    expect(m.robots).toEqual({ index: false, follow: false });
    expect(m.alternates).toBeUndefined();
    expect(m.openGraph).not.toHaveProperty("images");
  });

  it("test_ven_25_texto_da_locadora_segue_como_texto_puro_para_o_next_escapar", () => {
    const perigoso = "<b>Promoção</b> <script>alert(1)</script>";
    const m = metadadosDaPagina({ ...base, titulo: perigoso, og_titulo: perigoso });
    expect(m.title).toEqual({ absolute: perigoso });
    expect(m.openGraph?.title).toBe(perigoso);
  });
});
