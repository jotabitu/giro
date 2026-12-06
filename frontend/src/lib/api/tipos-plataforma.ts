// Tipos do contrato docs/api/plataforma.md (T-525, leva 1). TEMPORÁRIO: saem quando o OpenAPI da leva 1 (navegação, contadores,
// reconfirmar) estiver gerado; hoje o `eu` da plataforma ainda não traz `navegacao` no schema.

export type FuncaoPlataforma = "dono" | "suporte" | "financeiro" | "sucesso";

/** `eu.pode` (PLT-09): o que a pessoa pode fazer. A tela só lê; nunca repete a tabela de funções. */
export type PodePlataforma = {
  ver_empresas: boolean;
  entrar_como_suporte: boolean;
  estender_teste_e_mudar_plano: boolean;
  cobranca_e_faturas: boolean;
  suspender_empresa: boolean;
  planos_e_precos: boolean;
  equipe_interna: boolean;
};

export type UsuarioPlataforma = {
  id: number;
  nome: string;
  email: string;
  funcao: FuncaoPlataforma;
  pode: PodePlataforma;
};

export type ItemMenuPlataforma = { chave: string; rotulo: string; contador: string | null };
export type GrupoMenuPlataforma = { grupo: string | null; itens: ItemMenuPlataforma[] };
export type NavegacaoPlataforma = { inicio: { rota: string }; menu: GrupoMenuPlataforma[] };

/** `GET auth/eu/`: o `usuario` do login mais o estado do autenticador e o menu pronto. */
export type EuPlataforma = UsuarioPlataforma & {
  dois_fatores_ativo: boolean;
  codigos_recuperacao_restantes: number;
  navegacao: NavegacaoPlataforma;
};

export type RespostaEntrarPlataforma =
  | { etapa: "pronto"; access: string; usuario: UsuarioPlataforma; codigos_recuperacao?: string[] }
  | { etapa: "configurar_2fa"; token_pre_2fa: string };

export type Configurar2faPlataforma = { otpauth_uri: string; chave: string | null };

export type ConvitePlataforma = {
  email: string;
  nome: string;
  funcao: FuncaoPlataforma;
  expira_em: string;
};

export type ContadoresPlataforma = { contadores: Record<string, number>; atualizado_em: string };

/** O código das 2 etapas: o do autenticador ou, para quem perdeu o acesso a ele, um de recuperação. */
export type CorpoDoCodigoPlataforma = { codigo: string } | { codigo_recuperacao: string };
