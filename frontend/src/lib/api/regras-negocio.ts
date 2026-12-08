// "Regras de negócio" da empresa na API real (docs/api/empresas.md, LOC-18): o administrador muda; o suporte só lê.
import { http } from "./http";
import type { RegrasDeNegocio } from "./tipos-configuracoes";

export const regrasDeNegocioApi = {
  obter(): Promise<RegrasDeNegocio> {
    return http.get("/api/regras-de-negocio/");
  },

  /** A resposta traz `mensagem` com o aviso de sucesso. 403 `PLT-07` no modo suporte. */
  mudar(corpo: { locacao_compra: boolean }): Promise<RegrasDeNegocio> {
    return http.patch("/api/regras-de-negocio/", corpo);
  },
};
