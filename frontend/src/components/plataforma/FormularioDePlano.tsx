"use client";

import Link from "next/link";
import { useId, type FormEvent, type ReactNode } from "react";
import { Aviso, Button, CampoDeDinheiro, LigaDesliga, TextField } from "@/design-system";
import type { DetalheDoPlano } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { dicaDosMeses, RECURSOS_FIXOS, type FormularioDePlano as Formulario } from "@/lib/planos-plataforma";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { erroDoCampo } from "./FormularioDeAcao";

// Referência: docs/telas/html/Plat-Plano-Novo-Desktop.dc.html, Plat-Plano-Editar-Desktop.dc.html e as versões de celular.
// Os campos do Novo plano e do Editar plano são os mesmos (CA-525-34). A tela só junta os campos: preço do anual, trava, frase do
// preço e recusa vêm da API, e o erro dela aparece no campo certo (docs/api/plataforma.md, "Campos e validações").

function Secao({ titulo, children }: { titulo: string; children: ReactNode }) {
  return (
    <section aria-label={titulo} className="flex flex-col gap-4">
      <h2 className="m-0 text-body font-semibold">{titulo}</h2>
      {children}
    </section>
  );
}

/** Uma chave com o nome e a dica ao lado (módulo, "Mostrar na página de compra", selo). */
function LinhaLigada({ rotulo, dica, ligado, aoMudar, desabilitado }: { rotulo: string; dica?: string; ligado: boolean; aoMudar: (v: boolean) => void; desabilitado?: boolean }) {
  return (
    <div className="flex items-center gap-3 py-1">
      <div className="min-w-0 flex-1">
        <div className="text-body">{rotulo}</div>
        {dica && <div className="text-caption text-ink-muted">{dica}</div>}
      </div>
      <LigaDesliga rotulo={rotulo} ligado={ligado} aoMudar={aoMudar} desabilitado={desabilitado} />
    </div>
  );
}

function CampoDeLimite({ rotulo, valor, semLimite, aoMudar, erro }: { rotulo: string; valor: string; semLimite: boolean; aoMudar: (valor: string, semLimite: boolean) => void; erro?: string }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-2">
      <TextField cheio rotulo={rotulo} inputMode="numeric" value={semLimite ? "" : valor} disabled={semLimite} onChange={(ev) => aoMudar(ev.target.value.replace(/\D/g, ""), false)} erro={erro} />
      <label htmlFor={id} className="flex items-center gap-2 text-caption text-ink-muted">
        <input id={id} type="checkbox" checked={semLimite} onChange={(ev) => aoMudar(valor, ev.target.checked)} />
        Sem limite
      </label>
    </div>
  );
}

function CampoDeTexto({ rotulo, dica, valor, linhas, erro, aoMudar }: { rotulo: string; dica: string; valor: string; linhas: number; erro?: string; aoMudar: (v: string) => void }) {
  return (
    <label className={erro ? "wl-field wl-field--cheio wl-field--error" : "wl-field wl-field--cheio"}>
      <span className="wl-field__label">{rotulo}</span>
      <textarea className="wl-input h-auto w-full resize-none pt-3" rows={linhas} value={valor} onChange={(ev) => aoMudar(ev.target.value)} aria-invalid={erro ? true : undefined} />
      <span className="wl-field__hint">{erro ?? dica}</span>
    </label>
  );
}

export type PropsDoFormularioDePlano = {
  titulo: string;
  apoio: string;
  valor: Formulario;
  aoMudar: (parcial: Partial<Formulario>) => void;
  /** Os nomes dos módulos, na ordem da API (`rotulos_recursos`): a tela não guarda os rótulos. */
  rotulos: Record<string, string>;
  /** Só no Editar plano: o que a API diz que não pode mudar. Com 0 empresas, tudo livre. */
  travas?: DetalheDoPlano["travas"];
  /** A frase do preço, pronta (nula, sem empresas). */
  mensagemDoPreco?: string | null;
  /** Nome do outro plano que tem o selo hoje, para a dica "Ligar aqui tira do {plano}". */
  planoComOSelo?: string;
  rotuloDoBotao: string;
  enviando: boolean;
  /** Plano que mudou depois que a tela abriu (409): salvar de novo seria recusado, então o botão espera a pessoa abrir a tela de novo. */
  desabilitado?: boolean;
  erro?: unknown;
  aoEnviar: () => void;
  voltar: string;
  /** Acima dos campos: o "Começar de" do Novo plano. */
  topo?: ReactNode;
};

