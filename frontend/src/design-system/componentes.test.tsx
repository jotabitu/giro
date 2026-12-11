import { existsSync, readFileSync } from "node:fs";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { CATALOGO } from "@/app/design-system/catalogo";
import { ExemploDe } from "@/app/design-system/exemplos";
import { Avatar, Aviso, CaixaDeMarcar, GradeDeCaixas, Button, Dialogo, Escolha, Etapas, Gaveta, IconButton, KpiTile, LigaDesliga, LinhaDeLista, ListaDeLinhas, PerfilNoMenu, ProgressBar, SegmentedControl, Sidebar, SelectField, StatusBadge, TextField, Valores, VehicleCard } from "./components";

const dir = new URL("./", import.meta.url);

describe("componentes", () => {
  it("são os 12 do design system mais os componentes da T-042, T-046, T-054, T-440, T-496, T-503, T-509, T-510, T-514, T-520, T-521 e T-538, cada um com preview e README", () => {
    expect(CATALOGO).toHaveLength(33);
    for (const c of CATALOGO) {
      expect(existsSync(new URL(`components/${c.nome}/README.md`, dir)), `README de ${c.nome}`).toBe(true);
      expect(existsSync(new URL(`components/${c.nome}/${c.nome}.tsx`, dir)), `código de ${c.nome}`).toBe(true);
    }
  });

  it("todo preview renderiza", () => {
    for (const c of CATALOGO) expect(renderToStaticMarkup(<ExemploDe slug={c.slug} />), c.nome).toContain("<");
  });

  it("estilos só usam tokens, sem cor fixa", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8");
    expect(css.match(/#[0-9a-fA-F]{3,8}\b/g)).toBeNull();
    expect(css).not.toMatch(/rgba?\(/);
  });

  it("Button usa as classes da variante e tem tipo button", () => {
    const html = renderToStaticMarkup(<Button variante="solido" compacto>Salvar</Button>);
    expect(html).toContain("wl-btn wl-btn--solid wl-btn--sm");
    expect(html).toContain('type="button"');
  });

  it("Button critico usa a classe wl-btn--critical", () => {
    const html = renderToStaticMarkup(<Button variante="critico">Suspender empresa</Button>);
    expect(html).toContain("wl-btn wl-btn--critical");
  });

  it("IconButton leva aria-label", () => {
    expect(renderToStaticMarkup(<IconButton aria-label="Filtros" icone={<i />} notificacao />)).toContain('aria-label="Filtros"');
  });

  it("StatusBadge mostra o texto e o tom", () => {
    const html = renderToStaticMarkup(<StatusBadge tom="critico">Atrasado</StatusBadge>);
    expect(html).toContain("wl-badge--critical");
    expect(html).toContain("Atrasado");
  });

  it("TextField liga rótulo, dica e erro", () => {
    const html = renderToStaticMarkup(<TextField rotulo="CNH" dica="ignorada" erro="CNH vencida: renove antes de alugar" />);
    expect(html).toContain("wl-field--error");
    expect(html).toContain('aria-invalid="true"');
    expect(html).toContain("CNH vencida");
    expect(html).not.toContain("ignorada");
  });

  it("VehicleCard sem foto escolhe a ilustração pelo tipo", () => {
    const props = { placa: "QXA-4B21", status: "Devolução hoje", modelo: "Modelo", cliente: "Cliente", contrato: "LOC-1", diasCorridos: 1, diasContratados: 2, fatos: [{ rotulo: "A", valor: "1" }, { rotulo: "B", valor: "2" }, { rotulo: "C", valor: "3" }] } as const;
    const moto = renderToStaticMarkup(<VehicleCard {...props} />);
    const carro = renderToStaticMarkup(<VehicleCard {...props} tipo="carro" />);
    expect(moto).toContain('viewBox="0 0 120 64"');
    expect(moto).toContain("M24 44 44 20h26l16 24");
    expect(carro).not.toContain("M24 44 44 20h26l16 24");
  });

  it("Tailwind usa a variável da fonte, que leva a Geist do next/font", async () => {
    const { default: config } = await import("../../tailwind.config");
    expect(config.theme?.fontFamily).toMatchObject({ sans: ["var(--font-sans)"], mono: ["var(--font-mono)"] });
  });
});

describe("Dialogo e Gaveta (T-046)", () => {
  const sem = () => {};

  it("Dialogo nomeia e descreve a janela e só monta o conteúdo quando aberto", () => {
    const fechado = renderToStaticMarkup(
      <Dialogo aberto={false} aoFechar={sem} titulo="Cancelar contrato LOC-2841" descricao="Não dá para desfazer.">
        <p>texto do conteudo</p>
      </Dialogo>,
    );
    expect(fechado).toContain("<dialog");
    expect(fechado).toContain("aria-labelledby");
    expect(fechado).toContain("aria-describedby");
    expect(fechado).toContain("Cancelar contrato LOC-2841");
    expect(fechado).not.toContain("texto do conteudo");
    const aberto = renderToStaticMarkup(
      <Dialogo aberto aoFechar={sem} titulo="Título" acoes={<button>Confirmar</button>}>
        <p>texto do conteudo</p>
      </Dialogo>,
    );
    expect(aberto).toContain("texto do conteudo");
    expect(aberto).toContain("Confirmar");
    expect(aberto).toContain('aria-label="Fechar"');
    expect(aberto).not.toContain("aria-describedby");
  });

  it("Dialogo amplo leva a classe do tamanho e o CSS dá 1100 x 820 e tela cheia no celular", () => {
    expect(renderToStaticMarkup(<Dialogo aberto aoFechar={sem} titulo="Foto" tamanho="amplo" />)).toContain("wl-dialogo--amplo");
    const css = readFileSync(new URL("componentes.css", dir), "utf8");
    expect(css).toMatch(/\.wl-dialogo--amplo \{[^}]*1100px[^}]*820px/);
    expect(css).toMatch(/max-width: 720px\) \{\s*\.wl-dialogo--amplo \{[^}]*100vw[^}]*100dvh/);
  });

  it("Gaveta aplica o lado pedido e abre da esquerda por padrão", () => {
    expect(renderToStaticMarkup(<Gaveta aberto aoFechar={sem} titulo="Menu" />)).toContain("wl-gaveta--esquerda");
    expect(renderToStaticMarkup(<Gaveta aberto aoFechar={sem} titulo="Filtros" lado="baixo" />)).toContain("wl-gaveta--baixo");
  });
});

