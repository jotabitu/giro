// Importação por planilha: assistente (Onboarding-Importar-*) e telas Importar-Veiculos e Importar-Clientes (T-542), contra
// docs/qa/criterios/T-542.md (IMP-02, IMP-03, IMP-08 a IMP-16) e CA-027-22 (IMP-05). Lógica de linha e de número é da API; aqui se confere o que a tela mostra.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { renderToStaticMarkup } from "react-dom/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { contas, implantacao, importacao, type Eu, type Importacao, type TipoDeImportacao } from "@/lib/api";
import { atualDoTipo, emAndamento, filtrosDaImportacao, nomeDoModelo, plural, resumoDoArquivo } from "@/lib/importacao";
import { rotaPermitida } from "@/lib/menu";
import { expirarDesfazerFalso, reiniciarImportacaoFalso } from "@/testes/falsos/falso-importacao";

const sessao = vi.hoisted(() => ({ eu: null as unknown }));
vi.mock("@/lib/sessao", () => ({ useSessao: () => ({ eu: sessao.eu as Eu, sair: async () => {} }) }));
vi.mock("@/lib/filial-escolhida", () => ({ useFilial: () => null }));
vi.mock("@/lib/marca-empresa", () => ({ useMarcaDaEmpresa: () => ({ nome: "Moto Rápida", iniciais: "MR", logo: null }) }));

import { PaginaDeImportacao } from "@/components/importacao/PaginaDeImportacao";
import { ImportarDados } from "./ImportarDados";

const texto = (h: string) => h.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
const planilha = (nome: string) => new File(["x"], nome);

const sessoes = new Map<string, Eu>();

/** Entra uma vez por e-mail: o falso limita entradas seguidas (429), e a sessão não muda entre os testes. */
async function entrar(email: string) {
  const guardada = sessoes.get(email);
  if (guardada) {
    sessao.eu = guardada;
    return;
  }
  const r = await contas.entrar({ email, senha: "senhaforte123", aparelho: "desktop" });
  if (r.etapa === "configurar_2fa") await contas.configurar2fa(r.token_pre_2fa);
  if (r.etapa !== "pronto") {
    const v = await contas.verificar2fa(r.token_pre_2fa, { codigo: "123456" });
    if (v.etapa !== "pronto") throw new Error("esperava pronto");
  }
  sessao.eu = await contas.eu();
  sessoes.set(email, sessao.eu as Eu);
}

/** A chave que ConferenciaDeLinhas usa; o filtro de abertura é "Com erro" quando há erro, depois "Já cadastrados". */
async function preparar(cache: QueryClient, lista: Importacao[]) {
  for (const i of lista) {
    const c = i.contagens;
    const filtro = c.com_erro > 0 ? "com_erro" : c.ja_cadastrados > 0 ? "ja_cadastrado" : "todas";
    cache.setQueryData(["importacao", "linhas", i.id, filtro], await importacao.linhas(i.id, filtro === "todas" ? undefined : filtro));
  }
}

async function paginaDoTipo(tipo: TipoDeImportacao): Promise<string> {
  const cache = new QueryClient();
  const lista = await importacao.listar(tipo);
  cache.setQueryData(["importacao", "lista", tipo], lista);
  cache.setQueryData(["importacao", "preparo"], await importacao.preparo());
  await preparar(cache, lista);
  return renderToStaticMarkup(
    <QueryClientProvider client={cache}>
      <PaginaDeImportacao tipo={tipo} />
    </QueryClientProvider>,
  );
}

async function assistente(): Promise<string> {
  const cache = new QueryClient();
  const lista = await importacao.listar();
  cache.setQueryData(["implantacao"], await implantacao.obter());
  cache.setQueryData(["importacao", "abas"], lista);
  cache.setQueryData(["importacao", "lista", "veiculos"], await importacao.listar("veiculos"));
  cache.setQueryData(["importacao", "preparo"], await importacao.preparo());
  await preparar(cache, lista);
  return renderToStaticMarkup(
    <QueryClientProvider client={cache}>
      <ImportarDados />
    </QueryClientProvider>,
  );
}

