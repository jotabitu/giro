// DADOS FALSOS do painel da plataforma (docs/api/plataforma.md, T-525 leva 1), no lugar da API nos testes.
// Conta: dono@giro.example, senha senhaforte123, código 123456. "sem-autenticador@giro.example" cai na configuração das 2 etapas.
import { ErroApi } from "@/lib/api/tipos";
import type { Configurar2faPlataforma, ContadoresPlataforma, ConvitePlataforma, EuPlataforma, RespostaEntrarPlataforma, UsuarioPlataforma } from "@/lib/api/tipos-plataforma";

const SENHA = "senhaforte123";
const CODIGO = "123456";
const RECUPERACAO = "K7QF-29XM";

const PODE_DO_DONO: UsuarioPlataforma["pode"] = {
  ver_empresas: true,
  entrar_como_suporte: true,
  estender_teste_e_mudar_plano: true,
  cobranca_e_faturas: true,
  suspender_empresa: true,
  planos_e_precos: true,
  equipe_interna: true,
};

export const donoFalso: UsuarioPlataforma = { id: 1, nome: "Você", email: "dono@giro.example", funcao: "dono", pode: PODE_DO_DONO };

export const euFalso: EuPlataforma = {
  ...donoFalso,
  dois_fatores_ativo: true,
  codigos_recuperacao_restantes: 8,
  navegacao: {
    inicio: { rota: "/plataforma" },
    menu: [
      {
        grupo: null,
        itens: [
          { chave: "visao_geral", rotulo: "Visão geral", contador: null },
          { chave: "empresas", rotulo: "Empresas", contador: "empresas" },
        ],
      },
      { grupo: "Configurar", itens: [{ chave: "auditoria", rotulo: "Auditoria de acessos", contador: null }] },
    ],
  },
};

let access: string | null = null;

const codigoCerto = (c: { codigo?: string; codigo_recuperacao?: string }) => c.codigo === CODIGO || c.codigo_recuperacao === RECUPERACAO;

export const plataformaFalso = {
  async entrar(corpo: { email: string; senha: string; codigo?: string; codigo_recuperacao?: string }): Promise<RespostaEntrarPlataforma> {
    const email = corpo.email.trim().toLowerCase();
    if (email === "sem-autenticador@giro.example" && corpo.senha === SENHA) return { etapa: "configurar_2fa", token_pre_2fa: "pre2fa.novo" };
    if (email !== donoFalso.email || corpo.senha !== SENHA || !codigoCerto(corpo)) {
      throw new ErroApi(401, "credenciais_invalidas", "E-mail, senha ou código incorretos");
    }
    access = "falso.plataforma";
    return { etapa: "pronto", access, usuario: donoFalso };
  },

  async configurar2fa(): Promise<Configurar2faPlataforma> {
    return { otpauth_uri: "otpauth://totp/Giro:dono@giro.example?secret=JBSWY3DPEHPK3PXP&issuer=Giro", chave: "JBSWY3DPEHPK3PXP" };
  },

  async verificar2fa(_tokenPre: string, corpo: { codigo?: string; codigo_recuperacao?: string }): Promise<RespostaEntrarPlataforma> {
    if (!codigoCerto(corpo)) throw new ErroApi(401, "credenciais_invalidas", "E-mail, senha ou código incorretos");
    access = "falso.plataforma";
    return { etapa: "pronto", access, usuario: donoFalso, codigos_recuperacao: [RECUPERACAO, "PW3R-84TN"] };
  },

  async reconfirmar2fa(corpo: { codigo?: string; codigo_recuperacao?: string }): Promise<void> {
    if (!codigoCerto(corpo)) throw new ErroApi(401, "credenciais_invalidas", "E-mail, senha ou código incorretos");
  },

  async renovar(): Promise<{ access: string }> {
    if (!access) throw new ErroApi(401, "sessao_encerrada", "Sua sessão terminou. Entre de novo.");
    return { access };
  },

  async eu(): Promise<EuPlataforma> {
    return euFalso;
  },

  async sair(): Promise<void> {
    access = null;
  },

  async contadores(): Promise<ContadoresPlataforma> {
    return { contadores: { empresas: 148 }, atualizado_em: "2026-10-07T12:00:00Z" };
  },

  async consultarConvite(corpo: { token: string }): Promise<ConvitePlataforma> {
    if (corpo.token === "convite-vencido") throw new ErroApi(410, "convite_expirado", "Este convite venceu. Peça um novo.");
    if (corpo.token !== "convite-larissa") throw new ErroApi(404, "nao_encontrado", "Convite não encontrado");
    return { email: "larissa@girolocadoras.com.br", nome: "Larissa Melo", funcao: "suporte", expira_em: "2026-10-14T12:00:00Z" };
  },

  async aceitarConvite(): Promise<RespostaEntrarPlataforma> {
    return { etapa: "configurar_2fa", token_pre_2fa: "pre2fa.convite" };
  },
};
