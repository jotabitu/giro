// DADOS FALSOS enquanto a T-011 (backend de contas) não existe.
// Único módulo a trocar: quando a API real chegar, reescreva `contas` e `relatorios` em ./index.ts
// com o cliente gerado do OpenAPI e apague este arquivo. Contrato: docs/api/contas.md.
//
// Contas de teste (senha de todas: senhaforte123):
//   mariana@motorapida.com.br    administradora, 2 etapas ativa  -> verificar_2fa (código 123456)
//   rodrigo@motorapida.com.br    gerente, sem 2 etapas           -> pronto
//   financeiro@motorapida.com.br financeiro sem autenticador     -> configurar_2fa (código 123456)
//   bruna@motorapida.com.br      vendedora, sem 2 etapas         -> pronto (início do vendedor)
//   joao@motorapida.com.br       vistoriador, sem 2 etapas       -> pronto (início do vistoriador)
//   novo@motorapida.com.br       administrador antes da 1ª locação, 2 etapas ativa -> verificar_2fa (início da implantação)
// Convites: "convite-rodrigo" (gerente), "convite-financeiro" (exige 2 etapas), "convite-vencido" (410).
// Redefinir senha: token "link-valido" funciona; qualquer outro responde 410.
import {
  ErroApi,
  type Aparelho,
  type Configurar2fa,
  type Convite,
  type Eu,
  type MarcaEmpresa,
  type MarcaSimulada,
  type Perfil,
  type Pode,
  type RespostaEntrar,
  type VarianteInicio,
} from "@/lib/api/tipos";
import { navegacaoFalsa } from "./falso-navegacao";
import { camposDePerfilFalsos } from "./falso-perfil";

const SENHA = "senhaforte123";
const CODIGO = "123456";
const FILIAL_CENTRO = { id: 1, nome: "Filial Centro", nome_curto: "Centro" };
const FILIAL_ALDEOTA = { id: 2, nome: "Filial Aldeota", nome_curto: "Filial Aldeota" };

const PODE: Record<Perfil, Pode> = {
  administrador: { painel: "todas_filiais", veiculos: "editar", movimentacoes: "gerir", clientes_cadastrar: true, locacoes_criar: true, locacoes_ver: true, vistorias_fazer: true, locacoes_cancelar: "sim", desconto_acima_limite: "sim", vendas_criar: true, caixa_receber: true, caixa_abrir_fechar: true, despesas_lancar: "todas", despesas_aprovar: true, despesas_exportar: true, financeiro_pagar: true, lancamento_avulso: true, os_abrir: true, administracao: true },
  gerente: { painel: "filial", veiculos: "editar", movimentacoes: "gerir", clientes_cadastrar: true, locacoes_criar: true, locacoes_ver: true, vistorias_fazer: true, locacoes_cancelar: "aprova", desconto_acima_limite: "aprova", vendas_criar: true, caixa_receber: true, caixa_abrir_fechar: true, despesas_lancar: "todas", despesas_aprovar: true, despesas_exportar: false, financeiro_pagar: false, lancamento_avulso: true, os_abrir: true, administracao: false },
  vendedor: { painel: "proprios", veiculos: "ver", movimentacoes: "levar", clientes_cadastrar: true, locacoes_criar: true, locacoes_ver: true, vistorias_fazer: true, locacoes_cancelar: "pede", desconto_acima_limite: "pede", vendas_criar: true, caixa_receber: true, caixa_abrir_fechar: true, despesas_lancar: "todas", despesas_aprovar: false, despesas_exportar: false, financeiro_pagar: false, lancamento_avulso: false, os_abrir: false, administracao: false },
  vistoriador: { painel: "nao", veiculos: "km_e_avarias", movimentacoes: "levar", clientes_cadastrar: false, locacoes_criar: false, locacoes_ver: false, vistorias_fazer: true, locacoes_cancelar: "nao", desconto_acima_limite: "nao", vendas_criar: false, caixa_receber: false, caixa_abrir_fechar: false, despesas_lancar: "manutencao", despesas_aprovar: false, despesas_exportar: false, financeiro_pagar: false, lancamento_avulso: false, os_abrir: true, administracao: false },
  financeiro: { painel: "todas_filiais", veiculos: "ver", movimentacoes: "nao", clientes_cadastrar: false, locacoes_criar: false, locacoes_ver: true, vistorias_fazer: false, locacoes_cancelar: "nao", desconto_acima_limite: "nao", vendas_criar: false, caixa_receber: true, caixa_abrir_fechar: true, despesas_lancar: "todas", despesas_aprovar: false, despesas_exportar: true, financeiro_pagar: true, lancamento_avulso: true, os_abrir: false, administracao: false },
};

