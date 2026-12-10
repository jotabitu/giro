// Marca Giro do painel da plataforma. É um dos poucos lugares em que a marca Giro aparece (CLAUDE.md, "White label"): o painel
// não tem marca de locadora. O logo é sempre o SVG do kit, nunca o nome digitado.

/**
 * Selo quadrado do kit de marca: fundo grafite com símbolo claro no tema claro; no escuro, a versão do guia (limão, símbolo grafite).
 * Os dois vão na página e o CSS mostra um (`.wl-selo-giro--*`), sem esperar o tema chegar ao React.
 */
export function SeloGiro({ tamanho = 40 }: { tamanho?: number }) {
  return (
    <>
      {/* eslint-disable @next/next/no-img-element -- logo do kit de marca, sempre por SVG */}
      <img src="/marca/giro-motos-app-icon.svg" alt="" width={tamanho} height={tamanho} className="wl-selo-giro--claro rounded-md" />
      <img src="/marca/giro-motos-app-icon-limao.svg" alt="" width={tamanho} height={tamanho} className="wl-selo-giro--escuro rounded-md" />
      {/* eslint-enable @next/next/no-img-element */}
    </>
  );
}

/** Logo horizontal claro, para o painel escuro do login. */
export function LogoGiroClaro({ altura = 56 }: { altura?: number }) {
  // eslint-disable-next-line @next/next/no-img-element -- logo do kit de marca, sempre por SVG
  return <img src="/marca/giro-motos-horizontal.svg" alt="Giro" height={altura} width={Math.round((altura * 690) / 256)} />;
}

/** Cabeçalho das páginas de acesso do painel (convite, configurar o autenticador). */
export function CabecalhoDaPlataforma() {
  return (
    <div className="flex items-center gap-3">
      <SeloGiro />
      <div className="flex flex-col">
        <span className="text-heading">Giro</span>
        <span className="text-caption text-ink-muted">Painel da plataforma</span>
      </div>
    </div>
  );
}

export function RodapeDaPlataforma() {
  return (
    <div className="flex flex-wrap justify-between gap-2 text-caption text-ink-muted">
      <span>Tecnologia Giro</span>
      <span>Acesso restrito à equipe</span>
    </div>
  );
}
