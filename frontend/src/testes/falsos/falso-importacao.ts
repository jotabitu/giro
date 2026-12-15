// DADOS FALSOS da importação por planilha nos testes (docs/api/importacao.md). Só api-falsa.ts importa este arquivo.
// Caso do seed (CA-027-01): frota-moto-rapida.xlsx com 86 linhas, 83 prontas e 3 com erro (linhas 14, 37 e 52); corrigidas, 86 veículos.
// T-440 e T-522 (IMP-08): sem filial e veículo na planilha; 7 modelos, o Veículo (moto ou carro, começa em Moto) escolhido por modelo, exceção por linha em "Corrigir aqui".
import { ErroApi } from "@/lib/api/tipos";
import type { TipoVeiculo } from "@/lib/api/tipos-frota";
import type { Importacao, LinhaDaImportacao, ModeloDaImportacao, ModeloEscolhido, NovaImportacao, PreparoDaImportacao, StatusDaLinha, TipoDeImportacao } from "@/lib/api/tipos-importacao";
import { pausa } from "./falso";

type Estado = { imp: Importacao; linhas: LinhaDaImportacao[] };

let estados: Estado[] = [];
let proximoId = 12;
let limiteDeVeiculos: number | null = 150;
let jaImportadosAntes = 0;
let filiaisAtivas = [{ id: 1, nome: "Filial Centro" }];
// Escolha guardada por linha, como a API (`_tipo_veiculo`, `_tipo_proprio`); sem escolha, a linha vai como Moto.
const escolhido = new Map<string, TipoVeiculo>();
const TIPOS: TipoVeiculo[] = ["moto", "carro"];
// Os 7 modelos da frota da Moto Rápida, na ordem da planilha (42 + 32 + 6 + 6 = 86).
const MODELOS: [string, string, number][] = [
  ["Honda", "Pop 110i", 21],
  ["Honda", "Biz 125", 21],
  ["Honda", "CG 160 Fan", 16],
  ["Yamaha", "Factor 150", 16],
  ["Yamaha", "NMax 160", 6],
  ["Renault", "Kwid", 3],
  ["Fiat", "Mobi", 3],
];
const MODELO_DA_LINHA = MODELOS.flatMap(([marca, modelo, n]) => Array.from({ length: n }, () => ({ marca, modelo })));
const chave = (marca = "", modelo = "") => `${marca} ${modelo}`.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/\s+/g, " ").trim();

const ERROS_DO_SEED: Record<number, { campo: string; codigo: string; mensagem: string; dados: Record<string, string> }> = {
  14: { campo: "placa", codigo: "VEI-01", mensagem: "Placa QXA4B2 está incompleta", dados: { placa: "QXA4B2", chassi: "9C2KC2210PR004417", marca: "Honda", modelo: "Pop 110i" } },
  37: { campo: "chassi", codigo: "VEI-01", mensagem: "Chassi repetido na linha 12", dados: { placa: "RJD5B38", chassi: "9C2KC2210PR004412", marca: "Honda", modelo: "Biz 125" } },
  52: { campo: "ano_modelo", codigo: "validacao", mensagem: "Ano do modelo em branco", dados: { placa: "PQD6E21", chassi: "9C2KC2210PR004450", marca: "Honda", modelo: "CG 160 Fan", ano_modelo: "" } },
};

// T-542 (IMP-11): a forma curta do erro e a "situação" da linha vêm da API.
const resumir = (mensagem: string) => mensagem.charAt(0).toLowerCase() + mensagem.slice(1);
const comResumo = (erros: { campo: string; codigo: string; mensagem: string }[]) => erros.map((x) => ({ ...x, resumo: resumir(x.mensagem) }));
const SITUACAO: Partial<Record<StatusDaLinha, string>> = { pronta: "pronto", importada: "importado", acima_do_limite: "acima do limite", ignorada: "ignorada", ja_cadastrado: "já é cliente", desfeita: "desfeito" };
const situacaoDe = (l: Pick<LinhaDaImportacao, "status" | "erros">) => (l.status === "com_erro" ? (l.erros[0]?.resumo ?? "com erro") : (SITUACAO[l.status] ?? "pronto"));