type Conta = { id: number; nome: string; email: string; perfil: Perfil; filiais: Eu["filiais"]; autenticador: boolean; variante: VarianteInicio };

const CONTAS: Conta[] = [
  { id: 1, nome: "Mariana Costa", email: "mariana@motorapida.com.br", perfil: "administrador", filiais: [FILIAL_CENTRO, FILIAL_ALDEOTA], autenticador: true, variante: "geral" },
  { id: 2, nome: "Rodrigo Pinheiro", email: "rodrigo@motorapida.com.br", perfil: "gerente", filiais: [FILIAL_CENTRO], autenticador: false, variante: "gerente" },
  { id: 3, nome: "Paula Ribeiro", email: "financeiro@motorapida.com.br", perfil: "financeiro", filiais: [FILIAL_CENTRO, FILIAL_ALDEOTA], autenticador: false, variante: "financeiro" },
  { id: 4, nome: "Bruna Alves", email: "bruna@motorapida.com.br", perfil: "vendedor", filiais: [FILIAL_CENTRO], autenticador: false, variante: "vendedor" },
  { id: 5, nome: "João Silva", email: "joao@motorapida.com.br", perfil: "vistoriador", filiais: [FILIAL_CENTRO], autenticador: false, variante: "vistoriador" },
  { id: 6, nome: "Mariana Costa", email: "novo@motorapida.com.br", perfil: "administrador", filiais: [FILIAL_CENTRO], autenticador: true, variante: "implantacao" },
];

const SUPORTE_DO_EU: NonNullable<Eu["suporte"]> = {
  acesso_suporte_id: 31,
  nome: "Diego Santos",
  permissao: "ver",
  fim: "2026-10-07T15:30:00Z",
  motivo: "Chamado #1042",
  permissao_rotulo: "Só ver",
  fim_rotulo: "Expira às 15:30",
};

/** Modo suporte "só ver": como a API, a lista de locações vem desligada (docs/api/contas.md, T-458). */
const comoSuporte = (eu: Eu): Eu => ({ ...eu, pode: { ...eu.pode, locacoes_ver: false }, suporte: SUPORTE_DO_EU });

const exige2fa = (p: Perfil) => p === "administrador" || p === "financeiro";

function montarEu(c: Conta): Eu {
  return {
    id: c.id,
    nome: c.nome,
    email: c.email,
    celular: null,
    perfil: c.perfil,
    permissoes_extras: [],
    filiais: c.filiais,
    dois_fatores: { ativo: c.autenticador, obrigatorio: exige2fa(c.perfil), codigos_recuperacao_restantes: c.autenticador ? 8 : 0 },
    pode: PODE[c.perfil],
    navegacao: navegacaoFalsa(c.perfil, PODE[c.perfil], c.variante),
    ...camposDePerfilFalsos({ nome: c.nome, perfil: c.perfil, filiais: c.filiais, forma: FORMA_DE_TRATAMENTO[c.id] }),
    suporte: null,
    empresa: { nome_exibicao: "Moto Rápida", status: "em_teste", somente_leitura: false },
  };
}

