// DADOS FALSOS do painel da plataforma (docs/api/plataforma.md, T-525 leva 1), no lugar da API nos testes.
// Conta: dono@giro.example, senha senhaforte123, código 123456. "sem-autenticador@giro.example" cai na configuração das 2 etapas.
import { ErroApi } from "@/lib/api/tipos";
import type {
  AcessoDeSuporteAberto,
  AndamentoDoPedidoDoPainel,
  CancelamentosDoMes,
  CobrancaDaFaturaDaPlataforma,
  CobrancaEnviada,
  DetalheDaFatura,
  FaturaDaLista,
  ListaDeFaturasDaPlataforma,
  LoteCobrado,
  PreviaDoLote,
  EnderecoDaNovaEmpresa,
  OpcoesDeEstenderTeste,
  OpcoesDeMudarPlano,
  OpcoesDeSuspender,
  PedidoDeCriarEmpresa,
  PedidoDeEmpresaCriado,
  PedidoDeEstenderTeste,
  PedidoDeMudarPlano,
  PedidoDeReativar,
  PedidoDeSimulacao,
  PedidoDeSuspender,
  RespostaDeMudarPlano,
  SimulacaoDaMudanca,
  SituacaoDoCnpjDoPainel,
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
import type { CamposDoPerfilDoPainel } from "@/lib/api/tipos-perfil-plataforma";
import type { DetalheDoPlano, ListaDePlanosDoPainel, PedidoDeCriarPlano, PedidoDeEditarPlano, PlanoDoPainel, PlanoSalvo } from "@/lib/api/tipos-planos-plataforma";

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
  demandas: true,
  configurar_github: true,
};

export const donoFalso: UsuarioPlataforma = { id: 1, nome: "Você", email: "dono@giro.example", funcao: "dono", pode: PODE_DO_DONO };

