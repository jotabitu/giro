// DADOS FALSOS da importação por planilha nos testes (docs/api/importacao.md, T-542). Só api-falsa.ts importa este arquivo.
// Casos: o seed da implantação (frota-moto-rapida.xlsx, 86 linhas, 83 prontas, 3 com erro), o lote-honda-dezembro.csv (24 linhas, 22 prontas)
// e o clientes-indicacoes.csv (58 linhas: 53 prontas, 2 com erro, 3 já cadastrados; a linha 31 com CNH vencida). Os números do resumo são montados aqui
// como a API monta (IMP-14); nenhuma tela deriva número de linha.
import { ErroApi } from "@/lib/api/tipos";
import type { TipoVeiculo } from "@/lib/api/tipos-frota";
import type { ColunasDaImportacao, Importacao, LigacaoDeColuna, LinhaDaImportacao, ModeloDaImportacao, ModeloEscolhido, NovaImportacao, PreparoDaImportacao, StatusDaLinha, TipoDeImportacao } from "@/lib/api/tipos-importacao";
import { pausa } from "./falso";

type Caso = "seed" | "lote" | "indicacoes";
type Estado = { imp: Importacao; linhas: LinhaDaImportacao[]; caso: Caso };

let estados: Estado[] = [];
let proximoId = 12;
let limiteDeVeiculos: number | null = 150;
let frotaAntes = 86;
let filiaisAtivas = [{ id: 1, nome: "Filial Centro" }];
const escolhido = new Map<string, TipoVeiculo>();
const TIPOS: TipoVeiculo[] = ["moto", "carro"];

const MODELOS_SEED: [string, string, number][] = [
  ["Honda", "Pop 110i", 21],
  ["Honda", "Biz 125", 21],
  ["Honda", "CG 160 Fan", 16],
  ["Yamaha", "Factor 150", 16],
  ["Yamaha", "NMax 160", 6],
  ["Renault", "Kwid", 3],
  ["Fiat", "Mobi", 3],
];
const MODELO_DA_LINHA_SEED = MODELOS_SEED.flatMap(([marca, modelo, n]) => Array.from({ length: n }, () => ({ marca, modelo })));
const chave = (marca = "", modelo = "") => `${marca} ${modelo}`.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

type Erro = { campo: string; codigo: string; mensagem: string; resumo: string };
const ERROS_DO_SEED: Record<number, Erro & { dados: Record<string, string> }> = {
  14: { campo: "placa", codigo: "VEI-01", mensagem: "Placa QXA4B2 está incompleta", resumo: "placa incompleta", dados: { placa: "QXA4B2", chassi: "9C2KC2210PR004417", marca: "Honda", modelo: "Pop 110i" } },
  37: { campo: "chassi", codigo: "VEI-01", mensagem: "Chassi repetido na linha 12", resumo: "chassi igual ao da linha 12", dados: { placa: "RJD5B38", chassi: "9C2KC2210PR004412", marca: "Honda", modelo: "Biz 125" } },
  52: { campo: "ano_modelo", codigo: "validacao", mensagem: "Ano do modelo em branco", resumo: "ano em branco", dados: { placa: "PQD6E21", chassi: "9C2KC2210PR004450", marca: "Honda", modelo: "CG 160 Fan", ano_modelo: "" } },
};

const comErro = (e: Erro) => ({ campo: e.campo, codigo: e.codigo, mensagem: e.mensagem, resumo: e.resumo });

function linhasDoSeed(): LinhaDaImportacao[] {
  return Array.from({ length: 86 }, (_, i) => {
    const numero = i + 1;
    const erro = ERROS_DO_SEED[numero];
    const veiculo = MODELO_DA_LINHA_SEED[i] ?? { marca: "Honda", modelo: "CG 160 Fan" };
    return {
      numero,
      status: erro ? "com_erro" : "pronta",
      situacao: erro ? erro.resumo : "pronto",
      dados: erro ? erro.dados : { placa: `AAA${1000 + numero}`, ...veiculo },
      erros: erro ? [comErro(erro)] : [],
      avisos: [],
      objeto: null,
      tipo_veiculo: "moto" as const,
      tipo_proprio: false,
    } satisfies LinhaDaImportacao;
  });
}

