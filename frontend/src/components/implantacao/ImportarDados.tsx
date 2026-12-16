"use client";

import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, Info, Users } from "lucide-react";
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

/** "86 linhas · 83 prontos · 3 com erro" (desktop) e "83 prontos · 3 erros" (celular): os números são `contagens` da API. */
function resumoDaAba(i: Importacao | null, vazio: string): { longo: string; curto: string } {
  if (!i) return { longo: vazio, curto: vazio };
  if (i.status === "concluida") return { longo: `${i.contagens.importadas} importados`, curto: `${i.contagens.importadas} importados` };
  if (emAndamento(i)) return { longo: "Conferindo…", curto: "Conferindo…" };
  const c = i.contagens;
  return i.tipo === "clientes"
    ? { longo: `${c.linhas} linhas · ${c.prontas} prontos · ${c.para_ver} para ver`, curto: `${c.prontas} prontos · ${c.para_ver} para ver` }
    : { longo: `${c.linhas} linhas · ${c.prontas} prontos · ${c.com_erro} com erro`, curto: `${c.prontas} prontos · ${c.com_erro} ${c.com_erro === 1 ? "erro" : "erros"}` };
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
        <section className="flex min-w-0 flex-1 flex-col gap-4 md:wl-panel md:gap-6" aria-label="Importar dados">
          <div>
            <h1 className="text-title md:text-display">Traga sua frota e seus clientes</h1>
            <p className="mt-1.5 mb-0 text-body text-ink-muted">
              <span className="hidden md:inline">São duas importações separadas, cada uma com a sua planilha. Faça uma, as duas ou nenhuma agora: depois é só usar o botão Importar nas telas de Veículos e de Clientes.</span>
              <span className="md:hidden">Duas importações separadas, cada uma com a sua planilha.</span>
            </p>
          </div>

          <div role="tablist" aria-label="O que importar" className="grid grid-cols-2 gap-3 max-md:gap-1 max-md:rounded-[22px] max-md:bg-surface max-md:p-1">
            {TIPOS_DE_IMPORTACAO.map((t) => {
              const ativa = aba === t.tipo;
              const resumo = resumoDaAba(atualDoTipo(lista, t.tipo), t.apoio);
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
                  className={`flex items-center gap-3.5 rounded-[22px] border-2 p-3.5 text-left md:p-4 max-md:flex-col max-md:justify-center max-md:gap-0.5 max-md:rounded-[18px] max-md:border-0 max-md:px-2 max-md:py-3 max-md:text-center ${ativa ? "border-ink bg-surface max-md:bg-solid max-md:text-on-solid" : "border-transparent bg-surface-sunken max-md:bg-transparent"}`}
                >
                  <span className={`grid size-11 shrink-0 place-items-center rounded-[16px] max-md:hidden md:size-12 ${ativa ? "bg-solid text-on-solid" : "bg-surface"}`} aria-hidden="true">
                    <Icone de={t.tipo === "veiculos" ? FileSpreadsheet : Users} />
                  </span>
                  <span className="min-w-0">
                    <b className="block text-body font-semibold md:text-title">{t.titulo}</b>
                    <small className={`block text-caption ${ativa ? "max-md:opacity-80" : "text-ink-muted"} md:text-ink-muted`}>
                      <span className="max-md:hidden">{resumo.longo}</span>
                      <span className="md:hidden">{resumo.curto}</span>
                    </small>
                  </span>
                </button>
              );
            })}
          </div>

          <div role="tabpanel" id={`painel-${aba}`} aria-labelledby={`aba-${aba}`}>
            <ImportarPlanilha key={aba} tipo={aba} origem="implantacao" barra={{ href: destinoDepoisDe(andamento, "importar"), rotulo: "Pular" }} />
          </div>

          <p className="m-0 flex items-start gap-3 text-caption text-ink-muted md:rounded-md md:bg-surface-sunken md:p-4">
            <span className="mt-0.5 max-md:hidden">
              <Icone de={Info} />
            </span>
            <span className="max-md:hidden">
              Contratos em andamento não entram por planilha: cadastre cada um em <Link href="/locacoes/nova" className="text-ink underline">Nova locação</Link> para gerar as parcelas certas. Prefere que a gente faça? Mande as planilhas pelo suporte e importamos em até 1 dia útil.
            </span>
            <span className="md:hidden">Contratos em andamento não entram por planilha: cadastre cada um em Nova locação. Planilhas grandes ficam mais fáceis no computador.</span>
          </p>

          <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line pt-4 max-md:hidden">
            <Link href={destinoAntesDe(andamento, "importar")} className="wl-btn wl-btn--quiet mr-auto">
              Voltar
            </Link>
            <Link href={destinoDepoisDe(andamento, "importar")} className="wl-btn wl-btn--quiet">
              Pular, cadastro um por um depois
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