function linhasDe(tipo: TipoDeImportacao, total: number): LinhaDaImportacao[] {
  return Array.from({ length: total }, (_, i) => {
    const numero = i + 1;
    const erro = tipo === "veiculos" ? ERROS_DO_SEED[numero] : undefined;
    const veiculo = MODELO_DA_LINHA[i] ?? { marca: "Honda", modelo: "CG 160 Fan" };
    const erros = erro ? comResumo([{ campo: erro.campo, codigo: erro.codigo, mensagem: erro.mensagem }]) : [];
    const status: StatusDaLinha = erro ? "com_erro" : "pronta";
    return {
      numero,
      status,
      situacao: situacaoDe({ status, erros }),
      dados: erro ? erro.dados : tipo === "veiculos" ? { placa: `AAA${1000 + numero}`, ...veiculo } : { nome: `Cliente ${numero}`, cpf_cnpj: "***.218.330-**", celular: "85988771203" },
      erros,
      avisos: [],
      objeto: null,
      ...(tipo === "veiculos" ? { tipo_veiculo: "moto" as const, tipo_proprio: false } : {}),
    } satisfies LinhaDaImportacao;
  });
}

const aGravar = (l: LinhaDaImportacao) => l.status === "pronta" || l.status === "acima_do_limite";

/** IMP-08: como a API, o Veículo do modelo é o escolhido para ele; sem escolha, Moto. */
const tipoDoModelo = (e: Estado, k: string): TipoVeiculo => escolhido.get(`${e.imp.id}|${k}`) ?? "moto";

function tipos(e: Estado): ModeloDaImportacao[] | null {
  if (e.imp.tipo !== "veiculos") return null;
  const modelos = new Map<string, ModeloDaImportacao>();
  for (const l of e.linhas.filter((x) => aGravar(x) && !x.tipo_proprio)) {
    const k = chave(l.dados.marca, l.dados.modelo);
    const m = modelos.get(k) ?? { marca: l.dados.marca ?? "", modelo: l.dados.modelo ?? "", veiculos: 0, tipo_veiculo: tipoDoModelo(e, k) };
    m.veiculos += 1;
    modelos.set(k, m);
  }
  return [...modelos.values()];
}

function recontar(e: Estado) {
  e.linhas = e.linhas.map((l) => ({ ...l, situacao: situacaoDe(l) }));
  const n = (s: StatusDaLinha) => e.linhas.filter((l) => l.status === s).length;
  e.imp = { ...e.imp, contagens: contagensDe(e.linhas.length, n) };
  e.imp = { ...e.imp, tipos: tipos(e) };
  const a_importar = n("pronta") + n("acima_do_limite");
  e.imp = { ...e.imp, resumo: { ...e.imp.resumo, a_importar, novos: a_importar, com_erro: n("com_erro") } };
}

function contagensDe(linhas: number, n: (s: StatusDaLinha) => number): Importacao["contagens"] {
  return {
    linhas,
    prontas: n("pronta"),
    com_erro: n("com_erro"),
    ja_cadastrados: n("ja_cadastrado"),
    com_aviso: 0,
    para_ver: n("com_erro") + n("ja_cadastrado"),
    importadas: n("importada"),
    acima_do_limite: n("acima_do_limite"),
    ignoradas: n("ignorada"),
    desfeitas: n("desfeita"),
  };
}

