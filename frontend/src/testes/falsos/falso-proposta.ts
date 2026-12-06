// DADOS FALSOS da página pública da proposta nos testes (docs/api/vendas.md, VEN-15, S-15). Só api-falsa.ts importa este arquivo.
// Tokens: "link-diego" (VEN-0177, vence em 14 out), "link-vencido" (410 link_expirado); outro, 404.
import { ErroApi } from "@/lib/api/tipos";
import type { ConsultaDaProposta } from "@/lib/api/tipos-proposta";
import { pausa } from "./falso";

let consultas = 0;

export const propostaFalsa = {
  async consultar(corpo: { token: string }): Promise<ConsultaDaProposta> {
    await pausa();
    if (corpo.token === "link-vencido") throw new ErroApi(410, "link_expirado", "Este link venceu. Peça um novo à locadora.");
    if (corpo.token !== "link-diego") throw new ErroApi(404, "nao_encontrado", "Link não encontrado");
    consultas += 1;
    return {
      empresa: { nome_exibicao: "Moto Rápida", logo_url: null, cor_marca: "#0E7C66" },
      // A URL do PDF muda a cada consulta, como a assinada de 15 minutos da API.
      proposta: { codigo: "VEN-0177", cliente_primeiro_nome: "Diego", veiculo: "Honda CB 300F", vence_em: "2026-10-14", pdf_url: `/propostas/VEN-0177.pdf?v=${consultas}`, pdf_url_expira_em: "2026-10-07T13:15:00Z" },
    };
  },
};