beforeEach(() => reiniciarImportacaoFalso());

describe("passo Importar dados (Onboarding-Importar, IMP-16)", () => {
  it("CA-542-27: sem nada enviado, duas abas, planilha modelo e os botões do passo", async () => {
    await entrar("mariana@motorapida.com.br");
    const t = texto(await assistente());
    for (const trecho of ["Moto Rápida", "Configuração inicial", "Salvar e sair", "Passo 6 de 7", "Importar dados", "Convidar equipe", "Traga sua frota e seus clientes", "Veículos", "Clientes", "Placa, chassi, marca, modelo, ano, cor e km", "Nome, CPF, CNH, telefone e endereço", "Arraste a planilha aqui", "Baixar modelo (.csv)", "Voltar", "Pular, cadastro um por um depois", "Continuar"]) {
      expect(t, trecho).toContain(trecho);
    }
    expect(t).not.toContain("Preços das motos");
  });

  it("CA-542-28: contratos em andamento não entram por planilha; desfazer por 24 horas", async () => {
    await entrar("mariana@motorapida.com.br");
    const t = texto(await assistente());
    expect(t).toContain("Contratos em andamento não entram por planilha: cadastre cada um em |Nova locação| para gerar as parcelas certas. Prefere que a gente faça? Mande as planilhas pelo suporte e importamos em até 1 dia útil.");
    expect(t).toContain("Contratos em andamento não entram por planilha: cadastre cada um em Nova locação. Planilhas grandes ficam mais fáceis no computador.");
  });

  it("CA-027-22: frota enviada pelo assistente mostra a aba com 86 linhas · 83 prontos · 3 com erro e as linhas com erro", async () => {
    reiniciarImportacaoFalso({ veiculosEnviados: true });
    await entrar("mariana@motorapida.com.br");
    const t = texto(await assistente());
    expect(t).toContain("86 linhas · 83 prontos · 3 com erro");
    expect(t).toContain("frota-moto-rapida.xlsx");
    expect(t).toContain("Todas · 86");
    expect(t).toContain("Prontas · 83");
    expect(t).toContain("Com erro · 3");
    for (const l of ["placa incompleta", "chassi igual ao da linha 12", "ano em branco"]) expect(t, l).toContain(l);
    expect(t).toContain("Importar 83 veículos");
  });

  it("só o administrador vê o passo (CA-027-16)", async () => {
    await entrar("rodrigo@motorapida.com.br");
    expect(texto(await assistente())).toContain("Só o administrador importa dados.");
    expect(rotaPermitida(sessao.eu as Eu, "/implantacao/importar")).toBe(false);
    await entrar("mariana@motorapida.com.br");
    expect(rotaPermitida(sessao.eu as Eu, "/implantacao/importar")).toBe(true);
  });
});