function montar(tipo: TipoDeImportacao, arquivo: string, total: number): Estado {
  const imp: Importacao = {
    id: proximoId++,
    tipo,
    arquivo,
    status: "validada",
    origem: "tela",
    filial_padrao: tipo === "veiculos" ? { id: 1, nome: "Filial Centro" } : null,
    colunas: null,
    contagens: contagensDe(total, () => 0),
    ja_cadastrados: tipo === "clientes" ? "completar" : null,
    resumo: { a_importar: 0, novos: 0, ja_cadastrados: 0, cnh_vencida: 0, com_erro: 0, frota_antes: tipo === "veiculos" ? jaImportadosAntes : null, frota_depois: null, limite: tipo === "veiculos" ? limiteDeVeiculos : null, acima_do_limite: 0 },
    plano: tipo === "veiculos" ? { usado: jaImportadosAntes, limite: limiteDeVeiculos, cabem: limiteDeVeiculos === null ? null : limiteDeVeiculos - jaImportadosAntes } : null,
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
  const e = { imp, linhas: linhasDe(tipo, total) };
  recontar(e);
  return e;
}

export function reiniciarImportacaoFalso(opcoes: { veiculosEnviados?: boolean; limite?: number | null; duasFiliais?: boolean } = {}) {
  estados = [];
  proximoId = 12;
  limiteDeVeiculos = opcoes.limite === undefined ? 150 : opcoes.limite;
  jaImportadosAntes = 0;
  filiaisAtivas = opcoes.duasFiliais ? [{ id: 1, nome: "Filial Centro" }, { id: 2, nome: "Filial Messejana" }] : [{ id: 1, nome: "Filial Centro" }];
  escolhido.clear();
  if (opcoes.veiculosEnviados) estados.push(montar("veiculos", "frota-moto-rapida.xlsx", 86));
}
reiniciarImportacaoFalso();

const achar = (id: number) => {
  const e = estados.find((x) => x.imp.id === id);
  if (!e) throw new ErroApi(404, "nao_encontrado", "Importação não encontrada.");
  return e;
};

export const importacaoFalso = {
  async listar(): Promise<Importacao[]> {
    await pausa(40);
    return estados.map((e) => ({ ...e.imp }));
  },

  async obter(id: number): Promise<Importacao> {
    await pausa(40);
    return { ...achar(id).imp };
  },

  async enviar(corpo: NovaImportacao): Promise<Importacao> {
    await pausa(60);
    if (!/\.(xlsx|csv)$/i.test(corpo.arquivo.name)) throw new ErroApi(400, "validacao", "Envie um arquivo .xlsx ou .csv.", undefined, { arquivo: "Envie um arquivo .xlsx ou .csv." });
    if (estados.some((e) => e.imp.tipo === corpo.tipo && ["validando", "importando"].includes(e.imp.status))) throw new ErroApi(409, "importacao_em_andamento", "Já existe uma importação em andamento.");
    const filial = filiaisAtivas.length === 1 ? filiaisAtivas[0] : filiaisAtivas.find((f) => f.id === corpo.filial_id);
    if (corpo.tipo === "veiculos" && !filial) throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { filial_id: "Escolha a filial dos veículos." });
    const e = montar(corpo.tipo, corpo.arquivo.name, corpo.tipo === "veiculos" ? 86 : 10);
    if (filial && corpo.tipo === "veiculos") e.imp = { ...e.imp, filial_padrao: filial };
    estados = [e, ...estados];
    return { ...e.imp };
  },

  async linhas(id: number, status?: StatusDaLinha): Promise<LinhaDaImportacao[]> {
    await pausa(40);
    return achar(id)
      .linhas.filter((l) => !status || l.status === status)
      .map((l) => ({ ...l, dados: { ...l.dados }, erros: l.erros.map((x) => ({ ...x })) }));
  },

  async corrigir(id: number, numero: number, dados: Record<string, string>, veiculo?: { tipo_veiculo: TipoVeiculo | null }): Promise<LinhaDaImportacao> {
    await pausa(40);
    const e = achar(id);
    const l = e.linhas.find((x) => x.numero === numero);
    if (!l || !["com_erro", "pronta"].includes(l.status)) throw new ErroApi(409, "transicao_linha", "Esta linha não pode ser corrigida.");
    const novos = { ...l.dados, ...dados };
    const vazio = Object.values(dados).some((v) => v.trim() === "");
    const placaCurta = typeof dados.placa === "string" && dados.placa.replace(/\W/g, "").length !== 7;
    const erros = comResumo(vazio ? [{ campo: Object.keys(dados)[0]!, codigo: "validacao", mensagem: "Campo obrigatório em branco" }] : placaCurta ? [{ campo: "placa", codigo: "VEI-01", mensagem: "Placa incompleta" }] : []);
    const status: StatusDaLinha = erros.length ? "com_erro" : "pronta";
    let nova: LinhaDaImportacao = { ...l, dados: novos, erros, status, situacao: situacaoDe({ status, erros }) };
    if (e.imp.tipo === "veiculos") {
      const proprio = veiculo ? veiculo.tipo_veiculo !== null : (l.tipo_proprio ?? false);
      const tipo_veiculo = proprio ? (veiculo?.tipo_veiculo ?? l.tipo_veiculo ?? "moto") : tipoDoModelo(e, chave(novos.marca, novos.modelo));
      nova = { ...nova, tipo_veiculo, tipo_proprio: proprio };
    }
    e.linhas = e.linhas.map((x) => (x.numero === numero ? nova : x));
    recontar(e);
    return nova;
  },

  async ignorar(id: number, numero: number): Promise<LinhaDaImportacao> {
    await pausa(40);
    const e = achar(id);
    e.linhas = e.linhas.map((x) => (x.numero === numero ? { ...x, status: "ignorada" as const } : x));
    recontar(e);
    return { ...e.linhas.find((x) => x.numero === numero)! };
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
    return { ...e.imp };
  },

  async preparo(filial_id?: number): Promise<PreparoDaImportacao> {
    await pausa(20);
    const filial = filiaisAtivas.length === 1 ? filiaisAtivas[0]! : (filiaisAtivas.find((f) => f.id === filial_id) ?? null);
    return { filiais: filiaisAtivas, pede_filial: filiaisAtivas.length > 1, filial, pode_importar: filiaisAtivas.length > 0, motivo: filiaisAtivas.length > 0 ? null : "Cadastre a filial antes de importar veículos." };
  },

  async importar(id: number): Promise<Importacao> {
    await pausa(60);
    const e = achar(id);
    const prontas = e.linhas.filter((l) => l.status === "pronta");
    if (prontas.length === 0) throw new ErroApi(422, "nada_para_importar", "Não há linhas prontas para importar.");
    const cabem = limiteDeVeiculos === null || e.imp.tipo === "clientes" ? prontas.length : Math.max(limiteDeVeiculos - jaImportadosAntes, 0);
    const entram = new Set(prontas.slice(0, cabem).map((l) => l.numero));
    e.linhas = e.linhas.map((l) => (l.status !== "pronta" ? l : entram.has(l.numero) ? { ...l, status: "importada" as const, objeto: { tipo: e.imp.tipo === "veiculos" ? "veiculo" : "cliente", id: 500 + l.numero } } : { ...l, status: "acima_do_limite" as const }));
    jaImportadosAntes += entram.size;
    const fora = prontas.length - entram.size;
    recontar(e);
    e.imp = {
      ...e.imp,
      status: "concluida",
      concluida_em: "2026-10-07T13:05:00Z",
      aviso: fora > 0 ? { codigo: "IMP-03", mensagem: `Importamos ${entram.size} veículos, o limite do plano Essencial. ${fora} ficaram de fora: mude de plano para importar o resto.` } : null,
    };
    return { ...e.imp };
  },

  async cancelar(id: number): Promise<Importacao> {
    await pausa(40);
    const e = achar(id);
    if (e.imp.status !== "validada") throw new ErroApi(409, "transicao_importacao", "Só uma importação validada pode ser cancelada.");
    e.imp = { ...e.imp, status: "cancelada" };
    return { ...e.imp };
  },

  async modelo(tipo: TipoDeImportacao): Promise<Blob> {
    await pausa(40);
    return new Blob([`modelo ${tipo}`], { type: "text/csv" });
  },
};
