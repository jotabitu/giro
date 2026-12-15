"use client";

import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Icone } from "@/design-system";
import { importacao, type Importacao, type TipoDeImportacao } from "@/lib/api";
import { atualDoTipo, emAndamento, TIPOS_DE_IMPORTACAO } from "@/lib/importacao";
import { destinoAntesDe, destinoDepoisDe } from "@/lib/implantacao";
import { ImportarPlanilha } from "@/components/importacao/ImportarPlanilha";
import { CascaDoAssistente } from "./CascaDoAssistente";

// Referência: docs/telas/html/Onboarding-Importar-Desktop|Mobile.dc.html (aba Veículos) e Onboarding-Importar-Clientes-Desktop|Mobile.dc.html (aba Clientes).
// A moldura e os passos vêm da CascaDoAssistente. Cada aba é a mesma importação da tela própria, enviada com origem "implantacao" (IMP-15, IMP-16).

/** "86 linhas · 83 prontos · 3 com erro" e "412 linhas · 398 prontos · 14 para ver": os números são `contagens` da API. */
function resumoDaAba(i: Importacao | null, vazio: string): string {
  if (!i) return vazio;
  if (i.status === "concluida") return `${i.contagens.importadas} importados`;
  if (emAndamento(i)) return "Conferindo…";
  const c = i.contagens;
  return i.tipo === "clientes" ? `${c.linhas} linhas · ${c.prontas} prontos · ${c.para_ver} para ver` : `${c.linhas} linhas · ${c.prontas} prontos · ${c.com_erro} com erro`;
}

/** Passo "Importar dados" do assistente de implantação: abas Veículos e Clientes, planilhas conferidas linha por linha. Só o administrador. */
export function ImportarDados() {
  const [aba, setAba] = useState<TipoDeImportacao>("veiculos");
  const consulta = useQuery({
    queryKey: ["importacao", "abas"],
    queryFn: () => importacao.listar(),
    refetchInterval: (q) => (q.state.data?.some(emAndamento) ? 3_000 : false),
  });
  const lista = consulta.data ?? [];

  return (
    <CascaDoAssistente passo="importar" semPermissao="Só o administrador importa dados.">
      {(andamento) => (
        <section className="flex min-w-0 flex-1 flex-col gap-6 md:wl-panel" aria-label="Importar dados">
          <div>
            <h1 className="text-title md:text-display">Traga sua frota e seus clientes</h1>
            <p className="mt-1.5 mb-0 text-body text-ink-muted">
              <span className="hidden md:inline">Baixe a planilha modelo, preencha e envie. Conferimos linha por linha antes de importar.</span>
              <span className="md:hidden">Envie a planilha modelo preenchida. Conferimos linha por linha.</span>
            </p>
          </div>

          <div role="tablist" aria-label="O que importar" className="grid grid-cols-2 gap-3">
            {TIPOS_DE_IMPORTACAO.map((t) => {
              const ativa = aba === t.tipo;
              return (
                <button
                  key={t.tipo}
                  type="button"
                  role="tab"
                  id={`aba-${t.tipo}`}
                  aria-selected={ativa}
                  aria-controls={`painel-${t.tipo}`}
                  aria-current={ativa ? "page" : undefined}
                  onClick={() => setAba(t.tipo)}
                  className={`flex items-center gap-3.5 rounded-[22px] border-2 p-3.5 text-left md:p-4 ${ativa ? "border-ink bg-surface" : "border-transparent bg-surface-sunken"}`}
                >
                  <span className={`grid size-11 shrink-0 place-items-center rounded-[16px] md:size-12 ${ativa ? "bg-solid text-on-solid" : "bg-surface"}`} aria-hidden="true">
                    <Icone de={t.tipo === "veiculos" ? FileSpreadsheet : Users} />
                  </span>
                  <span className="min-w-0">
                    <b className="block text-body font-semibold md:text-title">{t.titulo}</b>
                    <small className="block text-caption text-ink-muted">{resumoDaAba(atualDoTipo(lista, t.tipo), t.apoio)}</small>
                  </span>
                </button>
              );
            })}
          </div>

          <div role="tabpanel" id={`painel-${aba}`} aria-labelledby={`aba-${aba}`}>
            <ImportarPlanilha key={aba} tipo={aba} origem="implantacao" />
          </div>

          <p className="m-0 rounded-md bg-surface-sunken p-4 text-caption text-ink-muted">
            Contratos em andamento não entram por planilha: cadastre cada um em Nova locação para gerar as parcelas certas. Prefere que a gente faça? Mande as planilhas pelo suporte e importamos em até 1 dia útil.
            <br />
            Dá para desfazer por 24 horas na tela de importação de cada lista.
          </p>

          <div className="flex flex-wrap items-center justify-end gap-2">
            <Link href={destinoAntesDe(andamento, "importar")} className="wl-btn wl-btn--quiet mr-auto hidden md:inline-flex">
              Voltar
            </Link>
            <Link href={destinoDepoisDe(andamento, "importar")} className="wl-btn">
              <span className="hidden md:inline">Pular, cadastro um por um depois</span>
              <span className="md:hidden">Depois</span>
            </Link>
            <Link href={destinoDepoisDe(andamento, "importar")} className="wl-btn wl-btn--solid">
              Continuar
            </Link>
          </div>
        </section>
      )}
    </CascaDoAssistente>
  );
}