/** O seed grava feminino para a Mariana, a Bruna e a financeira, e masculino para o Rodrigo e o João (CA-538-25). */
const FORMA_DE_TRATAMENTO: Record<number, "feminino" | "masculino"> = { 1: "feminino", 2: "masculino", 3: "feminino", 4: "feminino", 5: "masculino", 6: "feminino" };

/** O `eu` falso de uma conta de teste, para os testes de tela (CA-538). */
export function euFalsoDe(email: string): Eu {
  const c = CONTAS.find((x) => x.email === email);
  if (!c) throw new Error(`conta falsa ${email} não existe`);
  return montarEu(c);
}

/** Perfil de quem está logado (para os outros módulos falsos decidirem o que devolver, como a API faria). */
export function perfilAtualFalso(): Perfil | null {
  const id = access?.split(".")[1];
  return CONTAS.find((x) => String(x.id) === id)?.perfil ?? null;
}

export const pausa = (ms = 250) => new Promise((r) => setTimeout(r, ms));
const CHAVE_SESSAO = "giro_falso_sessao"; // faz o papel do cookie de refresh
let access: string | null = null;
let comSuporte = false;
let tentativas = 0;
const pre2fa = new Map<string, Conta>();

function guardar(c: Conta): RespostaEntrar {
  comSuporte = false;
  access = `falso.${c.id}.${Date.now()}`;
  try {
    sessionStorage.setItem(CHAVE_SESSAO, String(c.id));
  } catch {
    /* sem armazenamento */
  }
  return { etapa: "pronto", access, usuario: montarEu(c) };
}

function bloqueio(): ErroApi {
  return new ErroApi(429, "USR-06", "Acesso bloqueado por 15 minutos depois de 5 tentativas erradas", {
    tentar_de_novo_em: new Date(Date.now() + 15 * 60_000).toISOString(),
  });
}

/** Limite de `muitas_requisicoes` (docs/api/plataforma.md): 10 entradas por minuto por e-mail. */
const entradasPorEmail = new Map<string, number[]>();
function limitarEntradas(email: string) {
  const agora = Date.now();
  const recentes = (entradasPorEmail.get(email) ?? []).filter((t) => agora - t < 60_000);
  if (recentes.length >= 10) {
    const espera = Math.ceil((60_000 - (agora - recentes[0]!)) / 1000);
    throw new ErroApi(429, "muitas_requisicoes", "Muitas tentativas seguidas. Espere um pouco e tente de novo.", { tentar_de_novo_em_segundos: espera });
  }
  entradasPorEmail.set(email, [...recentes, agora]);
}

function problemaDaSenha(senha: string, email?: string): string | null {
  if (senha.length < 12) return "Use 12 caracteres ou mais";
  if (!/[A-Za-z]/.test(senha) || !/\d/.test(senha)) return "Use letras e números";
  if (email && senha.toLowerCase() === email.toLowerCase()) return "Use uma senha diferente do e-mail";
  return null;
}

const CODIGOS_RECUPERACAO = ["K7QD-92MX", "PW3R-84TN", "HZ5C-61LB", "V9ME-27YA", "D4XU-50GJ", "N8FS-73RK", "B2TQ-19WC", "Y6AH-38ZP"];