export const euFalso: EuPlataforma & CamposDoPerfilDoPainel = {
  ...donoFalso,
  // Meu perfil do painel (PLT-22, T-539)
  celular: null,
  iniciais: "V",
  foto_url: null,
  tema: "sistema",
  forma_de_tratamento: "",
  rotulo_funcao: "Dono",
  rotulos_da_funcao: { feminino: "Dona", masculino: "Dono" },
  senha_trocada_em: null,
  troca_email_pendente: null,
  dois_fatores: { ativo: true, obrigatorio: true, obrigatorio_por: "plataforma", codigos_recuperacao_restantes: 8 },
  cartao: { nome: "Você", iniciais: "V", foto_url: null, linha: "Dono" },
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

/** O detalhe da leva 2: o Dono vê todas as ações de uma empresa em teste (a `reativar` só vem na suspensa e na cancelada). */
export const detalheComAcoesFalso: DetalheDaEmpresa = {
  ...detalheFalso,
  acoes: { entrar_como_suporte: true, estender_teste: true, mudar_plano: true, suspender: true, reativar: false },
  suspensao: null,
};
export const detalheSuspensoFalso: DetalheDaEmpresa = {
  ...detalheFalso,
  status: "suspensa",
  situacao: { codigo: "suspensa", rotulo: "Suspensa", tom: "perigo" },
  acoes: { entrar_como_suporte: true, estender_teste: false, mudar_plano: false, suspender: false, reativar: true },
  suspensao: { motivo: "uso_indevido", rotulo: "Uso indevido", desde: "2026-10-28T12:00:00Z" },
};

export const opcoesDeEstenderTesteFalsas: OpcoesDeEstenderTeste = {
  teste_fim: "2026-10-21",
  opcoes: [
    { dias: 3, novo_fim: "2026-10-24", primeira_fatura: { vencimento: "2026-10-25", valor_centavos: 16000 } },
    { dias: 7, novo_fim: "2026-10-28", primeira_fatura: { vencimento: "2026-10-29", valor_centavos: 16000 } },
    { dias: 14, novo_fim: "2026-11-04", primeira_fatura: { vencimento: "2026-11-05", valor_centavos: 16000 } },
  ],
  motivos: [
    { codigo: "implantacao_parada", rotulo: "Implantação parada" },
    { codigo: "esperando_dados", rotulo: "Esperando dados do sistema antigo" },
    { codigo: "pedido_comercial", rotulo: "Pedido comercial" },
    { codigo: "problema_no_giro", rotulo: "Problema no Giro" },
  ],
};

export const opcoesDeSuspenderFalsas: OpcoesDeSuspender = {
  motivos: [{ codigo: "uso_indevido", rotulo: "Uso indevido" }],
  confirmacao: { nome: "Moto Rápida" },
};

export const opcoesDeMudarPlanoFalsas: OpcoesDeMudarPlano = {
  empresa: { id: 12, nome_exibicao: "Moto Rápida", status: "em_teste" },
  atual: { plano: { id: 2, nome: "Profissional" }, ciclo: "mensal", preco_contratado_centavos: 16000 },
  resumo: "Moto Rápida · hoje no Profissional, em teste",
  ciclo_agendado: null,
  planos: [
    { id: 1, nome: "Essencial", atual: false, meses_cobrados_no_anual: 10, preco_centavos: { mensal: 13000, anual: 130000 }, limites: { veiculos: 30, filiais: 1, usuarios: 3 }, cabe: false, nao_cabe: "Não cabe: 86 veículos para um limite de 30" },
    { id: 2, nome: "Profissional", atual: true, meses_cobrados_no_anual: 10, preco_centavos: { mensal: 16000, anual: 160000 }, limites: { veiculos: 150, filiais: 3, usuarios: 10 }, cabe: true, nao_cabe: null },
  ],
  aviso: "A empresa está em teste: o plano muda agora, sem cobrança. A 1ª fatura já vem com o valor novo.",
};

export const simulacaoDeCicloFalsa: SimulacaoDaMudanca = {
  tipo: "ciclo",
  vale_em: "2026-11-22",
  preco_novo_centavos: 160000,
  diferenca_centavos: 0,
  fatura_diferenca: null,
  proxima_fatura: { vencimento: "2026-11-22", valor_centavos: 160000, descricao: "Plano Profissional anual · nov 2026 a nov 2027" },
  mensagem: "O plano Profissional anual vale a partir de 22 nov.",
};

// Cobrança das assinaturas em 07 out (docs/regras/dados-de-teste.md): 4 faturas, 1 atrasada (a FAT-0003 da Roda Vida).
const empresaDaFatura = (id: number, nome: string) => ({ id, nome_exibicao: nome, cnpj: "12345678000195", apagada: false });
const faturaDaLista = (p: Partial<FaturaDaLista> & Pick<FaturaDaLista, "id" | "codigo" | "empresa" | "vencimento" | "situacao">): FaturaDaLista => ({
  plano: { id: 2, nome: "Profissional" },
  tipo: "mensalidade",
  descricao: "Plano Profissional",
  valor_centavos: 16000,
  status: "aberta",
  forma: null,
  forma_rotulo: null,
  cartao_recusado: false,
  pago_em: null,
  acoes: { cobrar: true, recibo: false },
  ...p,
});

export const faturaAtrasadaFalsa = faturaDaLista({
  id: 3,
  codigo: "FAT-0003",
  empresa: empresaDaFatura(13, "Roda Vida Locações"),
  vencimento: "2026-10-01",
  status: "atrasada",
  situacao: { rotulo: "6 dias atrasada", detalhe: null, tom: "alerta" },
});
export const faturaPagaFalsa = faturaDaLista({
  id: 2,
  codigo: "FAT-0002",
  empresa: empresaDaFatura(14, "Pedalada Motos"),
  plano: { id: 1, nome: "Essencial" },
  vencimento: "2026-09-17",
  valor_centavos: 13000,
  status: "paga",
  forma: "boleto",
  forma_rotulo: "Boleto",
  pago_em: "2026-09-17T15:00:00Z",
  situacao: { rotulo: "Paga", detalhe: "Paga em 17 set", tom: "sucesso" },
  acoes: { cobrar: false, recibo: true },
});

export const faturasFalsas: ListaDeFaturasDaPlataforma = {
  mes: "2026-10-01",
  resumo: { recebido_centavos: 0, faturas_pagas: 0, faturas_do_mes: 4, em_aberto: 3, atrasadas: 1, suspendem_em_3_dias: 0, cartao_recusado: 0, nova_tentativa_amanha: 0 },
  contagens: { todas: 4, atrasadas: 1, abertas: 3, pagas: 0 },
  resultados: [
    faturaAtrasadaFalsa,
    faturaDaLista({ id: 4, codigo: "FAT-0001", empresa: empresaDaFatura(15, "Estrada Fácil Aluguel"), vencimento: "2026-10-15", situacao: { rotulo: "Vence em 8 dias", detalhe: null, tom: "info" } }),
    faturaDaLista({ id: 5, codigo: "FAT-0001", empresa: empresaDaFatura(16, "Vento Sul Veículos"), plano: { id: 1, nome: "Essencial" }, vencimento: "2026-10-17", valor_centavos: 13000, situacao: { rotulo: "Vence em 10 dias", detalhe: null, tom: "info" } }),
    faturaDaLista({ id: 1, codigo: "FAT-0001", empresa: empresaDaFatura(12, "Moto Rápida"), vencimento: "2026-10-22", situacao: { rotulo: "Vence em 15 dias", detalhe: null, tom: "info" } }),
  ],
  proximo: null,
  anterior: null,
};
export const faturasSemAtrasadasFalsas: ListaDeFaturasDaPlataforma = {
  ...faturasFalsas,
  resumo: { ...faturasFalsas.resumo, atrasadas: 0, em_aberto: 3, faturas_do_mes: 3 },
  contagens: { todas: 3, atrasadas: 0, abertas: 3, pagas: 0 },
  resultados: faturasFalsas.resultados.slice(1),
};

export const detalheDaFaturaPagaFalso: DetalheDaFatura = {
  id: 2,
  codigo: "FAT-0002",
  empresa: empresaDaFatura(14, "Pedalada Motos"),
  plano: { id: 1, nome: "Essencial" },
  descricao: "Plano Essencial · 17 set a 16 out",
  vencimento: "2026-09-17",
  valor_centavos: 13000,
  status: "paga",
  situacao: { rotulo: "Paga", detalhe: "Paga em 17 set", tom: "sucesso" },
  pagamento: { forma: "boleto", forma_rotulo: "Boleto", pago_em: "2026-09-17T15:00:00Z", recibo_url: "https://exemplo.test/recibo-FAT-0002.pdf" },
  nota: { situacao: "processando", rotulo: "Processando", numero: "", url: "" },
  historico: [
    { em: "2026-09-12T12:00:00Z", rotulo: "Fatura criada" },
    { em: "2026-09-17T15:00:00Z", rotulo: "Paga pelo boleto" },
  ],
  acoes: { cobrar: false, recibo: true },
};
export const detalheDaFaturaAtrasadaFalso: DetalheDaFatura = {
  id: 3,
  codigo: "FAT-0003",
  empresa: empresaDaFatura(13, "Roda Vida Locações"),
  plano: { id: 2, nome: "Profissional" },
  descricao: "Plano Profissional · 01 out a 31 out",
  vencimento: "2026-10-01",
  valor_centavos: 16000,
  status: "atrasada",
  situacao: { rotulo: "6 dias atrasada", detalhe: null, tom: "alerta" },
  pagamento: null,
  nota: null,
  historico: [{ em: "2026-09-26T12:00:00Z", rotulo: "Fatura criada" }],
  acoes: { cobrar: true, recibo: false },
};

export const cobrancaDaFaturaFalsa: CobrancaDaFaturaDaPlataforma = {
  id: 3,
  codigo: "FAT-0003",
  empresa: { id: 13, nome_exibicao: "Roda Vida Locações" },
  plano: { nome: "Profissional" },
  valor_centavos: 16000,
  vencimento: "2026-10-01",
  dias_atraso: 6,
  suspensao_automatica_em: "2026-10-16",
  canais: [
    { canal: "email", destinatarios: ["admin@rodavida.example"] },
    { canal: "whatsapp", destino: null, vai: false, motivo: "Sem o aceite de mensagens pelo WhatsApp." },
  ],
  mensagem: "A fatura FAT-0003 da empresa Roda Vida Locações, de R$ 160,00, venceu em 01 out e ainda não foi paga. Para pagar: https://pagar.exemplo.test/f/0003.",
  ja_enviado: [],
};
export const cobrancaEnviadaFalsa: CobrancaEnviada = {
  enviado_em: "2026-10-07T15:00:00Z",
  canais: ["email"],
  ja_enviado: [{ em: "2026-10-07T15:00:00Z", rotulo: "Cobrança enviada por Você · e-mail" }],
};
export const loteFalso: PreviaDoLote = {
  faturas: [{ id: 3, codigo: "FAT-0003", empresa: { id: 13, nome_exibicao: "Roda Vida Locações" }, dias_atraso: 6, valor_centavos: 16000 }],
  total_centavos: 16000,
};
export const loteVazioFalso: PreviaDoLote = { faturas: [], total_centavos: 0 };

export const cancelamentosVaziosFalsos: CancelamentosDoMes = {
  mes: "2026-10-01",
  taxa: { taxa_percentual: "0.00", cancelamentos: 0, empresas_pagantes: 2 },
  receita_que_sai: { valor_centavos: 0, empresas: 0 },
  saindo: [],
  por_que_cancelam: {
    cancelamentos: 0,
    motivos: [
      { codigo: "preco_alto", rotulo: "Preço alto para o meu tamanho", empresas: 0, percentual: null },
      { codigo: "faltou_funcao", rotulo: "Faltou alguma função", empresas: 0, percentual: null },
      { codigo: "outro_sistema", rotulo: "Vou usar outro sistema", empresas: 0, percentual: null },
      { codigo: "fechar_ou_pausar", rotulo: "Vou fechar ou pausar a locadora", empresas: 0, percentual: null },
      { codigo: "outro", rotulo: "Outro motivo", empresas: 0, percentual: null },
    ],
  },
  quando_saem: {
    cancelamentos: 0,
    faixas: [
      { faixa: "ate_3_meses", rotulo: "Até 3 meses", empresas: 0, percentual: null },
      { faixa: "3_a_12_meses", rotulo: "3 a 12 meses", empresas: 0, percentual: null },
      { faixa: "mais_de_12_meses", rotulo: "Mais de 12 meses", empresas: 0, percentual: null },
    ],
  },
};
/** Casos (a) e (b) de dados-de-teste: a Pedalada cancelou e outra saiu; a Pedalada continua em "Saindo". */
export const cancelamentosComCasosFalsos: CancelamentosDoMes = {
  ...cancelamentosVaziosFalsos,
  taxa: { taxa_percentual: "50.00", cancelamentos: 1, empresas_pagantes: 2 },
  receita_que_sai: { valor_centavos: 13000, empresas: 1 },
  saindo: [
    {
      empresa: { id: 14, nome_exibicao: "Pedalada Motos" },
      plano: { id: 1, nome: "Essencial" },
      meses_de_casa: 1,
      cancela_em: "2026-10-17",
      rotulo: "Cancela em 17 out",
      valor_mensal_centavos: 13000,
      motivo: { codigo: "faltou_funcao", rotulo: "Faltou alguma função" },
    },
    {
      empresa: { id: 12, nome_exibicao: "Moto Rápida" },
      plano: { id: 2, nome: "Profissional" },
      meses_de_casa: 0,
      cancela_em: "2026-10-22",
      rotulo: "Cancela em 22 out",
      valor_mensal_centavos: null,
      motivo: null,
    },
  ],
  por_que_cancelam: {
    cancelamentos: 1,
    motivos: cancelamentosVaziosFalsos.por_que_cancelam.motivos.map((m) => (m.codigo === "preco_alto" ? { ...m, empresas: 1, percentual: "100.00" } : m)),
  },
  quando_saem: {
    cancelamentos: 1,
    faixas: cancelamentosVaziosFalsos.quando_saem.faixas.map((f) => (f.faixa === "ate_3_meses" ? { ...f, empresas: 1, percentual: "100.00" } : f)),
  },
};

// Planos e preços em 07 out (docs/regras/dados-de-teste.md, "Planos e preços em 07 out"; CA-525-28): Essencial com a Pedalada e a Vento Sul,
// Profissional com a Roda Vida, a Moto Rápida e a Estrada Fácil, Completo fora da venda e sem empresa. Os textos são os do catálogo da fase 1 (PLT-11).
const RECURSOS_DO_ESSENCIAL = ["locacoes_vistoria", "contas_receber", "contrato_digital"];
const RECURSOS_DO_PROFISSIONAL = [...RECURSOS_DO_ESSENCIAL, "manutencao_despesas", "recebimento_parceiro"];

export const rotulosDeRecursosFalsos: Record<string, string> = {
  locacoes_vistoria: "Locação e vistoria",
  contas_receber: "Contas a receber",
  contrato_digital: "Contrato digital",
  vendas_comissoes: "Vendas e comissões",
  manutencao_despesas: "Manutenção e despesas",
  conciliacao: "Conciliação",
  relatorios: "Relatórios",
  recebimento_parceiro: "Pix e boleto automáticos",
  cobranca_whatsapp: "Cobrança pelo WhatsApp",
  vitrine: "Vitrine de vendas",
  suporte_prioritario: "Suporte prioritário",
};

export const essencialFalso: PlanoDoPainel = {
  id: 1,
  nome: "Essencial",
  ativo: true,
  a_venda: true,
  destaque: false,
  ordem: 1,
  preco_mensal_centavos: 13000,
  meses_cobrados_no_anual: 10,
  preco_anual_centavos: 130000,
  limite_veiculos: 30,
  limite_filiais: 1,
  limite_usuarios: 3,
  recursos: RECURSOS_DO_ESSENCIAL,
  descricao: "Para quem está começando a frota.",
  inclui: ["Locação, vistoria e contas a receber", "Contrato digital, assinado pelo cliente no celular", "Sua marca e seu endereço de acesso"],
  a_mais: [],
  empresas_no_plano: 2,
  atualizado_em: "2026-10-07T12:00:00Z",
};

export const profissionalFalso: PlanoDoPainel = {
  id: 2,
  nome: "Profissional",
  ativo: true,
  a_venda: true,
  destaque: true,
  ordem: 2,
  preco_mensal_centavos: 16000,
  meses_cobrados_no_anual: 10,
  preco_anual_centavos: 160000,
  limite_veiculos: 150,
  limite_filiais: 3,
  limite_usuarios: 10,
  recursos: RECURSOS_DO_PROFISSIONAL,
  descricao: "Para locadoras com equipe e mais de uma loja.",
  inclui: ["Tudo do Essencial, mais despesas", "Pix e boleto automáticos"],
  a_mais: ["Despesas", "Pix e boleto automáticos", "Até 150 veículos, 3 filiais e 10 usuários"],
  empresas_no_plano: 3,
  atualizado_em: "2026-10-07T12:00:00Z",
};

export const completoFalso: PlanoDoPainel = {
  id: 3,
  nome: "Completo",
  ativo: true,
  a_venda: false,
  destaque: false,
  ordem: 3,
  preco_mensal_centavos: 89900,
  meses_cobrados_no_anual: 10,
  preco_anual_centavos: 899000,
  limite_veiculos: null,
  limite_filiais: null,
  limite_usuarios: null,
  recursos: [...RECURSOS_DO_PROFISSIONAL, "suporte_prioritario", "vitrine"],
  descricao: "Para redes e operações maiores.",
  inclui: ["Tudo do Profissional", "Veículos, filiais e usuários sem limite", "Implantação acompanhada por chamada", "Suporte prioritário"],
  a_mais: ["Veículos, filiais e usuários sem limite", "Implantação acompanhada por chamada", "Suporte prioritário"],
  empresas_no_plano: 0,
  atualizado_em: "2026-10-07T12:00:00Z",
};

export const planosFalsos: ListaDePlanosDoPainel = {
  resultados: [essencialFalso, profissionalFalso, completoFalso],
  rotulos_recursos: rotulosDeRecursosFalsos,
  proximo: null,
  anterior: null,
};

const PRECO_COM_EMPRESAS = "Preço novo vale só para novas assinaturas. As {N} empresas que já assinam continuam com o preço que contrataram.";

/** `GET planos/{id}/`: as travas e a frase do preço, como a API monta (com 0 empresas, tudo livre e sem frase). */
export const detalheDoPlanoFalso = (p: PlanoDoPainel): DetalheDoPlano => ({
  ...p,
  travas:
    p.empresas_no_plano > 0
      ? {
          empresas: p.empresas_no_plano,
          mensagem: `Este plano tem ${p.empresas_no_plano} ${p.empresas_no_plano === 1 ? "empresa" : "empresas"}. Para baixar limite ou tirar módulo, crie um plano novo e mude as empresas para ele.`,
          nome: true,
        }
      : { empresas: 0, mensagem: null, nome: false },
  mensagem_do_preco: p.empresas_no_plano > 0 ? PRECO_COM_EMPRESAS.replace("{N}", String(p.empresas_no_plano)) : null,
});

let ultimaGravacaoDePlano: { acao: "criar" | "editar"; id?: number; corpo: PedidoDeCriarPlano | PedidoDeEditarPlano } | null = null;
/** O último `POST` ou `PATCH` de plano que a tela mandou (para o teste conferir o corpo). */
export const ultimaGravacaoDePlanoFalsa = () => ultimaGravacaoDePlano;

let ultimaCobranca: number | null = null;
export const ultimaCobrancaFalsa = () => ultimaCobranca;
let ultimaAcao: { acao: string; id?: number; corpo: unknown } | null = null;
/** A última ação de empresa que a tela mandou (para o teste conferir o corpo). */
export const ultimaAcaoDeEmpresaFalsa = () => ultimaAcao;
export const registrarAcaoFalsa = (acao: string, corpo: unknown, id?: number) => {
  ultimaAcao = { acao, id, corpo };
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

  async listaDePlanos(): Promise<ListaDePlanosDoPainel> {
    return planosFalsos;
  },
  async plano(id: number): Promise<DetalheDoPlano> {
    const p = planosFalsos.resultados.find((x) => x.id === id);
    if (!p) throw new ErroApi(404, "nao_encontrado", "Plano não encontrado");
    return detalheDoPlanoFalso(p);
  },
  async criarPlano(corpo: PedidoDeCriarPlano): Promise<PlanoSalvo> {
    ultimaGravacaoDePlano = { acao: "criar", corpo };
    const campos: Partial<PedidoDeCriarPlano> = { ...corpo };
    delete campos.duplicado_de;
    return { mensagem: `Plano ${corpo.nome} criado.`, plano: detalheDoPlanoFalso({ ...completoFalso, ...campos, id: 4, ordem: 4, preco_anual_centavos: corpo.preco_mensal_centavos * corpo.meses_cobrados_no_anual, empresas_no_plano: 0 }) };
  },
  async editarPlano(id: number, corpo: PedidoDeEditarPlano): Promise<PlanoSalvo> {
    ultimaGravacaoDePlano = { acao: "editar", id, corpo };
    const atual = planosFalsos.resultados.find((x) => x.id === id);
    if (!atual) throw new ErroApi(404, "nao_encontrado", "Plano não encontrado");
    if (corpo.atualizado_em !== atual.atualizado_em) throw new ErroApi(409, "plano_mudou", "Este plano mudou depois que você abriu. Abra de novo para ver como ficou.");
    const campos: Partial<PedidoDeEditarPlano> = { ...corpo };
    delete campos.atualizado_em;
    return { mensagem: `Plano ${campos.nome ?? atual.nome} salvo.`, plano: detalheDoPlanoFalso({ ...atual, ...campos }) };
  },

  async empresa(id: number): Promise<DetalheDaEmpresa> {
    if (id !== detalheFalso.id) throw new ErroApi(404, "nao_encontrado", "Empresa não encontrada");
    return detalheFalso;
  },

  async abrirAcessoDeSuporte(id: number, corpo: PedidoDeAcessoDeSuporte): Promise<AcessoDeSuporteAberto> {
    ultimoPedidoDeSuporte = { id, corpo };
    return { acesso_suporte_id: 31, fim: "2026-10-07T17:10:00Z", url_entrada: "https://motorapida.girolocadoras.com.br/suporte/entrar#codigo-de-uso-unico" };
  },

  async opcoesDeEstenderTeste(): Promise<OpcoesDeEstenderTeste> {
    return opcoesDeEstenderTesteFalsas;
  },
  async estenderTeste(id: number, corpo: PedidoDeEstenderTeste): Promise<DetalheDaEmpresa> {
    registrarAcaoFalsa("estender-teste", corpo, id);
    return detalheComAcoesFalso;
  },
  async opcoesDeSuspender(): Promise<OpcoesDeSuspender> {
    return opcoesDeSuspenderFalsas;
  },
  async suspender(id: number, corpo: PedidoDeSuspender): Promise<DetalheDaEmpresa> {
    registrarAcaoFalsa("suspender", corpo, id);
    if (corpo.nome_confirmacao.trim() !== "Moto Rápida") throw new ErroApi(422, "nome_nao_confere", "O nome digitado não confere com o nome da empresa.");
    return detalheSuspensoFalso;
  },
  async reativar(id: number, corpo: PedidoDeReativar): Promise<DetalheDaEmpresa> {
    registrarAcaoFalsa("reativar", corpo, id);
    return detalheComAcoesFalso;
  },
  async opcoesDeMudarPlano(): Promise<OpcoesDeMudarPlano> {
    return opcoesDeMudarPlanoFalsas;
  },
  async simularMudancaDePlano(_id: number, corpo: PedidoDeSimulacao): Promise<SimulacaoDaMudanca> {
    if (corpo.ciclo === "anual") return simulacaoDeCicloFalsa;
    throw new ErroApi(422, "mesmo_plano", "Este já é o seu plano.");
  },
  async mudarPlano(id: number, corpo: PedidoDeMudarPlano): Promise<RespostaDeMudarPlano> {
    registrarAcaoFalsa("mudar-plano", corpo, id);
    return { mensagem: "Ciclo anual agendado a partir de 22 nov.", empresa: detalheComAcoesFalso };
  },

  async checarCnpjDaNovaEmpresa(cnpj: string): Promise<SituacaoDoCnpjDoPainel> {
    if (cnpj === "12345678000195") return { pode_comprar: false, codigo: "cnpj_em_uso", mensagem: "Este CNPJ já tem uma assinatura no Giro. Para voltar, fale com a equipe Giro." } as SituacaoDoCnpjDoPainel;
    if (cnpj === "98765432000110") return { pode_comprar: true, teste_gratis: false, aviso: "Este CNPJ já usou o teste grátis. A 1ª fatura vence hoje.", primeira_fatura: "2026-10-07" } as SituacaoDoCnpjDoPainel;
    return { pode_comprar: true, teste_gratis: true, aviso: null, dados: { razao_social: "Motos Litoral Ltda", nome_fantasia: "Motos Litoral", cidade: "Natal", uf: "RN", ativo: true } } as SituacaoDoCnpjDoPainel;
  },
  async checarEnderecoDaNovaEmpresa(corpo: { subdominio: string } | { nome: string }): Promise<EnderecoDaNovaEmpresa> {
    const pedido = "subdominio" in corpo ? corpo.subdominio : corpo.nome.toLowerCase().replace(/[^a-z0-9]/g, "");
    if (pedido === "motorapida") return { subdominio: pedido, disponivel: false, sugestao: "motorapida2", mensagem: "Este endereço já está em uso. Escolha outro." };
    return { subdominio: pedido, disponivel: true, endereco: `${pedido}.girolocadoras.com.br` };
  },
  async criarEmpresa(corpo: PedidoDeCriarEmpresa): Promise<PedidoDeEmpresaCriado> {
    registrarAcaoFalsa("criar-empresa", corpo);
    return { pedido: { chave: "pedido-falso", status: "criando" } };
  },
  async pedidoDaNovaEmpresa(): Promise<AndamentoDoPedidoDoPainel> {
    return {
      status: "pronto",
      administrador: { nome: "Fernanda", email: "fernanda@motoslitoral.com.br" },
      empresa: { id: 17, nome_exibicao: "Motos Litoral", endereco: "motoslitoral.girolocadoras.com.br" },
      passos: [{ passo: "assinatura", texto: "Teste de 14 dias ativo, até 21 out", feito_em: "2026-10-07T12:12:10Z" }],
    };
  },

  async faturas(): Promise<ListaDeFaturasDaPlataforma> {
    return faturasFalsas;
  },
  async fatura(id: number): Promise<DetalheDaFatura> {
    if (id === detalheDaFaturaPagaFalso.id) return detalheDaFaturaPagaFalso;
    if (id === detalheDaFaturaAtrasadaFalso.id) return detalheDaFaturaAtrasadaFalso;
    throw new ErroApi(404, "nao_encontrado", "Fatura não encontrada");
  },
  async cobrancaDaFatura(id: number): Promise<CobrancaDaFaturaDaPlataforma> {
    if (id !== cobrancaDaFaturaFalsa.id) throw new ErroApi(409, "PLT-19", "Só a fatura aberta ou atrasada pode ser cobrada.");
    return cobrancaDaFaturaFalsa;
  },
  async cobrarFatura(id: number): Promise<CobrancaEnviada> {
    registrarAcaoFalsa("cobrar", {}, undefined);
    ultimaCobranca = id;
    return cobrancaEnviadaFalsa;
  },
  async atrasadasParaCobrar(): Promise<PreviaDoLote> {
    return loteFalso;
  },
  async cobrarAtrasadas(ids: number[]): Promise<LoteCobrado> {
    registrarAcaoFalsa("cobrar-atrasadas", { faturas: ids });
    return { enviadas: ids.length, ignoradas: [] };
  },
  async cancelamentos(): Promise<CancelamentosDoMes> {
    return cancelamentosVaziosFalsos;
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