describe("KpiTile com valor longo (T-046)", () => {
  it("passa o tamanho do texto ao CSS e não abrevia o valor", () => {
    const html = renderToStaticMarkup(<KpiTile rotulo="Receita" valor="R$ 1.284.350,00" />);
    expect(html).toContain("--chars:15");
    expect(html).toContain("R$ 1.284.350,00");
  });

  it("o CSS encolhe por container query até o mínimo de 16px", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8");
    expect(css).toContain("--chars");
    expect(css).toMatch(/container-type:\s*inline-size/);
    expect(css).toMatch(/16px/);
  });
});

describe("T-054: alvo de toque, barra de frota, ProgressBar e LinhaDeLista", () => {
  const css = () => readFileSync(new URL("componentes.css", dir), "utf8");

  it("o botão compacto tem 44px de alto no celular", () => {
    expect(css()).toMatch(/@media \(max-width: 720px\) \{ \.wl-btn--sm \{ height: 44px; \} \}/);
  });

  it("a barra de frota quebra linha em vez de estourar a lateral estreita", () => {
    expect(css()).toMatch(/\.wl-pipe__row \{[^}]*flex-wrap: wrap/);
  });

  it("ProgressBar limita o valor entre 0 e 100 e nomeia a barra", () => {
    const html = renderToStaticMarkup(<ProgressBar valor={140} rotulo="Primeiros passos" />);
    expect(html).toContain('role="progressbar"');
    expect(html).toContain('aria-label="Primeiros passos"');
    expect(html).toContain('aria-valuenow="100"');
    expect(html).toContain("width:100%");
    expect(renderToStaticMarkup(<ProgressBar valor={-3} rotulo="x" />)).toContain('aria-valuenow="0"');
  });

  it("LinhaDeLista mostra título, apoio e ação, e omite o que não vem", () => {
    const completa = renderToStaticMarkup(
      <ListaDeLinhas rotulo="Parcelas">
        <LinhaDeLista titulo="Carlos" apoio="Parcela 2 de 5" acao={<button>Cobrar</button>} />
      </ListaDeLinhas>,
    );
    expect(completa).toContain('aria-label="Parcelas"');
    expect(completa).toContain("Carlos");
    expect(completa).toContain("Parcela 2 de 5");
    expect(completa).toContain("Cobrar");
    const simples = renderToStaticMarkup(<LinhaDeLista titulo="Só título" />);
    expect(simples).not.toContain("wl-linha__apoio");
    expect(simples).not.toContain("wl-linha__acao");
  });
});

