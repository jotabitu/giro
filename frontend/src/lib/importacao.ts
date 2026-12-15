// Textos da importação por planilha. Contagens, estado, erros e avisos vêm da API (docs/api/importacao.md); a tela não conta linha.
import type { Importacao, ModeloDaImportacao, TipoDeImportacao, TipoVeiculo } from "@/lib/api";

export const TIPOS_DE_IMPORTACAO: { tipo: TipoDeImportacao; titulo: string; apoio: string; modelo: string }[] = [
  { tipo: "veiculos", titulo: "Veículos", apoio: "Placa, chassi, marca, modelo, ano, cor e km", modelo: "Baixar planilha modelo de veículos" },
  { tipo: "clientes", titulo: "Clientes", apoio: "Nome, CPF, CNH, telefone e endereço", modelo: "Baixar planilha modelo de clientes" },
];

export const TAMANHO_MAXIMO_DA_PLANILHA = 5 * 1024 * 1024;

/** A importação ainda está sendo conferida ou gravada: a tela atualiza sozinha. */
export const emAndamento = (i: Pick<Importacao, "status">): boolean => i.status === "validando" || i.status === "importando" || i.status === "desfazendo";

/** A mais recente do tipo que não foi cancelada. */
export function atualDoTipo(lista: Importacao[], tipo: TipoDeImportacao): Importacao | null {
  return [...lista].filter((i) => i.tipo === tipo && i.status !== "cancelada").sort((a, b) => b.id - a.id)[0] ?? null;
}

export const plural = (n: number, um: string, varios: string): string => `${n} ${n === 1 ? um : varios}`;

/** "Desfeita: 21 saíram e 3 cadastros voltaram ao que eram." (IMP-15): só o que aconteceu; `completados_desfeitos` são os cadastros que a importação tinha completado. */
export function fraseDaDesfeita(d: { sairam: number; completados_desfeitos: number; mensagem: string | null }): string {
  const partes: string[] = [];
  if (d.sairam > 0) partes.push(plural(d.sairam, "saiu", "saíram"));
  if (d.completados_desfeitos > 0) partes.push(d.completados_desfeitos === 1 ? "1 cadastro voltou ao que era" : `${d.completados_desfeitos} cadastros voltaram ao que eram`);
  const abertura = partes.length > 0 ? `Desfeita: ${partes.join(" e ")}.` : "Desfeita.";
  return d.mensagem ? `${abertura} ${d.mensagem}` : abertura;
}

/** "frota-moto-rapida.xlsx · 86 linhas". */
export const resumoDoArquivo = (i: Pick<Importacao, "arquivo" | "contagens">): string => `${i.arquivo} · ${plural(i.contagens.linhas, "linha", "linhas")}`;

/** Campos da linha que a pessoa pode corrigir: o campo do erro. */
export const rotuloDoCampo = (campo: string): string => campo.replace(/_/g, " ");

/** "Honda CG 160 Fan" (IMP-08). */
export const nomeDoModelo = (m: Pick<ModeloDaImportacao, "marca" | "modelo">): string => [m.marca, m.modelo].filter(Boolean).join(" ");

/** IMP-08 (T-522): o "Veículo" de cada modelo e de cada linha, Moto ou Carro. */
export const OPCOES_DE_VEICULO: { valor: TipoVeiculo; rotulo: string }[] = [
  { valor: "moto", rotulo: "Moto" },
  { valor: "carro", rotulo: "Carro" },
];

/** IMP-09: os modelos .csv ficam em public/modelos (copiados de docs/telas/html/exports). */
export const MODELO_PARA_BAIXAR: Record<TipoDeImportacao, { href: string; arquivo: string }> = {
  veiculos: { href: "/modelos/modelo-veiculos.csv", arquivo: "modelo-veiculos.csv" },
  clientes: { href: "/modelos/modelo-clientes.csv", arquivo: "modelo-clientes.csv" },
};

/** IMP-09: as colunas que a tela lista antes do envio. Depois do envio, o que vale é `colunas.opcoes` da API. */
export const COLUNAS_DO_MODELO: Record<TipoDeImportacao, { obrigatorias: string[]; opcionais: string[] }> = {
  veiculos: {
    obrigatorias: ["Placa", "Chassi", "Marca", "Modelo", "Ano de fabricação", "Ano do modelo", "Km atual", "Cor"],
    opcionais: ["Renavam", "Valor de compra", "Data da compra", "IMEI do rastreador"],
  },
  clientes: {
    obrigatorias: ["Nome", "CPF ou CNPJ", "Celular"],
    opcionais: ["E-mail", "Nascimento", "CNH: número, categoria e validade", "Endereço com CEP", "Observações"],
  },
};

export type FiltroDeLinhas = "todas" | "pronta" | "com_erro" | "ja_cadastrado";

/** "Todas · 24": o número vem de `contagens` da API. */
export function filtrosDaImportacao(i: Pick<Importacao, "tipo" | "contagens">): { valor: FiltroDeLinhas; rotulo: string }[] {
  const c = i.contagens;
  const base = [
    { valor: "todas" as const, rotulo: `Todas · ${c.linhas}` },
    { valor: "pronta" as const, rotulo: `Prontas · ${c.prontas}` },
    { valor: "com_erro" as const, rotulo: `Com erro · ${c.com_erro}` },
  ];
  return i.tipo === "clientes" ? [...base, { valor: "ja_cadastrado" as const, rotulo: `Já cadastrados · ${c.ja_cadastrados}` }] : base;
}

/** As colunas da tabela de conferência: título, campo(s) de `dados` e o campo que a correção edita. */
export const COLUNAS_DA_CONFERENCIA: Record<TipoDeImportacao, { titulo: string; campos: string[]; mono?: boolean; largura?: number }[]> = {
  veiculos: [
    { titulo: "Placa", campos: ["placa"], mono: true, largura: 100 },
    { titulo: "Modelo", campos: ["marca", "modelo"] },
    { titulo: "Chassi", campos: ["chassi"], largura: 168 },
    { titulo: "Ano", campos: ["ano_fabricacao", "ano_modelo"] },
  ],
  clientes: [
    { titulo: "Nome", campos: ["nome"], largura: 152 },
    { titulo: "CPF", campos: ["cpf_cnpj"], mono: true, largura: 144 },
    { titulo: "Celular", campos: ["celular"], largura: 128 },
    { titulo: "CNH", campos: ["cnh_categoria", "cnh_validade"] },
  ],
};

export function valorDaCelula(dados: Record<string, string>, campos: string[]): string {
  if (campos.length === 2 && campos[0] === "ano_fabricacao") return [dados.ano_fabricacao, dados.ano_modelo].filter(Boolean).join("/");
  if (campos[0] === "cnh_categoria") return [dados.cnh_categoria, dados.cnh_validade].filter(Boolean).join(" · ");
  return campos.map((c) => dados[c]).filter(Boolean).join(" ");
}



export const rotuloDoVeiculo =(t: TipoVeiculo): string => OPCOES_DE_VEICULO.find((o) => o.valor === t)?.rotulo ?? t;
