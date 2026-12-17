"use client";

import { ExternalLink, ImagePlus, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState, type DragEvent } from "react";
import { Button, Dialogo, Icone } from "@/design-system";
import { demandas as api, type ImagemDaDemanda } from "@/lib/api";
import { imagensDaColagem, problemaDaImagem, tamanhoLegivel, TIPOS_DE_IMAGEM } from "@/lib/demandas";
import { mensagemDoErro } from "@/lib/erros";
import { dataCurta } from "@/lib/formatos";

// Imagens de referência da demanda (Plat-Demanda-Nova e Plat-Demanda-Detalhe, PLT-24): miniaturas em grade, a última
// casa para adicionar (escolher, arrastar ou colar um print com Ctrl+V; no celular, abre a câmera) e a imagem grande ao
// clicar. Na demanda que já existe, cada imagem vai na hora para a API; na nova, espera a demanda ser criada.

type Miniatura = { chave: string; nome: string; src: string | null; enviando?: boolean };

/** A grade (`.thumbs` da tela): miniaturas e a casa de adicionar. Só mostra; quem usa decide o que fazer. */
function GradeDeImagens({ itens, podeAdicionar, aoAdicionar, aoAbrir, erro }: { itens: Miniatura[]; podeAdicionar: boolean; aoAdicionar: (arquivos: File[]) => void; aoAbrir: (chave: string) => void; erro: string | null }) {
  const [sobre, setSobre] = useState(false);
  const entrada = useRef<HTMLInputElement>(null);
  const soltar = (e: DragEvent<HTMLElement>) => {
    e.preventDefault();
    setSobre(false);
    const arquivos = Array.from(e.dataTransfer.files).filter((f) => f.type.startsWith("image/"));
    if (arquivos.length) aoAdicionar(arquivos);
  };
  return (
    <div className="flex flex-col gap-2">
      <ul className="m-0 grid list-none grid-cols-2 gap-2.5 p-0 md:grid-cols-4">
        {itens.map((m) => (
          <li key={m.chave} className="min-w-0">
            <button type="button" disabled={m.enviando || !m.src} onClick={() => aoAbrir(m.chave)} className="group flex w-full flex-col gap-1 border-0 bg-transparent p-0 text-left" aria-label={`Ver ${m.nome}`}>
              <span className="relative block aspect-[4/3] w-full overflow-hidden rounded-md bg-surface-sunken">
                {m.src && (
                  // eslint-disable-next-line @next/next/no-img-element -- link assinado e temporário, fora do otimizador
                  <img src={m.src} alt="" className="size-full object-cover transition-opacity group-hover:opacity-90" />
                )}
                {m.enviando && (
                  <span className="absolute inset-0 grid place-items-center bg-surface/70 text-caption text-ink">
                    <span className="inline-flex items-center gap-1.5">
                      <Icone de={LoaderCircle} className="size-4 animate-spin" /> Enviando
                    </span>
                  </span>
                )}
              </span>
              <span className="truncate text-[12px] text-ink-muted" title={m.nome}>
                {m.nome}
              </span>
            </button>
          </li>
        ))}
        {podeAdicionar && (
          <li className="min-w-0">
            <label
              onDragOver={(e) => {
                e.preventDefault();
                setSobre(true);
              }}
              onDragLeave={() => setSobre(false)}
              onDrop={soltar}
              className={`flex aspect-[4/3] w-full cursor-pointer flex-col items-center justify-center gap-1 rounded-md px-2 text-center text-[12px] leading-4 text-ink-muted shadow-[inset_0_0_0_1.5px_var(--line)] hover:bg-surface-sunken ${sobre ? "bg-surface-sunken ring-2 ring-focus" : ""}`}
            >
              <Icone de={ImagePlus} className="size-5 text-ink" />
              <span className="font-medium text-ink">Adicionar</span>
              <span className="hidden md:block">Arraste, cole ou escolha</span>
              <span>PNG, JPG ou WebP · até 10 MB</span>
              <input
                ref={entrada}
                type="file"
                multiple
                accept={TIPOS_DE_IMAGEM.join(",")}
                className="sr-only"
                aria-label="Adicionar imagens de referência"
                onChange={(e) => {
                  const arquivos = Array.from(e.target.files ?? []);
                  if (entrada.current) entrada.current.value = "";
                  if (arquivos.length) aoAdicionar(arquivos);
                }}
              />
            </label>
          </li>
        )}
      </ul>
      {erro && (
        <p role="alert" className="m-0 text-caption text-critical-ink">
          {erro}
        </p>
      )}
    </div>
  );
}

