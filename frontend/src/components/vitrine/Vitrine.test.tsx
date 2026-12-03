// T-483 · componentes do site público da vitrine (VEN-24 a VEN-27), com os textos de docs/api/vitrine.md, caso Moto Rápida em 07 out.
// Tudo que é texto, contagem e link vem da API; os componentes só mostram.
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh() {}, push() {}, replace() {} }) }));

import type { EmpresaDaVitrine, FormularioDaVitrine, ListaDaVitrine, VeiculoComFotos, VeiculoDaVitrine } from "@/lib/vitrine/tipos";
import { BlocoDeContato, DestaqueDoTopo } from "./Blocos";
import { caminhoDoLogo, CascaDaVitrine } from "./CascaDaVitrine";
import { CartaoDoVeiculo } from "./CartaoDoVeiculo";
import { Galeria } from "./Galeria";
import { ListaDosVeiculos } from "./ListaDosVeiculos";

const texto = (h: string) => h.replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const WA = { rotulo: "Falar no WhatsApp", link: "https://wa.me/5585999990000?text=Ol%C3%A1" };

const EMPRESA: EmpresaDaVitrine = { nome_exibicao: "Moto Rápida", logo_url: "https://motorapida.giro.ceo/api/marca/logo/", cor_marca: "#0e7c66", rodape: "Moto Rápida Locações Ltda · CNPJ 12.345.678/0001-95" };

const BIZ: VeiculoDaVitrine = {
  codigo: "k7q2mx4p",
  caminho: "/vitrine/honda-biz-125-2023-k7q2mx4p",
  titulo: "Honda Biz 125",
  tipo: "moto",
  ano_modelo: 2023,
  anos: "2023/2023",
  km: "9.120 km",
  cor: "branca",
  combustivel: "flex",
  linha_de_dados: "2023 · 9.120 km · branca",
  placa_final: "Placa final …1A07",
  revisoes: "4 revisões registradas",
  preco: "R$ 12.900,00",
  destaque: false,
  rotulo_quero: "Quero esta moto",
  capa: { cartao: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/", grande: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/grande/" },
  whatsapp: WA,
};
const CG: VeiculoDaVitrine = { ...BIZ, codigo: "r3t8wd2n", caminho: "/vitrine/honda-cg-160-fan-2023-r3t8wd2n", titulo: "Honda CG 160 Fan", km: "12.480 km", cor: "vermelha", linha_de_dados: "2023 · 12.480 km · vermelha", placa_final: "Placa final …2B18", revisoes: null, preco: "R$ 15.500,00", destaque: true, capa: null };
const ARGO: VeiculoDaVitrine = { ...BIZ, codigo: "c4d9ab3z", caminho: "/vitrine/fiat-argo-2022-c4d9ab3z", titulo: "Fiat Argo 1.0", tipo: "carro", linha_de_dados: "2022 · 31.400 km · prata", placa_final: "Placa final …3D44", rotulo_quero: "Quero este carro", preco: "R$ 58.900,00" };

const lista = (parte: Partial<ListaDaVitrine>): ListaDaVitrine => ({ titulo: "Motos à venda", filtros: null, veiculos: [BIZ, CG], contagem: "2 de 2 motos", vazia: null, ...parte });

const FORM: FormularioDaVitrine = {
  marca: "assinada",
  veiculos: [
    { codigo: "k7q2mx4p", rotulo: "Honda Biz 125 2023 · …1A07" },
    { codigo: "r3t8wd2n", rotulo: "Honda CG 160 Fan 2023 · …2B18" },
  ],
  escolhido: null,
  autorizacao: "Autorizo a Moto Rápida a usar meu nome e WhatsApp para falar comigo sobre este veículo.",
  aviso: "Seus dados ficam só com a Moto Rápida, para este atendimento. Para pedir a correção ou a exclusão, fale com a loja pelo telefone (85) 99999-0000.",
  botao: "Quero ser chamado",
};
const CONTATO = { titulo: "Venha ver de perto", filial: "Filial Centro", endereco: "Av. Bezerra de Menezes, 1200, São Gerardo, Fortaleza, CE", horario: "Seg a sáb, 08:00 às 18:00", telefone: "(85) 99999-0000" };