describe("Importar veículos (Importar-Veiculos)", () => {
  it("CA-542-03: modelo .csv, obrigatórias e opcionais, sem filial, finalidade e modelo de preço", async () => {
    await entrar("mariana@motorapida.com.br");
    const h = await paginaDoTipo("veiculos");
    const t = texto(h);
    expect(h).toContain('href="/modelos/modelo-veiculos.csv"');
    expect(t).toContain("Baixar modelo (.csv)");
    for (const c of ["Placa", "Chassi", "Marca", "Modelo", "Ano de fabricação", "Ano do modelo", "Km atual", "Cor"]) expect(t, c).toContain(c);
    for (const c of ["Renavam", "Valor de compra", "Data da compra", "IMEI do rastreador"]) expect(t, c).toContain(c);
    expect(t).not.toMatch(/Finalidade|Modelo de preço|Tipo de plano/);
    expect(t).toContain("Importar veículos");
    expect(t).toContain("Vai trazer clientes também? A planilha é outra: |Importar clientes");
  });

  it("CA-542-04, 08, 12, 13: lote conferido mostra colunas, filtros, erros, veículo de cada modelo e o resumo da API", async () => {
    await entrar("mariana@motorapida.com.br");
    await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    const t = texto(await paginaDoTipo("veiculos"));
    expect(t).toContain("lote-honda-dezembro.csv");
    expect(t).toContain("9 de 11 colunas reconhecidas · “LOJA” e “TABELA” ficam de fora");
    expect(t).toContain("PLACA|→|Placa");
    for (const f of ["Todas · 24", "Prontas · 22", "Com erro · 2"]) expect(t, f).toContain(f);
    expect(t).toContain("placa incompleta");
    expect(t).toContain("chassi já é da QXA-4B21");
    expect(t).toContain("Placa ou chassi que já existe na frota é tratado como erro: veículo não se atualiza por planilha, para não mexer em locações em andamento.");
    expect(t).toContain("Os veículos entram na Filial Centro.");
    expect(t).toContain("Veículo de cada modelo");
    expect(t).toContain("2 modelos · 22 veículos prontos");
    expect(t).toContain("Honda Pop 110i ES");
    expect(t).toContain("Honda CG 160 Fan");
    expect(t).toContain("22 veículos");
    expect(t).toContain("entram como Indisponível “sem preço”. Você liga os planos de cada um na ficha");
    expect(t).toContain("2 linhas com erro");
    expect(t).toContain("ficam de fora até você corrigir");
    expect(t).toContain("Frota passa de 86 para |108| de 150 veículos do plano");
    expect(t).toContain("Importar 22 veículos");
    expect(t).toContain("Dá para desfazer por 24 horas em “Importações anteriores”");
  });

  it("T-542 (fidelidade): ordem dos blocos, cartão da filial e barra fixa do celular", async () => {
    await entrar("mariana@motorapida.com.br");
    await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    const h = await paginaDoTipo("veiculos");
    const t = texto(h);
    // Desktop: 1 Modelo, Filial, 2 Planilha enviada, 3 Conferir, Veículo de cada modelo.
    const ordem = ["1 · Planilha modelo de veículos", "Filial dos veículos", "2 · Planilha enviada", "3 · Conferir", "Veículo de cada modelo"].map((x) => t.indexOf(x));
    expect(ordem.every((n) => n >= 0)).toBe(true);
    expect([...ordem].sort((a, b) => a - b)).toEqual(ordem);
    // Celular: cartão "Planilha de veículos" com "Baixar modelo" e a barra fixa com Cancelar e Importar.
    expect(t).toContain("Planilha de veículos");
    expect(h).toContain("md:hidden bottom-[88px]");
    expect(h).toContain('href="/veiculos">Cancelar</a><button type="button" class="wl-btn wl-btn--solid min-w-0 flex-1">Importar 22 veículos</button>');
    // As colunas reconhecidas mostram só as primeiras, com "Ver todas".
    expect(t).toContain("Ver todas (");
  });

  it("T-542 (fidelidade): assistente em duas colunas, com a barra Pular e Importar no celular", async () => {
    reiniciarImportacaoFalso({ veiculosEnviados: true });
    await entrar("mariana@motorapida.com.br");
    const h = await assistente();
    expect(h).toContain("md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]");
    expect(h).toContain("md:hidden bottom-4");
    expect(h).toContain('>Pular</a><button type="button" class="wl-btn wl-btn--solid min-w-0 flex-1">Importar ');
    const t = texto(h);
    expect(t).toContain("Duas importações separadas, cada uma com a sua planilha.");
    expect(t).toContain("83 prontos · 3 erros");
    expect(t).toContain("Dá para desfazer por 24 horas na tela de importação de cada lista");
    expect(t).not.toContain("Importações anteriores");
  });

  it("CA-542-23: importações anteriores com data, arquivo, quantidade, quem e origem", async () => {
    reiniciarImportacaoFalso({ anteriores: true });
    await entrar("mariana@motorapida.com.br");
    const t = texto(await paginaDoTipo("veiculos"));
    expect(t).toContain("07 out · frota-moto-rapida.xlsx");
    expect(t).toContain("83 veículos · Mariana · na implantação");
    expect(t).toContain("não dá mais para desfazer");
    expect(t).not.toContain("403 clientes");
  });

  it("test_imp_08_mais_de_uma_filial (CA-440-04): campo Filial dos veículos; sem escolher, a API recusa", async () => {
    reiniciarImportacaoFalso({ duasFiliais: true });
    await entrar("mariana@motorapida.com.br");
    const h = await paginaDoTipo("veiculos");
    const campo = h.match(/<label[^>]*>Filial dos veículos<\/label>.*?<\/select>/s)?.[0] ?? "";
    expect(campo).toContain('<option value="" selected="">Escolha a filial</option>');
    expect(campo).toContain(">Filial Messejana</option>");
    expect(texto(h)).toContain("Todos os veículos da planilha entram nela. Para outra filial, envie outra planilha.");
    await expect(importacao.enviar({ tipo: "veiculos", arquivo: planilha("a.csv") })).rejects.toMatchObject({ status: 400, campos: { filial_id: "Escolha a filial dos veículos." } });
    expect((await importacao.enviar({ tipo: "veiculos", arquivo: planilha("a.csv"), filial_id: 2 })).filial_padrao).toEqual({ id: 2, nome: "Filial Messejana" });
  });

  it("uma filial só: a tela diz em que filial os veículos entram, sem pergunta", async () => {
    await entrar("mariana@motorapida.com.br");
    const h = await paginaDoTipo("veiculos");
    expect(texto(h)).toContain("Os veículos entram na Filial Centro.");
    expect(h).not.toContain("Escolha a filial");
  });

  it("só o administrador abre a tela e a rota (IMP-09)", async () => {
    await entrar("rodrigo@motorapida.com.br");
    expect(texto(await paginaDoTipo("veiculos"))).toContain("Só o administrador importa planilhas.");
    expect(rotaPermitida(sessao.eu as Eu, "/veiculos/importar")).toBe(false);
    expect(rotaPermitida(sessao.eu as Eu, "/clientes/importar")).toBe(false);
    await entrar("mariana@motorapida.com.br");
    expect(rotaPermitida(sessao.eu as Eu, "/veiculos/importar")).toBe(true);
    expect(rotaPermitida(sessao.eu as Eu, "/clientes/importar")).toBe(true);
  });
});