function linhasDoLote(): LinhaDaImportacao[] {
  return Array.from({ length: 24 }, (_, i): LinhaDaImportacao => {
    const numero = i + 1;
    const modelo = numero <= 13 ? "Pop 110i ES" : "CG 160 Fan";
    const dados: Record<string, string> = { placa: `TBF-${1000 + numero}`, chassi: `9C2JC75000R00${3290 + numero}`, marca: "Honda", modelo, ano_fabricacao: "2026", ano_modelo: "2026" };
    const base = { numero, avisos: [], objeto: null, tipo_veiculo: "moto" as const, tipo_proprio: false };
    if (numero === 6) return { ...base, status: "com_erro", situacao: "placa incompleta", dados: { ...dados, placa: "TBF1C" }, erros: [{ campo: "placa", codigo: "VEI-01", mensagem: "Placa TBF1C está incompleta", resumo: "placa incompleta" }] };
    if (numero === 19) return { ...base, status: "com_erro", situacao: "chassi já é da QXA-4B21", dados: { ...dados, chassi: "9C2KC2210PR004417" }, erros: [{ campo: "chassi", codigo: "VEI-01", mensagem: "Chassi já é da QXA-4B21", resumo: "chassi já é da QXA-4B21" }] };
    return { ...base, status: "pronta", situacao: "pronto", dados, erros: [] };
  });
}

function linhasDasIndicacoes(): LinhaDaImportacao[] {
  return Array.from({ length: 58 }, (_, i): LinhaDaImportacao => {
    const numero = i + 1;
    const dados: Record<string, string> = { nome: `Cliente ${numero}`, cpf_cnpj: `${100 + numero}.218.330-11`, celular: "(85) 98877-1203", cnh_categoria: "A", cnh_validade: "05/2029" };
    const base = { numero, erros: [], avisos: [], objeto: null };
    if (numero === 4) return { ...base, status: "com_erro", situacao: "CPF inválido", dados: { ...dados, nome: "Renan Lopes", cpf_cnpj: "321.654.987-00" }, erros: [{ campo: "cpf_cnpj", codigo: "CLI-01", mensagem: "CPF inválido", resumo: "CPF inválido" }] };
    if (numero === 17) return { ...base, status: "com_erro", situacao: "sem celular", dados: { ...dados, nome: "Jéssica Araújo", celular: "" }, erros: [{ campo: "celular", codigo: "validacao", mensagem: "Informe o celular", resumo: "sem celular" }] };
    if (numero === 31) return { ...base, status: "pronta", situacao: "CNH vencida em 02/2026", dados: { ...dados, nome: "Marcos Viana", cnh_categoria: "B", cnh_validade: "15/02/2026" }, avisos: [{ campo: "cnh_validade", codigo: "IMP-13", mensagem: "CNH vencida em 02/2026" }] };
    if (numero >= 45 && numero <= 47) return { ...base, status: "ja_cadastrado", situacao: "já é cliente", dados: { ...dados, nome: numero === 45 ? "Ana Beatriz Lima" : dados.nome! }, objeto: { tipo: "cliente", id: 40 + numero } };
    return { ...base, status: "pronta", situacao: "pronto", dados };
  });
}

const OPCOES_VEICULOS = [
  ["placa", "Placa", true], ["chassi", "Chassi", true], ["renavam", "Renavam", false], ["marca", "Marca", true], ["modelo", "Modelo", true], ["ano_fabricacao", "Ano de fabricação", true], ["ano_modelo", "Ano do modelo", true],
  ["km_atual", "Km atual", true], ["cor", "Cor", true], ["valor_compra", "Valor de compra", false], ["data_compra", "Data da compra", false], ["imei_rastreador", "Rastreador · número ou IMEI", false], ["ano_fabricacao_modelo", "Ano de fabricação / modelo", false],
] as const;
const OPCOES_CLIENTES = [
  ["nome", "Nome", true], ["cpf_cnpj", "CPF ou CNPJ", true], ["celular", "Celular", true], ["email", "E-mail", false], ["data_nascimento", "Data de nascimento", false], ["cnh_numero", "CNH · número", false], ["cnh_categoria", "CNH · categoria", false],
  ["cnh_validade", "CNH · validade", false], ["cep", "CEP", false], ["observacoes", "Observações", false],
] as const;

