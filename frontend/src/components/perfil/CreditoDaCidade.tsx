import type { AtribuicaoDaCidade } from "@/lib/api";

/** Crédito da base que dá a cidade pelo IP, exigido pela licença (ADR 0048). Texto e link vêm da API; sem eles, nada aparece. */
export function CreditoDaCidade({ atribuicao }: { atribuicao: AtribuicaoDaCidade | null | undefined }) {
  if (!atribuicao) return null;
  return (
    <p className="m-0 text-caption text-ink-muted">
      <a href={atribuicao.url} target="_blank" rel="noopener noreferrer" className="text-ink-muted">
        {atribuicao.texto}
      </a>
    </p>
  );
}
