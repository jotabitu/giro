import type { ReactNode } from "react";
import type { ContatoDaVitrine, DestaqueDaVitrine, FormularioDaVitrine } from "@/lib/vitrine/tipos";
import { BotaoWhatsapp } from "./BotaoWhatsapp";
import { FormularioDeContato } from "./FormularioDeContato";
import { FotoDoVeiculo } from "./Foto";
import { ContagemDoDestaque, PlacaFinal } from "./texto";

/** O bloco do topo da vitrine: a mensagem da locadora e a contagem à esquerda; o veículo em destaque, só se houver, à direita. */
export function DestaqueDoTopo({ destaque }: { destaque: DestaqueDaVitrine }) {
  const v = destaque.veiculo;
  return (
    <section className="topo" aria-label="Destaque">
      <div className="topo__esq">
        <div className="topo__texto">
          {destaque.etiqueta && <span className="etq">{destaque.etiqueta}</span>}
          <h1>{destaque.titulo}</h1>
          {destaque.texto_apoio && <p>{destaque.texto_apoio}</p>}
        </div>
        <div className="cont">
          <ContagemDoDestaque texto={destaque.contagem} />
        </div>
      </div>
      {v && (
        <div className="topo__dir">
          <div className="foto foto--g">
            <FotoDoVeiculo foto={v.capa} tamanho="grande" tipo={v.tipo} descricao={v.titulo} />
            <span className="wl-badge wl-badge--sm wl-badge--solid sel">Destaque</span>
          </div>
          <div className="dados">
            <div>
              <h2>{v.titulo}</h2>
              <div className="lbl">
                {v.linha_de_dados} · <PlacaFinal texto={v.placa_final} />
              </div>
            </div>
            <div className="preco">{v.preco}</div>
          </div>
          <div className="acoes">
            <a className="btn btn--solido" href={`/vitrine?veiculo=${encodeURIComponent(v.codigo)}#contato`}>
              {v.rotulo_quero}
            </a>
            <BotaoWhatsapp whatsapp={v.whatsapp} variante="suave" />
          </div>
        </div>
      )}
    </section>
  );
}

/** "Venha ver de perto": a filial exibida e o formulário. O texto da filial vem do cadastro dela. A seleção (VEN-25) não tem formulário. */
export function BlocoDeContato({ contato, formulario, children }: { contato: ContatoDaVitrine | null; formulario?: FormularioDaVitrine; children?: ReactNode }) {
  return (
    <section id="contato" className="bloco">
      <div className="venha">
        {contato && (
          <div className="venha__info">
            <h2>{contato.titulo}</h2>
            <div className="filial">
              <strong>{contato.filial}</strong>
              <span>{contato.endereco}</span>
              <span>
                {contato.horario}
                {contato.horario && contato.telefone ? " · " : ""}
                {contato.telefone && <span className="whitespace-nowrap">{contato.telefone}</span>}
              </span>
            </div>
            {children}
          </div>
        )}
        {formulario && <FormularioDeContato formulario={formulario} />}
      </div>
    </section>
  );
}