const lig = (indice: number, cabecalho: string, campo: string | null, rotulo: string | null, reconhecida = campo !== null): LigacaoDeColuna => ({ indice, cabecalho, campo, rotulo, reconhecida });

function colunasDe(caso: Caso): ColunasDaImportacao | null {
  if (caso === "seed") return null;
  const veiculos = caso === "lote";
  const opcoes = (veiculos ? OPCOES_VEICULOS : OPCOES_CLIENTES).map(([campo, rotulo, obrigatoria]) => ({ campo, rotulo, obrigatoria }));
  const ligacoes = veiculos
    ? [lig(0, "PLACA", "placa", "Placa"), lig(1, "CHASSI", "chassi", "Chassi"), lig(2, "MARCA", "marca", "Marca"), lig(3, "MODELO", "modelo", "Modelo"), lig(4, "ANO", "ano_fabricacao_modelo", "Ano de fabricação / modelo"), lig(5, "KM", "km_atual", "Km atual"), lig(6, "COR", "cor", "Cor"), lig(7, "RENAVAM", "renavam", "Renavam"), lig(8, "VALOR NF", "valor_compra", "Valor de compra"), lig(9, "LOJA", null, null), lig(10, "TABELA", null, null)]
    : [lig(0, "NOME", "nome", "Nome"), lig(1, "CPF", "cpf_cnpj", "CPF ou CNPJ"), lig(2, "WHATSAPP", "celular", "Celular"), lig(3, "E-MAIL", "email", "E-mail"), lig(4, "NASCIMENTO", "data_nascimento", "Data de nascimento"), lig(5, "CNH", "cnh_numero", "CNH · número"), lig(6, "CATEGORIA", "cnh_categoria", "CNH · categoria"), lig(7, "VALIDADE", "cnh_validade", "CNH · validade"), lig(8, "CEP", "cep", "CEP"), lig(9, "INDICOU", "observacoes", "Observações", false)];
  return refazerColunas({ ligacoes, reconhecidas: 0, total: ligacoes.length, para_observacoes: [], parecem_documento: [], problemas: [], opcoes, pode_ajustar: true });
}

function refazerColunas(c: ColunasDaImportacao): ColunasDaImportacao {
  const reconhecidas = c.ligacoes.filter((l) => l.reconhecida && l.campo !== null).length;
  const para_observacoes = c.ligacoes.filter((l) => l.campo === "observacoes" && !l.reconhecida).map((l) => l.cabecalho);
  const problemas = c.opcoes.filter((o) => o.obrigatoria && !c.ligacoes.some((l) => l.campo === o.campo) && !(o.campo.startsWith("ano_") && c.ligacoes.some((l) => l.campo === "ano_fabricacao_modelo"))).map((o) => `Falta a coluna ${o.rotulo}.`);
  return { ...c, reconhecidas, para_observacoes, problemas };
}

const aGravar = (l: LinhaDaImportacao, completar: boolean) => l.status === "pronta" || l.status === "acima_do_limite" || (completar && l.status === "ja_cadastrado");

/** IMP-08: como a API, o Veículo do modelo é o escolhido para ele; sem escolha, Moto. */
const tipoDoModelo = (e: Estado, k: string): TipoVeiculo => escolhido.get(`${e.imp.id}|${k}`) ?? "moto";

function tipos(e: Estado): ModeloDaImportacao[] | null {
  if (e.imp.tipo !== "veiculos") return null;
  const modelos = new Map<string, ModeloDaImportacao>();
  for (const l of e.linhas.filter((x) => aGravar(x, false) && !x.tipo_proprio)) {
    const k = chave(l.dados.marca, l.dados.modelo);
    const m = modelos.get(k) ?? { marca: l.dados.marca ?? "", modelo: l.dados.modelo ?? "", veiculos: 0, tipo_veiculo: tipoDoModelo(e, k) };
    m.veiculos += 1;
    modelos.set(k, m);
  }
  return [...modelos.values()];
}