describe("T-440: SelectField", () => {
  const opcoes = [{ valor: "a", rotulo: "Urbana 110–125" }, { valor: "b", rotulo: "Street 150–160" }];

  it("liga o rótulo ao campo, mostra a opção em branco e as opções", () => {
    const html = renderToStaticMarkup(<SelectField rotulo="Categoria" vazio="Escolha a categoria" opcoes={opcoes} />);
    expect(html).toContain("Categoria");
    expect(html).toContain("Escolha a categoria");
    expect(html).toContain("Street 150–160");
    expect(html).not.toContain("aria-invalid");
  });

  it("erro pinta o campo e troca a dica; rotuloOculto mantém o rótulo para o leitor de tela", () => {
    const html = renderToStaticMarkup(<SelectField rotulo="Categoria de CG" rotuloOculto dica="Dica" erro="Escolha a categoria." opcoes={opcoes} />);
    expect(html).toContain("wl-field--error");
    expect(html).toContain("aria-invalid");
    expect(html).toContain("Escolha a categoria.");
    expect(html).not.toContain("Dica");
    expect(html).toContain("wl-sr-only");
    expect(html).toContain("Categoria de CG");
  });
});

describe("LigaDesliga e Aviso (T-496)", () => {
  it("LigaDesliga é um switch com nome acessível e estado", () => {
    const ligado = renderToStaticMarkup(<LigaDesliga ligado rotulo="Oferecer plano semanal" aoMudar={() => {}} />);
    expect(ligado).toContain('role="switch"');
    expect(ligado).toContain('aria-checked="true"');
    expect(ligado).toContain('aria-label="Oferecer plano semanal"');
    expect(ligado).toContain('type="button"');
    const desligado = renderToStaticMarkup(<LigaDesliga ligado={false} rotulo="Oferecer plano diário" aoMudar={() => {}} desabilitado />);
    expect(desligado).toContain('aria-checked="false"');
    expect(desligado).toContain("disabled");
  });

  it("Aviso usa a classe do tom e o papel certo", () => {
    expect(renderToStaticMarkup(<Aviso>Texto</Aviso>)).toContain('class="wl-note"');
    expect(renderToStaticMarkup(<Aviso tom="info">Texto</Aviso>)).toContain("wl-note--info");
    const critico = renderToStaticMarkup(<Aviso tom="critico">Texto</Aviso>);
    expect(critico).toContain("wl-note--critical");
    expect(critico).toContain('role="alert"');
  });
});

