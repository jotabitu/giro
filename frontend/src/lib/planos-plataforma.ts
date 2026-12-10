// Planos e preços do painel (PLT-21, docs/api/plataforma.md, "Planos"). Só texto e conversão do formulário: valor, trava, frase do
// preço, número de empresas e anual vêm da API. A validação final é a dela, e o erro volta no campo certo.
import { mascaraDinheiro } from "@/design-system";
import type { CorpoDoPlano, DetalheDoPlano, PlanoDoPainel, RecursoDoPlano } from "@/lib/api";

/** Os três módulos que todo plano tem (`PLT-11`, `PLT-12`): ligados e travados no formulário. */
export const RECURSOS_FIXOS = ["locacoes_vistoria", "contas_receber", "contrato_digital"] as const;

/** "Nenhuma empresa", "1 empresa", "71 empresas". */
export const empresasDoPlano = (n: number): string => (n === 0 ? "Nenhuma empresa" : n === 1 ? "1 empresa" : `${n} empresas`);

/** "anual com 2 meses grátis", "anual com 1 mês grátis"; com 12 meses cobrados não há linha. */
export function anualComMesesGratis(mesesCobrados: number): string | null {
  const gratis = 12 - mesesCobrados;
  if (gratis <= 0) return null;
  return `anual com ${gratis} ${gratis === 1 ? "mês grátis" : "meses grátis"}`;
}

/** Dica do campo "Meses cobrados no anual": "O anual cobra 10 mensalidades: 2 meses grátis.". */
export function dicaDosMeses(texto: string): string {
  const n = Number(texto);
  if (!Number.isInteger(n) || n < 1 || n > 12) return "O anual cobra de 1 a 12 mensalidades.";
  const gratis = 12 - n;
  if (gratis === 0) return "O anual cobra 12 mensalidades.";
  return `O anual cobra ${n} ${n === 1 ? "mensalidade" : "mensalidades"}: ${gratis} ${gratis === 1 ? "mês grátis" : "meses grátis"}.`;
}

export const limiteEmTexto = (n: number | null): string => (n === null ? "Sem limite" : String(n));

/** O que o Dono edita, como texto de campo. `inclui` e `a_mais` têm um item por linha. */
export type FormularioDePlano = {
  nome: string;
  preco: string;
  meses: string;
  veiculos: string;
  filiais: string;
  usuarios: string;
  semLimiteDeVeiculos: boolean;
  semLimiteDeFiliais: boolean;
  semLimiteDeUsuarios: boolean;
  recursos: string[];
  descricao: string;
  inclui: string;
  aMais: string;
  aVenda: boolean;
  destaque: boolean;
};

const numero = (n: number | null): string => (n === null ? "" : String(n));

export function formularioDoPlano(p: PlanoDoPainel): FormularioDePlano {
  return {
    nome: p.nome,
    preco: mascaraDinheiro(String(p.preco_mensal_centavos), true),
    meses: String(p.meses_cobrados_no_anual),
    veiculos: numero(p.limite_veiculos),
    filiais: numero(p.limite_filiais),
    usuarios: numero(p.limite_usuarios),
    semLimiteDeVeiculos: p.limite_veiculos === null,
    semLimiteDeFiliais: p.limite_filiais === null,
    semLimiteDeUsuarios: p.limite_usuarios === null,
    recursos: [...p.recursos],
    descricao: p.descricao,
    inclui: p.inclui.join("\n"),
    aMais: p.a_mais.join("\n"),
    aVenda: p.a_venda,
    destaque: p.destaque,
  };
}

/** "Novo plano" em branco: só os três módulos fixos ligados, fora da venda e sem selo. */
export const formularioEmBranco = (): FormularioDePlano => ({
  nome: "",
  preco: "",
  meses: "10",
  veiculos: "",
  filiais: "",
  usuarios: "",
  semLimiteDeVeiculos: false,
  semLimiteDeFiliais: false,
  semLimiteDeUsuarios: false,
  recursos: [...RECURSOS_FIXOS],
  descricao: "",
  inclui: "",
  aMais: "",
  aVenda: false,
  destaque: false,
});

/** "Começar de" um plano (CA-525-35): tudo do plano, com "{nome} (cópia)", fora da venda e sem selo. A API não copia nada sozinha. */
export const formularioDaCopia = (p: PlanoDoPainel): FormularioDePlano => ({ ...formularioDoPlano(p), nome: `${p.nome} (cópia)`, aVenda: false, destaque: false });

