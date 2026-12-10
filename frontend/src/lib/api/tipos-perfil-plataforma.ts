// Meu perfil e sino do painel (docs/api/plataforma.md, "Meu perfil e sino do painel", T-539, PLT-22, PLT-23). Vêm do OpenAPI: o `eu` do
// painel (`Eu`) já traz os campos do perfil; as formas dos outros recursos são as de tipos-perfil.ts.
import type { components } from "./schema";
import type { EuPlataforma } from "./tipos-plataforma";

type S = components["schemas"];

/** Os campos que o `eu` do painel ganhou para o Meu perfil. */
export type CamposDoPerfilDoPainel = Pick<
  EuPlataforma,
  "celular" | "iniciais" | "foto_url" | "tema" | "forma_de_tratamento" | "rotulo_funcao" | "rotulos_da_funcao" | "senha_trocada_em" | "troca_email_pendente" | "dois_fatores" | "cartao"
>;

export type EuDoPainel = EuPlataforma;

/** Os grupos do sino e de "Avisos para mim" do painel (PLT-23). */
export type GrupoDeAvisoDoPainel = S["GrupoAvisoEquipeEnum"];
