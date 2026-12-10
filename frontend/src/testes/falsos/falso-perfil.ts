// DADOS FALSOS de Meu perfil, avisos, atividade e sino (docs/api/perfil.md, T-538) no lugar da API nos testes e na stack falsa.
// Seed Moto Rápida em 07 out 2026 (docs/regras/dados-de-teste.md, "Meu perfil da Mariana em 07 out"). A flexão do perfil ("Administradora")
// e a linha do cartão são montadas aqui como a API faria; a tela só lê o que vem pronto.
import { ErroApi } from "@/lib/api/tipos";
import type { Eu, Perfil } from "@/lib/api/tipos";
import type {
  AparelhoConectado,
  ListaDeAparelhos,
  AtividadeRecente,
  AvisoDoPerfil,
  CamposDoPerfil,
  CorpoDosDadosPessoais,
  FormaDeTratamento,
  GrupoDeAviso,
  ListaDeNotificacoes,
  NotificacaoDoSino,
  TemaDaPessoa,
} from "@/lib/api/tipos-perfil";

const PERFIL_NEUTRO: Record<Perfil, string> = { administrador: "Administrador", gerente: "Gerente", vendedor: "Vendedor", vistoriador: "Vistoriador", financeiro: "Financeiro" };
const PERFIL_FEMININO: Record<Perfil, string> = { administrador: "Administradora", gerente: "Gerente", vendedor: "Vendedora", vistoriador: "Vistoriadora", financeiro: "Financeiro" };

export const iniciaisFalsas = (nome: string): string => {
  const p = nome.split(/\s+/).filter(Boolean);
  return ((p[0]?.[0] ?? "") + (p.length > 1 ? (p[p.length - 1]?.[0] ?? "") : "")).toUpperCase();
};

/** O que a API acrescenta ao `eu` (`USR-10`, `USR-11`): perfil na forma escolhida, filiais e cartão. */
export function camposDePerfilFalsos(c: { nome: string; perfil: Perfil; filiais: { nome: string; nome_curto: string }[]; forma?: FormaDeTratamento; apelido?: string }): CamposDoPerfil {
  const forma = c.forma ?? "";
  const rotuloPerfil = (forma === "feminino" ? PERFIL_FEMININO : PERFIL_NEUTRO)[c.perfil];
  const todas = c.perfil === "administrador" || c.perfil === "financeiro";
  const linha = c.perfil === "administrador" ? rotuloPerfil : c.perfil === "financeiro" ? `${rotuloPerfil} · todas as filiais` : c.filiais.length === 1 ? `${rotuloPerfil} · ${c.filiais[0]?.nome}` : `${rotuloPerfil} · ${c.filiais.length} filiais`;
  const iniciais = iniciaisFalsas(c.nome);
  return {
    apelido: c.apelido ?? "",
    como_chamar: c.apelido || (c.nome.split(/\s+/)[0] ?? ""),
    iniciais,
    foto_url: null,
    tema: "claro",
    forma_de_tratamento: forma,
    senha_trocada_em: "2026-08-07T14:20:00Z",
    troca_email_pendente: null,
    rotulo_perfil: rotuloPerfil,
    rotulo_filiais: todas ? `Todas (${c.filiais.length})` : c.filiais.map((f) => f.nome_curto).join(", "),
    cartao: { nome: c.nome, iniciais, foto_url: null, linha },
  };
}

export const aparelhosFalsos: AparelhoConectado[] = [
  { id: 41, tipo: "desktop", aparelho: "Chrome no Windows", sistema: "windows", cidade: "Fortaleza, CE", ip: "177.12.34.0/24", criada_em: "2026-10-07T12:12:00Z", ultimo_uso: "2026-10-07T12:12:00Z", atual: true },
  { id: 42, tipo: "celular", aparelho: "Safari no iPhone", sistema: "ios", cidade: "Fortaleza, CE", ip: "177.12.34.0/24", criada_em: "2026-10-06T00:14:00Z", ultimo_uso: "2026-10-07T00:14:00Z", atual: false },
];

