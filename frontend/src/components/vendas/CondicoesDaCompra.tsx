"use client";

import { Aviso, CaixaDeMarcar, CampoDeDinheiro, SegmentedControl, TextField } from "@/design-system";
import { dinheiro } from "@/lib/formatos";
import { textoDeMeses, textoDosJuros } from "@/lib/precos-veiculo";
import type { CompraSimulada, CondicoesDigitadas, PeriodicidadeDaCompra } from "@/lib/compra-da-venda";
import { Painel } from "./AssinaturaDaVenda";

// Referência: docs/telas/html/Venda-Desktop.dc.html e Venda-Mobile.dc.html, "Condições da locação com compra" (T-543, VEN-29, VEN-30).
// No lugar de "Pagamento". Parcela da moto, financiado, juros, recebe pela moto e lucro vêm da API (`simular`, a cada mudança);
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

export function CondicoesDaCompra({
  c,
  editavel,
  compra,
  erro,
  aoEditar,
  precoDeTabela,
  desconto,
}: {
  c: CondicoesDigitadas;
  editavel: boolean;
  compra: CompraSimulada | null;
  erro: (campo: string) => string | undefined;
  aoEditar: (parte: Partial<CondicoesDigitadas>) => void;
  /** Os campos de preço e desconto, que a tela da venda monta igual nas duas modalidades. */
  precoDeTabela: React.ReactNode;
  desconto: React.ReactNode;
}) {
  const e = (campo: string) => erro(`condicoes_compra.${campo}`);
  const digitando = c.modo === "digitar";
  const unidade = PERIODICIDADES.find((p) => p.valor === c.periodicidade)?.rotulo.toLowerCase() ?? "";
  return (
    <Painel titulo="Condições da locação com compra">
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
          dica={compra ? `${c.parcelas} parcelas ${unidade}s = ${textoDeMeses(compra.meses_do_prazo)}` : undefined}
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
          rotulo="Parcela da moto"
          placeholder="R$ 0,00"
          value={digitando ? c.parcelaMoto : compra ? dinheiro(compra.parcela_moto_centavos) : ""}
          readOnly={!digitando}
          disabled={!editavel || !digitando}
          onChange={(ev) => aoEditar({ parcelaMoto: ev.target.value })}
          erro={e("parcela_moto_centavos")}
        />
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
      </div>
      {compra?.alerta && <Aviso tom="atencao">{compra.alerta}</Aviso>}
    </Painel>
  );
}

/** VEN-30: a confirmação dos juros acima de 1% ao mês. O texto da caixa e o aviso fixo vêm da API. */
export function ConfirmarJuros({ compra, marcado, aoMudar }: { compra: CompraSimulada; marcado: boolean; aoMudar: (m: boolean) => void }) {
  if (!compra.pede_confirmacao_juros) return null;
  return (
    <div className="flex flex-col gap-3">
      <Aviso tom="atencao">{compra.aviso_juros ?? "Locadora não é financeira: juros acima de 1% ao mês (12% ao ano) pedem confirmação. Valide o contrato com seu advogado."}</Aviso>
      <CaixaDeMarcar marcado={marcado} aoMudar={aoMudar} rotulo={compra.confirmacao_juros_texto ?? `Entendo e confirmo os juros de ${textoDosJuros(compra.juros_mes_pct)} ao mês`} />
    </div>
  );
}