const linhas = (texto: string): string[] =>
  texto
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter((l) => l !== "");

/** Dígitos do campo como inteiro; o que não é número vai como 0, que a API recusa no campo certo. */
const inteiro = (texto: string): number => (/^\d{1,9}$/.test(texto.trim()) ? Number(texto.trim()) : 0);
const limite = (texto: string, semLimite: boolean): number | null => (semLimite ? null : inteiro(texto));

/** O corpo do `POST`: o formulário inteiro em centavos e números. Nada é calculado. */
export function corpoDoFormulario(f: FormularioDePlano): CorpoDoPlano {
  return {
    nome: f.nome,
    preco_mensal_centavos: inteiro(f.preco.replace(/\D/g, "")),
    meses_cobrados_no_anual: inteiro(f.meses),
    limite_veiculos: limite(f.veiculos, f.semLimiteDeVeiculos),
    limite_filiais: limite(f.filiais, f.semLimiteDeFiliais),
    limite_usuarios: limite(f.usuarios, f.semLimiteDeUsuarios),
    recursos: [...f.recursos] as RecursoDoPlano[],
    descricao: f.descricao.trim(),
    inclui: linhas(f.inclui),
    a_mais: linhas(f.aMais),
    a_venda: f.aVenda,
    destaque: f.destaque,
  };
}

const mesmoConjunto = (a: string[], b: string[]) => a.length === b.length && [...a].sort().join("|") === [...b].sort().join("|");
const mesmaLista = (a: string[], b: string[]) => a.length === b.length && a.every((x, i) => x === b[i]);

/** O corpo do `PATCH`: só o que mudou em relação ao plano que a tela abriu (contrato: "os campos do POST que mudam"). */
export function corpoDoQueMudou(f: FormularioDePlano, original: DetalheDoPlano): Partial<CorpoDoPlano> {
  const novo = corpoDoFormulario(f);
  const mudou: Partial<CorpoDoPlano> = {};
  if (novo.nome !== original.nome) mudou.nome = novo.nome;
  if (novo.preco_mensal_centavos !== original.preco_mensal_centavos) mudou.preco_mensal_centavos = novo.preco_mensal_centavos;
  if (novo.meses_cobrados_no_anual !== original.meses_cobrados_no_anual) mudou.meses_cobrados_no_anual = novo.meses_cobrados_no_anual;
  if (novo.limite_veiculos !== original.limite_veiculos) mudou.limite_veiculos = novo.limite_veiculos;
  if (novo.limite_filiais !== original.limite_filiais) mudou.limite_filiais = novo.limite_filiais;
  if (novo.limite_usuarios !== original.limite_usuarios) mudou.limite_usuarios = novo.limite_usuarios;
  if (!mesmoConjunto(novo.recursos, original.recursos)) mudou.recursos = novo.recursos;
  if (novo.descricao !== original.descricao) mudou.descricao = novo.descricao;
  if (!mesmaLista(novo.inclui, original.inclui)) mudou.inclui = novo.inclui;
  if (!mesmaLista(novo.a_mais, original.a_mais)) mudou.a_mais = novo.a_mais;
  if (novo.a_venda !== original.a_venda) mudou.a_venda = novo.a_venda;
  if (novo.destaque !== original.destaque) mudou.destaque = novo.destaque;
  return mudou;
}

/** "30 veículos" vira o número e o rótulo no cartão: `{ valor: "30", rotulo: "veículos" }`; sem limite, `{ valor: "Sem limite" }` (CA-525-28). */
export function limiteDoCartao(n: number | null, um: string, varios: string): { valor: string; rotulo: string } {
  return { valor: n === null ? "Sem limite" : String(n), rotulo: n === 1 ? um : varios };
}

/** "Ver página de compra": a compra pública fica no domínio principal, e o painel no `admin.` dele (ADR 0046). */
export function enderecoDaCompra(host: string, protocolo: string): string {
  const [, ...resto] = host.split(".");
  return `${protocolo}//${resto.length > 0 ? resto.join(".") : host}/compra`;
}

/** "3 planos · 5 empresas": o resumo do celular. */
export function resumoDosPlanos(planos: PlanoDoPainel[]): string {
  const empresas = planos.reduce((total, p) => total + p.empresas_no_plano, 0);
  return `${planos.length} ${planos.length === 1 ? "plano" : "planos"} · ${empresas === 1 ? "1 empresa" : `${empresas} empresas`}`;
}
