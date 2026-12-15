"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, Laptop, LogOut, Smartphone, KeyRound, ShieldCheck, Camera } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Avatar, Button, Icone, LigaDesliga, LinhaDeLista, ListaDeLinhas, SeletorDeTema, StatusBadge, TextField } from "@/design-system";
import type { AparelhoConectado, Eu, FormaDeTratamento, TemaDaPessoa } from "@/lib/api";
import { mensagemDoErro, campoDoErro } from "@/lib/erros";
import { useAgora } from "@/lib/ambiente";
import { mascaraCelular, soDigitos } from "@/lib/formatos";
import { linhaDaSenha, linhaDasDuasEtapas, linhaDoAparelho, nomeDoAparelho, nomeNoCelular, opcoesDaForma, perfilDaTela, quandoDaAtividade, rotuloDoApelido } from "@/lib/perfil";
import { Confirmacao } from "@/components/financeiro/Comuns";
import { CreditoDaCidade } from "./CreditoDaCidade";
import { GerenciarDuasEtapas, TrocarEmail, TrocarSenha } from "./DialogosDoPerfil";
import { FonteDaEmpresa, FonteDoPainel, useFonte } from "./fonte";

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

function Cabecalho({ eu, semFiliais, aoTrocarFoto, aoRemoverFoto, erroDaFoto, enviandoFoto }: { eu: Eu; semFiliais: boolean; aoTrocarFoto: (f: File) => void; aoRemoverFoto: () => void; erroDaFoto: string | null; enviandoFoto: boolean }) {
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
          {!semFiliais && (
            <span className="hidden md:inline-flex">
              <StatusBadge tom="neutro" compacto>
                {eu.perfil === "administrador" || eu.perfil === "financeiro" ? "Todas as filiais" : p.rotulo_filiais}
              </StatusBadge>
            </span>
          )}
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

/** Meu perfil da locadora (`Perfil-Desktop`, `Perfil-Mobile`): dados pessoais, segurança, aparência, avisos e atividade. */
export function MeuPerfil() {
  return (
    <FonteDaEmpresa>
      <MeuPerfilDaFonte />
    </FonteDaEmpresa>
  );
}

/** Meu perfil do painel da plataforma (`Plat-Meu-perfil`, PLT-22): a mesma tela, sem apelido nem filiais. */
export function MeuPerfilDoPainel() {
  return (
    <FonteDoPainel>
      <MeuPerfilDaFonte />
    </FonteDoPainel>
  );
}

function MeuPerfilDaFonte() {
  const { eu, sair, chaveDoEu, api: perfil, executar, textoDosAvisos, variante, rotulosDaFuncao, funcao, rotaDaAuditoria, linkDaMarca } = useFonte();
  const painel = variante === "plataforma";
  const roteador = useRouter();
  const cliente = useQueryClient();
  const p = perfilDaTela(eu);
  // O "agora" da tela: a data de referência da API (a faixa "Data simulada") com a hora do navegador (ADR 0021), não só o relógio dele.
  const agora = useAgora();

  const [nome, setNome] = useState(eu.nome);
  const [apelido, setApelido] = useState(p.apelido);
  const [forma, setForma] = useState<FormaDeTratamento>(p.forma_de_tratamento);
  const [celular, setCelular] = useState(mascaraCelular(eu.celular ?? ""));
  const [erros, setErros] = useState<Record<string, string>>({});
  const [feito, setFeito] = useState<string | null>(null);
  const [janela, setJanela] = useState<"senha" | "email" | "duas-etapas" | null>(null);
  const [erroDaFoto, setErroDaFoto] = useState<string | null>(null);

  const mudou = nome !== eu.nome || (!painel && apelido !== p.apelido) || forma !== p.forma_de_tratamento || soDigitos(celular) !== soDigitos(eu.celular ?? "");
  // No painel a resposta é o `eu` do painel; a sessão dele é a que guarda a chave (a casca relê dela).
  const gravarEu = (novo: unknown) => cliente.setQueryData(chaveDoEu, novo);
  const reler = () => void cliente.invalidateQueries({ queryKey: chaveDoEu });

  const salvar = useMutation({
    mutationFn: () => perfil.salvarDados({ nome: nome.trim(), ...(painel ? {} : { apelido: apelido.trim() }), celular: soDigitos(celular), forma_de_tratamento: forma }),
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
    onMutate: (t) => cliente.setQueryData<Eu>(chaveDoEu, (v) => (v ? { ...v, tema: t } : v)),
    onError: reler,
  });

  const aparelhos = useQuery({ queryKey: CHAVE_APARELHOS, queryFn: () => perfil.aparelhos() });
  const avisos = useQuery({ queryKey: CHAVE_AVISOS, queryFn: () => perfil.avisos() });
  const atividade = useQuery({ queryKey: CHAVE_ATIVIDADE, queryFn: () => perfil.atividade() });
  const desconectar = useMutation({ mutationFn: (id: number) => perfil.desconectar(id), onSuccess: () => void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }) });
  const sairDosOutros = useMutation({ mutationFn: () => perfil.sairDosOutros(), onSuccess: () => void cliente.invalidateQueries({ queryKey: CHAVE_APARELHOS }) });
  const mudarAviso = useMutation({ mutationFn: (v: { grupo: string; ligado: boolean }) => perfil.mudarAviso(v.grupo as never, v.ligado), onSuccess: (r) => cliente.setQueryData(CHAVE_AVISOS, r) });

  // O link do sino leva a `/perfil#avisos`.
  useEffect(() => {
    if (window.location.hash === "#avisos") document.getElementById("avisos")?.scrollIntoView();
  }, []);

  // A cidade só aparece junto com o crédito da base (ADR 0048).
  const atribuicao = aparelhos.data?.atribuicao_cidade;
  const lista: AparelhoConectado[] = (aparelhos.data?.resultados ?? []).map((a) => (atribuicao ? a : { ...a, cidade: "" }));
  const outros = lista.filter((a) => !a.atual).length > 0;
  const admin = !painel && eu.perfil === "administrador";
  const todasAsFiliais = admin || eu.perfil === "financeiro";
  const opcoesDeForma = painel && rotulosDaFuncao
    ? [
        { valor: "" as FormaDeTratamento, rotulo: `Sem escolha (${rotulosDaFuncao.masculino})` },
        { valor: "feminino" as FormaDeTratamento, rotulo: `Feminino (${rotulosDaFuncao.feminino})` },
        { valor: "masculino" as FormaDeTratamento, rotulo: `Masculino (${rotulosDaFuncao.masculino})` },
      ]
    : opcoesDaForma(eu.perfil);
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
            <Cabecalho eu={eu} semFiliais={painel} aoTrocarFoto={(f) => (f.size > TAMANHO_MAXIMO_DA_FOTO ? setErroDaFoto("Envie uma foto JPG, PNG ou WebP de até 5 MB.") : foto.mutate(f))} aoRemoverFoto={() => removerFoto.mutate()} erroDaFoto={erroDaFoto} enviandoFoto={foto.isPending} />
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
                {!painel && <TextField cheio rotulo={rotuloDoApelido(forma)} value={apelido} maxLength={30} onChange={(ev) => setApelido(ev.target.value)} dica="Aparece no “Bom dia” do início" erro={erros.apelido || undefined} />}
                <label className="wl-field wl-field--cheio">
                  <span className="wl-field__label">Como devemos escrever</span>
                  <select className="wl-input" value={forma} onChange={(ev) => setForma(ev.target.value as FormaDeTratamento)}>
                    {opcoesDeForma.map((o) => (
                      <option key={o.valor || "sem"} value={o.valor}>
                        {o.rotulo}
                      </option>
                    ))}
                  </select>
                  <span className="wl-field__hint">{painel ? "Ajusta o nome da função no menu e no cabeçalho" : "Ajusta o nome do perfil no menu e no cabeçalho"}</span>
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
                  <span className="wl-field__label">{painel ? "Função" : "Perfil de acesso"}</span>
                  <input className={painel ? "wl-input bg-surface-sunken text-ink-muted" : "wl-input hidden bg-surface-sunken text-ink-muted md:block"} value={p.rotulo_perfil} readOnly aria-label={painel ? "Função" : "Perfil de acesso"} />
                  {!painel && <input className="wl-input bg-surface-sunken text-ink-muted md:hidden" value={`${p.rotulo_perfil} · ${todasAsFiliais ? "todas as filiais" : p.rotulo_filiais}`} readOnly aria-label="Perfil de acesso e filiais" />}
                  {/* No painel o Dono não tem dica (a Equipe interna ainda não existe); as outras funções dependem dele (PLT-22). */}
                  {(!painel || funcao !== "dono") && (
                    <span className="wl-field__hint">
                      {painel ? (
                        "Quem muda é o Dono."
                      ) : admin ? (
                        <>
                          Muda em <Link href="/admin/usuarios">Usuários</Link>
                        </>
                      ) : (
                        "Quem muda é o administrador."
                      )}
                    </span>
                  )}
                </label>
                {!painel && (
                  <label className="wl-field wl-field--cheio hidden md:flex">
                    <span className="wl-field__label">Filiais</span>
                    <input className="wl-input bg-surface-sunken text-ink-muted" value={p.rotulo_filiais} readOnly />
                  </label>
                )}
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
            <CreditoDaCidade atribuicao={atribuicao} />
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
              {linkDaMarca ? (
                <>
                  Vale só para você. As cores da marca vêm de {admin ? <Link href="/admin/marca">Empresa e marca</Link> : "Empresa e marca"}.
                </>
              ) : (
                "Vale só para você."
              )}
            </p>
          </Painel>

          {grupos.length > 0 && (
            <Painel id="avisos">
              <div>
                <Titulo>Avisos para mim</Titulo>
                <p className="m-0 mt-1 hidden text-caption text-ink-muted md:block">{painel ? "No sino do painel" : "No sino do sistema e no celular"}</p>
              </div>
              <ListaDeLinhas rotulo="Avisos para mim" compacta>
                {grupos.map((g) => (
                  <LinhaDeLista key={g.grupo} titulo={textoDosAvisos[g.grupo]?.titulo ?? g.grupo} apoio={textoDosAvisos[g.grupo]?.apoio} acao={<LigaDesliga compacto rotulo={textoDosAvisos[g.grupo]?.titulo ?? g.grupo} ligado={g.ligado} aoMudar={(ligado) => mudarAviso.mutate({ grupo: g.grupo, ligado })} />} />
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
                <Link href={rotaDaAuditoria} className="text-caption">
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
    </div>
  );
}
