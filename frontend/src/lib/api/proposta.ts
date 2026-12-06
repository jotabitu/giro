// Proposta pública da venda (docs/api/vendas.md, VEN-15, S-15): sem login e sem filial; o token vai no corpo, nunca na URL.
import { http } from "./http";
import type { ConsultaDaProposta } from "./tipos-proposta";

export const propostaApi = {
  consultar(corpo: { token: string }): Promise<ConsultaDaProposta> {
    return http.post("/api/publico/propostas/consultar/", corpo, { semSessao: true });
  },
};
