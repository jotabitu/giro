// Demandas do Giro no painel da plataforma (PLT-24 a PLT-28, T-543). Todas as funções da equipe; a ligação com o
// GitHub, só o dono (`configurar_github`).
import { httpPainel } from "./http-painel";
import type {
  ConfiguracaoDasDemandas,
  Demanda,
  DemandaSalva,
  ImagemEnviada,
  MensagemDasDemandas,
  OpcoesDasDemandas,
  PedidoDeCriarDemanda,
  PedidoDeEditarDemanda,
  PedidoDeEditarVersao,
  PedidoDeLigacaoDoGit,
  PedidoDeVersao,
  QuadroDeDemandas,
  SincronizacaoDoGit,
  TesteDoGit,
} from "./tipos-demandas";

const BASE = "/api/plataforma/demandas";
const daDemanda = (codigo: string) => `${BASE}/${encodeURIComponent(codigo)}`;

export const demandasApi = {
  quadro(): Promise<QuadroDeDemandas> {
    return httpPainel.get<QuadroDeDemandas>(`${BASE}/`);
  },
  opcoes(): Promise<OpcoesDasDemandas> {
    return httpPainel.get<OpcoesDasDemandas>(`${BASE}/opcoes/`);
  },
  ler(codigo: string): Promise<Demanda> {
    return httpPainel.get<Demanda>(`${daDemanda(codigo)}/`);
  },
  criar(corpo: PedidoDeCriarDemanda): Promise<DemandaSalva> {
    return httpPainel.post<DemandaSalva>(`${BASE}/`, corpo);
  },
  editar(codigo: string, corpo: PedidoDeEditarDemanda): Promise<DemandaSalva> {
    return httpPainel.patch<DemandaSalva>(`${daDemanda(codigo)}/`, corpo);
  },
  comentar(codigo: string, texto: string): Promise<MensagemDasDemandas> {
    return httpPainel.post<MensagemDasDemandas>(`${daDemanda(codigo)}/comentarios/`, { texto });
  },
  anexarImagem(codigo: string, arquivo: File): Promise<ImagemEnviada> {
    const corpo = new FormData();
    corpo.append("arquivo", arquivo);
    return httpPainel.post<ImagemEnviada>(`${daDemanda(codigo)}/imagens/`, corpo);
  },
  tirarImagem(codigo: string, id: number): Promise<MensagemDasDemandas> {
    return httpPainel.post<MensagemDasDemandas>(`${daDemanda(codigo)}/imagens/${id}/tirar/`);
  },
  sincronizar(): Promise<SincronizacaoDoGit> {
    return httpPainel.post<SincronizacaoDoGit>(`${BASE}/git/sincronizar/`);
  },
  configuracao(): Promise<ConfiguracaoDasDemandas> {
    return httpPainel.get<ConfiguracaoDasDemandas>(`${BASE}/configuracao/`);
  },
  salvarGit(corpo: PedidoDeLigacaoDoGit): Promise<SincronizacaoDoGit> {
    return httpPainel.patch<SincronizacaoDoGit>(`${BASE}/configuracao/github/`, corpo);
  },
  testarGit(): Promise<TesteDoGit> {
    return httpPainel.post<TesteDoGit>(`${BASE}/configuracao/github/testar/`);
  },
  criarVersao(corpo: PedidoDeVersao): Promise<MensagemDasDemandas> {
    return httpPainel.post<MensagemDasDemandas>(`${BASE}/versoes/`, corpo);
  },
  editarVersao(id: number, corpo: PedidoDeEditarVersao): Promise<MensagemDasDemandas> {
    return httpPainel.patch<MensagemDasDemandas>(`${BASE}/versoes/${id}/`, corpo);
  },
  acaoDaVersao(id: number, acao: "iniciar" | "lancar" | "cancelar"): Promise<MensagemDasDemandas> {
    return httpPainel.post<MensagemDasDemandas>(`${BASE}/versoes/${id}/${acao}/`);
  },
};
