"use client";

import { useQueryClient, type QueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { importacao, type Importacao, type LinhaDaImportacao, type StatusDaLinha } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";

/** IMP-11: a API aceita corrigir linha `pronta`, `com_erro` e `ja_cadastrado` (importação `validada` ou `concluida`). */
export const linhaEditavel = (l: Pick<LinhaDaImportacao, "status">): boolean => l.status === "pronta" || l.status === "com_erro" || l.status === "ja_cadastrado";

/** Quanto a pessoa precisa ficar sem digitar para o campo salvar sozinho. Os testes encurtam este prazo. */
export const salvamento = { atrasoMs: 1000, salvoVisivelMs: 2500 };

/** Troca a linha devolvida pela API em todas as listas de linhas já em cache, sem refazer a consulta: a tabela não pisca e o foco fica onde está. */
export function guardarLinha(cliente: QueryClient, importacaoId: number, nova: LinhaDaImportacao): void {
  for (const [chave, lista] of cliente.getQueriesData<LinhaDaImportacao[]>({ queryKey: ["importacao", "linhas", importacaoId] })) {
    if (!Array.isArray(lista)) continue;
    if (lista.some((x) => x.numero === nova.numero)) {
      cliente.setQueryData(chave, lista.map((x) => (x.numero === nova.numero ? nova : x)));
    } else if (chave[3] === "celular" && chave[4] === nova.status) {
      // Linha que acabou de passar a erro (ou a "já cadastrado") entra na lista do celular, no lugar certo.
      cliente.setQueryData(chave, [...lista, nova].sort((a, b) => a.numero - b.numero));
    }
  }
}

/** A linha tirada da importação sai de todas as listas em cache (a tabela e os blocos do celular), sem refazer nenhuma consulta. */
export function removerLinha(cliente: QueryClient, importacaoId: number, numero: number): void {
  for (const [chave, lista] of cliente.getQueriesData<LinhaDaImportacao[]>({ queryKey: ["importacao", "linhas", importacaoId] })) {
    if (Array.isArray(lista)) cliente.setQueryData(chave, lista.filter((x) => x.numero !== numero));
  }
}

/** Quantos salvamentos estão em andamento (em toda a tela): o refresh em segundo plano espera todos terminarem para não passar por cima de uma resposta mais nova. */
let emVoo = 0;

/**
 * A API reconfere as OUTRAS linhas com a mesma placa, chassi ou CPF (a chave antiga e a nova) a cada correção, e elas podem mudar de situação.
 * Depois de salvar, busca de novo as linhas em segundo plano e troca no cache só as que mudaram (as que a pessoa já tem à vista continuam no lugar e no foco).
 * Linha que passou a entrar no filtro (ex.: acabou de ficar com erro) é acrescentada; nenhuma sai antes de a pessoa trocar de filtro.
 */
export async function atualizarLinhasEmSegundoPlano(cliente: QueryClient, importacaoId: number): Promise<void> {
  const caches = cliente.getQueriesData<LinhaDaImportacao[]>({ queryKey: ["importacao", "linhas", importacaoId] });
  await Promise.all(
    caches.map(async ([chave, antigas]) => {
      if (!Array.isArray(antigas)) return;
      const filtro = chave[3] === "celular" ? (chave[4] as StatusDaLinha) : chave[3] === "todas" ? undefined : (chave[3] as StatusDaLinha);
      let novas: LinhaDaImportacao[];
      try {
        novas = await importacao.linhas(importacaoId, filtro);
      } catch {
        return;
      }
      if (emVoo > 0) return;
      cliente.setQueryData<LinhaDaImportacao[]>(chave, (atuais) => {
        if (!Array.isArray(atuais)) return atuais;
        const porNumero = new Map(novas.map((n) => [n.numero, n]));
        const tinha = new Set(atuais.map((a) => a.numero));
        const mesclada = atuais.map((a) => {
          const nova = porNumero.get(a.numero);
          // Só troca a linha que mudou de verdade: o objeto igual fica como está e a linha não renderiza de novo.
          return nova && JSON.stringify(nova) !== JSON.stringify(a) ? nova : a;
        });
        // Linha tirada da importação (`ignorada`) não volta para a tabela.
        for (const n of novas) if (!tinha.has(n.numero) && n.status !== "ignorada") mesclada.push(n);
        return mesclada.sort((a, b) => a.numero - b.numero);
      });
    }),
  );
}

type Marcas = { ocupados: Record<number, string[]>; salvo: Record<number, boolean> };
type Painel = { marcar: (numero: number, campo: string, ocupado: boolean) => void; salvou: (numero: number) => void; marcas: Marcas };
const Contexto = createContext<Painel | null>(null);

/** Guarda, por linha, se algum campo está esperando para salvar ou salvando, e se acabou de salvar: o "Salvando…" e o "Salvo" da linha. */
export function EstadoDasLinhas({ children }: { children: ReactNode }) {
  const [marcas, setMarcas] = useState<Marcas>({ ocupados: {}, salvo: {} });
  const relogios = useRef<Record<number, ReturnType<typeof setTimeout>>>({});
  const marcar = useCallback((numero: number, campo: string, ocupado: boolean) => {
    setMarcas((m) => {
      const atuais = m.ocupados[numero] ?? [];
      if (atuais.includes(campo) === ocupado) return m;
      const novos = ocupado ? [...atuais, campo] : atuais.filter((c) => c !== campo);
      return { ...m, ocupados: { ...m.ocupados, [numero]: novos }, salvo: ocupado ? { ...m.salvo, [numero]: false } : m.salvo };
    });
  }, []);
  const salvou = useCallback((numero: number) => {
    setMarcas((m) => (m.salvo[numero] ? m : { ...m, salvo: { ...m.salvo, [numero]: true } }));
    clearTimeout(relogios.current[numero]);
    relogios.current[numero] = setTimeout(() => setMarcas((m) => ({ ...m, salvo: { ...m.salvo, [numero]: false } })), salvamento.salvoVisivelMs);
  }, []);
  useEffect(() => {
    const r = relogios.current;
    return () => Object.values(r).forEach(clearTimeout);
  }, []);
  const valor = useMemo(() => ({ marcar, salvou, marcas }), [marcar, salvou, marcas]);
  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

/** "Salvando…" enquanto a pessoa digita ou a API confere; "Salvo" por um instante depois. Discreto, ao lado da situação da linha. */
export function EstadoDaLinha({ numero }: { numero: number }) {
  const painel = useContext(Contexto);
  const ocupada = (painel?.marcas.ocupados[numero]?.length ?? 0) > 0;
  const salvo = Boolean(painel?.marcas.salvo[numero]);
  return (
    <span role="status" aria-live="polite" className="text-caption text-ink-muted">
      {ocupada ? "Salvando…" : salvo ? "Salvo" : ""}
    </span>
  );
}

const CLASSES = {
  celula: "wl-input wl-mono !h-[34px] !px-2.5 !text-[14px] max-md:!h-[44px] max-md:!w-full",
  painel: "wl-input !h-[40px] !w-full !px-3 !text-[14px] max-md:!h-[44px]",
} as const;

/**
 * Campo de uma linha da conferência (IMP-11). Guarda o texto localmente: digitar não mexe no resto da tela, o campo não perde o foco nem o cursor.
 * Salva sozinho quando a pessoa para de digitar (`salvamento.atrasoMs`); sair do campo e o Enter salvam na hora. Voltar a digitar cancela o salvamento marcado.
 * Um pedido por vez por campo: se a pessoa continua digitando durante um envio, o texto mais novo vai depois da resposta, e resposta atrasada não sobrescreve nada.
 * A resposta troca só aquela linha no cache; contagens e resumo da importação são recarregados em segundo plano. A cor de erro da célula só aparece ao sair do campo.
 */
export function CampoDaLinha({ imp, linha, campo, variante = "celula", largura, rotulo }: { imp: Importacao; linha: LinhaDaImportacao; campo: string; variante?: keyof typeof CLASSES; largura?: number; rotulo: string }) {
  const cliente = useQueryClient();
  const painel = useContext(Contexto);
  const numero = linha.numero;
  const doServidor = linha.dados[campo] ?? "";
  const [valor, setValor] = useState(doServidor);
  const [emEdicao, setEmEdicao] = useState(false);
  const [ocupado, setOcupado] = useState(false);
  const [falha, setFalha] = useState<unknown>(null);
  /** O que a API já tem (ou está recebendo) para este campo. */
  const enviado = useRef(doServidor);
  const servidor = useRef(doServidor);
  servidor.current = doServidor;
  const atual = useRef(doServidor);
  const focado = useRef(false);
  const relogio = useRef<ReturnType<typeof setTimeout> | null>(null);
  const voando = useRef(false);
  const depois = useRef(false);
  const ordem = useRef(0);
  const aplicada = useRef(0);
  const comErro = linha.status === "com_erro" && linha.erros.some((e) => e.campo === campo);

  // Mudança que veio de fora (a API normalizou o texto, outra edição): só entra quando a pessoa não está digitando aqui.
  useEffect(() => {
    if (!focado.current && doServidor !== enviado.current) {
      enviado.current = doServidor;
      atual.current = doServidor;
      setValor(doServidor);
    }
  }, [doServidor]);

  function parar() {
    if (relogio.current) clearTimeout(relogio.current);
    relogio.current = null;
  }

  function enviar() {
    parar();
    const v = atual.current.trim();
    if (v === enviado.current.trim()) {
      if (!voando.current) painel?.marcar(numero, campo, false);
      return;
    }
    // Um pedido por vez: o texto mais novo espera a resposta do que já foi (a API recebe na ordem em que a pessoa digitou).
    if (voando.current) {
      depois.current = true;
      return;
    }
    voando.current = true;
    emVoo += 1;
    setOcupado(true);
    enviado.current = v;
    const minha = ++ordem.current;
    painel?.marcar(numero, campo, true);
    let salvou = false;
    importacao
      .corrigir(imp.id, numero, { [campo]: v })
      .then(async (nova) => {
        setFalha(null);
        salvou = true;
        // Resposta atrasada (de um envio anterior ao último já aplicado) é ignorada.
        if (minha > aplicada.current) {
          aplicada.current = minha;
          guardarLinha(cliente, imp.id, nova);
          await cliente.invalidateQueries({ queryKey: ["importacao"], predicate: (q) => q.queryKey[1] !== "linhas" });
        }
        painel?.salvou(numero);
      })
      .catch((e: unknown) => {
        enviado.current = servidor.current;
        setFalha(e);
      })
      .finally(() => {
        emVoo -= 1;
        voando.current = false;
        setOcupado(false);
        if (depois.current) {
          depois.current = false;
          enviar();
        } else {
          painel?.marcar(numero, campo, false);
          // Outras linhas podem ter mudado de situação (placa, chassi ou CPF repetidos): busca em segundo plano e troca só as que mudaram.
          if (salvou) void atualizarLinhasEmSegundoPlano(cliente, imp.id);
        }
      });
  }
  const enviarAgora = useRef(enviar);
  enviarAgora.current = enviar;

  // Saiu da tela com texto ainda esperando para salvar (mudou de filtro, por exemplo): salva antes de ir.
  useEffect(
    () => () => {
      if (relogio.current) enviarAgora.current();
    },
    [],
  );

  return (
    <>
      <input
        className={`${CLASSES[variante]} ${comErro && !emEdicao ? "!border-critical" : ""}`}
        style={largura && variante === "celula" ? { width: largura } : undefined}
        aria-label={rotulo}
        aria-invalid={comErro && !emEdicao ? true : undefined}
        aria-busy={ocupado || undefined}
        value={valor}
        onChange={(e) => {
          const v = e.target.value;
          setValor(v);
          atual.current = v;
          parar();
          if (v.trim() === enviado.current.trim()) {
            if (!voando.current) painel?.marcar(numero, campo, false);
            return;
          }
          painel?.marcar(numero, campo, true);
          relogio.current = setTimeout(() => enviarAgora.current(), salvamento.atrasoMs);
        }}
        onFocus={() => {
          focado.current = true;
          setEmEdicao(true);
        }}
        onBlur={() => {
          focado.current = false;
          setEmEdicao(false);
          enviar();
        }}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            enviar();
          }
        }}
      />
      {falha != null && (
        <span role="alert" className="mt-1 block text-caption text-critical-ink">
          {mensagemDoErro(falha)}
        </span>
      )}
    </>
  );
}