/** O que a API manda ao lado de `resultados` quando há cidade (ADR 0048). */
export const atribuicaoFalsa = { texto: "IP Geolocation by DB-IP", url: "https://db-ip.com" };

export const avisosFalsos: AvisoDoPerfil[] = [
  { grupo: "parcela_atrasada", ligado: true },
  { grupo: "aprovacao_pedida", ligado: true },
  { grupo: "manutencao_chegando", ligado: true },
  { grupo: "documento_vencendo", ligado: true },
  { grupo: "resumo_do_dia", ligado: false },
];

export const atividadeFalsa: AtividadeRecente = {
  resultados: [
    { id: 50311, ocorrido_em: "2026-10-07T12:12:00Z", frase: "entrou pelo Chrome" },
    { id: 50190, ocorrido_em: "2026-10-06T18:02:00Z", frase: "convidou João Silva" },
  ],
  ver_tudo: true,
};

const aviso = (id: number, titulo: string, lida: boolean, link: string = "/financeiro/contas-a-receber"): NotificacaoDoSino => ({ id, tipo: "parcela_atrasada", titulo, link, urgente: false, criado_em: "2026-10-08T12:00:00Z", lida_em: lida ? "2026-10-08T13:00:00Z" : null });

export const notificacoesFalsas: ListaDeNotificacoes = {
  resultados: [aviso(3, "Parcela de Carlos Souza venceu em 07 out", false), aviso(2, "Parcela de Ana Lima venceu em 07 out", false), aviso(1, "CRLV da CDL-0B10 vence em 30 dias", true, "/veiculos")],
  nao_lidas: 2,
  proxima: null,
};

/** Doze avisos não lidos: o contador mostra "9+" (`AUT-22`). */
export const muitasNotificacoesFalsas: ListaDeNotificacoes = {
  resultados: Array.from({ length: 12 }, (_, i) => aviso(100 + i, `Parcela ${i + 1} venceu em 07 out`, false)),
  nao_lidas: 12,
  proxima: null,
};

let ultimaAcao: { acao: string; corpo?: unknown } | null = null;
/** A última ação de Meu perfil que a tela mandou (para o teste conferir o corpo). */
export const ultimaAcaoDePerfilFalsa = () => ultimaAcao;
const registrar = (acao: string, corpo?: unknown) => {
  ultimaAcao = { acao, corpo };
};

let aparelhos = aparelhosFalsos;
let avisos = avisosFalsos;
let notificacoes = notificacoesFalsas;

