// Pedaços de apresentação de textos que a API já mandou prontos. Nada aqui conta, pluraliza ou monta texto.

/** "Placa final …1A07": o rótulo em texto comum e o final em fonte mono. */
export function PlacaFinal({ texto }: { texto: string }) {
  const i = texto.indexOf("…");
  if (i < 0) return <span className="mono">{texto}</span>;
  const rotulo = texto.slice(0, i).trim();
  return (
    <>
      {rotulo && <small>{rotulo}</small>}
      <span className="mono">{texto.slice(i)}</span>
    </>
  );
}

/** "2 motos à venda" no destaque: o número grande e o resto abaixo, pelo mesmo texto da API. */
export function ContagemDoDestaque({ texto }: { texto: string }) {
  const m = /^(\d+)\s+(.+)$/.exec(texto);
  if (!m) return <b>{texto}</b>;
  return (
    <>
      <b>{m[1]}</b>
      <span>{m[2]}</span>
    </>
  );
}