describe("Escolha, Etapas e Valores (T-503)", () => {
  it("Escolha é um radiogroup com a opção marcada", () => {
    const html = renderToStaticMarkup(
      <Escolha rotulo="Forma de pagamento" valor="b" aoMudar={() => {}} opcoes={[{ valor: "a", titulo: "À vista", apoio: "Pix ou TED" }, { valor: "b", titulo: "Entrada + parcelas" }]} />,
    );
    expect(html).toContain('role="radiogroup"');
    expect(html).toContain('aria-label="Forma de pagamento"');
    expect(html).toContain('aria-checked="true"');
    expect(html).toContain('aria-checked="false"');
    expect(html).toContain("Pix ou TED");
  });

  it("Etapas marca feita e atual, e escreve o texto de cada passo", () => {
    const html = renderToStaticMarkup(
      <Etapas rotulo="Assinatura" etapas={[{ titulo: "Contrato enviado", texto: "07 out", estado: "feita" }, { titulo: "Assinatura do cliente", estado: "atual" }, { titulo: "Venda concluída", estado: "pendente" }]} />,
    );
    expect(html).toContain('data-state="done"');
    expect(html).toContain('aria-current="step"');
    expect(html).toContain("07 out");
    expect(html.match(/aria-current/g)).toHaveLength(1);
  });

  it("Valores mostra rótulo e valor como vêm", () => {
    const html = renderToStaticMarkup(<Valores linhas={[{ rotulo: "Saldo", valor: "12 × R$ 1.339,00" }]} />);
    expect(html).toContain("wl-kv");
    expect(html).toContain("12 × R$ 1.339,00");
  });
});

describe("Meu perfil no design system (T-538)", () => {
  it("test_usr_10_perfil_no_menu_abre_meu_perfil_e_sai_da_conta", () => {
    const html = renderToStaticMarkup(<PerfilNoMenu nome="Mariana Costa" iniciais="MC" linha="Administradora" href="/perfil" aoSair={() => {}} ativo />);
    expect(html).toContain('class="wl-profile"');
    expect(html).toContain('aria-label="Meu perfil: Mariana Costa"');
    expect(html).toContain('aria-current="page"');
    expect(html).toContain("wl-profile__av");
    expect(html).toContain("wl-profile__role");
    expect(html).toContain('<button type="button" class="wl-profile__out" aria-label="Sair da conta"');
    const link = renderToStaticMarkup(<PerfilNoMenu nome="Ana" iniciais="A" linha="Gerente" href="/perfil" hrefSair="/entrar" />);
    expect(link).toContain('href="/entrar"');
    expect(link).not.toContain("aria-current");
  });

  it("test_usr_10_perfil_com_foto_mostra_a_foto_no_lugar_das_iniciais", () => {
    const html = renderToStaticMarkup(<PerfilNoMenu nome="Ana" iniciais="AB" linha="x" fotoUrl="https://s3/foto.jpg" href="/perfil" />);
    expect(html).toContain('src="https://s3/foto.jpg"');
    expect(html).not.toContain(">AB<");
  });

  it("Sidebar põe o perfil depois do menu", () => {
    const html = renderToStaticMarkup(<Sidebar marca={{ nome: "Moto Rápida" }} grupos={[{ itens: [{ rotulo: "Visão geral", href: "/", icone: null }] }]} perfil={<PerfilNoMenu nome="Ana" iniciais="A" linha="x" href="/perfil" />} />);
    expect(html.indexOf("wl-nav-item")).toBeLessThan(html.indexOf("wl-profile"));
    expect(html.indexOf("wl-profile")).toBeLessThan(html.lastIndexOf("</nav>"));
  });

  it("Avatar tem 40 px e 88 px; com nome vira imagem para o leitor de tela", () => {
    expect(renderToStaticMarkup(<Avatar iniciais="MC" />)).toContain('class="wl-avatar"');
    const grande = renderToStaticMarkup(<Avatar iniciais="MC" tamanho="lg" nome="Mariana Costa" />);
    expect(grande).toContain("wl-avatar--lg");
    expect(grande).toContain('aria-label="Mariana Costa"');
  });

  it("variantes das telas: chave compacta, linha com ícone, lista compacta e seletor de largura cheia", () => {
    expect(renderToStaticMarkup(<LigaDesliga ligado rotulo="Aviso" aoMudar={() => {}} compacto />)).toContain("wl-toggle wl-toggle--compacto");
    const lista = renderToStaticMarkup(
      <ListaDeLinhas rotulo="Aparelhos" compacta>
        <LinhaDeLista titulo="Safari" icone={<i />} />
      </ListaDeLinhas>,
    );
    expect(lista).toContain("wl-linhas--compacta");
    expect(lista).toContain("wl-linha--icone");
    expect(lista).toContain("wl-linha__ic");
    expect(renderToStaticMarkup(<SegmentedControl rotulo="Tema" opcoes={[{ valor: "a", rotulo: "A" }]} valor="a" aoMudar={() => {}} cheio />)).toContain("wl-seg wl-seg--cheio");
  });

  it("estilos do perfil e do tema escuro usam só tokens", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8");
    expect(css).toContain(".wl-profile__out");
    expect(css).toContain("var(--space-22)");
    const doc = readFileSync(new URL("../../../docs/design-system/wl-theme.css", import.meta.url), "utf8");
    expect(doc).toContain(".wl-profile__me");
    expect(doc).toContain("--space-22: 88px");
  });

  it("test_usr_10_chaves_balanceadas: regra sem o fecha-chave engole as seguintes (avatar e perfil ficavam sem estilo)", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect((css.match(/\{/g) ?? []).length).toBe((css.match(/\}/g) ?? []).length);
    // Linha com chave aberta e sem fechar só vale se termina na chave (bloco em várias linhas).
    for (const linha of css.split(/\r?\n/)) {
      const abertas = (linha.match(/\{/g) ?? []).length - (linha.match(/\}/g) ?? []).length;
      if (abertas > 0 && !linha.trimEnd().endsWith("{")) throw new Error(`regra sem o fecha-chave: ${linha.slice(0, 70)}`);
    }
  });
});