function recontar(e: Estado) {
  const n = (s: StatusDaLinha) => e.linhas.filter((l) => l.status === s).length;
  const veiculos = e.imp.tipo === "veiculos";
  const completar = (e.imp.ja_cadastrados ?? "completar") === "completar";
  const cabem = limiteDeVeiculos === null ? Infinity : Math.max(limiteDeVeiculos - frotaAntes, 0);
  const prontas = n("pronta");
  const acima = veiculos ? Math.max(prontas - cabem, 0) + n("acima_do_limite") : 0;
  const c = { linhas: e.linhas.length, prontas, com_erro: n("com_erro"), ja_cadastrados: n("ja_cadastrado"), com_aviso: e.linhas.filter((l) => l.status === "pronta" && l.avisos.length > 0).length, para_ver: n("com_erro") + n("ja_cadastrado"), importadas: n("importada"), acima_do_limite: n("acima_do_limite"), ignoradas: n("ignorada"), desfeitas: n("desfeita") };
  const cabemAgora = Math.min(prontas, cabem);
  e.imp = {
    ...e.imp,
    contagens: c,
    tipos: tipos(e),
    resumo: {
      a_importar: veiculos ? prontas + n("acima_do_limite") : prontas + (completar ? n("ja_cadastrado") : 0),
      novos: prontas,
      ja_cadastrados: veiculos ? 0 : n("ja_cadastrado"),
      cnh_vencida: veiculos ? 0 : c.com_aviso,
      com_erro: c.com_erro,
      frota_antes: veiculos ? frotaAntes : null,
      frota_depois: veiculos ? frotaAntes + cabemAgora : null,
      limite: veiculos ? limiteDeVeiculos : null,
      acima_do_limite: acima,
    },
  };
}

function montar(tipo: TipoDeImportacao, arquivo: string, caso: Caso, origem: "tela" | "implantacao"): Estado {
  const linhas = caso === "seed" ? linhasDoSeed() : caso === "lote" ? linhasDoLote() : linhasDasIndicacoes();
  const imp: Importacao = {
    id: proximoId++,
    tipo,
    arquivo,
    status: "validada",
    origem,
    filial_padrao: tipo === "veiculos" ? { id: 1, nome: "Filial Centro" } : null,
    colunas: colunasDe(caso),
    contagens: { linhas: linhas.length, prontas: 0, com_erro: 0, ja_cadastrados: 0, com_aviso: 0, para_ver: 0, importadas: 0, acima_do_limite: 0, ignoradas: 0, desfeitas: 0 },
    ja_cadastrados: tipo === "clientes" ? "completar" : null,
    resumo: { a_importar: 0, novos: 0, ja_cadastrados: 0, cnh_vencida: 0, com_erro: 0, frota_antes: null, frota_depois: null, limite: null, acima_do_limite: 0 },
    plano: tipo === "veiculos" ? { usado: frotaAntes, limite: limiteDeVeiculos, cabem: limiteDeVeiculos === null ? null : limiteDeVeiculos - frotaAntes } : null,
    tipos: null,
    aviso: null,
    desfazer: { pode: false, ate: null, motivo: null },
    desfeita: null,
    enviada_por: "Mariana Costa",
    enviada_em: "2026-10-07T13:00:00Z",
    importada_em: null,
    concluida_em: null,
    apagar_em: "2026-11-06",
  };
  const e = { imp, linhas, caso };
  recontar(e);
  return e;
}

/** Importação já feita, só para "Importações anteriores" (o seed: 83 veículos na implantação e 403 clientes). */
function anterior(tipo: TipoDeImportacao, arquivo: string, importadas: number): Estado {
  const e = montar(tipo, arquivo, tipo === "veiculos" ? "lote" : "indicacoes", "implantacao");
  e.linhas = [];
  e.imp = { ...e.imp, status: "concluida", importada_em: "2026-10-07T13:05:00Z", concluida_em: "2026-10-07T13:05:00Z", contagens: { ...e.imp.contagens, linhas: importadas, importadas, prontas: 0, com_erro: 0, ja_cadastrados: 0, para_ver: 0 }, desfazer: { pode: false, ate: null, motivo: "Não dá mais para desfazer." } };
  return e;
}

