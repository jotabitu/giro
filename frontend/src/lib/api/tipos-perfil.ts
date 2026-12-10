// Tipos de Meu perfil, avisos e sino (docs/api/perfil.md, T-538), a partir do cliente gerado do OpenAPI (Backend 1, 3 e 4).
// Só a troca de e-mail (Backend 2, ainda sem PR) e a cidade do aparelho (ADR 0048) seguem escritas à mão, até o OpenAPI trazê-las.
import type { components } from "./schema";

type S = components["schemas"];

export type FormaDeTratamento = "feminino" | "masculino" | "";
export type TemaDaPessoa = S["TemaEnum"];

/** O cartão do pé do menu e do topo de Mais (`USR-10`). A linha de baixo e o perfil já vêm na forma escolhida (`USR-11`). */
export type CartaoDoPerfil = S["CartaoDoPerfil"];

/** O que `GET /api/auth/eu/` ganha (docs/api/perfil.md): a API sempre manda estes campos; o OpenAPI só os marca como opcionais. */
export type CamposDoPerfil = {
  apelido: string;
  como_chamar: string;
  iniciais: string;
  foto_url: string | null;
  tema: TemaDaPessoa;
  forma_de_tratamento: FormaDeTratamento;
  senha_trocada_em: string | null;
  troca_email_pendente: S["TrocaEmailPendente"] | null;
  rotulo_perfil: string;
  rotulo_filiais: string;
  cartao: CartaoDoPerfil;
};

/** `PATCH /api/auth/eu/`: "Salvar alterações" (`USR-11`). E-mail, perfil e filiais ficam de fora. */
export type CorpoDosDadosPessoais = Required<S["PatchedEditarEu"]> & { forma_de_tratamento: FormaDeTratamento };

/** `GET /api/auth/sessoes/` com `sistema` e `cidade` (`USR-14`, ADR 0048; `""` quando não se sabe). A atual vem primeiro. */
export type AparelhoConectado = S["Sessao"];
export type ListaDeAparelhos = S["Sessoes"];
/** Crédito da base de IP, ao lado de `resultados`; `null` quando nenhuma sessão tem cidade. */
export type AtribuicaoDaCidade = S["AtribuicaoDaCidade"];

export type GrupoDeAviso = S["GrupoEnum"];
export type AvisoDoPerfil = S["PreferenciaAviso"];

export type AtividadeRecente = S["Atividade"];

/** `POST /api/auth/eu/email/` (202). */
export type TrocaDeEmailPedida = S["PedidoDeTroca"];

/** `POST /api/auth/2fa/configurar/` para trocar de aparelho: o aparelho novo ainda não confirmado. */
export type NovoAutenticador = S["Configurar"];

/** Sino (`AUT-22`). `link` é sempre um caminho interno (começa com `/`) ou vazio. */
export type NotificacaoDoSino = S["AvisoDoSino"];
export type ListaDeNotificacoes = S["Sino"];
