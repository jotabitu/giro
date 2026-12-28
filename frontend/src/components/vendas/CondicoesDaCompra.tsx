"use client";

import { useState } from "react";
import { Aviso, CampoDeDinheiro, SegmentedControl, TextField } from "@/design-system";
import { dinheiro } from "@/lib/formatos";
import { ROTULO_DA_PERIODICIDADE_DA_COMPRA, textoDeMeses, textoDosJuros } from "@/lib/precos-veiculo";
import type { CompraSimulada, CondicoesDigitadas, PeriodicidadeDaCompra } from "@/lib/compra-da-venda";
import { Painel } from "./AssinaturaDaVenda";

// Referência: docs/telas/html/Venda-Desktop.dc.html e Venda-Mobile.dc.html, "Condições da locação com compra" (T-543, VEN-29, VEN-30)
// e "Entrada + parcelas" da venda normal (T-544, VEN-04). Na locação com compra, no lugar de "Pagamento"; na venda normal, dentro
// dele, sem adicional e sem caução. Parcela, financiado, juros, total a prazo e lucro vêm da API (`simular`, a cada mudança);
// a tela só mostra. Custo, lucro e margem só chegam para quem os vê (USR-09).

const PERIODICIDADES: { valor: PeriodicidadeDaCompra; rotulo: string }[] = [
  { valor: "diaria", rotulo: "Diária" },
  { valor: "semanal", rotulo: "Semanal" },
  { valor: "quinzenal", rotulo: "Quinzenal" },
  { valor: "mensal", rotulo: "Mensal" },
];
const MODOS = [
  { valor: "calcular" as const, rotulo: "Calcular" },
  { valor: "digitar" as const, rotulo: "Digitar" },
];
const SEG_CHEIO = "max-md:[&_.wl-seg]:flex max-md:[&_.wl-seg]:w-full max-md:[&_.wl-seg>button]:flex-1 max-md:[&_.wl-seg>button]:px-1";

