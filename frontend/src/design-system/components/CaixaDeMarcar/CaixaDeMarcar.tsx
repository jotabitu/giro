import type { ReactNode } from "react";

export type CaixaDeMarcarProps = {
  marcado: boolean;
  /** Recebe o valor pedido (o contrário do atual). Controlado: quem usa guarda o estado. */
  aoMudar: (marcado: boolean) => void;
  /** O que a caixa liga ("Vendas e comissões"). É o nome acessível. */
  rotulo: ReactNode;
  /** Linha de apoio em `ink-muted` embaixo do rótulo ("Todo plano tem."). */
  apoio?: ReactNode;
  /** Esmaece a caixa a 60% e não deixa mudar (módulo que todo plano tem). */
  desabilitado?: boolean;
};

/**
 * Caixa de marcar: uma opção de uma lista que só vale ao salvar (módulos de um plano, "Sem limite").
 * Para o que vale na hora, use `LigaDesliga`. É um `input type="checkbox"` de verdade: teclado, foco e leitor de tela vêm dele.
 */
export function CaixaDeMarcar({ marcado, aoMudar, rotulo, apoio, desabilitado = false }: CaixaDeMarcarProps) {
  return (
    <label className="wl-check">
      <input type="checkbox" className="wl-check__input" checked={marcado} disabled={desabilitado} onChange={(e) => aoMudar(e.target.checked)} />
      <i className="wl-check__box" aria-hidden="true" />
      <span className="wl-check__texto">
        {rotulo}
        {apoio && <small>{apoio}</small>}
      </span>
    </label>
  );
}

/** Grade das caixas: duas colunas (uma no celular), com 12 px entre elas. Use `colunas={1}` para uma só. */
export function GradeDeCaixas({ rotulo, colunas = 2, children }: { rotulo: string; colunas?: 1 | 2; children: ReactNode }) {
  return (
    <div role="group" aria-label={rotulo} className={colunas === 1 ? "wl-checks" : "wl-checks wl-checks--2"}>
      {children}
    </div>
  );
}
