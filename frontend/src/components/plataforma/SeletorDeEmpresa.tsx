"use client";

import { useQuery } from "@tanstack/react-query";
import { ChevronDown } from "lucide-react";
import { useId, useState } from "react";
import { Icone } from "@/design-system";
import { plataforma, type EmpresaDaLista } from "@/lib/api";
import { useAtrasado } from "@/lib/atrasado";
import { mensagemDoErro } from "@/lib/erros";
import { nomeDaEmpresa } from "@/lib/painel-plataforma";

// Filtro "Empresa" da Auditoria (docs/api/plataforma.md, "Auditoria da plataforma · leva 1"): não há rota de lista própria;
// a busca é GET empresas/?busca=&ordem=nome (nome, subdomínio ou CNPJ) e só a primeira página vem. Quando há mais, a tela avisa.

type OpcoesProps = {
  empresas: Pick<EmpresaDaLista, "id" | "nome_exibicao" | "cnpj">[];
  selecionada?: number;
  haMais: boolean;
  busca: string;
  aoEscolher: (id: number | null) => void;
};

/** A lista de opções: "Todas as empresas" primeiro, depois as achadas. Com mais páginas, diz que a lista foi cortada e pede para digitar. */
export function OpcoesDeEmpresa({
  empresas,
  selecionada,
  haMais,
  busca,
  aoEscolher,
}: OpcoesProps) {
  const item = (marcada: boolean) =>
    `flex min-h-11 w-full items-center rounded-md px-3 text-left text-body hover:bg-surface-sunken ${marcada ? "font-semibold" : ""}`;
  return (
    <ul
      role="listbox"
      aria-label="Empresas"
      className="m-0 flex max-h-[288px] list-none flex-col gap-1 overflow-y-auto p-0"
    >
      <li role="option" aria-selected={selecionada === undefined}>
        <button
          type="button"
          className={item(selecionada === undefined)}
          onClick={() => aoEscolher(null)}
        >
          Todas as empresas
        </button>
      </li>
      {empresas.map((e) => (
        <li key={e.id} role="option" aria-selected={e.id === selecionada}>
          <button
            type="button"
            className={item(e.id === selecionada)}
            onClick={() => aoEscolher(e.id)}
          >
            {e.nome_exibicao ?? `Dados apagados · ${nomeDaEmpresa(e)}`}
          </button>
        </li>
      ))}
      {empresas.length === 0 && (
        <li className="px-3 py-2 text-caption text-ink-muted">
          {busca ? "Nenhuma empresa com essa busca." : "Nenhuma empresa."}
        </li>
      )}
      {haMais && (
        <li className="px-3 py-2 text-caption text-ink-muted">
          Há mais empresas. Digite o nome, o subdomínio ou o CNPJ para achar a
          que você procura.
        </li>
      )}
    </ul>
  );
}

function Busca({
  empresaId,
  aoEscolher,
}: {
  empresaId?: number;
  aoEscolher: (id: number | null) => void;
}) {
  const [texto, setTexto] = useState("");
  const busca = useAtrasado(texto.trim());
  const consulta = useQuery({
    queryKey: ["plataforma", "empresas", "filtro", busca],
    queryFn: () =>
      plataforma.empresas({ busca: busca || undefined, ordem: "nome" }),
    placeholderData: (anterior) => anterior,
  });
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <label htmlFor={id} className="sr-only">
        Buscar empresa
      </label>
      <input
        id={id}
        type="search"
        autoComplete="off"
        value={texto}
        onChange={(ev) => setTexto(ev.target.value)}
        placeholder="Nome, subdomínio ou CNPJ"
        className="wl-input"
      />
      {consulta.isError && (
        <p role="alert" className="m-0 text-caption">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {consulta.isPending && (
        <p className="m-0 text-caption text-ink-muted" aria-busy="true">
          Carregando as empresas…
        </p>
      )}
      {consulta.data && (
        <OpcoesDeEmpresa
          empresas={consulta.data.resultados}
          selecionada={empresaId}
          haMais={consulta.data.proximo !== null}
          busca={busca}
          aoEscolher={aoEscolher}
        />
      )}
    </div>
  );
}

/** Desktop: botão "Empresa: todas" que abre o painel de busca. */
export function SeletorDeEmpresa({
  empresaId,
  rotulo,
  aoEscolher,
}: {
  empresaId?: number;
  rotulo: string;
  aoEscolher: (id: number | null) => void;
}) {
  const [aberto, setAberto] = useState(false);
  const painel = useId();
  return (
    <div className="relative">
      <button
        type="button"
        className="wl-btn wl-btn--sm"
        aria-haspopup="listbox"
        aria-expanded={aberto}
        aria-controls={painel}
        onClick={() => setAberto((a) => !a)}
      >
        Empresa: {rotulo}
        <Icone de={ChevronDown} />
      </button>
      {aberto && (
        <div
          id={painel}
          className="absolute right-0 z-20 mt-2 w-[320px] rounded-lg border border-line bg-surface p-3 shadow-lg"
        >
          <Busca
            empresaId={empresaId}
            aoEscolher={(id) => {
              setAberto(false);
              aoEscolher(id);
            }}
          />
        </div>
      )}
    </div>
  );
}

/** Gaveta do celular: o mesmo campo de busca, sem o botão. */
export function SeletorDeEmpresaEmbutido({
  empresaId,
  aoEscolher,
}: {
  empresaId?: number;
  aoEscolher: (id: number | null) => void;
}) {
  return (
    <div className="flex flex-col gap-2">
      <span className="wl-field__label">Empresa</span>
      <Busca empresaId={empresaId} aoEscolher={aoEscolher} />
    </div>
  );
}