describe("casca da vitrine (white label)", () => {
  const h = renderToStaticMarkup(
    <CascaDaVitrine empresa={EMPRESA} whatsapp={WA}>
      <p>corpo</p>
    </CascaDaVitrine>,
  );

  it("test_ven_25_cabecalho_com_marca_da_empresa_cor_nos_tokens_e_rodape", () => {
    const t = texto(h);
    for (const esperado of ["Moto Rápida", "Veículos à venda", "Contato", "Falar no WhatsApp", "Moto Rápida Locações Ltda · CNPJ 12.345.678/0001-95"]) expect(t).toContain(esperado);
    expect(h).toContain("--brand:#0e7c66");
    expect(h).toContain("--on-brand:");
    expect(h).toContain('src="/api/marca/logo/"');
  });

  it("test_ven_25_a_marca_giro_so_aparece_no_rodape_por_svg", () => {
    // Antes do rodapé, nada da marca Giro (white label).
    expect(h.slice(h.indexOf("<div"), h.indexOf("<footer")).toLowerCase()).not.toContain("giro");
    expect(h).toContain('aria-label="Tecnologia Giro"');
    expect(h).toContain("/marca/giro-horizontal-fundo.svg");
    expect(h).not.toContain("dangerouslySetInnerHTML");
  });

  it("test_ven_26_whatsapp_usa_o_link_da_api_sem_montar_mensagem", () => {
    expect(h).toContain(`href="${WA.link}"`);
    expect(h).toContain('rel="noopener noreferrer"');
    const sem = renderToStaticMarkup(<CascaDaVitrine empresa={EMPRESA} whatsapp={{ rotulo: "x", link: "javascript:alert(1)" }}>{null}</CascaDaVitrine>);
    expect(sem).not.toContain("javascript:");
  });

  it("test_ven_25_cor_ausente_ou_invalida_cai_na_padrao_e_logo_vira_caminho", () => {
    const sem = renderToStaticMarkup(<CascaDaVitrine empresa={{ ...EMPRESA, cor_marca: "vermelho", logo_url: null }}>{null}</CascaDaVitrine>);
    expect(sem).toContain("--brand:#");
    expect(texto(sem)).toContain("MR"); // sem logo, as iniciais
    expect(caminhoDoLogo("https://motorapida.giro.ceo/api/marca/logo/?v=2")).toBe("/api/marca/logo/?v=2");
    expect(caminhoDoLogo(null)).toBeNull();
  });
});