describe("CaixaDeMarcar (T-538)", () => {
  it("é um checkbox de verdade, com rótulo, apoio e estado", () => {
    const html = renderToStaticMarkup(<CaixaDeMarcar marcado rotulo="Vendas e comissões" apoio="Só no Profissional." aoMudar={() => {}} />);
    expect(html).toContain('type="checkbox"');
    expect(html).toContain("checked");
    expect(html).toContain("wl-check__box");
    expect(html).toContain("Vendas e comissões");
    expect(html).toContain("<small>Só no Profissional.</small>");
    const fora = renderToStaticMarkup(<CaixaDeMarcar marcado={false} desabilitado rotulo="Todo plano" aoMudar={() => {}} />);
    expect(fora).toContain("disabled");
    expect(fora).not.toContain("checked");
  });

  it("GradeDeCaixas nomeia o grupo e usa duas colunas por padrão", () => {
    const html = renderToStaticMarkup(<GradeDeCaixas rotulo="Módulos"><span /></GradeDeCaixas>);
    expect(html).toContain('role="group"');
    expect(html).toContain('aria-label="Módulos"');
    expect(html).toContain("wl-checks--2");
    expect(renderToStaticMarkup(<GradeDeCaixas rotulo="x" colunas={1}><span /></GradeDeCaixas>)).not.toContain("wl-checks--2");
  });
});

describe("camada dos estilos (T-538)", () => {
  it("test_usr_10_todo_o_css_fica_dentro_do_layer_components", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    expect(css.match(/@layer components \{/g)).toHaveLength(1);
    // A chave que abre o layer só pode fechar no fim do arquivo: antes disso, o que vem depois fica fora da camada
    // e a classe wl- vence o utilitário do Tailwind (hidden, md:hidden).
    let fundo = 0;
    let fechouEm = -1;
    for (let i = 0; i < css.length; i++) {
      if (css[i] === "{") fundo++;
      if (css[i] === "}" && --fundo === 0) {
        fechouEm = i;
        break;
      }
    }
    expect(fechouEm).toBeGreaterThan(0);
    expect(css.slice(fechouEm + 1).trim()).toBe("");
  });
});

describe("menu lateral sem barra de rolagem (T-538)", () => {
  it("esconde só a barra, sem travar a rolagem", () => {
    const css = readFileSync(new URL("componentes.css", dir), "utf8");
    expect(css).toContain(":is(aside, [role=\"dialog\"]):has(> .wl-sidebar) { scrollbar-width: none; }");
    expect(css).toContain(":has(> .wl-sidebar)::-webkit-scrollbar { display: none; }");
    expect(css).not.toMatch(/has(> .wl-sidebar)[^{]*{[^}]*overflow/);
  });
});
