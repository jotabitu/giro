"use client";

import { useState } from "react";
import { SegmentedControl } from "@/design-system";
import type { ListaDaVitrine } from "@/lib/vitrine/tipos";
import { BotaoWhatsapp } from "./BotaoWhatsapp";
import { CartaoDoVeiculo } from "./CartaoDoVeiculo";

/**
 * A lista da vitrine. O filtro "Todos", "Motos", "Carros" só vem na resposta quando o site tem os dois tipos; a página filtra a
 * lista que já veio pelo `tipo` e mostra a contagem pronta da opção (ADR 0045, item 5). Nada é contado aqui.
 */
export function ListaDosVeiculos({ lista }: { lista: ListaDaVitrine }) {
  const filtros = lista.filtros;
  const [escolha, setEscolha] = useState("todos");
  const atual = filtros?.find((f) => f.valor === escolha) ?? filtros?.[0];
  const veiculos = atual && atual.valor !== "todos" ? lista.veiculos.filter((v) => v.tipo === atual.valor) : lista.veiculos;
  const contagem = filtros ? atual?.contagem : lista.contagem;

  return (
    <section id="lista" className="bloco" aria-labelledby="titulo-da-lista">
      <div className="cab-lista">
        <div>
          <h2 id="titulo-da-lista">{lista.titulo}</h2>
          {lista.veiculos.length > 0 && contagem && <div className="lbl">{contagem}</div>}
        </div>
        {filtros && <SegmentedControl rotulo="Filtrar por tipo" opcoes={filtros.map((f) => ({ valor: f.valor, rotulo: f.rotulo }))} valor={atual?.valor ?? "todos"} aoMudar={setEscolha} />}
      </div>
      {lista.vazia ? (
        <div className="vazio">
          <p>{lista.vazia.texto}</p>
          <BotaoWhatsapp whatsapp={lista.vazia.whatsapp} />
        </div>
      ) : (
        <div className="grade">
          {veiculos.map((v) => (
            <CartaoDoVeiculo key={v.codigo} veiculo={v} />
          ))}
        </div>
      )}
    </section>
  );
}