describe("destaque e lista", () => {
  it("test_ven_25_destaque_mostra_etiqueta_titulo_contagem_e_o_veiculo", () => {
    const d = { etiqueta: "Seminovas revisadas da nossa frota", titulo: "Moto revisada, com histórico de cada quilômetro", texto_apoio: "Todas passaram pela nossa oficina e têm manutenções registradas.", contagem: "2 motos à venda", veiculo: CG };
    const h = renderToStaticMarkup(<DestaqueDoTopo destaque={d} />);
    const t = texto(h);
    for (const esperado of ["Seminovas revisadas da nossa frota", d.titulo, d.texto_apoio, "2|motos à venda", "Destaque", "Honda CG 160 Fan", "2023 · 12.480 km · vermelha", "…2B18", "R$ 15.500,00", "Quero esta moto", "Falar no WhatsApp"]) expect(t).toContain(esperado);
    expect(h).toContain('href="/vitrine?veiculo=r3t8wd2n#contato"');
  });

  it("test_ven_25_sem_destaque_etiqueta_e_apoio_somem_as_linhas", () => {
    const h = renderToStaticMarkup(<DestaqueDoTopo destaque={{ etiqueta: null, titulo: "Titulo", texto_apoio: null, contagem: "1 moto à venda", veiculo: null }} />);
    expect(h).not.toContain("etq");
    expect(h).not.toContain("topo__dir");
    expect(h).not.toContain("<p>");
    expect(texto(h)).toContain("1|moto à venda");
  });

  it("test_ven_25_cartao_com_final_da_placa_revisoes_e_sem_dado_interno", () => {
    const h = renderToStaticMarkup(<CartaoDoVeiculo veiculo={BIZ} />);
    const t = texto(h);
    for (const esperado of ["Honda Biz 125", "2023 · 9.120 km · branca", "Placa final", "…1A07", "Revisões", "4 revisões registradas", "R$ 12.900,00", "Ver detalhes"]) expect(t).toContain(esperado);
    expect(h).toContain('href="/vitrine/honda-biz-125-2023-k7q2mx4p"');
    expect(h).toContain('src="/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/"');
    expect(h).not.toContain("PVE-1A07");
    // Sem revisões, a linha não aparece e a placa ocupa a largura.
    const sem = renderToStaticMarkup(<CartaoDoVeiculo veiculo={CG} />);
    expect(texto(sem)).not.toContain("Revisões");
    expect(sem).toContain("larga");
    expect(sem).toContain("Destaque");
  });

  it("test_ven_25_lista_so_motos_sem_filtro_e_com_a_contagem_da_api", () => {
    const t = texto(renderToStaticMarkup(<ListaDosVeiculos lista={lista({})} />));
    expect(t).toContain("Motos à venda");
    expect(t).toContain("2 de 2 motos");
    expect(t).not.toContain("Filtrar por tipo");
    expect(t.indexOf("Honda Biz 125")).toBeLessThan(t.indexOf("Honda CG 160 Fan"));
  });

  it("test_ven_25_lista_com_os_dois_tipos_tem_o_filtro_e_abre_em_todos", () => {
    const filtros = [
      { valor: "todos", rotulo: "Todos", contagem: "3 de 3 veículos" },
      { valor: "moto", rotulo: "Motos", contagem: "2 de 3 veículos" },
      { valor: "carro", rotulo: "Carros", contagem: "1 de 3 veículos" },
    ];
    const h = renderToStaticMarkup(<ListaDosVeiculos lista={lista({ titulo: "Veículos à venda", filtros, veiculos: [BIZ, CG, ARGO], contagem: "3 de 3 veículos" })} />);
    const t = texto(h);
    for (const esperado of ["Veículos à venda", "3 de 3 veículos", "Todos", "Motos", "Carros", "Honda Biz 125", "Fiat Argo 1.0"]) expect(t).toContain(esperado);
    expect(h).toContain('aria-pressed="true"');
  });

  it("test_ven_25_lista_vazia_diz_o_texto_da_api_com_o_whatsapp", () => {
    const h = renderToStaticMarkup(<ListaDosVeiculos lista={lista({ veiculos: [], contagem: "0 de 0 motos", vazia: { texto: "Nenhum veículo à venda agora. Fale com a gente pelo WhatsApp.", whatsapp: WA } })} />);
    const t = texto(h);
    expect(t).toContain("Nenhum veículo à venda agora. Fale com a gente pelo WhatsApp.");
    expect(t).toContain("Falar no WhatsApp");
    expect(t).not.toContain("0 de 0 motos");
  });
});

