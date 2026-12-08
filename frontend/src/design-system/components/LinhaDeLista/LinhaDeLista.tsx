import type { ReactNode } from "react";

/** Lista de linhas dentro de um painel. `rotulo` nomeia a lista para o leitor de tela. `compacta`: título em peso normal e apoio de 13 px (avisos de Meu perfil). */
export function ListaDeLinhas({ rotulo, children, compacta = false }: { rotulo: string; children: ReactNode; compacta?: boolean }) {
  return (
    <ul aria-label={rotulo} className={compacta ? "wl-linhas wl-linhas--compacta" : "wl-linhas"}>
      {children}
    </ul>
  );
}

/** Linha de lista: título, apoio opcional e ação à direita (botão ou link compacto). `icone` (use <Icone />) põe o ícone num quadro de 44 px à esquerda. */
export function LinhaDeLista({ titulo, apoio, acao, icone }: { titulo: ReactNode; apoio?: ReactNode; acao?: ReactNode; icone?: ReactNode }) {
  return (
    <li className={icone ? "wl-linha wl-linha--icone" : "wl-linha"}>
      {icone && <div className="wl-linha__ic">{icone}</div>}
      <div className="wl-linha__texto">
        <div className="wl-linha__titulo">{titulo}</div>
        {apoio && <div className="wl-linha__apoio">{apoio}</div>}
      </div>
      {acao && <div className="wl-linha__acao">{acao}</div>}
    </li>
  );
}
