"use client";

import { Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { IconButton, Icone, Sidebar, TemaDaPessoa, type GrupoMenu } from "@/design-system";
import { rotaDoPainel } from "@/lib/host-plataforma";
import { gruposDoEu, montarMenuDaPlataforma, type ItemDaPlataforma } from "@/lib/menu-plataforma";
import { useContadoresDoPainel, useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { CartaoDoPerfilDoPainel } from "@/components/perfil/CartaoDoPerfilEmMais";
import { PerfilDoMenuDoPainel } from "@/components/perfil/PerfilDoMenu";
import { SinoDoPainel } from "@/components/perfil/Sino";
import { MarcaDoMenuDaPlataforma, SeloGiro } from "./MarcaDaPlataforma";

/** O menu que a API mandou em `eu.navegacao.menu` (PLT-09), com os contadores. A tela só liga cada chave à rota e ao ícone. */
function useMenuDoPainel() {
  const { eu } = useSessaoDoPainel();
  const rota = rotaDoPainel(usePathname() ?? "/");
  const contadores = useContadoresDoPainel();
  return montarMenuDaPlataforma(gruposDoEu(eu.navegacao), rota, contadores);
}

/** `comSino`: no computador o sino fica ao lado do nome do painel (`PLT-23`, como na locadora); no menu do celular não, porque já está no cabeçalho. */
function SidebarDaPlataforma({ comSino = false, comPerfil = true }: { comSino?: boolean; comPerfil?: boolean }) {
  const grupos: GrupoMenu[] = useMenuDoPainel().map((g) => ({
    rotulo: g.rotulo,
    itens: g.itens.map((i) => ({ rotulo: i.rotulo, href: i.href, icone: <Icone de={i.icone} />, ativo: i.ativo, contador: i.total })),
  }));
  return <Sidebar componenteLink={Link} marca={{ nome: "Painel da plataforma", nomeNaMarca: <MarcaDoMenuDaPlataforma />, logo: <SeloGiro /> }} grupos={grupos} perfil={comPerfil ? <PerfilDoMenuDoPainel /> : undefined} acaoDaMarca={comSino ? <SinoDoPainel noMenu /> : undefined} />;
}

function Gaveta({ aberta, aoFechar }: { aberta: boolean; aoFechar: () => void }) {
  const fechar = useRef<HTMLButtonElement>(null);
  const rota = usePathname();

  useEffect(() => {
    if (!aberta) return;
    fechar.current?.focus();
    const aoTeclar = (e: KeyboardEvent) => e.key === "Escape" && aoFechar();
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  }, [aberta, aoFechar]);

  // Navegou: fecha.
  useEffect(() => {
    aoFechar();
    // eslint-disable-next-line react-hooks/exhaustive-deps -- só reage à troca de rota
  }, [rota]);

  if (!aberta) return null;
  return (
    <div className="fixed inset-0 z-40 md:hidden">
      <button type="button" aria-label="Fechar menu" className="absolute inset-0 bg-ink opacity-40" onClick={aoFechar} tabIndex={-1} />
      <div role="dialog" aria-modal="true" aria-label="Menu" className="absolute inset-y-0 left-0 flex w-[320px] max-w-[88vw] flex-col gap-2 overflow-y-auto bg-canvas p-3 shadow-pop">
        <div className="flex justify-end">
          <button ref={fechar} type="button" aria-label="Fechar menu" onClick={aoFechar} className="grid size-[44px] place-items-center rounded-full bg-surface">
            <Icone de={X} />
          </button>
        </div>
        {/* No celular o perfil é o cartão do topo (PLT-22); o pé do menu fica só no computador. */}
        <CartaoDoPerfilDoPainel />
        <SidebarDaPlataforma comPerfil={false} />
      </div>
    </div>
  );
}

function ItemDaBarra({ item }: { item: ItemDaPlataforma }) {
  return (
    <Link
      href={item.href}
      aria-label={item.rotulo}
      aria-current={item.ativo ? "page" : undefined}
      className={`flex h-[48px] min-w-0 flex-1 basis-0 flex-col items-center justify-center rounded-pill ${item.ativo ? "bg-solid text-on-solid" : "text-ink"}`}
    >
      <Icone de={item.icone} />
      {item.ativo && <span className="max-w-full truncate text-caption font-medium leading-none">{item.rotulo}</span>}
    </Link>
  );
}

/** Barra de baixo do celular: os primeiros quatro itens do mesmo menu; o resto abre pela gaveta. */
function BarraInferior() {
  const itens = useMenuDoPainel().flatMap((g) => g.itens);
  if (itens.length === 0) return null;
  return (
    <nav aria-label="Navegação da plataforma" className="fixed inset-x-4 bottom-4 z-30 flex items-center gap-1 rounded-pill bg-surface p-2 shadow-pop md:hidden">
      {itens.slice(0, 4).map((i) => (
        <ItemDaBarra key={i.chave} item={i} />
      ))}
    </nav>
  );
}

/** Moldura do painel: sidebar de 280px no desktop; no celular, cabeçalho com a gaveta e a barra de baixo (Plataforma-Desktop|Mobile). */
export function CascaDaPlataforma({ children }: { children: ReactNode }) {
  const [gaveta, setGaveta] = useState(false);
  const { eu } = useSessaoDoPainel();
  return (
    <div className="min-h-screen bg-canvas md:flex md:gap-6 md:p-6">
      <TemaDaPessoa preferencia={(eu as { tema?: "claro" | "escuro" | "sistema" }).tema ?? "claro"} />
      <aside className="sticky top-6 hidden h-[calc(100vh-48px)] shrink-0 flex-col gap-2 overflow-y-auto md:flex">
        <SidebarDaPlataforma comSino />
      </aside>

      <div className="flex items-center justify-between gap-3 p-4 pb-0 md:hidden">
        <div className="flex items-center gap-3">
          <SeloGiro />
          <div className="flex flex-col">
            <span className="text-heading">Giro</span>
            <span className="text-caption text-ink-muted">Painel da plataforma</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <SinoDoPainel />
          <IconButton aria-label="Abrir menu" icone={<Icone de={Menu} />} onClick={() => setGaveta(true)} />
        </div>
      </div>
      <Gaveta aberta={gaveta} aoFechar={() => setGaveta(false)} />

      <main className="min-w-0 flex-1 p-4 pb-[104px] md:p-0">{children}</main>
      <BarraInferior />
    </div>
  );
}