/** Ctrl+V na página: as imagens coladas entram na demanda. Texto colado segue normal. */
function useColarImagens(ativo: boolean, aoColar: (arquivos: File[]) => void) {
  const ultimo = useRef(aoColar);
  useEffect(() => {
    ultimo.current = aoColar;
  });
  useEffect(() => {
    if (!ativo) return;
    const colar = (e: ClipboardEvent) => {
      const arquivos = imagensDaColagem(e.clipboardData);
      if (!arquivos.length) return;
      e.preventDefault();
      ultimo.current(arquivos);
    };
    document.addEventListener("paste", colar);
    return () => document.removeEventListener("paste", colar);
  }, [ativo]);
}

/** Separa o que pode ir do que não pode, com a primeira recusa como mensagem. */
function conferir(arquivos: File[]): { aceitos: File[]; erro: string | null } {
  const aceitos: File[] = [];
  let erro: string | null = null;
  for (const f of arquivos) {
    const problema = problemaDaImagem(f);
    if (problema) erro ??= `${f.name}: ${problema}`;
    else aceitos.push(f);
  }
  return { aceitos, erro };
}

/**
 * O link assinado muda a cada leitura da demanda (a página relê a cada minuto); trocar o `src` baixaria a imagem de
 * novo. Fica o primeiro link de cada imagem até faltar 1 minuto para ele vencer.
 */
function useLinksEstaveis(imagens: readonly ImagemDaDemanda[]): Map<number, string | null> {
  const guardados = useRef(new Map<number, { url: string | null; expira: number }>());
  const agora = Date.now();
  const links = new Map<number, string | null>();
  for (const i of imagens) {
    const antigo = guardados.current.get(i.id);
    const expira = i.url_expira_em ? new Date(i.url_expira_em).getTime() : 0;
    const usar = antigo && antigo.url && antigo.expira - agora > 60_000 ? antigo : { url: i.url, expira };
    links.set(i.id, usar.url);
  }
  useEffect(() => {
    for (const i of imagens) {
      const antigo = guardados.current.get(i.id);
      const expira = i.url_expira_em ? new Date(i.url_expira_em).getTime() : 0;
      if (!antigo || !antigo.url || antigo.expira - Date.now() <= 60_000) guardados.current.set(i.id, { url: i.url, expira });
    }
  }, [imagens]);
  return links;
}

/** A imagem grande, com o nome, quem enviou e as ações. */
function ImagemAberta({ nome, src, detalhe, ocupado, aoTirar, aoFechar }: { nome: string; src: string; detalhe: string; ocupado?: boolean; aoTirar?: () => void; aoFechar: () => void }) {
  return (
    <Dialogo
      aberto
      tamanho="amplo"
      aoFechar={aoFechar}
      titulo={nome}
      descricao={detalhe}
      acoes={
        <>
          {aoTirar && (
            <Button variante="quieto" disabled={ocupado} onClick={aoTirar}>
              Tirar da demanda
            </Button>
          )}
          <a href={src} target="_blank" rel="noreferrer" className="wl-btn no-underline">
            <Icone de={ExternalLink} /> Abrir em nova aba
          </a>
          <Button variante="solido" onClick={aoFechar}>
            Fechar
          </Button>
        </>
      }
    >
      {/* eslint-disable-next-line @next/next/no-img-element -- link assinado e temporário, fora do otimizador */}
      <img src={src} alt={nome} className="mx-auto block max-h-[70vh] max-w-full rounded-md object-contain" />
    </Dialogo>
  );
}