export const contasFalso = {
  async entrar(corpo: { email: string; senha: string; aparelho: Aparelho }): Promise<RespostaEntrar> {
    await pausa();
    limitarEntradas(corpo.email.trim().toLowerCase());
    const c = CONTAS.find((x) => x.email === corpo.email.trim().toLowerCase());
    if (!c || corpo.senha !== SENHA) {
      tentativas += 1;
      if (tentativas >= 5) throw bloqueio();
      throw new ErroApi(401, "credenciais_invalidas", "E-mail ou senha incorretos");
    }
    tentativas = 0;
    if (exige2fa(c.perfil) || c.autenticador) {
      const token = `pre2fa.${c.id}`;
      pre2fa.set(token, c);
      return { etapa: c.autenticador ? "verificar_2fa" : "configurar_2fa", token_pre_2fa: token };
    }
    return guardar(c);
  },

  async configurar2fa(tokenPre: string): Promise<Configurar2fa> {
    await pausa();
    const c = pre2fa.get(tokenPre);
    if (!c) throw new ErroApi(401, "nao_autenticado", "Sua sessão venceu. Entre de novo.");
    return {
      otpauth_uri: `otpauth://totp/Moto%20R%C3%A1pida:${c.email}?secret=JBSWY3DPEHPK3PXP&issuer=Moto%20R%C3%A1pida`,
      chave: "JBSW Y3DP EHPK 3PXP",
    };
  },

  async verificar2fa(tokenPre: string, corpo: { codigo?: string; codigo_recuperacao?: string }): Promise<RespostaEntrar> {
    await pausa();
    const c = pre2fa.get(tokenPre);
    if (!c) throw new ErroApi(401, "nao_autenticado", "Sua sessão venceu. Entre de novo.");
    const valido = corpo.codigo === CODIGO || (corpo.codigo_recuperacao !== undefined && CODIGOS_RECUPERACAO.includes(corpo.codigo_recuperacao));
    if (!valido) {
      tentativas += 1;
      if (tentativas >= 5) throw bloqueio();
      throw new ErroApi(401, "codigo_invalido", "Código incorreto. Confira o horário do celular e tente de novo.");
    }
    tentativas = 0;
    const primeira = !c.autenticador;
    c.autenticador = true;
    pre2fa.delete(tokenPre);
    const r = guardar(c);
    return primeira && r.etapa === "pronto" ? { ...r, codigos_recuperacao: CODIGOS_RECUPERACAO } : r;
  },

  async reconfirmar2fa(corpo: { codigo?: string; codigo_recuperacao?: string }): Promise<void> {
    await pausa();
    const valido = corpo.codigo === CODIGO || (corpo.codigo_recuperacao !== undefined && CODIGOS_RECUPERACAO.includes(corpo.codigo_recuperacao));
    if (!valido) {
      tentativas += 1;
      if (tentativas >= 5) throw bloqueio();
      throw new ErroApi(400, "validacao", "Confira os campos destacados", undefined, {
        [corpo.codigo_recuperacao !== undefined ? "codigo_recuperacao" : "codigo"]: "Código incorreto. Confira o horário do celular e tente de novo.",
      });
    }
    tentativas = 0;
  },

  async renovar(): Promise<{ access: string }> {
    await pausa(80);
    let id: string | null = null;
    try {
      id = sessionStorage.getItem(CHAVE_SESSAO);
    } catch {
      /* sem armazenamento */
    }
    const c = CONTAS.find((x) => String(x.id) === id);
    if (!c) throw new ErroApi(401, "nao_autenticado", "Entre para continuar");
    access = `falso.${c.id}.${Date.now()}`;
    return { access };
  },

  async eu(): Promise<Eu> {
    await pausa(80);
    const id = access?.split(".")[1];
    const c = CONTAS.find((x) => String(x.id) === id);
    if (!c) throw new ErroApi(401, "nao_autenticado", "Entre para continuar");
    return comSuporte ? comoSuporte(montarEu(c)) : montarEu(c);
  },

  /** Código do link de suporte (PLT-07, uso único): "codigo-valido" troca por "suporte-valido"; "codigo-usado" responde 410; o resto, 401. */
  async trocarCodigoDoSuporte(codigo: string): Promise<string> {
    await pausa(80);
    if (codigo === "codigo-valido") return "suporte-valido";
    if (codigo === "codigo-usado") throw new ErroApi(410, "link_usado", "Este link já foi usado. Abra um novo acesso de suporte.");
    throw new ErroApi(401, "PLT-07", "O acesso de suporte terminou");
  },

  /** Link de suporte (T-358): "suporte-valido" entra como a administradora; qualquer outro token responde 401 `PLT-07`. */
  async entrarComoSuporte(token: string): Promise<Eu> {
    await pausa(80);
    if (token !== "suporte-valido") throw new ErroApi(401, "PLT-07", "O acesso de suporte terminou");
    access = "falso.1.suporte";
    comSuporte = true;
    return comoSuporte(montarEu(CONTAS[0]!));
  },

  async sairDoSuporte(): Promise<void> {
    await pausa(80);
    access = null;
    comSuporte = false;
  },

  async sair(): Promise<void> {
    await pausa(80);
    access = null;
    comSuporte = false;
    try {
      sessionStorage.removeItem(CHAVE_SESSAO);
    } catch {
      /* sem armazenamento */
    }
  },

  /** `POST /api/convites/consultar/` com `{ token }` (T-072): o token vai no corpo, nunca na URL. */
  async consultarConvite(corpo: { token: string }): Promise<Convite> {
    const { token } = corpo;
    await pausa();
    if (token === "convite-vencido") throw new ErroApi(410, "convite_expirado", "Este convite venceu. Peça um novo ao administrador.");
    const base = { empresa: "Moto Rápida", convidado_por: "Mariana Costa", expira_em: "2026-10-14T23:59:59Z" };
    if (token === "convite-rodrigo") return { ...base, email: "rodrigo@motorapida.com.br", nome: "Rodrigo Pinheiro", perfil: "gerente", filiais: [FILIAL_CENTRO], exige_2fa: false };
    if (token === "convite-financeiro") return { ...base, email: "financeiro@motorapida.com.br", nome: "Paula Ribeiro", perfil: "financeiro", filiais: [FILIAL_CENTRO], exige_2fa: true };
    throw new ErroApi(404, "nao_encontrado", "Convite não encontrado");
  },

  /** `POST /api/convites/aceitar/` com `{ token, nome, senha, aparelho }` (T-072). */
  async aceitarConvite(corpo: { token: string; nome: string; senha: string; aparelho: Aparelho }): Promise<RespostaEntrar> {
    const convite = await this.consultarConvite({ token: corpo.token });
    const problema = problemaDaSenha(corpo.senha, convite.email);
    if (problema) throw new ErroApi(400, "validacao", "Confira os campos", undefined, { senha: problema });
    const c = CONTAS.find((x) => x.email === convite.email);
    if (!c) throw new ErroApi(404, "nao_encontrado", "Convite não encontrado");
    c.nome = corpo.nome;
    if (convite.exige_2fa) {
      const tokenPre = `pre2fa.${c.id}`;
      pre2fa.set(tokenPre, c);
      return { etapa: "configurar_2fa", token_pre_2fa: tokenPre };
    }
    return guardar(c);
  },

  /** Sempre 202, exista ou não o e-mail. */
  async esqueciSenha(email: string): Promise<void> {
    void email;
    await pausa();
  },

  async redefinirSenha(corpo: { token: string; senha_nova: string }): Promise<void> {
    await pausa();
    if (corpo.token !== "link-valido") throw new ErroApi(410, "link_expirado", "Este link venceu. Peça outro.");
    const problema = problemaDaSenha(corpo.senha_nova);
    if (problema) throw new ErroApi(400, "validacao", "Confira os campos", undefined, { senha_nova: problema });
  },
};

