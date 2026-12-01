import type { TipoVeiculo } from "./IlustracaoVeiculo";

/**
 * Contorno grande do veículo, de perfil, para a ficha ("Fotos e avarias"). A moto é o desenho de
 * docs/telas/html/Veiculo-Desktop.dc.html; o carro segue o mesmo traço, na mesma caixa (320 x 170).
 * O `tipo` vem da API (`tipo_veiculo`, VEI-11); quem usa não decide. Cor herdada do token `ink-muted`
 * (claro e escuro). Sem marcadores: a API não manda a posição da avaria.
 */
export function SilhuetaVeiculo({ tipo }: { tipo: TipoVeiculo }) {
  return (
    <svg viewBox="0 0 320 170" className="block h-[170px] w-full" role="img" aria-label={tipo === "carro" ? "Contorno do carro" : "Contorno da moto"} data-tipo={tipo}>
      <g fill="none" stroke="var(--ink-muted)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
        {tipo === "carro" ? (
          <>
            <circle cx="78" cy="126" r="26" />
            <circle cx="78" cy="126" r="10" />
            <circle cx="244" cy="126" r="26" />
            <circle cx="244" cy="126" r="10" />
            <path d="M24 126 V100 Q24 92 34 90 L74 82 L102 54 Q106 48 114 48 H196 Q204 48 210 54 L238 82 L288 92 Q298 94 298 102 V126 H270" />
            <path d="M24 126 H52 M104 126 H218" />
            <path d="M108 82 L124 58 H196 L222 82 Z" />
            <path d="M160 58 V122 M170 96 H186" />
            <path d="M34 102 H46 M288 102 H276" />
          </>
        ) : (
          <>
            <circle cx="62" cy="118" r="38" />
            <circle cx="62" cy="118" r="14" />
            <circle cx="258" cy="118" r="38" />
            <circle cx="258" cy="118" r="14" />
            <path d="M62 118 L112 70 L178 66 L212 84 L258 118" />
            <path d="M112 70 Q128 46 160 46 L196 48 Q206 50 210 62 L212 84" />
            <path d="M150 46 L176 34 L206 36" />
            <path d="M232 30 L244 70 L258 118" />
            <path d="M222 28 L246 24" />
            <path d="M240 46 L252 44" />
            <path d="M136 92 L196 92 L204 108 L144 108 Z" />
            <path d="M84 100 L140 102" />
          </>
        )}
      </g>
    </svg>
  );
}
