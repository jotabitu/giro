import { contas, ErroApi, type Eu } from "@/lib/api";

export const ROTA_DA_ENTRADA_DO_SUPORTE = "/suporte/entrar";
/** Destino depois de "Sair do suporte": a página de entrada, avisando que a saída foi pedida. */
export const ROTA_DEPOIS_DE_SAIR = `${ROTA_DA_ENTRADA_DO_SUPORTE}?saiu=1`;

export const TEXTO_SUPORTE_TERMINOU = "O acesso de suporte terminou";
export const TEXTO_SAIU_DO_SUPORTE = "Você saiu do modo suporte";

const ROTULO_DA_PERMISSAO = { ver: "Só ver", ver_editar: "Ver e editar" } as const;

type Suporte = NonNullable<Eu["suporte"]>;

/** Rótulos da faixa. Vêm da API (`permissao_rotulo`, `fim_rotulo`); sem eles, o rótulo fixo da permissão e nenhum horário. */
export function rotulosDaFaixa(s: Suporte): { permissao: string; fim: string | null } {
  return { permissao: s.permissao_rotulo ?? ROTULO_DA_PERMISSAO[s.permissao], fim: s.fim_rotulo ?? null };
}

/**
 * Troca o código de uso único do link pelo token de suporte e entra (PLT-07; ADR 0013, adendo de 06 dez 2026), uma vez só por
 * referência: no modo estrito o efeito roda duas vezes no desenvolvimento, e a 2ª troca do mesmo código daria 410. A troca em
 * andamento fica na referência do componente; o código não é guardado em lugar nenhum.
 */
export function entrarPeloLinkDoSuporte(troca: { current: Promise<Eu> | null }, codigo: string): Promise<Eu> {
  troca.current ??= contas.trocarCodigoDoSuporte(codigo).then((access) => contas.entrarComoSuporte(access));
  return troca.current;
}

/** Link já usado (410 `link_usado`) e limite (429): a mensagem da API. O resto (401 `PLT-07`, outra empresa): `null`, e a página diz que o acesso terminou. */
export function mensagemDaEntrada(erro: unknown): string | null {
  return erro instanceof ErroApi && (erro.status === 410 || erro.status === 429) ? erro.message : null;
}
