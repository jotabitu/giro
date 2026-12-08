// Tipos de Meu perfil, avisos e sino (docs/api/perfil.md, T-538; ADR 0048). Escritos à mão a partir do contrato porque o OpenAPI dos
// PRs do Backend ainda não entrou na `develop`. Quando entrarem, `npm run api:gerar` e estes tipos passam a vir de `components["schemas"]`.

export type FormaDeTratamento = "feminino" | "masculino" | "";
export type TemaDaPessoa = "claro" | "escuro" | "sistema";

/** O cartão do pé do menu e do topo de Mais (`USR-10`). A linha de baixo e o perfil já vêm na forma escolhida (`USR-11`). */
export type CartaoDoPerfil = { nome: string; iniciais: string; foto_url: string | null; linha: string };

/** O que `GET /api/auth/eu/` ganha (docs/api/perfil.md, "GET /api/auth/eu/ (acréscimos)"). */
export type CamposDoPerfil = {
  apelido: string;
  como_chamar: string;
  iniciais: string;
  foto_url: string | null;
  tema: TemaDaPessoa;
  forma_de_tratamento: FormaDeTratamento;
  senha_trocada_em: string | null;
  troca_email_pendente: { email_novo: string; expira_em: string } | null;
  rotulo_perfil: string;
  rotulo_filiais: string;
  cartao: CartaoDoPerfil;
};

/** `PATCH /api/auth/eu/`: "Salvar alterações" (`USR-11`). E-mail, perfil e filiais ficam de fora. */
export type CorpoDosDadosPessoais = { nome: string; apelido: string; celular: string; forma_de_tratamento: FormaDeTratamento };

/** `GET /api/auth/sessoes/` com `cidade` e `sistema` (ADR 0048, `USR-14`). A atual vem primeiro. */
export type AparelhoConectado = {
  id: number;
  tipo: "desktop" | "celular";
  aparelho: string;
  sistema?: "ios" | "android" | "windows" | "macos" | "linux" | "outro";
  cidade?: string;
  ip: string | null;
  criada_em: string;
  ultimo_uso: string;
  atual: boolean;
};

export type GrupoDeAviso = "parcela_atrasada" | "aprovacao_pedida" | "manutencao_chegando" | "documento_vencendo" | "resumo_do_dia";
export type AvisoDoPerfil = { grupo: GrupoDeAviso; ligado: boolean };

export type AtividadeRecente = { resultados: { id: number; ocorrido_em: string; frase: string }[]; ver_tudo: boolean };

/** `POST /api/auth/eu/email/` (202). */
export type TrocaDeEmailPedida = { mensagem: string; troca_email_pendente: { email_novo: string; expira_em: string } };

/** `POST /api/auth/2fa/configurar/` para trocar de aparelho: o aparelho novo ainda não confirmado. */
export type NovoAutenticador = { otpauth_uri: string; chave: string };

/** Sino (`AUT-22`). `link` é sempre um caminho interno (começa com `/`). */
export type NotificacaoDoSino = { id: number; tipo: string; titulo: string; link: string | null; urgente: boolean; criado_em: string; lida_em: string | null };
export type ListaDeNotificacoes = { resultados: NotificacaoDoSino[]; nao_lidas: number; proxima: string | null };