describe("Importar clientes (Importar-Clientes)", () => {
  it("CA-542-03, 10, 15, 19, 29: colunas, filtros, quem já é cliente e o resumo", async () => {
    await entrar("mariana@motorapida.com.br");
    expect(texto(await paginaDoTipo("clientes"))).toContain("Nome");
    await importacao.enviar({ tipo: "clientes", arquivo: planilha("clientes-indicacoes.csv") });
    const h = await paginaDoTipo("clientes");
    const t = texto(h);
    expect(h).toContain('href="/modelos/modelo-clientes.csv"');
    expect(t).toContain("9 de 10 colunas reconhecidas · “INDICOU” vai para Observações");
    expect(t).toContain("WHATSAPP|→|Celular");
    expect(t).toContain("Ver todas (10)");
    for (const f of ["Todas · 58", "Prontas · 53", "Com erro · 2", "Já cadastrados · 3"]) expect(t, f).toContain(f);
    expect(t).toContain("CPF inválido");
    expect(t).toContain("sem celular");
    expect(t).toContain("Quem já é cliente (3)");
    expect(t).toContain("Completar o cadastro");
    expect(t).toContain("Pular essas linhas");
    expect(t).toContain("53 clientes novos");
    expect(t).toContain("entram com o cadastro incompleto: as fotos dos documentos e o consentimento se completam na ficha");
    expect(t).toContain("3 já cadastrados");
    expect(t).toContain("têm o cadastro completado (pelo CPF)");
    expect(t).toContain("1 com CNH vencida");
    expect(t).toContain("entra com aviso; com a CNH vencida há mais de 30 dias, não retira veículo até atualizar");
    expect(t).toContain("Ninguém recebe mensagem agora");
    expect(t).toContain("Importar 56 clientes");
    expect(t).not.toContain("prontos para alugar");
    expect(t).not.toContain("aviso de privacidade");
    expect(t).toContain("Vai trazer veículos também? A planilha é outra: |Importar veículos");
    expect(t).not.toContain("Veículo de cada modelo");
  });

  it("CA-542-17: pular essas linhas muda o botão para 53 e os já cadastrados ficam como estão", async () => {
    const imp = await importacao.enviar({ tipo: "clientes", arquivo: planilha("clientes-indicacoes.csv") });
    expect(imp.resumo.a_importar).toBe(56);
    const pulando = await importacao.jaCadastrados(imp.id, "pular");
    expect(pulando.resumo.a_importar).toBe(53);
    await entrar("mariana@motorapida.com.br");
    const t = texto(await paginaDoTipo("clientes"));
    expect(t).toContain("Importar 53 clientes");
    expect(t).toContain("ficam como estão");
  });
});

