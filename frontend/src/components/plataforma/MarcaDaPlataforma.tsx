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

/** Logotipo Giro em SVG com `currentColor` (vale nos dois temas) e "Painel da plataforma" embaixo: o nome do painel no topo do menu (Plat-*). */
export function MarcaDoMenuDaPlataforma() {
  return (
    <>
      <span className="inline-flex h-[22px] items-center text-ink">
        <svg viewBox="0 0 439 120" height="17" width="62" fill="currentColor" role="img" aria-label="Giro">
          <path fillRule="evenodd" d="M123.0 60.0 A61.5 61.5 0 1 1 104.99 16.51 L88.02 33.48 A37.5 37.5 0 1 0 99.0 60.0 Z M146 0 H170 V120 H146 Z M196 0 H252 A36 36 0 0 1 252 84 H220 V120 H196 Z M220 24 V60 H252 A12 12 0 0 0 252 24 Z M226 84 H260 L296 120 H262 Z M316.0 60 A61.5 61.5 0 1 1 439.0 60 A61.5 61.5 0 1 1 316.0 60 Z M340.0 60 A37.5 37.5 0 1 0 415.0 60 A37.5 37.5 0 1 0 340.0 60 Z" />
          <path d="M65.5 59 H123.0 V81 H65.5 Z" />
        </svg>
      </span>
      <span className="truncate text-small text-ink-muted">Painel da plataforma</span>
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
