"use client";

export type LigaDesligaProps = {
  ligado: boolean;
  /** Recebe o valor pedido (o contrário do atual). Quem usa decide se muda na hora ou depois de confirmar. */
  aoMudar: (ligado: boolean) => void;
  /** Nome acessível: diz o que liga ("Oferecer plano semanal"). */
  rotulo: string;
  desabilitado?: boolean;
  /** Chave de 40 x 24 px (avisos de Meu perfil). Sem isto, 44 x 26 px. */
  compacto?: boolean;
};

/** Interruptor de uma opção que vale já: ligar ou desligar um plano de preço. Controlado. */
export function LigaDesliga({ ligado, aoMudar, rotulo, desabilitado = false, compacto = false }: LigaDesligaProps) {
  return (
    <button
      type="button"
      role="switch"
      className={compacto ? "wl-toggle wl-toggle--compacto" : "wl-toggle"}
      aria-checked={ligado}
      aria-label={rotulo}
      disabled={desabilitado}
      onClick={() => aoMudar(!ligado)}
    />
  );
}
