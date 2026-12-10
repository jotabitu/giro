"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Laptop, LogOut, Smartphone, KeyRound, ShieldCheck, Camera } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Avatar, Button, Icone, LigaDesliga, LinhaDeLista, ListaDeLinhas, SeletorDeTema, StatusBadge, TextField } from "@/design-system";
import { useReconfirmar2fa } from "@/components/acesso/useReconfirmar2fa";
import { perfil, type AparelhoConectado, type Eu, type FormaDeTratamento, type TemaDaPessoa } from "@/lib/api";
import { mensagemDoErro, campoDoErro } from "@/lib/erros";
import { mascaraCelular, soDigitos } from "@/lib/formatos";
import { linhaDaSenha, linhaDasDuasEtapas, linhaDoAparelho, nomeDoAparelho, nomeNoCelular, opcoesDaForma, perfilDaTela, quandoDaAtividade, rotuloDoApelido, TEXTO_DOS_AVISOS } from "@/lib/perfil";
import { CHAVE_DO_EU, useSessao } from "@/lib/sessao";
import { Confirmacao } from "@/components/financeiro/Comuns";
import { GerenciarDuasEtapas, TrocarEmail, TrocarSenha } from "./DialogosDoPerfil";

// Referência: docs/telas/html/Perfil-Desktop.dc.html e Perfil-Mobile.dc.html. Regras: USR-10 a USR-17. Contrato: docs/api/perfil.md.
// A tela mostra o que a API manda (rótulos do perfil, filiais, datas, aparelhos, frases da atividade); a validação final é a dela.

const CHAVE_APARELHOS = ["perfil", "aparelhos"] as const;
const CHAVE_AVISOS = ["perfil", "avisos"] as const;
const CHAVE_ATIVIDADE = ["perfil", "atividade"] as const;
const TAMANHO_MAXIMO_DA_FOTO = 5 * 1024 * 1024;

const Painel = ({ id, children }: { id?: string; children: React.ReactNode }) => (
  <section id={id} className="wl-panel flex flex-col gap-4 rounded-lg p-4 md:rounded-xl md:p-6">
    {children}
  </section>
);
const Titulo = ({ children }: { children: React.ReactNode }) => <h2 className="m-0 text-section">{children}</h2>;

/** No celular a linha de Segurança abre pela seta (Perfil-Mobile); no desktop a ação é o botão. */
const SetaDaLinha = ({ rotulo, aoAbrir }: { rotulo: string; aoAbrir: () => void }) => (
  <button type="button" aria-label={rotulo} onClick={aoAbrir} className="wl-icon-btn wl-icon-btn--sm md:hidden">
    <Icone de={ChevronRight} />
  </button>
);

function Cabecalho({ eu, aoTrocarFoto, aoRemoverFoto, erroDaFoto, enviandoFoto }: { eu: Eu; aoTrocarFoto: (f: File) => void; aoRemoverFoto: () => void; erroDaFoto: string | null; enviandoFoto: boolean }) {
  const p = perfilDaTela(eu);
  const entrada = useRef<HTMLInputElement>(null);
  return (
    <div className="flex flex-col items-center gap-2 rounded-lg bg-surface px-4 py-6 text-center md:mb-2 md:rounded-none md:bg-transparent md:p-0 md:flex-row md:flex-wrap md:gap-5 md:text-left">
      <Avatar tamanho="lg" iniciais={p.iniciais} fotoUrl={p.foto_url} />
      <div className="min-w-0 md:flex-1 md:basis-[220px]">
        <div className="text-[22px] font-semibold leading-7 md:text-title">{eu.nome}</div>
        <div className="mt-2 flex flex-wrap justify-center gap-2 md:justify-start">
          <StatusBadge tom="marca" compacto>
            {p.rotulo_perfil}
          </StatusBadge>
          <span className="hidden md:inline-flex">
            <StatusBadge tom="neutro" compacto>
              {eu.perfil === "administrador" || eu.perfil === "financeiro" ? "Todas as filiais" : p.rotulo_filiais}
            </StatusBadge>
          </span>
          {eu.dois_fatores.ativo && (
            <StatusBadge tom="sucesso" compacto>
              2FA ativa
            </StatusBadge>
          )}
        </div>
        {erroDaFoto && (
          <p role="alert" className="m-0 mt-2 text-caption text-critical-ink">
            {erroDaFoto}
          </p>
        )}
      </div>
      <div className="mt-1 flex gap-2 md:mt-0">
        <input ref={entrada} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" aria-label="Escolher foto" tabIndex={-1} onChange={(ev) => { const f = ev.target.files?.[0]; if (f) aoTrocarFoto(f); ev.target.value = ""; }} />
        <Button variante="quieto" compacto disabled={enviandoFoto} onClick={() => entrada.current?.click()}>
          <Icone de={Camera} />
          Trocar foto
        </Button>
        {p.foto_url && (
          <Button variante="quieto" compacto onClick={aoRemoverFoto}>
            Remover foto
          </Button>
        )}
      </div>
    </div>
  );
}