/** A parcela com o mesmo prazo em meses nas quatro periodicidades, como a API simulou; a escolhida fica em destaque (VEN-04, VEN-30). */
function ParcelaNasPeriodicidades({ compra, escolhida }: { compra: CompraSimulada; escolhida: PeriodicidadeDaCompra }) {
  if (compra.nas_periodicidades.length === 0) return null;
  return (
    <div className="flex flex-col gap-2 rounded-lg bg-surface-sunken p-3">
      <div className="text-caption text-ink-muted">
        Parcela, mesmo prazo de {textoDeMeses(compra.meses_do_prazo)} · juros {textoDosJuros(compra.juros_mes_pct)} ao mês
      </div>
      <dl className="m-0 grid grid-cols-2 gap-x-3 gap-y-2 md:grid-cols-4">
        {compra.nas_periodicidades.map((p) => (
          <div key={p.periodicidade} aria-current={p.periodicidade === escolhida ? "true" : undefined} className={p.periodicidade === escolhida ? "font-semibold" : undefined}>
            <dt className="text-caption text-ink-muted">{ROTULO_DA_PERIODICIDADE_DA_COMPRA[p.periodicidade]}</dt>
            <dd className="m-0 text-body">
              {p.parcelas} × {dinheiro(p.parcela_cliente_centavos)}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function CondicoesDaCompra({
  c,
  editavel,
  compra,
  erro,
  aoEditar: aoEditarFora,
  precoDeTabela,
  desconto,
  naVenda = false,
  enviou = false,
}: {
  c: CondicoesDigitadas;
  editavel: boolean;
  compra: CompraSimulada | null;
  erro: (campo: string) => string | undefined;
  aoEditar: (parte: Partial<CondicoesDigitadas>) => void;
  /** Os campos de preço e desconto, que a tela da venda monta igual nas duas modalidades. */
  precoDeTabela: React.ReactNode;
  desconto: React.ReactNode;
  /** VEN-04 (T-544): a entrada + parcelas da venda normal: sem adicional e sem caução, erros em `parcelamento.<campo>`, sem o painel próprio. */
  naVenda?: boolean;
  /** Depois de tentar gravar ou enviar, todos os erros aparecem; antes, só os dos campos que a pessoa já tocou. */
  enviou?: boolean;
}) {
  const [tocados, setTocados] = useState<ReadonlySet<string>>(new Set());
  const aoEditar = (parte: Partial<CondicoesDigitadas>) => {
    setTocados((t) => new Set([...t, ...Object.keys(parte)]));
    aoEditarFora(parte);
  };
  const CHAVE: Record<string, string> = { parcelas: "parcelas", entrada_centavos: "entrada", juros_mes_pct: "juros", parcela_moto_centavos: "parcelaMoto", adicional_centavos: "adicional", caucao_centavos: "caucao", periodicidade: "periodicidade" };
  const e = (campo: string) => {
    if (!enviou && !tocados.has(CHAVE[campo] ?? campo)) return undefined;
    return erro(naVenda ? `parcelamento.${campo === "parcela_moto_centavos" ? "parcela_centavos" : campo}` : `condicoes_compra.${campo}`);
  };
  const digitando = c.modo === "digitar";
  const unidade = ROTULO_DA_PERIODICIDADE_DA_COMPRA[c.periodicidade].toLowerCase();
  const campos = (
    <>
      {naVenda && (
        <div className="grid gap-3 md:grid-cols-3">
          {precoDeTabela}
          {desconto}
        </div>
      )}
      <div className={SEG_CHEIO}>
        <span className="wl-field__label mb-[6px] block">Periodicidade</span>
        <SegmentedControl rotulo="Periodicidade" opcoes={PERIODICIDADES} valor={c.periodicidade} aoMudar={(periodicidade) => editavel && aoEditar({ periodicidade })} cheio />
        {e("periodicidade") && <p className="m-0 mt-1 text-caption text-critical-ink">{e("periodicidade")}</p>}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <TextField
          cheio
          rotulo="Número de parcelas"
          inputMode="numeric"
          value={c.parcelas}
          disabled={!editavel}
          onChange={(ev) => aoEditar({ parcelas: ev.target.value.replace(/\D/g, "").slice(0, 4) })}
          dica={compra && c.parcelas ? `${c.parcelas} parcelas ${unidade} = ${textoDeMeses(compra.meses_do_prazo)}` : undefined}
          erro={e("parcelas")}
        />
        <CampoDeDinheiro
          prefixo
          cheio
          rotulo="Entrada"
          placeholder="R$ 0,00"
          value={c.entrada}
          disabled={!editavel}
          onChange={(ev) => aoEditar({ entrada: ev.target.value })}
          dica={compra ? `Financia ${dinheiro(compra.financiado_centavos)}` : undefined}
          erro={e("entrada_centavos")}
        />
        <TextField
          cheio
          rotulo="Juros ao mês"
          inputMode="decimal"
          value={digitando && compra ? textoDosJuros(compra.juros_mes_pct) : c.juros}
          readOnly={digitando}
          disabled={!editavel}
          onChange={(ev) => aoEditar({ juros: ev.target.value })}
          dica={digitando ? "Os juros que a parcela digitada representa" : undefined}
          erro={e("juros_mes_pct")}
        />
        <div className={SEG_CHEIO}>
          <span className="wl-field__label mb-[6px] block">Modo da parcela</span>
          <SegmentedControl rotulo="Modo da parcela" opcoes={MODOS} valor={c.modo} aoMudar={(modo) => editavel && aoEditar({ modo })} cheio />
        </div>
        <CampoDeDinheiro
          prefixo
          cheio
          rotulo={naVenda ? "Parcela" : "Parcela da moto"}
          placeholder="R$ 0,00"
          value={digitando ? c.parcelaMoto : compra ? dinheiro(compra.parcela_moto_centavos) : ""}
          readOnly={!digitando}
          disabled={!editavel || !digitando}
          onChange={(ev) => aoEditar({ parcelaMoto: ev.target.value })}
          erro={e("parcela_moto_centavos")}
        />
        {!naVenda && (
          <>
            <CampoDeDinheiro
              prefixo
              cheio
              rotulo="Adicional por parcela"
              placeholder="R$ 0,00"
              value={c.adicional}
              disabled={!editavel}
              onChange={(ev) => aoEditar({ adicional: ev.target.value })}
              dica="Seguro, rastreador e outros custos que continuam com a locadora."
              erro={e("adicional_centavos")}
            />
            <CampoDeDinheiro
              prefixo
              cheio
              rotulo="Caução"
              placeholder="R$ 0,00"
              value={c.caucao}
              disabled={!editavel}
              onChange={(ev) => aoEditar({ caucao: ev.target.value })}
              dica="Abatida só da última parcela. A sobra volta na quitação."
              erro={e("caucao_centavos")}
            />
            {precoDeTabela}
            {desconto}
          </>
        )}
      </div>
      {compra && c.parcelas && <ParcelaNasPeriodicidades compra={compra} escolhida={c.periodicidade} />}
      {compra?.alerta && <Aviso tom="atencao">{compra.alerta}</Aviso>}
    </>
  );
  // Na venda normal, os campos entram no painel "Pagamento" da tela da venda.
  return naVenda ? campos : <Painel titulo="Condições da locação com compra">{campos}</Painel>;
}
