import Link from "next/link";
import { CelulaDupla, ProgressBar, StatusBadge, type ColunaTabela } from "@/design-system";
import type { EmpresaDaLista } from "@/lib/api";
import { iniciaisDaEmpresa, nomeDaEmpresa, tomDaSituacao, ultimoAcesso } from "@/lib/painel-plataforma";

/** Empresa, com as iniciais no lugar do logo (AUD-08: a apagada mostra o CNPJ). */
function Empresa({ e }: { e: EmpresaDaLista }) {
  return (
    <span className="flex items-center gap-3 whitespace-nowrap">
      <span aria-hidden="true" className="grid size-9 shrink-0 place-items-center rounded-md bg-surface-sunken text-caption font-semibold">
        {iniciaisDaEmpresa(e)}
      </span>
      <span>
        <CelulaDupla principal={nomeDaEmpresa(e)} secundaria={e.apagada ? "Dados apagados" : e.subdominio} />
      </span>
    </span>
  );
}

/** "86 de 150" com a barra; sem limite (ilimitado), só o número; empresa apagada (sem uso), "—". */
function UsoDeVeiculos({ e }: { e: EmpresaDaLista }) {
  if (!e.uso) return <span className="wl-cell-sub">—</span>;
  const { veiculos, limite_veiculos: limite } = e.uso;
  if (limite === null) return <span className="wl-cell-sub">{veiculos} veículos</span>;
  return (
    <span className="flex max-w-[140px] flex-col gap-1">
      <ProgressBar rotulo={`Veículos de ${nomeDaEmpresa(e)}`} valor={limite > 0 ? (veiculos / limite) * 100 : 0} />
      <span className="wl-cell-sub">
        {veiculos} de {limite}
      </span>
    </span>
  );
}

const Situacao = ({ e }: { e: EmpresaDaLista }) => (
  <StatusBadge tom={tomDaSituacao(e.situacao.tom)} compacto>
    {e.situacao.rotulo}
  </StatusBadge>
);

const Abrir = ({ e }: { e: EmpresaDaLista }) => (
  <Link href={`/plataforma/empresas/${e.id}`} aria-label={`Abrir ${nomeDaEmpresa(e)}`} className="wl-btn wl-btn--quiet wl-btn--sm">
    Abrir
  </Link>
);

const PLANO: ColunaTabela<EmpresaDaLista> = { chave: "plano", titulo: "Plano", celula: (e) => e.plano?.nome ?? "—" };
const EMPRESA: ColunaTabela<EmpresaDaLista> = { chave: "empresa", titulo: "Empresa", celula: (e) => <Empresa e={e} /> };
const USO: ColunaTabela<EmpresaDaLista> = { chave: "uso", titulo: "Uso de veículos", celula: (e) => <UsoDeVeiculos e={e} /> };
const SITUACAO: ColunaTabela<EmpresaDaLista> = { chave: "situacao", titulo: "Situação", celula: (e) => <Situacao e={e} /> };
const ABRIR: ColunaTabela<EmpresaDaLista> = { chave: "abrir", titulo: "", celula: (e) => <Abrir e={e} /> };

/** Colunas da lista da Visão geral (`Plataforma-Desktop`). */
export const COLUNAS_RESUMIDAS: ColunaTabela<EmpresaDaLista>[] = [EMPRESA, PLANO, USO, SITUACAO, ABRIR];

/** Colunas da lista Empresas (`Plat-Empresas`): mais a estrutura e o último acesso. */
export const COLUNAS_COMPLETAS: ColunaTabela<EmpresaDaLista>[] = [
  EMPRESA,
  PLANO,
  USO,
  {
    chave: "estrutura",
    titulo: "Estrutura",
    celula: (e) => <span className="wl-cell-sub">{e.uso ? `${e.uso.filiais} ${e.uso.filiais === 1 ? "filial" : "filiais"} · ${e.uso.usuarios} ${e.uso.usuarios === 1 ? "usuário" : "usuários"}` : "—"}</span>,
  },
  SITUACAO,
  { chave: "ultimo_acesso_em", titulo: "Último acesso", celula: (e) => <span className="wl-cell-sub">{ultimoAcesso(e.ultimo_acesso_em)}</span> },
  ABRIR,
];
