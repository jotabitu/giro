// Extras da locação na API real (docs/api/veiculos.md "Extras"). Só o administrador muda; os outros perfis leem pela rota de escolha (`locacoes.extras`).
// As rotas de categoria, preço da categoria, histórico, planos especiais e planos de compra saíram na T-522 (ADR 0043): o preço mora em cada veículo.
import { http } from "./http";
import type { CorpoDoExtra, ExtraDePreco } from "./tipos-precos";

export const precosApi = {
  async extras(f: { ativo?: boolean } = {}): Promise<ExtraDePreco[]> {
    return (await http.get<{ resultados: ExtraDePreco[] }>("/api/extras/", { ativo: f.ativo === undefined ? undefined : String(f.ativo) })).resultados;
  },

  criarExtra(corpo: CorpoDoExtra): Promise<ExtraDePreco> {
    return http.post("/api/extras/", corpo);
  },

  alterarExtra(id: number, corpo: Partial<CorpoDoExtra>): Promise<ExtraDePreco> {
    return http.patch(`/api/extras/${id}/`, corpo);
  },

  desativarExtra(id: number): Promise<ExtraDePreco> {
    return http.post(`/api/extras/${id}/desativar/`, {});
  },
};
