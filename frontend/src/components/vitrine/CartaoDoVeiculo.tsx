import type { VeiculoDaVitrine } from "@/lib/vitrine/tipos";
import { BotaoWhatsapp } from "./BotaoWhatsapp";
import { FotoDoVeiculo } from "./Foto";
import { PlacaFinal } from "./texto";

/** Cartão da lista e da seleção. Tudo vem pronto da API: título, linha de dados, revisões, preço e o link do WhatsApp. */
export function CartaoDoVeiculo({ veiculo, comWhatsapp }: { veiculo: VeiculoDaVitrine; comWhatsapp?: boolean }) {
  return (
    <article className="cartao" data-tipo={veiculo.tipo}>
      <div className="foto foto--c">
        <FotoDoVeiculo foto={veiculo.capa} tamanho="cartao" tipo={veiculo.tipo} descricao={veiculo.titulo} />
        {veiculo.destaque && <span className="wl-badge wl-badge--sm wl-badge--solid sel">Destaque</span>}
      </div>
      <div className="cartao__txt">
        <h3>{veiculo.titulo}</h3>
        <div className="meta">{veiculo.linha_de_dados}</div>
      </div>
      <div className="pares">
        <div className={veiculo.revisoes ? undefined : "larga"}>
          <PlacaFinal texto={veiculo.placa_final} />
        </div>
        {veiculo.revisoes && (
          <div>
            <small>Revisões</small>
            {veiculo.revisoes}
          </div>
        )}
      </div>
      <div className="cartao__pe">
        <div className="preco">{veiculo.preco}</div>
        {!comWhatsapp && (
          <a className="btn btn--solido btn--sm" href={veiculo.caminho}>
            Ver detalhes
          </a>
        )}
      </div>
      {comWhatsapp && (
        <div className="acoes">
          <a className="btn btn--solido btn--sm" href={veiculo.caminho}>
            Ver detalhes
          </a>
          <BotaoWhatsapp whatsapp={veiculo.whatsapp} pequeno />
        </div>
      )}
    </article>
  );
}
