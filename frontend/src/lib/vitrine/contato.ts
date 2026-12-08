// Formulário de contato do site (docs/api/vitrine.md, VEN-27): o navegador envia direto à API pública, na mesma origem.
// A validação é só da API; a tela mostra o texto que ela devolve, no campo certo.
import { http } from "@/lib/api/http";
import type { components } from "@/lib/api/schema";

export type CorpoDoContato = Required<components["schemas"]["ContatoEntrada"]>;
export type ContatoEnviado = components["schemas"]["ContatoEnviado"];

export const contatoApi = {
  enviar(corpo: CorpoDoContato): Promise<ContatoEnviado> {
    return http.post("/api/publico/vitrine/contatos/", corpo, { semSessao: true });
  },
};