export function reiniciarImportacaoFalso(opcoes: { veiculosEnviados?: boolean; limite?: number | null; duasFiliais?: boolean; anteriores?: boolean; frota?: number } = {}) {
  estados = [];
  proximoId = 12;
  limiteDeVeiculos = opcoes.limite === undefined ? 150 : opcoes.limite;
  frotaAntes = opcoes.frota ?? (opcoes.veiculosEnviados ? 0 : 86);
  filiaisAtivas = opcoes.duasFiliais ? [{ id: 1, nome: "Filial Centro" }, { id: 2, nome: "Filial Messejana" }] : [{ id: 1, nome: "Filial Centro" }];
  escolhido.clear();
  if (opcoes.anteriores) estados.push(anterior("veiculos", "frota-moto-rapida.xlsx", 83), anterior("clientes", "clientes-moto-rapida.csv", 403));
  if (opcoes.veiculosEnviados) estados.unshift(montar("veiculos", "frota-moto-rapida.xlsx", "seed", "implantacao"));
}
reiniciarImportacaoFalso();

const achar = (id: number) => {
  const e = estados.find((x) => x.imp.id === id);
  if (!e) throw new ErroApi(404, "nao_encontrado", "Importação não encontrada.");
  return e;
};

const copia = (e: Estado): Importacao => structuredClone(e.imp);

/** Passa as 24 horas do desfazer (CA-542-26). */
export function expirarDesfazerFalso() {
  for (const e of estados) if (e.imp.status === "concluida") e.imp = { ...e.imp, desfazer: { pode: false, ate: null, motivo: "Não dá mais para desfazer." } };
}

function conferirLinha(e: Estado, l: LinhaDaImportacao): LinhaDaImportacao {
  const d = l.dados;
  let erro: Erro | null = null;
  if (e.imp.tipo === "veiculos") {
    if ("placa" in d && d.placa!.replace(/\W/g, "").length !== 7) erro = { campo: "placa", codigo: "VEI-01", mensagem: "Placa incompleta", resumo: "placa incompleta" };
    else if (d.placa === "QXA-4B21" || d.placa === "QXA4B21") erro = { campo: "placa", codigo: "VEI-01", mensagem: "Placa já cadastrada na frota", resumo: "placa já cadastrada" };
    else if (d.ano_modelo === "") erro = { campo: "ano_modelo", codigo: "validacao", mensagem: "Ano do modelo em branco", resumo: "ano em branco" };
    else if ("modelo" in d && d.modelo!.trim() === "") erro = { campo: "modelo", codigo: "validacao", mensagem: "Modelo em branco", resumo: "modelo em branco" };
  } else {
    const digitos = (d.cpf_cnpj ?? "").replace(/\D/g, "");
    if (digitos.length !== 11 || digitos.endsWith("00")) erro = { campo: "cpf_cnpj", codigo: "CLI-01", mensagem: "CPF inválido", resumo: "CPF inválido" };
    else if (!d.celular || d.celular.trim() === "") erro = { campo: "celular", codigo: "validacao", mensagem: "Informe o celular", resumo: "sem celular" };
    else if (d.email && !d.email.includes("@")) erro = { campo: "email", codigo: "validacao", mensagem: "E-mail inválido", resumo: "e-mail inválido" };
  }
  return erro ? { ...l, status: "com_erro", situacao: erro.resumo, erros: [comErro(erro)] } : { ...l, status: "pronta", situacao: l.avisos[0]?.mensagem ?? "pronto", erros: [] };
}