/** Marca da empresa como a API devolve em GET /api/marca/ (docs/api/empresas.md), sem logo. */
export const MARCA_FALSA: MarcaEmpresa = {
  nome_exibicao: "Moto Rápida",
  iniciais: "MR",
  logo: null,
  cor: "#C8F04A",
  cor_sobre: "#111114",
  cor_suave: "#EEF9CC",
  cor_suave_escuro: "#2B3510",
  personalizada: false,
  versao: "00000000",
};

/** As seis cores do Onboarding-Marca com as contas que a API devolve (docs/api/empresas.md, "Dados"). */
export const CORES_SIMULADAS: Record<string, Pick<MarcaSimulada, "cor_sobre" | "cor_suave" | "cor_suave_escuro">> = {
  "#C8F04A": { cor_sobre: "#111114", cor_suave: "#EEF9CC", cor_suave_escuro: "#2B3510" },
  "#FF7A45": { cor_sobre: "#111114", cor_suave: "#FFE7D6", cor_suave_escuro: "#47261A" },
  "#2F6FED": { cor_sobre: "#FFFFFF", cor_suave: "#DBF3FF", cor_suave_escuro: "#1E3050" },
  "#16B8A6": { cor_sobre: "#111114", cor_suave: "#D7FBF4", cor_suave_escuro: "#183732" },
  "#E11D48": { cor_sobre: "#FFFFFF", cor_suave: "#FFE0E1", cor_suave_escuro: "#4D2023" },
  "#7A5AF8": { cor_sobre: "#FFFFFF", cor_suave: "#EEECFF", cor_suave_escuro: "#2E2A51" },
};