/** Na demanda que já existe: cada imagem vai na hora, uma por vez, e a lista volta da API. */
export function ImagensDaDemanda({ codigo, imagens, travado, aoMudar }: { codigo: string; imagens: readonly ImagemDaDemanda[]; travado: boolean; aoMudar: (mensagem?: string) => void }) {
  const [fila, setFila] = useState<{ chave: string; nome: string; previa: string }[]>([]);
  const [erro, setErro] = useState<string | null>(null);
  const [aberta, setAberta] = useState<number | null>(null);
  const [tirando, setTirando] = useState(false);
  const links = useLinksEstaveis(imagens);

  const adicionar = async (arquivos: File[]) => {
    const { aceitos, erro: recusa } = conferir(arquivos);
    setErro(recusa);
    if (!aceitos.length) return;
    const novos = aceitos.map((f, i) => ({ arquivo: f, chave: `${Date.now()}-${i}`, nome: f.name, previa: URL.createObjectURL(f) }));
    setFila((atual) => [...atual, ...novos.map(({ chave, nome, previa }) => ({ chave, nome, previa }))]);
    let enviadas = 0;
    for (const n of novos) {
      try {
        await api.anexarImagem(codigo, n.arquivo);
        enviadas += 1;
      } catch (falha) {
        setErro(`${n.nome}: ${mensagemDoErro(falha)}`);
      } finally {
        URL.revokeObjectURL(n.previa);
        setFila((atual) => atual.filter((x) => x.chave !== n.chave));
      }
    }
    if (enviadas) aoMudar(enviadas === 1 ? "Imagem anexada." : `${enviadas} imagens anexadas.`);
  };

  useColarImagens(!travado, (arquivos) => void adicionar(arquivos));

  const atual = imagens.find((i) => i.id === aberta);
  const srcAberta = atual ? links.get(atual.id) : null;
  const itens: Miniatura[] = [...imagens.map((i) => ({ chave: String(i.id), nome: i.nome, src: links.get(i.id) ?? null })), ...fila.map((f) => ({ chave: f.chave, nome: f.nome, src: f.previa, enviando: true }))];

  return (
    <>
      <GradeDeImagens itens={itens} podeAdicionar={!travado} aoAdicionar={(a) => void adicionar(a)} aoAbrir={(chave) => setAberta(Number(chave))} erro={erro} />
      {atual && srcAberta && (
        <ImagemAberta
          nome={atual.nome}
          src={srcAberta}
          detalhe={`${atual.enviada_por.nome} · ${dataCurta(atual.criado_em)} · ${tamanhoLegivel(atual.tamanho)}`}
          ocupado={tirando}
          aoFechar={() => setAberta(null)}
          aoTirar={
            travado
              ? undefined
              : async () => {
                  setTirando(true);
                  try {
                    const r = await api.tirarImagem(codigo, atual.id);
                    setAberta(null);
                    aoMudar(r.mensagem);
                  } catch (falha) {
                    setErro(mensagemDoErro(falha));
                  } finally {
                    setTirando(false);
                  }
                }
          }
        />
      )}
    </>
  );
}

/** Na demanda nova: as imagens ficam aqui até a demanda ser criada; quem cria envia depois (`NovaDemanda`). */
export function ImagensDaNovaDemanda({ arquivos, aoMudar }: { arquivos: File[]; aoMudar: (arquivos: File[]) => void }) {
  const [erro, setErro] = useState<string | null>(null);
  const [aberta, setAberta] = useState<number | null>(null);
  const [previas, setPrevias] = useState<string[]>([]);

  useEffect(() => {
    const urls = arquivos.map((f) => URL.createObjectURL(f));
    setPrevias(urls);
    return () => urls.forEach((u) => URL.revokeObjectURL(u));
  }, [arquivos]);

  const adicionar = (novos: File[]) => {
    const { aceitos, erro: recusa } = conferir(novos);
    setErro(recusa);
    if (aceitos.length) aoMudar([...arquivos, ...aceitos]);
  };
  useColarImagens(true, adicionar);

  const atual = aberta !== null ? arquivos[aberta] : undefined;
  return (
    <>
      <GradeDeImagens itens={arquivos.map((f, i) => ({ chave: String(i), nome: f.name, src: previas[i] ?? null }))} podeAdicionar aoAdicionar={adicionar} aoAbrir={(chave) => setAberta(Number(chave))} erro={erro} />
      {atual && aberta !== null && previas[aberta] && (
        <ImagemAberta
          nome={atual.name}
          src={previas[aberta]}
          detalhe={`${tamanhoLegivel(atual.size)} · vai junto quando a demanda for criada`}
          aoFechar={() => setAberta(null)}
          aoTirar={() => {
            aoMudar(arquivos.filter((_, i) => i !== aberta));
            setAberta(null);
          }}
        />
      )}
    </>
  );
}