/** Meu perfil (`Perfil-Desktop`, `Perfil-Mobile`): dados pessoais, segurança, aparência, avisos e atividade. */
export function MeuPerfil() {
  const { eu, sair } = useSessao();
  const roteador = useRouter();
  const cliente = useQueryClient();
  const p = perfilDaTela(eu);
  const { executar, dialogo } = useReconfirmar2fa();
  const [agora] = useState(() => new Date());

  const [nome, setNome] = useState(eu.nome);
  const [apelido, setApelido] = useState(p.apelido);
  const [forma, setForma] = useState<FormaDeTratamento>(p.forma_de_tratamento);
  const [celular, setCelular] = useState(mascaraCelular(eu.celular ?? ""));
  const [erros, setErros] = useState<Record<string, string>>({});
  const [feito, setFeito] = useState<string | null>(null);
  const [janela, setJanela] = useState<"senha" | "email" | "duas-etapas" | null>(null);
  const [erroDaFoto, setErroDaFoto] = useState<string | null>(null);

  const mudou = nome !== eu.nome || apelido !== p.apelido || forma !== p.forma_de_tratamento || soDigitos(celular) !== soDigitos(eu.celular ?? "");
  const gravarEu = (novo: Eu) => cliente.setQueryData(CHAVE_DO_EU, novo);
  const reler = () => void cliente.invalidateQueries({ queryKey: CHAVE_DO_EU });

  const salvar = useMutation({
    mutationFn: () => perfil.salvarDados({ nome: nome.trim(), apelido: apelido.trim(), celular: soDigitos(celular), forma_de_tratamento: forma }),
    onSuccess: (novo) => {
      gravarEu(novo);
      setErros({});
      setFeito("Dados salvos.");
    },
    onError: (e) => {
      setFeito(null);
      setErros({ nome: campoDoErro(e, "nome") ?? "", apelido: campoDoErro(e, "apelido") ?? "", celular: campoDoErro(e, "celular") ?? "", geral: campoDoErro(e, "nome") || campoDoErro(e, "apelido") || campoDoErro(e, "celular") ? "" : mensagemDoErro(e) });
    },
  });
  const foto = useMutation({
    mutationFn: (arquivo: File) => perfil.trocarFoto(arquivo),
    onSuccess: (novo) => {
      gravarEu(novo);
      setErroDaFoto(null);
    },
    onError: (e) => setErroDaFoto(campoDoErro(e, "arquivo") ?? mensagemDoErro(e)),
  });
  const removerFoto = useMutation({ mutationFn: () => perfil.removerFoto(), onSuccess: reler });
  const tema = useMutation({
    mutationFn: (t: TemaDaPessoa) => perfil.mudarTema(t),
    onMutate: (t) => cliente.setQueryData<Eu>(CHAVE_DO_EU, (v) => (v ? { ...v, tema: t } : v)),
    onError: reler,
  });

  const aparelhos = useQuery({ queryKey: CHAVE_APARELHOS, queryFn: () => perfil.aparelhos() });
  const avisos = useQuery({ queryKey: CHAVE_AVISOS, queryFn: () => perfil.avisos() });
  const atividade = useQuery({ queryKey: CHAVE_ATIVIDADE, queryFn: () => perfil.atividade() });
  const desconectar = useMutation({ mutationFn: (id: number) => perfil.desconectar(id), onSuccess: () => void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }) });
  const sairDosOutros = useMutation({ mutationFn: () => perfil.sairDosOutros(), onSuccess: () => void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }) });
  const mudarAviso = useMutation({ mutationFn: (v: { grupo: Parameters<typeof perfil.mudarAviso>[0]; ligado: boolean }) => perfil.mudarAviso(v.grupo, v.ligado), onSuccess: (r) => cliente.setQueryData(CHAVE_AVISOS, r) });

  // O link do sino leva a `/perfil#avisos`.
  useEffect(() => {
    if (window.location.hash === "#avisos") document.getElementById("avisos")?.scrollIntoView();
  }, []);

  const lista: AparelhoConectado[] = aparelhos.data?.resultados ?? [];
  const outros = lista.filter((a) => !a.atual).length > 0;
  const admin = eu.perfil === "administrador";
  const todasAsFiliais = admin || eu.perfil === "financeiro";
  const linhaSenha = linhaDaSenha(p.senha_trocada_em, agora);
  const linhaSenhaCelular = linhaDaSenha(p.senha_trocada_em, agora, true);
  const grupos = avisos.data?.resultados ?? [];

  return (
    <div className="flex flex-col gap-3 md:gap-6">
      <header className="flex items-center gap-3 md:flex-wrap md:items-end md:gap-4">
        <button type="button" onClick={() => roteador.back()} aria-label="Voltar" className="wl-icon-btn size-11 md:hidden">
          <Icone de={ChevronLeft} />
        </button>
        <div>
          <div className="hidden text-caption text-ink-muted md:block">Sua conta</div>
          <h1 className="text-section md:text-display">Meu perfil</h1>
        </div>
        <button type="button" onClick={() => void sair()} className="wl-btn ml-auto hidden md:inline-flex">
          <Icone de={LogOut} />
          Sair da conta
        </button>
      </header>

      {feito && <Confirmacao>{feito}</Confirmacao>}

      <div className="flex flex-wrap items-start gap-3 md:gap-6">
        <div className="flex w-full min-w-0 flex-[999_1_560px] flex-col gap-3 md:w-auto md:gap-6">
          {/* No celular são dois cartões (identidade e Dados pessoais); no desktop, um painel só. */}
          <section className="wl-panel flex flex-col gap-3 bg-transparent p-0 md:gap-4 md:bg-surface md:p-6">
            <Cabecalho eu={eu} aoTrocarFoto={(f) => (f.size > TAMANHO_MAXIMO_DA_FOTO ? setErroDaFoto("Envie uma foto JPG, PNG ou WebP de até 5 MB.") : foto.mutate(f))} aoRemoverFoto={() => removerFoto.mutate()} erroDaFoto={erroDaFoto} enviandoFoto={foto.isPending} />
            <div className="flex flex-col gap-3 rounded-lg bg-surface p-4 md:gap-4 md:rounded-none md:bg-transparent md:p-0">
            <h2 className="m-0 text-section">Dados pessoais</h2>
            <form
              className="flex flex-col gap-6"
              onSubmit={(ev) => {
                ev.preventDefault();
                if (mudou && !salvar.isPending) salvar.mutate();
              }}
            >
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 md:gap-x-5">
                <TextField cheio rotulo="Nome" value={nome} maxLength={120} onChange={(ev) => setNome(ev.target.value)} erro={erros.nome || (nome.trim() === "" ? "Informe o nome." : undefined)} />
                <TextField cheio rotulo={rotuloDoApelido(forma)} value={apelido} maxLength={30} onChange={(ev) => setApelido(ev.target.value)} dica="Aparece no “Bom dia” do início" erro={erros.apelido || undefined} />
                <label className="wl-field wl-field--cheio">
                  <span className="wl-field__label">Como devemos escrever</span>
                  <select className="wl-input" value={forma} onChange={(ev) => setForma(ev.target.value as FormaDeTratamento)}>
                    {opcoesDaForma(eu.perfil).map((o) => (
                      <option key={o.valor || "sem"} value={o.valor}>
                        {o.rotulo}
                      </option>
                    ))}
                  </select>
                  <span className="wl-field__hint">Ajusta o nome do perfil no menu e no cabeçalho</span>
                </label>
                <div className="wl-field wl-field--cheio">
                  <span className="wl-field__label">E-mail de acesso</span>
                  <div className="flex gap-2">
                    <input className="wl-input min-w-0 flex-1" value={eu.email} readOnly aria-label="E-mail de acesso" />
                    <Button variante="quieto" compacto onClick={() => setJanela("email")}>
                      Trocar
                    </Button>
                  </div>
                  <span className="wl-field__hint">
                    <span className="hidden md:inline">Trocar pede confirmação no e-mail novo</span>
                    <span className="md:hidden">Trocar pede confirmação</span>
                  </span>
                  {p.troca_email_pendente && (
                    <span className="wl-field__hint">
                      Esperando a confirmação em {p.troca_email_pendente.email_novo}.{" "}
                      <button type="button" className="underline" onClick={() => void perfil.cancelarTrocaDeEmail().then(reler)}>
                        Cancelar a troca
                      </button>
                    </span>
                  )}
                </div>
                <TextField cheio mono rotulo="Celular" inputMode="tel" value={celular} onChange={(ev) => setCelular(mascaraCelular(ev.target.value))} dica="Para a equipe falar com você." erro={erros.celular || undefined} />
                <label className="wl-field wl-field--cheio">
                  <span className="wl-field__label">Perfil de acesso</span>
                  <input className="wl-input hidden bg-surface-sunken text-ink-muted md:block" value={p.rotulo_perfil} readOnly aria-label="Perfil de acesso" />
                  <input className="wl-input bg-surface-sunken text-ink-muted md:hidden" value={`${p.rotulo_perfil} · ${todasAsFiliais ? "todas as filiais" : p.rotulo_filiais}`} readOnly aria-label="Perfil de acesso e filiais" />
                  <span className="wl-field__hint">
                    {admin ? (
                      <>
                        Muda em <Link href="/admin/usuarios">Usuários</Link>
                      </>
                    ) : (
                      "Quem muda é o administrador."
                    )}
                  </span>
                </label>
                <label className="wl-field wl-field--cheio hidden md:flex">
                  <span className="wl-field__label">Filiais</span>
                  <input className="wl-input bg-surface-sunken text-ink-muted" value={p.rotulo_filiais} readOnly />
                </label>
              </div>
              {erros.geral && (
                <p role="alert" className="m-0 text-body text-critical-ink">
                  {erros.geral}
                </p>
              )}
              <div className="flex gap-3 md:justify-end">
                <Link href="/" className="wl-btn wl-btn--quiet hidden md:inline-flex">
                  Cancelar
                </Link>
                <div className="flex-1 md:flex-none [&>button]:w-full [&>button]:min-h-[52px] md:[&>button]:w-auto md:[&>button]:min-h-0">
                  <Button type="submit" variante="solido" disabled={!mudou || nome.trim() === "" || salvar.isPending}>
                    {salvar.isPending ? "Salvando…" : "Salvar alterações"}
                  </Button>
                </div>
              </div>
            </form>
            </div>
          </section>

          <Painel>
            <Titulo>Segurança</Titulo>
            <ListaDeLinhas rotulo="Segurança">
              <LinhaDeLista
                icone={<Icone de={KeyRound} />}
                titulo={
                  <>
                    <span className="hidden md:inline">Senha</span>
                    <span className="md:hidden">Trocar senha</span>
                  </>
                }
                apoio={
                  linhaSenha ? (
                    <>
                      <span className="hidden md:inline">{linhaSenha}</span>
                      <span className="md:hidden">{linhaSenhaCelular}</span>
                    </>
                  ) : undefined
                }
                acao={
                  <>
                    <span className="hidden md:inline-flex">
                      <Button variante="quieto" compacto onClick={() => setJanela("senha")}>
                        Trocar senha
                      </Button>
                    </span>
                    <SetaDaLinha rotulo="Trocar senha" aoAbrir={() => setJanela("senha")} />
                  </>
                }
              />
              <LinhaDeLista
                icone={<Icone de={ShieldCheck} />}
                titulo={
                  <>
                    <span className="hidden md:inline">Verificação em duas etapas</span>
                    <span className="md:hidden">Duas etapas</span>
                  </>
                }
                apoio={
                  <>
                    <span className="hidden md:inline">{linhaDasDuasEtapas(eu.dois_fatores, eu.perfil)}</span>
                    <span className="md:hidden">{linhaDasDuasEtapas(eu.dois_fatores, eu.perfil, true)}</span>
                  </>
                }
                acao={
                  <>
                    <span className="hidden items-center gap-2 md:flex">
                      <StatusBadge tom={eu.dois_fatores.ativo ? "sucesso" : "neutro"} compacto>
                        {eu.dois_fatores.ativo ? "Ativa" : "Desligada"}
                      </StatusBadge>
                      <Button variante="quieto" compacto onClick={() => setJanela("duas-etapas")}>
                        Gerenciar
                      </Button>
                    </span>
                    <SetaDaLinha rotulo="Gerenciar as duas etapas" aoAbrir={() => setJanela("duas-etapas")} />
                  </>
                }
              />
            </ListaDeLinhas>
            <h3 className="m-0 hidden text-body-strong md:block">Aparelhos conectados</h3>
            <ListaDeLinhas rotulo="Aparelhos conectados">
              {lista.map((a) => (
                <LinhaDeLista
                  key={a.id}
                  icone={<Icone de={a.tipo === "celular" ? Smartphone : Laptop} />}
                  titulo={
                    <>
                      <span className="hidden md:inline">{nomeDoAparelho(a)}</span>
                      <span className="md:hidden">{nomeNoCelular(a)}</span>
                    </>
                  }
                  apoio={
                    <>
                      <span className="hidden md:inline">{linhaDoAparelho(a, agora)}</span>
                      <span className="md:hidden">{linhaDoAparelho(a, agora, true)}</span>
                    </>
                  }
                  acao={
                    a.atual ? (
                      <span className="hidden md:inline-flex">
                        <StatusBadge tom="neutro" compacto>
                          Este aparelho
                        </StatusBadge>
                      </span>
                    ) : (
                      <Button variante="quieto" compacto onClick={() => desconectar.mutate(a.id)}>
                        Desconectar
                      </Button>
                    )
                  }
                />
              ))}
            </ListaDeLinhas>
            {lista.some((a) => a.cidade) && (
              <p className="m-0 text-caption text-ink-muted">
                <a href="https://db-ip.com" target="_blank" rel="noopener noreferrer" className="text-ink-muted">
                  IP Geolocation by DB-IP
                </a>
              </p>
            )}
            {outros && (
              <div>
                <button type="button" className="wl-btn wl-btn--sm" style={{ background: "var(--critical-soft)", color: "var(--critical-ink)" }} onClick={() => sairDosOutros.mutate()}>
                  Sair de todos os outros aparelhos
                </button>
              </div>
            )}
          </Painel>
        </div>

        <aside className="flex w-full min-w-0 flex-[1_1_320px] flex-col gap-3 md:w-auto md:gap-6">
          <Painel>
            <Titulo>Aparência</Titulo>
            <SeletorDeTema valor={p.tema} aoMudar={(t) => tema.mutate(t)} />
            <p className="m-0 hidden text-caption text-ink-muted md:block">
              Vale só para você. As cores da marca vêm de {admin ? <Link href="/admin/marca">Empresa e marca</Link> : "Empresa e marca"}.
            </p>
          </Painel>

          {grupos.length > 0 && (
            <Painel id="avisos">
              <div>
                <Titulo>Avisos para mim</Titulo>
                <p className="m-0 mt-1 hidden text-caption text-ink-muted md:block">No sino do sistema e no celular</p>
              </div>
              <ListaDeLinhas rotulo="Avisos para mim" compacta>
                {grupos.map((g) => (
                  <LinhaDeLista key={g.grupo} titulo={TEXTO_DOS_AVISOS[g.grupo].titulo} apoio={TEXTO_DOS_AVISOS[g.grupo].apoio} acao={<LigaDesliga compacto rotulo={TEXTO_DOS_AVISOS[g.grupo].titulo} ligado={g.ligado} aoMudar={(ligado) => mudarAviso.mutate({ grupo: g.grupo, ligado })} />} />
                ))}
              </ListaDeLinhas>
            </Painel>
          )}

          <div className="hidden md:block">
            <Painel>
              <Titulo>Atividade recente</Titulo>
              {atividade.data && atividade.data.resultados.length > 0 ? (
                <div>
                  {atividade.data.resultados.map((a) => (
                    <div key={a.id} className="wl-kv">
                      <span>{quandoDaAtividade(a.ocorrido_em, agora)}</span>
                      <span>{a.frase}</span>
                    </div>
                  ))}
                </div>
              ) : (
                atividade.data && <p className="m-0 text-body text-ink-muted">Nada por aqui ainda.</p>
              )}
              {atividade.data?.ver_tudo && (
                <Link href="/admin/auditoria" className="text-caption">
                  Ver tudo na auditoria
                </Link>
              )}
            </Painel>
          </div>
        </aside>
      </div>

      <div className="md:hidden">
        <button type="button" onClick={() => void sair()} className="wl-btn min-h-[52px] w-full text-critical-ink">
          <Icone de={LogOut} />
          Sair da conta
        </button>
      </div>

      {janela === "senha" && <TrocarSenha email={eu.email} aoFechar={() => setJanela(null)} aoTrocar={() => { setFeito("Senha trocada. As outras sessões foram encerradas."); reler(); void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }); }} />}
      {janela === "email" && <TrocarEmail executar={executar} aoFechar={() => setJanela(null)} aoPedir={(m) => { setFeito(m); reler(); }} />}
      {janela === "duas-etapas" && <GerenciarDuasEtapas eu={eu} executar={executar} aoFechar={() => setJanela(null)} aoMudar={() => { reler(); void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }); }} />}
      {dialogo}
    </div>
  );
}
