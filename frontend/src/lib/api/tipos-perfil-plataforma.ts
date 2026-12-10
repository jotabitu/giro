// Meu perfil e sino do painel (docs/api/plataforma.md, "Meu perfil e sino do painel", T-539, PLT-22, PLT-23). As formas são as de tipos-perfil.ts.
// O `eu` do painel ganha os campos abaixo; quando o OpenAPI do Backend (PR 886) chegar, troque por `S["Eu"]` com `npm run api:gerar`.
import type { EuPlataforma } from "./tipos-plataforma";
import type { CartaoDoPerfil, FormaDeTratamento, TemaDaPessoa } from "./tipos-perfil";

export type CamposDoPerfilDoPainel = {
  celular: string | null;
  iniciais: string;
  foto_url: string | null;
  tema: TemaDaPessoa;
  forma_de_tratamento: FormaDeTratamento;
  /** A função na forma escolhida ("Dona" no feminino do Dono). Texto do pé do menu, do cabeçalho e do campo Função. */
  rotulo_funcao: string;
  /** As duas formas escritas para a função, para as opções de "Como devemos escrever". */
  rotulos_da_funcao: { feminino: string; masculino: string };
  senha_trocada_em: string | null;
  troca_email_pendente: { email_novo: string; expira_em: string } | null;
  dois_fatores: { ativo: boolean; obrigatorio: true; obrigatorio_por: "plataforma"; codigos_recuperacao_restantes: number };
  cartao: CartaoDoPerfil;
};

export type EuDoPainel = EuPlataforma & CamposDoPerfilDoPainel;

/** Os grupos de "Avisos para mim" do painel (PLT-23). */
export type GrupoDeAvisoDoPainel = "empresa_nova" | "teste_acabando" | "fatura_atrasada" | "cartao_recusado" | "empresa_suspensa" | "cancelamento_marcado" | "suporte_bloqueado";