describe("fluxo na API falsa (importacao.md)", () => {
  it("CA-542-09: corrigir a placa na célula deixa a linha pronta e muda os filtros", async () => {
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    expect(filtrosDaImportacao(imp).map((f) => f.rotulo)).toEqual(["Todas · 24", "Prontas · 22", "Com erro · 2"]);
    expect((await importacao.corrigir(imp.id, 6, { placa: "TBF1C11" })).status).toBe("pronta");
    expect(filtrosDaImportacao(await importacao.obter(imp.id)).map((f) => f.rotulo)).toEqual(["Todas · 24", "Prontas · 23", "Com erro · 1"]);
    expect((await importacao.corrigir(imp.id, 19, { placa: "QXA-4B21" })).status).toBe("com_erro");
  });

  it("CA-542-05: ajustar as colunas; duas colunas no mesmo campo são recusadas com a frase da API", async () => {
    const imp = await importacao.enviar({ tipo: "clientes", arquivo: planilha("clientes-indicacoes.csv") });
    const sem = await importacao.ajustarColunas(imp.id, [{ indice: 9, campo: null }]);
    expect(sem.colunas).toMatchObject({ reconhecidas: 9, total: 10, para_observacoes: [] });
    await expect(importacao.ajustarColunas(imp.id, [{ indice: 3, campo: "celular" }])).rejects.toMatchObject({ campos: { ligacoes: "Duas colunas vão para Celular. Escolha uma." } });
    const falta = await importacao.ajustarColunas(imp.id, [{ indice: 2, campo: null }]);
    expect(falta.colunas?.problemas).toEqual(["Falta a coluna Celular."]);
    await expect(importacao.importar(imp.id)).rejects.toMatchObject({ codigo: "ajustar_colunas" });
  });

  it("CA-542-24 e 26: depois de importar, desfazer tira o que não tem locação; fora das 24 horas, 409", async () => {
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    const feita = await importacao.importar(imp.id);
    expect(feita).toMatchObject({ status: "concluida", contagens: { importadas: 22 }, desfazer: { pode: true } });
    const desfeita = await importacao.desfazer(imp.id);
    expect(desfeita).toMatchObject({ status: "desfeita", desfeita: { sairam: 21, ficaram: 1, mensagem: "1 veículo ficou porque já tem locação." } });
    const outra = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("outro.csv") });
    await importacao.importar(outra.id);
    expirarDesfazerFalso();
    expect((await importacao.obter(outra.id)).desfazer).toEqual({ pode: false, ate: null, motivo: "Não dá mais para desfazer." });
    await expect(importacao.desfazer(outra.id)).rejects.toMatchObject({ status: 409, codigo: "IMP-15" });
  });

  it("D3 (QA): a lista de importações anteriores diz a frase que a API devolve na desfeita", async () => {
    await entrar("mariana@motorapida.com.br");
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    await importacao.importar(imp.id);
    const desfeita = await importacao.desfazer(imp.id);
    expect(desfeita.desfeita?.frase).toBe("21 veículos saíram. 1 veículo ficou porque já tem locação.");
    const t = texto(await paginaDoTipo("veiculos"));
    expect(t).toContain("Desfeita: 21 veículos saíram. 1 veículo ficou porque já tem locação.");
    expect(t).not.toContain("0 saíram");
  });

  it("D1 (QA): com 21 canceladas depois da importação feita e uma planilha aberta, a lista traz a aberta na frente e a tela mostra a dela", async () => {
    await entrar("mariana@motorapida.com.br");
    const feita = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("primeira.csv") });
    await importacao.importar(feita.id);
    for (let i = 0; i < 21; i++) await importacao.cancelar((await importacao.enviar({ tipo: "veiculos", arquivo: planilha(`troca-${i}.csv`) })).id);
    const aberta = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("aberta.csv") });
    const lista = await importacao.listar("veiculos");
    expect(lista[0]).toMatchObject({ id: aberta.id, status: "validada" });
    expect(lista.some((i) => i.status === "cancelada")).toBe(false);
    expect(lista.map((i) => i.arquivo)).toEqual(["aberta.csv", "primeira.csv"]);
    const t = texto(await paginaDoTipo("veiculos"));
    expect(t).toContain("aberta.csv");
    expect(t).toContain("primeira.csv");
    expect(t).not.toContain("troca-");
  });

  it("CA-542-11: a linha corrigida depois entra numa segunda importação da mesma planilha", async () => {
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    expect((await importacao.importar(imp.id)).contagens).toMatchObject({ importadas: 22, com_erro: 2 });
    await importacao.corrigir(imp.id, 6, { placa: "TBF1C11" });
    expect((await importacao.importar(imp.id)).contagens.importadas).toBe(23);
  });

  it("caso do seed: 83 importados, depois as 3 corrigidas e importadas dão 86 veículos", async () => {
    reiniciarImportacaoFalso({ veiculosEnviados: true });
    const [imp] = await importacao.listar();
    expect(await importacao.importar(imp!.id)).toMatchObject({ status: "concluida", contagens: { importadas: 83, com_erro: 3 } });
    await importacao.corrigir(imp!.id, 14, { placa: "QXA4B22" });
    await importacao.corrigir(imp!.id, 37, { chassi: "9C2KC2210PR004499" });
    await importacao.corrigir(imp!.id, 52, { ano_modelo: "2024" });
    expect((await importacao.importar(imp!.id)).contagens.importadas).toBe(86);
  });

  it("IMP-03: acima do limite do plano importa até o limite e devolve o aviso como veio", async () => {
    reiniciarImportacaoFalso({ limite: 100, frota: 90 });
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    expect(imp.resumo).toMatchObject({ frota_antes: 90, frota_depois: 100, limite: 100, acima_do_limite: 12 });
    const r = await importacao.importar(imp.id);
    expect(r.contagens).toMatchObject({ importadas: 10, acima_do_limite: 12 });
    expect(r.aviso?.codigo).toBe("IMP-03");
  });

  it("IMP-08: Veículo de cada modelo e exceção por linha", async () => {
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("lote-honda-dezembro.csv") });
    expect(imp.tipos).toEqual([
      { marca: "Honda", modelo: "Pop 110i ES", veiculos: 12, tipo_veiculo: "moto" },
      { marca: "Honda", modelo: "CG 160 Fan", veiculos: 10, tipo_veiculo: "moto" },
    ]);
    const escolhida = await importacao.escolherTipos(imp.id, [{ marca: "Honda", modelo: "CG 160 Fan", tipo_veiculo: "carro" }]);
    expect(escolhida.tipos?.find((m) => m.modelo === "CG 160 Fan")?.tipo_veiculo).toBe("carro");
  });

  it("ignorar tira a linha; sem linha para gravar, importar responde nada_para_importar", async () => {
    const imp = await importacao.enviar({ tipo: "clientes", arquivo: planilha("clientes-indicacoes.csv") });
    await importacao.jaCadastrados(imp.id, "pular");
    for (let n = 1; n <= 58; n++) await importacao.ignorar(imp.id, n);
    await expect(importacao.importar(imp.id)).rejects.toMatchObject({ codigo: "nada_para_importar" });
  });

  it("recusa arquivo de outro tipo, e cancelamento só da validada", async () => {
    await expect(importacao.enviar({ tipo: "veiculos", arquivo: planilha("frota.pdf") })).rejects.toMatchObject({ status: 400 });
    const imp = await importacao.enviar({ tipo: "veiculos", arquivo: planilha("a.csv") });
    await importacao.cancelar(imp.id);
    await expect(importacao.cancelar(imp.id)).rejects.toMatchObject({ status: 409 });
    expect(atualDoTipo(await importacao.listar(), "veiculos")).toBeNull();
  });

  it("o envio vai em multipart com tipo, arquivo, filial e origem; Ajustar, já cadastrados e desfazer chamam as rotas novas", async () => {
    const { importacaoApi } = await import("@/lib/api/importacao");
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ id: 1 }), { status: 202, headers: { "content-type": "application/json" } }));
    vi.stubGlobal("fetch", fetchMock);
    try {
      await importacaoApi.enviar({ tipo: "veiculos", arquivo: planilha("a.xlsx"), filial_id: 1, origem: "implantacao" });
      const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit & { headers: Record<string, string> }];
      expect(url).toBe("/api/importacoes/");
      const f = init.body as FormData;
      expect([f.get("tipo"), f.get("filial_id"), f.get("origem"), (f.get("arquivo") as File).name]).toEqual(["veiculos", "1", "implantacao", "a.xlsx"]);
      expect(init.headers["Content-Type"]).toBeUndefined();
      await importacaoApi.ajustarColunas(7, [{ indice: 9, campo: null }]);
      await importacaoApi.jaCadastrados(7, "pular");
      await importacaoApi.desfazer(7);
      const chamadas = (fetchMock.mock.calls as unknown as [string, RequestInit][]).map((c) => `${c[1].method} ${c[0]}`);
      expect(chamadas.slice(1)).toEqual(["POST /api/importacoes/7/colunas/", "PATCH /api/importacoes/7/", "POST /api/importacoes/7/desfazer/"]);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("apoio da tela", () => {

  it("em andamento, plural, resumo do arquivo e nome do modelo", () => {
    expect(emAndamento({ status: "validando" })).toBe(true);
    expect(emAndamento({ status: "desfazendo" })).toBe(true);
    expect(emAndamento({ status: "validada" })).toBe(false);
    expect(plural(1, "linha", "linhas")).toBe("1 linha");
    expect(resumoDoArquivo({ arquivo: "frota.xlsx", contagens: { linhas: 86, prontas: 83, com_erro: 3, ja_cadastrados: 0, com_aviso: 0, para_ver: 3, importadas: 0, acima_do_limite: 0, ignoradas: 0, desfeitas: 0 } })).toBe("frota.xlsx · 86 linhas");
    expect(nomeDoModelo({ marca: "Honda", modelo: "CG 160 Fan" })).toBe("Honda CG 160 Fan");
  });
});
