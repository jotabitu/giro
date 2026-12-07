// DADOS FALSOS do painel da plataforma (docs/api/plataforma.md, T-525 leva 1), no lugar da API nos testes.
// Conta: dono@giro.example, senha senhaforte123, código 123456. "sem-autenticador@giro.example" cai na configuração das 2 etapas.
import { ErroApi } from "@/lib/api/tipos";
import type {
  AcessoDeSuporteAberto,
  Configurar2faPlataforma,
  ContadoresPlataforma,
  ConvitePlataforma,
  DetalheDaEmpresa,
  EmpresaDaLista,
  EuPlataforma,
  FiltroDeEmpresas,
  ListaDeEmpresas,
  ListaDeEventosDaPlataforma,
  PedidoDeAcessoDeSuporte,
  PlanoDaPlataforma,
  RespostaEntrarPlataforma,
  UsuarioPlataforma,
  VisaoGeralPlataforma,
} from "@/lib/api/tipos-plataforma";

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
  criar_empresa: true,
};

export const donoFalso: UsuarioPlataforma = { id: 1, nome: "Você", email: "dono@giro.example", funcao: "dono", pode: PODE_DO_DONO };

export const euFalso: EuPlataforma = {
  ...donoFalso,
  dois_fatores_ativo: true,
  codigos_recuperacao_restantes: 8,
  navegacao: {
    inicio: { rota: "/" },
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

/** Visão geral no caso da PLT-10 (docs/regras/dados-de-teste.md, "Indicadores da plataforma em 07 out"): R$ 290,00, 2 pagantes, 3 em teste, funil 3-1-1-1-1. */
export const visaoGeralFalsa: VisaoGeralPlataforma = {
  mes: "2026-10-01",
  atualizado_em: "2026-10-07T12:00:00Z",
  receita_recorrente: { valor_centavos: 29000, empresas_pagantes: 2 },
  em_teste: { empresas: 3, com_primeira_locacao: 1 },
  inadimplentes: { empresas: 1, suspendem_em_3_dias: 0 },
  cancelamentos: { no_mes: 0, taxa_percentual: "0.00" },
  funil: {
    empresas: 3,
    etapas: [
      { etapa: "conta", rotulo: "Conta", empresas: 3 },
      { etapa: "marca", rotulo: "Marca", empresas: 1 },
      { etapa: "filial", rotulo: "Filial", empresas: 1 },
      { etapa: "dados", rotulo: "Dados", empresas: 1 },
      { etapa: "primeira_locacao", rotulo: "1ª locação", empresas: 1 },
    ],
  },
  precisam_de_voce: [
    { codigo: "implantacao_parada", rotulo: "Implantações paradas", detalhe: "Há 3 dias ou mais no mesmo passo", empresas: 2 },
    { codigo: "fatura_atrasada", rotulo: "Assinaturas atrasadas", detalhe: null, empresas: 1 },
    { codigo: "perto_do_limite", rotulo: "Perto do limite do plano", detalhe: "Boas chances de upgrade", empresas: 1 },
  ],
};

const empresa = (e: Partial<EmpresaDaLista> & Pick<EmpresaDaLista, "id" | "nome_exibicao" | "subdominio">): EmpresaDaLista => ({
  cnpj: null,
  cidade: "Fortaleza",
  uf: "CE",
  apagada: false,
  ja_foi_cliente: false,
  plano: null,
  status: "em_teste",
  uso: null,
  situacao: { codigo: "em_teste", rotulo: "Teste · dia 1", tom: "info" },
  ultimo_acesso_em: null,
  ...e,
});

export const empresasFalsas: EmpresaDaLista[] = [
  empresa({ id: 12, nome_exibicao: "Moto Rápida", subdominio: "motorapida", cnpj: "12345678000195", plano: { id: 2, nome: "Profissional" }, uso: { veiculos: 86, limite_veiculos: 150, filiais: 1, usuarios: 5 }, ultimo_acesso_em: "2026-10-07T12:12:00Z" }),
  empresa({ id: 13, nome_exibicao: "Roda Vida Locações", subdominio: "rodavida", plano: { id: 2, nome: "Profissional" }, status: "inadimplente", situacao: { codigo: "fatura_atrasada", rotulo: "Fatura 12 dias atrasada", tom: "perigo" } }),
  empresa({ id: 14, nome_exibicao: "Vento Sul Veículos", subdominio: "ventosul", situacao: { codigo: "implantacao_parada", rotulo: "Parada no passo 2", tom: "alerta" } }),
  empresa({ id: 15, nome_exibicao: "Estrada Fácil Aluguel", subdominio: "estradafacil", situacao: { codigo: "implantacao_parada", rotulo: "Parada no passo 2", tom: "alerta" } }),
  empresa({ id: 16, nome_exibicao: "Pedalada Motos", subdominio: "pedalada", plano: { id: 1, nome: "Essencial" }, status: "ativa", situacao: { codigo: "perto_do_limite", rotulo: "Perto do limite", tom: "alerta" } }),
];

export const apagadaFalsa: EmpresaDaLista = empresa({ id: 99, nome_exibicao: null, subdominio: "extinta", cnpj: "98765432000110", apagada: true, status: "cancelada", situacao: { codigo: "cancelada", rotulo: "Dados apagados", tom: "neutro" } });

export const listaDeEmpresasFalsa: ListaDeEmpresas = {
  contagens: { todas: 5, pagantes: 2, em_teste: 3, ativa: 1, com_problema: 4, saindo: 0 },
  resultados: empresasFalsas,
  proximo: null,
  anterior: null,
};

// O contrato manda `observacao` no passo ("4 convites"); o OpenAPI ainda não a descreve.
const passoDaEquipe = { passo: "equipe", rotulo: "Equipe", concluido_em: "2026-10-07", observacao: "4 convites" };

export const detalheFalso: DetalheDaEmpresa = {
  id: 12,
  razao_social: "Moto Rápida Locações Ltda",
  nome_exibicao: "Moto Rápida",
  cnpj: "12345678000195",
  subdominio: "motorapida",
  endereco_acesso: "motorapida.girolocadoras.com.br",
  cidade: "Fortaleza",
  uf: "CE",
  responsavel: { nome: "Mariana Costa", email: "mariana@motorapida.com.br", telefone: "85998124410" },
  cliente_desde: "2026-10-07",
  apagada: false,
  ja_foi_cliente: null,
  plano: { id: 2, nome: "Profissional" },
  ciclo: "mensal",
  preco_contratado_centavos: 16000,
  status: "em_teste",
  situacao: { codigo: "em_teste", rotulo: "Teste · dia 1", tom: "info" },
  teste: { inicio: "2026-10-07", fim: "2026-10-21", dias_restantes: 14 },
  uso: { veiculos: { usado: 86, limite: 150, aviso: false }, filiais: { usado: 1, limite: 3, aviso: false }, usuarios: { usado: 5, limite: 10, aviso: false } },
  implantacao: {
    etapa_funil: "dados",
    concluidos: 5,
    total: 9,
    passos: [
      { passo: "conta", rotulo: "Conta e acesso", concluido_em: "2026-10-07" },
      { passo: "contrato", rotulo: "Contrato", concluido_em: null },
      passoDaEquipe,
    ],
  },
  locacoes_total: 0,
  suporte_bloqueado: false,
  faturas_recentes: [{ id: 1, codigo: "FAT-0001", vencimento: "2026-10-22", valor_centavos: 16000, status: "aberta", observacao: "1ª cobrança após o teste" }],
  acoes: { entrar_como_suporte: true, estender_teste: false, mudar_plano: false, suspender: false, reativar: false },
  suspensao: null,
  reativar_recusa: null,
};

export const auditoriaFalsa: ListaDeEventosDaPlataforma = {
  indicadores: { acessos_suporte_30d: 14, acessos_suporte_com_edicao_30d: 3, logins_bloqueados_hoje: 1, ultimo_login_bloqueado_em: "2026-10-07T11:02:00Z", mudancas_de_preco_7d: 1, ultima_mudanca_de_preco_em: "2026-10-06T21:10:00Z" },
  resultados: [
    {
      id: 1,
      ocorrido_em: "2026-10-07T16:40:00Z",
      ator: { tipo: "usuario", id: 1, nome: "Diego Santos", iniciais: "DS" },
      suporte: null,
      categoria: "suporte",
      acao: "suporte.entrar",
      resumo: "Entrou como suporte",
      detalhe: "só ver · 30 min",
      objeto: null,
      regra: "PLT-07",
      tom: "alerta",
      empresa: { id: 12, nome_exibicao: "Moto Rápida", cnpj: "12345678000195", apagada: false },
    },
    {
      id: 2,
      ocorrido_em: "2026-10-07T11:02:00Z",
      ator: { tipo: "sistema", id: null, nome: "Desconhecido", iniciais: "—" },
      suporte: null,
      categoria: "seguranca",
      acao: "usuario.bloqueado",
      resumo: "Login bloqueado",
      detalhe: "3 tentativas com código errado",
      objeto: null,
      regra: "PLT-08",
      tom: "perigo",
      empresa: null,
    },
  ],
  proximo: null,
  anterior: null,
};

let access: string | null = null;
let ultimoPedidoDeSuporte: { id: number; corpo: PedidoDeAcessoDeSuporte } | null = null;
/** O último pedido de "Entrar como suporte" que a tela mandou (para o teste conferir o corpo). */
export const ultimoPedidoDeSuporteFalso = () => ultimoPedidoDeSuporte;

const codigoCerto = (c: { codigo?: string; codigo_recuperacao?: string }) => c.codigo === CODIGO || c.codigo_recuperacao === RECUPERACAO;

export const plataformaFalso = {
  async entrar(corpo: { email: string; senha: string; codigo?: string; codigo_recuperacao?: string }): Promise<RespostaEntrarPlataforma> {
    const email = corpo.email.trim().toLowerCase();
    if (email === "sem-autenticador@giro.example" && corpo.senha === SENHA) return { etapa: "configurar_2fa", token_pre_2fa: "pre2fa.novo" };
    if (email !== donoFalso.email || corpo.senha !== SENHA || !codigoCerto(corpo)) {
      throw new ErroApi(401, "credenciais_invalidas", "E-mail, senha ou código incorretos");
    }
    access = "falso.plataforma";
    return { access, usuario: donoFalso };
  },

  async configurar2fa(): Promise<Configurar2faPlataforma> {
    return { otpauth_uri: "otpauth://totp/Giro:dono@giro.example?secret=JBSWY3DPEHPK3PXP&issuer=Giro", chave: "JBSWY3DPEHPK3PXP" };
  },

  async verificar2fa(_tokenPre: string, corpo: { codigo?: string; codigo_recuperacao?: string }): Promise<RespostaEntrarPlataforma> {
    if (!codigoCerto(corpo)) throw new ErroApi(401, "credenciais_invalidas", "E-mail, senha ou código incorretos");
    access = "falso.plataforma";
    return { access, usuario: donoFalso, codigos_recuperacao: [RECUPERACAO, "PW3R-84TN"] };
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

  async visaoGeral(): Promise<VisaoGeralPlataforma> {
    return visaoGeralFalsa;
  },

  async empresas(f: FiltroDeEmpresas = {}): Promise<ListaDeEmpresas> {
    const busca = f.busca?.toLowerCase();
    const resultados = empresasFalsas.filter((e) => !busca || e.nome_exibicao?.toLowerCase().includes(busca) || e.subdominio.includes(busca));
    return { ...listaDeEmpresasFalsa, resultados };
  },

  async planos(): Promise<PlanoDaPlataforma[]> {
    return [];
  },

  async empresa(id: number): Promise<DetalheDaEmpresa> {
    if (id !== detalheFalso.id) throw new ErroApi(404, "nao_encontrado", "Empresa não encontrada");
    return detalheFalso;
  },

  async abrirAcessoDeSuporte(id: number, corpo: PedidoDeAcessoDeSuporte): Promise<AcessoDeSuporteAberto> {
    ultimoPedidoDeSuporte = { id, corpo };
    return { acesso_suporte_id: 31, fim: "2026-10-07T17:10:00Z", url_entrada: "https://motorapida.girolocadoras.com.br/suporte/entrar#codigo-de-uso-unico" };
  },

  async auditoria(): Promise<ListaDeEventosDaPlataforma> {
    return auditoriaFalsa;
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