/** Os campos de um plano, do Novo plano e do Editar plano. Controlado: quem usa guarda o estado. */
export function FormularioDePlano({ titulo, apoio, valor: v, aoMudar, rotulos, travas, mensagemDoPreco, planoComOSelo, rotuloDoBotao, enviando, desabilitado = false, erro, aoEnviar, voltar, topo }: PropsDoFormularioDePlano) {
  const campo = (nome: string) => erroDoCampo(erro, nome);
  const nomeTravado = travas?.nome === true;
  const comTrava = travas !== undefined && travas.mensagem !== null;
  const recursos = new Set(v.recursos);
  const ligar = (chave: string, ligado: boolean) => {
    const resto = v.recursos.filter((r) => r !== chave);
    aoMudar({ recursos: ligado ? [...resto, chave] : resto });
  };
  // Erro que não é de campo (recusa 409, 403, rede) vai embaixo; erro de campo já está no campo. Cancelar o código não é erro.
  const erroDeCampo = erro !== null && typeof erro === "object" && "campos" in erro && (erro as { campos?: unknown }).campos !== undefined;
  const textoDoErro = erro === undefined || erro === null || erro instanceof ReconfirmacaoCancelada || erroDeCampo ? null : mensagemDoErro(erro);

  function enviar(ev: FormEvent) {
    ev.preventDefault();
    if (!enviando) aoEnviar();
  }

  return (
    <div className="mx-auto w-full max-w-[640px]">
      <form aria-label={titulo} className="wl-panel flex flex-col gap-6" onSubmit={enviar}>
        <div>
          <h1 className="text-title">{titulo}</h1>
          <p className="mt-1 mb-0 text-caption text-ink-muted">{apoio}</p>
        </div>

        {topo}

        <Secao titulo="Nome e preço">
          <TextField
            cheio
            rotulo="Nome"
            placeholder="Ex.: Frota grande"
            value={v.nome}
            maxLength={40}
            disabled={nomeTravado}
            onChange={(ev) => aoMudar({ nome: ev.target.value })}
            dica={nomeTravado ? (travas.empresas === 0 ? `O nome do ${v.nome} não muda.` : "O nome não muda com empresas no plano.") : undefined}
            erro={campo("nome")}
          />
          <CampoDeDinheiro cheio prefixo rotulo="Preço mensal" value={v.preco} onChange={(ev) => aoMudar({ preco: ev.target.value })} erro={campo("preco_mensal_centavos")} />
          <TextField
            cheio
            rotulo="Meses cobrados no anual"
            inputMode="numeric"
            value={v.meses}
            maxLength={2}
            onChange={(ev) => aoMudar({ meses: ev.target.value.replace(/\D/g, "") })}
            dica={dicaDosMeses(v.meses)}
            erro={campo("meses_cobrados_no_anual")}
          />
        </Secao>

        {comTrava && <Aviso>{travas.mensagem}</Aviso>}

        <Secao titulo="Limites">
          <CampoDeLimite rotulo="Veículos" valor={v.veiculos} semLimite={v.semLimiteDeVeiculos} aoMudar={(valor, sem) => aoMudar({ veiculos: valor, semLimiteDeVeiculos: sem })} erro={campo("limite_veiculos")} />
          <CampoDeLimite rotulo="Filiais" valor={v.filiais} semLimite={v.semLimiteDeFiliais} aoMudar={(valor, sem) => aoMudar({ filiais: valor, semLimiteDeFiliais: sem })} erro={campo("limite_filiais")} />
          <CampoDeLimite rotulo="Usuários" valor={v.usuarios} semLimite={v.semLimiteDeUsuarios} aoMudar={(valor, sem) => aoMudar({ usuarios: valor, semLimiteDeUsuarios: sem })} erro={campo("limite_usuarios")} />
        </Secao>

        <Secao titulo="Módulos">
          {Object.entries(rotulos).map(([chave, rotulo]) => {
            const fixo = (RECURSOS_FIXOS as readonly string[]).includes(chave);
            return <LinhaLigada key={chave} rotulo={rotulo} dica={fixo ? "Todo plano tem." : undefined} ligado={fixo || recursos.has(chave)} desabilitado={fixo} aoMudar={(ligado) => ligar(chave, ligado)} />;
          })}
          {campo("recursos") && (
            <p role="alert" className="m-0 text-caption text-critical-ink">
              {campo("recursos")}
            </p>
          )}
        </Secao>

        <Secao titulo="Textos da página de compra">
          <TextField cheio rotulo="Frase curta" value={v.descricao} maxLength={120} onChange={(ev) => aoMudar({ descricao: ev.target.value })} dica="Aparece abaixo do nome, na compra." erro={campo("descricao")} />
          <CampoDeTexto rotulo="O que inclui" dica="Um item por linha, até 8. Prometa só o que já existe no Giro." valor={v.inclui} linhas={4} erro={campo("inclui")} aoMudar={(inclui) => aoMudar({ inclui })} />
          <CampoDeTexto
            rotulo="A mais que o plano de baixo"
            dica={`Aparece no cartão "Precisa de mais veículos ou filiais?" de quem está no plano de baixo.`}
            valor={v.aMais}
            linhas={3}
            erro={campo("a_mais")}
            aoMudar={(aMais) => aoMudar({ aMais })}
          />
        </Secao>

        <Secao titulo="Na página de compra">
          <LinhaLigada
            rotulo="Mostrar na página de compra"
            dica={v.aVenda ? "Aparece na compra, em Criar empresa e em Mudar plano." : "Desligado: o plano não aparece na compra nem em Mudar plano. Quem já está nele continua."}
            ligado={v.aVenda}
            aoMudar={(aVenda) => aoMudar(aVenda ? { aVenda } : { aVenda, destaque: false })}
          />
          <LinhaLigada
            rotulo={`Selo "Mais escolhido"`}
            dica={planoComOSelo ? `Só um plano tem o selo. Ligar aqui tira do ${planoComOSelo}.` : "Só um plano tem o selo."}
            ligado={v.destaque}
            desabilitado={!v.aVenda}
            aoMudar={(destaque) => aoMudar({ destaque })}
          />
          {(campo("a_venda") || campo("destaque")) && (
            <p role="alert" className="m-0 text-caption text-critical-ink">
              {campo("a_venda") ?? campo("destaque")}
            </p>
          )}
        </Secao>

        {mensagemDoPreco && <Aviso tom="info">{mensagemDoPreco}</Aviso>}

        {textoDoErro && (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {textoDoErro}
          </p>
        )}

        <div className="flex flex-wrap justify-end gap-2">
          <Link href={voltar} className="wl-btn">
            Cancelar
          </Link>
          <Button type="submit" variante="solido" disabled={enviando || desabilitado}>
            {enviando ? "Salvando…" : rotuloDoBotao}
          </Button>
        </div>
      </form>
    </div>
  );
}