function iniciaisDe(nome: string): string {
  const palavras = nome.split(/\s+/).filter((p) => p && !["de", "da", "do", "das", "dos", "e"].includes(p.toLowerCase()));
  const letras = palavras.length > 1 ? `${palavras[0]?.[0] ?? ""}${palavras[1]?.[0] ?? ""}` : (palavras[0] ?? "").slice(0, 2);
  return letras.toUpperCase();
}

function simulada(corpo: { cor?: string; nome_exibicao?: string }): MarcaSimulada {
  const nome = corpo.nome_exibicao === undefined ? MARCA_FALSA.nome_exibicao : corpo.nome_exibicao.trim() || "Moto Rápida";
  if (corpo.nome_exibicao !== undefined && corpo.nome_exibicao.trim().length > 80) {
    throw new ErroApi(400, "validacao", "Confira os campos", undefined, { nome_exibicao: "Use até 80 caracteres." });
  }
  const cor = corpo.cor === undefined || corpo.cor === "" ? MARCA_FALSA.cor : corpo.cor.toUpperCase();
  if (!/^#[0-9A-F]{6}$/.test(cor)) throw new ErroApi(400, "validacao", "Confira os campos", undefined, { cor: "Use uma cor no formato #RRGGBB." });
  const contas = CORES_SIMULADAS[cor] ?? { cor_sobre: "#111114", cor_suave: "#EEEEEE", cor_suave_escuro: "#222222" };
  return { nome_exibicao: nome, iniciais: iniciaisDe(nome), cor, ...contas };
}

export const marcaFalsa = {
  async obter(): Promise<MarcaEmpresa | null> {
    await pausa();
    return MARCA_FALSA;
  },

  async simular(corpo: { cor?: string; nome_exibicao?: string }): Promise<MarcaSimulada> {
    await pausa();
    return simulada(corpo);
  },

  async salvar(corpo: { cor?: string; nome_exibicao?: string; logo?: File; remover_logo?: boolean }): Promise<MarcaEmpresa> {
    await pausa();
    if (corpo.logo && corpo.remover_logo) throw new ErroApi(400, "validacao", "Confira os campos", undefined, { logo: "Escolha trocar ou remover o logo." });
    const s = simulada(corpo);
    return { ...MARCA_FALSA, ...s, personalizada: true, versao: "11111111" };
  },
};

/** Quem está logado, como a API veria (os agregados do painel dependem da pessoa). */
export function contaAtualFalsa(): { nome: string; variante: VarianteInicio; eu: Eu } | null {
  const id = access?.split(".")[1];
  const c = CONTAS.find((x) => String(x.id) === id);
  return c ? { nome: c.nome, variante: c.variante, eu: montarEu(c) } : null;
}