export const perfilFalso = {
  async salvarDados(corpo: CorpoDosDadosPessoais): Promise<Eu> {
    registrar("salvar-dados", corpo);
    throw new ErroApi(501, "nao_implementado", "A tela falsa não grava dados pessoais");
  },
  async mudarTema(tema: TemaDaPessoa): Promise<{ tema: TemaDaPessoa }> {
    registrar("tema", tema);
    return { tema };
  },
  async trocarFoto(arquivo: File): Promise<Eu> {
    registrar("foto", arquivo.name);
    throw new ErroApi(501, "nao_implementado", "A tela falsa não grava foto");
  },
  async removerFoto(): Promise<void> {
    registrar("remover-foto");
  },
  async pedirTrocaDeEmail(corpo: { email_novo: string; senha: string }) {
    registrar("pedir-troca-email", corpo);
    if (corpo.senha !== "senhaforte123") throw new ErroApi(400, "validacao", "Confira os campos.", undefined, { senha: "Senha incorreta." });
    if (corpo.email_novo === "rodrigo@motorapida.com.br") throw new ErroApi(409, "email_em_uso", "Este e-mail já é usado por outra pessoa desta empresa.");
    return {
      mensagem: `Enviamos um link para ${corpo.email_novo}. O e-mail só muda quando você confirmar.`,
      troca_email_pendente: { email_novo: corpo.email_novo, expira_em: "2026-10-07T13:12:00Z" },
    };
  },
  async cancelarTrocaDeEmail(): Promise<void> {
    registrar("cancelar-troca-email");
  },
  async confirmarEmail(token: string): Promise<{ mensagem: string }> {
    registrar("confirmar-email", token);
    if (token !== "link-valido") throw new ErroApi(410, "link_expirado", "Este link venceu. Peça a troca de novo em Meu perfil.");
    return { mensagem: "Pronto. Seu e-mail de acesso mudou." };
  },
  async trocarSenha(corpo: { senha_atual: string; senha_nova: string }): Promise<void> {
    registrar("trocar-senha", corpo);
    if (corpo.senha_atual !== "senhaforte123") throw new ErroApi(400, "validacao", "Confira os campos.", undefined, { senha_atual: "Senha atual incorreta." });
  },
  async configurarAutenticador() {
    registrar("configurar-autenticador");
    return { otpauth_uri: "otpauth://totp/Moto%20R%C3%A1pida:mariana@motorapida.com.br?secret=KRSXG5CTMVRXEZLU&issuer=Moto%20R%C3%A1pida", chave: "KRSX G5CT MVRX EZLU" };
  },
  async ativarAutenticador(codigo: string) {
    registrar("ativar-autenticador", codigo);
    if (codigo !== "123456") throw new ErroApi(401, "codigo_invalido", "Código incorreto. Confira o horário do celular e tente de novo.");
    return { codigos_recuperacao: ["K7QF-29XM", "A1B2-C3D4", "E5F6-G7H8", "J9K1-L2M3", "N4P5-Q6R7", "S8T9-U1V2", "W3X4-Y5Z6", "B7C8-D9E1"] };
  },
  async novosCodigosDeRecuperacao(senha: string) {
    registrar("novos-codigos", senha);
    return { codigos_recuperacao: ["Z1Z1-Z2Z2", "Z3Z3-Z4Z4", "Z5Z5-Z6Z6", "Z7Z7-Z8Z8", "Y1Y1-Y2Y2", "Y3Y3-Y4Y4", "Y5Y5-Y6Y6", "Y7Y7-Y8Y8"] };
  },
  async desligarDuasEtapas(senha: string): Promise<void> {
    registrar("desligar-2fa", senha);
  },

  async aparelhos(): Promise<ListaDeAparelhos> {
    return { resultados: aparelhos, atribuicao_cidade: aparelhos.some((a) => a.cidade) ? atribuicaoFalsa : null };
  },
  async desconectar(id: number): Promise<void> {
    registrar("desconectar", id);
    aparelhos = aparelhos.filter((a) => a.id !== id);
  },
  async sairDosOutros(): Promise<void> {
    registrar("sair-dos-outros");
    aparelhos = aparelhos.filter((a) => a.atual);
  },

  async avisos(): Promise<{ resultados: AvisoDoPerfil[] }> {
    return { resultados: avisos };
  },
  async mudarAviso(grupo: GrupoDeAviso, ligado: boolean): Promise<{ resultados: AvisoDoPerfil[] }> {
    registrar("aviso", { grupo, ligado });
    avisos = avisos.map((a) => (a.grupo === grupo ? { ...a, ligado } : a));
    return { resultados: avisos };
  },
  async atividade(): Promise<AtividadeRecente> {
    return atividadeFalsa;
  },

  async notificacoes(f: { nao_lidas?: boolean } = {}): Promise<ListaDeNotificacoes> {
    return f.nao_lidas ? { ...notificacoes, resultados: notificacoes.resultados.filter((n) => n.lida_em === null) } : notificacoes;
  },
  async lerNotificacao(id: number): Promise<void> {
    registrar("ler-notificacao", id);
    const n = notificacoes.resultados.find((x) => x.id === id);
    if (!n) throw new ErroApi(404, "nao_encontrado", "Aviso não encontrado");
    if (n.lida_em === null) notificacoes = { ...notificacoes, nao_lidas: notificacoes.nao_lidas - 1, resultados: notificacoes.resultados.map((x) => (x.id === id ? { ...x, lida_em: "2026-10-08T14:00:00Z" } : x)) };
  },
  async lerTodasAsNotificacoes(): Promise<void> {
    registrar("ler-todas");
    notificacoes = { ...notificacoes, nao_lidas: 0, resultados: notificacoes.resultados.map((x) => ({ ...x, lida_em: x.lida_em ?? "2026-10-08T14:00:00Z" })) };
  },
};
