"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import { Aviso, Button, Dialogo } from "@/design-system";
import { ErroApi, vendas, type JanelaTrocarVendedor } from "@/lib/api";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { atualizarVendas } from "@/lib/vendas";
import type { AvisoDosDados } from "./ApagarDados";

// "Trocar vendedor" (VEN-28). Referência: Venda-Desktop e Venda-Mobile (T-483). Título, texto, pessoas, frase de cada pessoa e botão
// vêm de `acoes.trocar_vendedor.janela`; a tela só mostra. Gerente e administrador; quem decide é a API.

/** 409 (a venda saiu de andamento ou está sem vendedor): a janela fecha, a mensagem fica na venda e ela recarrega. */
export function avisoDoConflitoDaTroca(erro: unknown): AvisoDosDados | null {
  return erro instanceof ErroApi && erro.status === 409 ? { tom: "critico", texto: mensagemDoErro(erro) } : null;
}

export function TrocarVendedor({ vendaId, janela, aoFechar, aoAvisar }: { vendaId: number; janela: JanelaTrocarVendedor; aoFechar: () => void; aoAvisar: (a: AvisoDosDados) => void }) {
  const cliente = useQueryClient();
  const id = useId();
  const atual = janela.pessoas.find((p) => p.atual);
  const [escolhida, setEscolhida] = useState<number | null>(atual?.id ?? janela.pessoas[0]?.id ?? null);
  const pessoa = janela.pessoas.find((p) => p.id === escolhida);
  const concluir = (aviso: AvisoDosDados) => {
    aoAvisar(aviso);
    aoFechar();
    return atualizarVendas(cliente);
  };
  const trocar = useMutation({
    mutationFn: () => vendas.trocarVendedor(vendaId, escolhida ?? 0),
    onSuccess: (r) => concluir({ tom: "info", texto: r.mensagem }),
    onError: (erro) => {
      const aviso = avisoDoConflitoDaTroca(erro);
      if (aviso) return concluir(aviso);
      // 400: a pessoa saiu da lista; a janela segue aberta e a lista recarrega.
      return atualizarVendas(cliente);
    },
  });
  const erroDoCampo = campoDoErro(trocar.error, "vendedor_id");
  const erroGeral = trocar.isError && !erroDoCampo && !avisoDoConflitoDaTroca(trocar.error) ? mensagemDoErro(trocar.error) : null;
  return (
    <Dialogo
      aberto
      aoFechar={aoFechar}
      fecharAoClicarFora={false}
      titulo={janela.titulo}
      descricao={pessoa && !pessoa.atual ? pessoa.texto : janela.texto}
      acoes={
        <>
          <Button variante="quieto" onClick={aoFechar}>
            Cancelar
          </Button>
          <Button variante="solido" disabled={trocar.isPending || escolhida === null || !!pessoa?.atual} onClick={() => trocar.mutate()}>
            {janela.botao}
          </Button>
        </>
      }
    >
      <div className="flex flex-col gap-3">
        <div className={`wl-field wl-field--cheio ${erroDoCampo ? "wl-field--error" : ""}`}>
          <label className="wl-field__label" htmlFor={id}>
            Vendedor
          </label>
          <select
            id={id}
            data-autofocus
            className="wl-input"
            value={escolhida ?? ""}
            onChange={(e) => {
              trocar.reset();
              setEscolhida(Number(e.target.value));
            }}
            aria-invalid={erroDoCampo ? true : undefined}
            aria-describedby={erroDoCampo ? `${id}-erro` : undefined}
          >
            {janela.pessoas.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
          {erroDoCampo && (
            <span id={`${id}-erro`} className="wl-field__hint">
              {erroDoCampo}
            </span>
          )}
        </div>
        {erroGeral && <Aviso tom="critico">{erroGeral}</Aviso>}
      </div>
    </Dialogo>
  );
}
