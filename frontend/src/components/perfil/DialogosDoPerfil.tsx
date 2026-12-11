"use client";

import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";
import { Button, CodigoVerificacao, Dialogo, TextField } from "@/design-system";
import { ErroApi, type Eu, type NovoAutenticador } from "@/lib/api";
import { useFonte } from "./fonte";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { regrasDeSenha } from "@/lib/senha";
import { RegrasDeSenha } from "@/components/acesso/RegrasDeSenha";

// Janelas de Meu perfil (docs/api/perfil.md): trocar senha, trocar e-mail e gerenciar as 2 etapas (ligar, trocar de aparelho, códigos novos,
// desligar). As ações que pedem 2 etapas recentes (403 `2fa_recente`) passam por `executar`, que abre o código e repete uma vez.
// A API decide e confere tudo; a tela mostra a mensagem dela, no campo certo quando vier por campo.

export type Executar = <T>(acao: () => Promise<T>) => Promise<T>;

type Erros = Record<string, string>;
const doErro = (e: unknown): Erros => (e instanceof ErroApi && e.campos ? { ...e.campos } : {});
const semCancelar = (e: unknown) => !(e instanceof ReconfirmacaoCancelada);

function Rodape({ aoCancelar, rotulo, enviando, pronto, aoEnviar }: { aoCancelar: () => void; rotulo: string; enviando: boolean; pronto: boolean; aoEnviar: () => void }) {
  return (
    <>
      <Button variante="quieto" onClick={aoCancelar}>
        Cancelar
      </Button>
      <Button variante="solido" disabled={!pronto || enviando} onClick={aoEnviar}>
        {enviando ? "Enviando…" : rotulo}
      </Button>
    </>
  );
}

const Alerta = ({ texto }: { texto: string | null }) =>
  texto ? (
    <p role="alert" className="m-0 text-body text-critical-ink">
      {texto}
    </p>
  ) : null;

/** Trocar senha: senha atual, senha nova e as exigências de sempre. Termina em 204, e as outras sessões saem (`USR-13`). */
export function TrocarSenha({ email, aoFechar, aoTrocar }: { email: string; aoFechar: () => void; aoTrocar: () => void }) {
  const { api: perfil } = useFonte();
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const [erros, setErros] = useState<Erros>({});
  const [geral, setGeral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);
  const regras = regrasDeSenha(nova, email);
  const pronto = atual !== "" && regras.every((r) => r.ok);

  async function enviar() {
    setEnviando(true);
    setErros({});
    setGeral(null);
    try {
      await perfil.trocarSenha({ senha_atual: atual, senha_nova: nova });
      aoTrocar();
      aoFechar();
    } catch (e) {
      const campos = doErro(e);
      setErros(campos);
      if (Object.keys(campos).length === 0) setGeral(mensagemDoErro(e));
    } finally {
      setEnviando(false);
    }
  }
  return (
    <Dialogo aberto aoFechar={aoFechar} titulo="Trocar senha" descricao="As outras sessões saem quando você trocar." tamanho="pequeno" fecharAoClicarFora={false} acoes={<Rodape aoCancelar={aoFechar} rotulo="Trocar senha" enviando={enviando} pronto={pronto} aoEnviar={() => void enviar()} />}>
      <div className="flex flex-col gap-4">
        <TextField cheio rotulo="Senha atual" type="password" autoComplete="current-password" value={atual} onChange={(ev) => setAtual(ev.target.value)} erro={erros.senha_atual} />
        <TextField cheio rotulo="Senha nova" type="password" autoComplete="new-password" value={nova} onChange={(ev) => setNova(ev.target.value)} erro={erros.senha_nova} />
        <RegrasDeSenha regras={regras} />
        <Alerta texto={geral} />
      </div>
    </Dialogo>
  );
}