/** A API reconfere as outras linhas com o mesmo chassi (e placa, CPF) a cada correção: a repetida passa a "repetido na linha N", e quem deixou de repetir volta a ser conferida. */
function reconferirRepetidas(e: Estado, alterada: LinhaDaImportacao, chaveAntiga: string | undefined) {
  if (e.imp.tipo !== "veiculos") return;
  e.linhas = e.linhas.map((l) => {
    if (l.numero === alterada.numero || !["pronta", "com_erro"].includes(l.status)) return l;
    const repete = Boolean(alterada.dados.chassi) && l.dados.chassi === alterada.dados.chassi;
    if (repete) {
      const resumo = `chassi repetido na linha ${alterada.numero}`;
      return { ...l, status: "com_erro" as const, situacao: resumo, erros: [comErro({ campo: "chassi", codigo: "VEI-01", mensagem: resumo, resumo })] };
    }
    if (chaveAntiga && l.dados.chassi === chaveAntiga && l.erros[0]?.resumo.startsWith("chassi repetido")) return conferirLinha(e, l);
    return l;
  });
}

export const importacaoFalso = {
  async listar(tipo?: TipoDeImportacao): Promise<Importacao[]> {
    await pausa(40);
    // Contrato do GET /api/importacoes/?tipo= (IMP-15): a aberta sempre na frente; depois as 20 mais recentes do histórico, sem as canceladas nem as que falharam sem gravar nada.
    const doTipo = estados.filter((e) => !tipo || e.imp.tipo === tipo);
    const aberta = (e: Estado) => ["validando", "validada", "importando", "desfazendo"].includes(e.imp.status);
    const historico = doTipo.filter((e) => !aberta(e) && e.imp.status !== "cancelada" && e.imp.status !== "falhou").slice(0, 20);
    return [...doTipo.filter(aberta), ...historico].map(copia);
  },

  async obter(id: number): Promise<Importacao> {
    await pausa(40);
    return copia(achar(id));
  },

  async enviar(corpo: NovaImportacao): Promise<Importacao> {
    await pausa(60);
    if (!/\.(xlsx|csv)$/i.test(corpo.arquivo.name)) throw new ErroApi(400, "validacao", "Envie um arquivo .xlsx ou .csv.", undefined, { arquivo: "Envie um arquivo .xlsx ou .csv." });
    if (estados.some((e) => e.imp.tipo === corpo.tipo && ["validando", "importando", "desfazendo"].includes(e.imp.status))) throw new ErroApi(409, "importacao_em_andamento", "Já existe uma importação em andamento.");
    const filial = filiaisAtivas.length === 1 ? filiaisAtivas[0] : filiaisAtivas.find((f) => f.id === corpo.filial_id);
    if (corpo.tipo === "veiculos" && !filial) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { filial_id: "Escolha a filial dos veículos." });
    const e = montar(corpo.tipo, corpo.arquivo.name, corpo.tipo === "veiculos" ? "lote" : "indicacoes", corpo.origem ?? "tela");
    if (filial && corpo.tipo === "veiculos") e.imp = { ...e.imp, filial_padrao: filial };
    // Planilha que não dá para ler: falha na hora, sem gravar nada (a API não a lista depois).
    if (/ilegivel/i.test(corpo.arquivo.name)) e.imp = { ...e.imp, status: "falhou" };
    estados = [e, ...estados];
    return copia(e);
  },

  async linhas(id: number, status?: StatusDaLinha): Promise<LinhaDaImportacao[]> {
    await pausa(40);
    return structuredClone(achar(id).linhas.filter((l) => !status || l.status === status));
  },

  async corrigir(id: number, numero: number, dados: Record<string, string>, veiculo?: { tipo_veiculo: TipoVeiculo | null }): Promise<LinhaDaImportacao> {
    await pausa(40);
    const e = achar(id);
    const l = e.linhas.find((x) => x.numero === numero);
    if (!l || !["com_erro", "pronta", "ja_cadastrado"].includes(l.status)) throw new ErroApi(409, "transicao_linha", "Esta linha não pode ser corrigida.");
    let nova = conferirLinha(e, { ...l, dados: { ...l.dados, ...dados } });
    if (e.imp.tipo === "veiculos") {
      const proprio = veiculo ? veiculo.tipo_veiculo !== null : (l.tipo_proprio ?? false);
      nova = { ...nova, tipo_veiculo: proprio ? (veiculo?.tipo_veiculo ?? l.tipo_veiculo ?? "moto") : tipoDoModelo(e, chave(nova.dados.marca, nova.dados.modelo)), tipo_proprio: proprio };
    }
    e.linhas = e.linhas.map((x) => (x.numero === numero ? nova : x));
    reconferirRepetidas(e, nova, l.dados.chassi);
    recontar(e);
    return structuredClone(nova);
  },

  async ajustarColunas(id: number, ligacoes: { indice: number; campo: string | null }[]): Promise<Importacao> {
    await pausa(40);
    const e = achar(id);
    const colunas = e.imp.colunas;
    if (!colunas || !colunas.pode_ajustar) throw new ErroApi(409, "colunas_fixas", "As colunas desta importação não mudam mais.");
    const novas = colunas.ligacoes.map((l) => {
      const m = ligacoes.find((x) => x.indice === l.indice);
      if (!m) return l;
      const o = colunas.opcoes.find((x) => x.campo === m.campo);
      return { ...l, campo: m.campo, rotulo: o?.rotulo ?? null, reconhecida: m.campo !== null && !(m.campo === "observacoes" && l.cabecalho !== "OBSERVACOES") };
    });
    const repetido = novas.find((l, i) => l.campo && l.campo !== "observacoes" && novas.findIndex((x) => x.campo === l.campo) !== i);
    if (repetido) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { ligacoes: `Duas colunas vão para ${repetido.rotulo}. Escolha uma.` });
    e.imp = { ...e.imp, colunas: refazerColunas({ ...colunas, ligacoes: novas }) };
    return copia(e);
  },

  async jaCadastrados(id: number, escolha: "completar" | "pular"): Promise<Importacao> {
    await pausa(40);
    const e = achar(id);
    if (e.imp.tipo === "veiculos") throw new ErroApi(422, "so_clientes", "Só importação de clientes.");
    e.imp = { ...e.imp, ja_cadastrados: escolha };
    recontar(e);
    return copia(e);
  },

  async ignorar(id: number, numero: number): Promise<LinhaDaImportacao> {
    await pausa(40);
    const e = achar(id);
    const antes = e.linhas.find((x) => x.numero === numero);
    if (!antes || !["pronta", "com_erro", "ja_cadastrado"].includes(antes.status)) throw new ErroApi(409, "transicao_linha", "Esta linha não pode ser tirada da importação.");
    e.linhas = e.linhas.map((x) => (x.numero === numero ? { ...x, status: "ignorada" as const, situacao: "ignorada" } : x));
    // As linhas que repetiam esta são conferidas de novo (como no backend).
    reconferirRepetidas(e, { ...antes, dados: { ...antes.dados, chassi: "" } }, antes.dados.chassi);
    recontar(e);
    return structuredClone(e.linhas.find((x) => x.numero === numero)!);
  },

  async escolherTipos(id: number, modelos: ModeloEscolhido[]): Promise<Importacao> {
    await pausa(40);
    const e = achar(id);
    for (const m of modelos) {
      if (!TIPOS.includes(m.tipo_veiculo)) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { tipo_veiculo: "Escolha moto ou carro." });
      const k = chave(m.marca, m.modelo);
      escolhido.set(`${e.imp.id}|${k}`, m.tipo_veiculo);
      e.linhas = e.linhas.map((l) => (l.status !== "importada" && l.status !== "ignorada" && !l.tipo_proprio && chave(l.dados.marca, l.dados.modelo) === k ? { ...l, tipo_veiculo: m.tipo_veiculo } : l));
    }
    recontar(e);
    return copia(e);
  },

  async preparo(filial_id?: number): Promise<PreparoDaImportacao> {
    await pausa(20);
    const filial = filiaisAtivas.length === 1 ? filiaisAtivas[0]! : (filiaisAtivas.find((f) => f.id === filial_id) ?? null);
    return { filiais: filiaisAtivas, pede_filial: filiaisAtivas.length > 1, filial, pode_importar: filiaisAtivas.length > 0, motivo: filiaisAtivas.length > 0 ? null : "Cadastre a filial antes de importar veículos." };
  },

  async importar(id: number): Promise<Importacao> {
    await pausa(60);
    const e = achar(id);
    if (e.imp.colunas && e.imp.colunas.problemas.length > 0) throw new ErroApi(422, "ajustar_colunas", e.imp.colunas.problemas[0]!);
    const completar = (e.imp.ja_cadastrados ?? "completar") === "completar";
    const lista = e.linhas.filter((l) => aGravar(l, completar));
    if (lista.length === 0) throw new ErroApi(422, "nada_para_importar", "Não há linhas prontas para importar.");
    const veiculos = e.imp.tipo === "veiculos";
    const cabem = limiteDeVeiculos === null || !veiculos ? lista.length : Math.max(limiteDeVeiculos - frotaAntes, 0);
    const entram = new Set(lista.slice(0, cabem).map((l) => l.numero));
    e.linhas = e.linhas.map((l) => {
      if (!aGravar(l, completar)) return l.status === "ja_cadastrado" && !completar ? { ...l, status: "ignorada" as const, situacao: "ignorada" } : l;
      if (!entram.has(l.numero)) return { ...l, status: "acima_do_limite" as const, situacao: "acima do limite" };
      const objeto = l.objeto ?? { tipo: veiculos ? ("veiculo" as const) : ("cliente" as const), id: 500 + l.numero };
      return { ...l, status: "importada" as const, situacao: "importado", objeto };
    });
    if (veiculos) frotaAntes += entram.size;
    const fora = lista.length - entram.size;
    recontar(e);
    e.imp = {
      ...e.imp,
      status: "concluida",
      importada_em: e.imp.importada_em ?? "2026-10-07T13:05:00Z",
      concluida_em: "2026-10-07T13:05:00Z",
      desfazer: { pode: true, ate: "2026-10-08T13:05:00Z", motivo: null },
      colunas: e.imp.colunas ? { ...e.imp.colunas, pode_ajustar: false } : null,
      aviso: fora > 0 ? { codigo: "IMP-03", mensagem: `Importamos ${entram.size} veículos, o limite do plano Essencial. ${fora} ficaram de fora: mude de plano para importar o resto.` } : null,
    };
    return copia(e);
  },

  async desfazer(id: number): Promise<Importacao> {
    await pausa(60);
    const e = achar(id);
    if (e.imp.status !== "concluida") throw new ErroApi(409, "importacao_fechada", "A importação não está concluída.");
    if (!e.imp.desfazer.pode) throw new ErroApi(409, "IMP-15", "Passaram 24 horas do primeiro Importar: não dá mais para desfazer.");
    const saem = e.linhas.filter((l) => l.status === "importada");
    // O primeiro veículo de cada importação já tem locação, como no caso CA-542-24: ele fica.
    const ficam = e.imp.tipo === "veiculos" && saem.length > 1 ? 1 : 0;
    const sairam = saem.slice(ficam);
    e.linhas = e.linhas.map((l) => (sairam.includes(l) ? { ...l, status: "desfeita" as const, situacao: "desfeito" } : l));
    if (e.imp.tipo === "veiculos") frotaAntes -= sairam.length;
    recontar(e);
    e.imp = {
      ...e.imp,
      status: "desfeita",
      desfazer: { pode: false, ate: null, motivo: null },
      desfeita: { em: "2026-10-07T15:00:00Z", por: "Mariana Costa", sairam: sairam.length, ficaram: ficam, completados_desfeitos: 0, mensagem: ficam ? "1 veículo ficou porque já tem locação." : null, frase: `${sairam.length} veículos saíram.${ficam ? " 1 veículo ficou porque já tem locação." : ""}` },
    };
    return copia(e);
  },

  async cancelar(id: number): Promise<Importacao> {
    await pausa(40);
    const e = achar(id);
    if (e.imp.status !== "validada") throw new ErroApi(409, "transicao_importacao", "Só uma importação validada pode ser cancelada.");
    e.imp = { ...e.imp, status: "cancelada" };
    return copia(e);
  },

  async modelo(tipo: TipoDeImportacao): Promise<Blob> {
    await pausa(40);
    return new Blob([`modelo ${tipo}`], { type: "text/csv" });
  },
};