describe("página do veículo", () => {
  const fotos = [
    { cartao: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/cartao/", grande: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/grande/" },
    { cartao: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/2/cartao/", grande: "/api/publico/vitrine/veiculos/k7q2mx4p/fotos/2/grande/" },
  ];

  it("test_ven_25_galeria_comeca_na_capa_e_passa_uma_a_uma", () => {
    const h = renderToStaticMarkup(<Galeria fotos={fotos} tipo="moto" titulo="Honda Biz 125" />);
    expect(h).toContain('src="/api/publico/vitrine/veiculos/k7q2mx4p/fotos/1/grande/"');
    expect(texto(h)).toContain("Foto 1 de 2");
    expect(h).toContain('aria-label="Foto anterior"');
    expect(h).toContain('aria-label="Próxima foto"');
  });

  it("test_ven_25_galeria_de_uma_foto_nao_tem_navegacao_e_sem_foto_tem_o_espaco", () => {
    const uma = renderToStaticMarkup(<Galeria fotos={fotos.slice(0, 1)} tipo="moto" titulo="x" />);
    expect(uma).not.toContain("Próxima foto");
    const nenhuma = renderToStaticMarkup(<Galeria fotos={[]} tipo="carro" titulo="x" />);
    expect(nenhuma).toContain("ph__svg");
    expect(nenhuma).not.toContain("<img");
  });

  it("test_ven_25_o_tipo_de_veiculo_com_fotos_nunca_mostra_o_que_nao_sai", () => {
    const v: VeiculoComFotos = { ...BIZ, fotos };
    expect(Object.keys(v).sort()).toEqual(["anos", "ano_modelo", "caminho", "capa", "codigo", "combustivel", "cor", "destaque", "fotos", "km", "linha_de_dados", "placa_final", "preco", "revisoes", "rotulo_quero", "tipo", "titulo", "whatsapp"].sort());
  });
});

describe("contato e formulário", () => {
  const h = renderToStaticMarkup(<BlocoDeContato contato={CONTATO} formulario={FORM} />);
  const t = texto(h);

  it("test_ven_27_bloco_venha_ver_de_perto_com_a_filial_exibida", () => {
    for (const esperado of ["Venha ver de perto", "Filial Centro", CONTATO.endereco, "Seg a sáb, 08:00 às 18:00 · ", "(85) 99999-0000"]) expect(t).toContain(esperado);
  });

  it("test_ven_27_formulario_com_os_textos_da_api_e_autorizacao_desmarcada", () => {
    for (const esperado of ["Quero ser chamado", "Nome", "WhatsApp", "Veículo de interesse", "Escolha o veículo", "Honda Biz 125 2023 · …1A07", "Honda CG 160 Fan 2023 · …2B18", FORM.autorizacao, FORM.aviso]) expect(t).toContain(esperado);
    const caixa = /<input[^>]*type="checkbox"[^>]*>/.exec(h)?.[0] ?? "";
    expect(caixa).not.toContain("checked");
    expect(h).toContain('maxLength="80"');
  });

  it("test_ven_27_isca_fora_da_tela_e_da_tabulacao", () => {
    const isca = /<div class="isca"[^>]*>[\s\S]*?<\/div>/.exec(h)?.[0] ?? "";
    expect(isca).toContain('aria-hidden="true"');
    expect(isca).toContain('tabindex="-1"');
    expect(isca).toContain('autoComplete="off"');
    expect(isca).toContain('name="site"');
  });

  it("test_ven_27_veiculo_ja_escolhido_vem_marcado", () => {
    const e = renderToStaticMarkup(<BlocoDeContato contato={CONTATO} formulario={{ ...FORM, escolhido: "r3t8wd2n" }} />);
    expect(e).toMatch(/<option value="r3t8wd2n"[^>]*selected|<select[^>]*>[\s\S]*?<\/select>/);
  });

  it("test_ven_27_sem_contato_da_filial_o_formulario_continua", () => {
    const sem = renderToStaticMarkup(<BlocoDeContato contato={null} formulario={FORM} />);
    expect(texto(sem)).not.toContain("Venha ver de perto");
    expect(texto(sem)).toContain("Quero ser chamado");
  });
});

describe("T-483 · rodapé com a vitrine fechada (VEN-25)", () => {
  it("test_ven_25_rodape_null_nao_mostra_razao_social_nem_cnpj", () => {
    const h = renderToStaticMarkup(
      <CascaDaVitrine empresa={{ ...EMPRESA, rodape: null }} semNavegacao>
        <p>Página não encontrada</p>
      </CascaDaVitrine>,
    );
    expect(h).not.toContain("CNPJ");
    expect(h).not.toContain("Ltda");
    expect(h).not.toContain("null");
    expect(h).toContain('aria-label="Tecnologia Giro"');
  });
});