/** Trocar e-mail: e-mail novo e senha atual (2 etapas recentes para quem usa). O e-mail só muda ao confirmar no link (`USR-12`). */
export function TrocarEmail({ executar, aoFechar, aoPedir }: { executar: Executar; aoFechar: () => void; aoPedir: (mensagem: string) => void }) {
  const { api: perfil } = useFonte();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erros, setErros] = useState<Erros>({});
  const [geral, setGeral] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar() {
    setEnviando(true);
    setErros({});
    setGeral(null);
    try {
      const r = await executar(() => perfil.pedirTrocaDeEmail({ email_novo: email.trim(), senha }));
      aoPedir(r.mensagem);
      aoFechar();
    } catch (e) {
      if (!semCancelar(e)) return;
      const campos = doErro(e);
      setErros(campos);
      if (Object.keys(campos).length === 0) setGeral(mensagemDoErro(e));
    } finally {
      setSenha("");
      setEnviando(false);
    }
  }
  return (
    <Dialogo aberto aoFechar={aoFechar} titulo="Trocar e-mail de acesso" descricao="Trocar pede confirmação no e-mail novo. Até confirmar, você entra com o e-mail de hoje." tamanho="pequeno" fecharAoClicarFora={false} acoes={<Rodape aoCancelar={aoFechar} rotulo="Pedir a troca" enviando={enviando} pronto={email.trim() !== "" && senha !== ""} aoEnviar={() => void enviar()} />}>
      <div className="flex flex-col gap-4">
        <TextField cheio rotulo="E-mail novo" type="email" autoComplete="off" value={email} onChange={(ev) => setEmail(ev.target.value)} erro={erros.email_novo} />
        <TextField cheio rotulo="Senha atual" type="password" autoComplete="current-password" value={senha} onChange={(ev) => setSenha(ev.target.value)} erro={erros.senha} />
        <Alerta texto={geral} />
      </div>
    </Dialogo>
  );
}

function CodigosNovos({ codigos, aoFechar }: { codigos: string[]; aoFechar: () => void }) {
  const [guardei, setGuardei] = useState(false);
  return (
    <Dialogo aberto aoFechar={() => guardei && aoFechar()} titulo="Códigos de recuperação" descricao="Guarde em lugar seguro. Cada código vale uma vez, e os antigos deixaram de valer." tamanho="pequeno" fecharAoClicarFora={false} acoes={<Button variante="solido" disabled={!guardei} onClick={aoFechar}>Concluir</Button>}>
      <ul className="m-0 grid list-none grid-cols-2 gap-2 p-0" aria-label="Códigos de recuperação">
        {codigos.map((c) => (
          <li key={c} className="rounded-lg bg-surface-sunken px-3 py-3 text-center wl-mono">
            {c}
          </li>
        ))}
      </ul>
      <label className="mt-4 flex items-center gap-2 text-body">
        <input type="checkbox" checked={guardei} onChange={(ev) => setGuardei(ev.target.checked)} />
        Guardei os códigos
      </label>
    </Dialogo>
  );
}

/**
 * Gerenciar as 2 etapas (`USR-13`): ligar (quem não tem), trocar o aparelho, gerar códigos novos e desligar (só quando não é obrigatória).
 * Trocar, gerar e desligar pedem 2 etapas recentes; o aparelho antigo vale até o novo ser confirmado.
 */
