"use client";

import { ChevronLeft } from "lucide-react";
import Link from "next/link";
import { Icone } from "@/design-system";
import type { TipoDeImportacao } from "@/lib/api";
import { useSessao } from "@/lib/sessao";
import { ImportarPlanilha } from "./ImportarPlanilha";

// Referência: docs/telas/html/Importar-Veiculos-Desktop|Mobile.dc.html e Importar-Clientes-Desktop|Mobile.dc.html. Só o administrador (IMP-09).
const TEXTOS = {
  veiculos: { lista: "/veiculos", raiz: "Veículos", titulo: "Importar veículos", apoio: "Cadastre vários veículos de uma vez com a planilha modelo. Conferimos linha por linha antes de entrar na frota." },
  clientes: { lista: "/clientes", raiz: "Clientes", titulo: "Importar clientes", apoio: "Cadastre vários clientes de uma vez com a planilha modelo. Conferimos CPF, celular e CNH antes de entrar." },
} as const;

export function PaginaDeImportacao({ tipo }: { tipo: TipoDeImportacao }) {
  const { eu } = useSessao();
  const t = TEXTOS[tipo];
  if (!eu.pode.administracao)
    return (
      <p role="alert" className="m-4 rounded-lg bg-warning-soft p-4 text-body text-warning-ink">
        Só o administrador importa planilhas.
      </p>
    );
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end gap-x-6 gap-y-3">
        <Link href={t.lista} aria-label={`Voltar para ${t.raiz}`} className="wl-icon-btn md:hidden">
          <Icone de={ChevronLeft} />
        </Link>
        <div className="min-w-0 flex-1">
          <nav aria-label="Caminho" className="hidden text-body text-ink-muted md:block">
            <Link href={t.lista} className="text-ink">
              {t.raiz}
            </Link>{" "}
            / Importar planilha
          </nav>
          <h1 className="text-title md:mt-1.5 md:text-display">{t.titulo}</h1>
          <p className="mt-1.5 mb-0 hidden text-body text-ink-muted md:block">{t.apoio}</p>
        </div>
        <Link href={t.lista} className="wl-btn wl-btn--quiet hidden md:ml-auto md:inline-flex">
          Cancelar
        </Link>
      </header>
      <ImportarPlanilha tipo={tipo} origem="tela" barra={{ href: t.lista, rotulo: "Cancelar" }} />
    </div>
  );
}