export function GerenciarDuasEtapas({ eu, executar, aoFechar, aoMudar }: { eu: Eu; executar: Executar; aoFechar: () => void; aoMudar: () => void }) {
  const { api: perfil } = useFonte();
  const ativa = eu.dois_fatores.ativo;
  const obrigatoria = eu.dois_fatores.obrigatorio;
  const [passo, setPasso] = useState<"inicio" | "aparelho" | "senha-codigos" | "senha-desligar">("inicio");
  const [novo, setNovo] = useState<NovoAutenticador | null>(null);
  const [codigo, setCodigo] = useState("");
  const [senha, setSenha] = useState("");
  const [codigos, setCodigos] = useState<string[] | null>(null);
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function rodar<T>(acao: () => Promise<T>, depois: (r: T) => void) {
    setEnviando(true);
    setErro(null);
    try {
      depois(await acao());
    } catch (e) {
      if (semCancelar(e)) setErro(campoDoErro(e, "senha") ?? campoDoErro(e, "codigo") ?? mensagemDoErro(e));
    } finally {
      setSenha("");
      setEnviando(false);
    }
  }

  if (codigos) return <CodigosNovos codigos={codigos} aoFechar={() => { aoMudar(); aoFechar(); }} />;

  const comecarAparelho = () => rodar(() => executar(() => perfil.configurarAutenticador()), (r) => { setNovo(r); setCodigo(""); setPasso("aparelho"); });
  const confirmarAparelho = () => rodar(() => executar(() => perfil.ativarAutenticador(codigo)), (r) => setCodigos(r.codigos_recuperacao));

  if (passo === "aparelho" && novo) {
    return (
      <Dialogo aberto aoFechar={aoFechar} titulo={ativa ? "Trocar o aparelho" : "Ligar as 2 etapas"} descricao="Leia o código com o aplicativo autenticador e digite os 6 números. O aparelho antigo vale até você confirmar." tamanho="pequeno" fecharAoClicarFora={false} acoes={<Rodape aoCancelar={aoFechar} rotulo="Confirmar" enviando={enviando} pronto={codigo.length === 6} aoEnviar={() => void confirmarAparelho()} />}>
        <div className="flex flex-col items-center gap-4">
          <QRCodeSVG value={novo.otpauth_uri} size={160} title="Código para o aplicativo autenticador" />
          <p className="m-0 text-caption text-ink-muted">
            Sem câmera? Digite a chave: <span className="wl-mono">{novo.chave}</span>
          </p>
          <CodigoVerificacao rotulo="Código do aplicativo" valor={codigo} aoMudar={setCodigo} />
          <Alerta texto={erro} />
        </div>
      </Dialogo>
    );
  }

  if (passo === "senha-codigos" || passo === "senha-desligar") {
    const desligar = passo === "senha-desligar";
    const enviar = () => (desligar ? rodar(() => executar(() => perfil.desligarDuasEtapas(senha)), () => { aoMudar(); aoFechar(); }) : rodar(() => executar(() => perfil.novosCodigosDeRecuperacao(senha)), (r) => setCodigos(r.codigos_recuperacao)));
    return (
      <Dialogo aberto aoFechar={aoFechar} titulo={desligar ? "Desligar as 2 etapas" : "Gerar códigos novos"} descricao={desligar ? "Digite sua senha para desligar a verificação em duas etapas." : "Digite sua senha. Os códigos antigos deixam de valer."} tamanho="pequeno" fecharAoClicarFora={false} acoes={<Rodape aoCancelar={aoFechar} rotulo={desligar ? "Desligar" : "Gerar códigos"} enviando={enviando} pronto={senha !== ""} aoEnviar={() => void enviar()} />}>
        <div className="flex flex-col gap-4">
          <TextField cheio rotulo="Senha atual" type="password" autoComplete="current-password" value={senha} onChange={(ev) => setSenha(ev.target.value)} />
          <Alerta texto={erro} />
        </div>
      </Dialogo>
    );
  }

  return (
    <Dialogo aberto aoFechar={aoFechar} titulo="Verificação em duas etapas" descricao={ativa ? "Aplicativo autenticador · ativa" : "Aplicativo autenticador · desligada"} tamanho="pequeno" acoes={<Button variante="quieto" onClick={aoFechar}>Fechar</Button>}>
      <div className="flex flex-col gap-2">
        <Button onClick={() => void comecarAparelho()} disabled={enviando}>
          {ativa ? "Trocar o aparelho" : "Ligar as 2 etapas"}
        </Button>
        {ativa && <Button onClick={() => setPasso("senha-codigos")}>Gerar códigos novos</Button>}
        {ativa && !obrigatoria && <Button onClick={() => setPasso("senha-desligar")}>Desligar</Button>}
        <Alerta texto={erro} />
      </div>
    </Dialogo>
  );
}
