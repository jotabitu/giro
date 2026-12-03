"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { SelectField, TextField } from "@/design-system";
import { ErroApi } from "@/lib/api/tipos";
import { contatoApi } from "@/lib/vitrine/contato";
import type { FormularioDaVitrine } from "@/lib/vitrine/tipos";

type Valores = { nome: string; whatsapp: string; veiculo: string; autorizo: boolean; site: string };

const CAMPOS = ["nome", "whatsapp", "veiculo", "autorizo"] as const;

/**
 * "Quero ser chamado" (VEN-27). Os textos (autorização, aviso, botão) e a marca anti-robô vêm da API. Não há validação no
 * cliente: o envio vai sempre e a recusa da API aparece no campo certo. O campo `site` é a isca contra robôs: fora da tela,
 * fora da tabulação, e tem que chegar vazio.
 */
export function FormularioDeContato({ formulario, titulo = "Quero ser chamado" }: { formulario: FormularioDaVitrine; titulo?: string }) {
  const router = useRouter();
  const inicial = formulario.escolhido ?? "";
  const { register, handleSubmit, reset, setError, setValue, clearErrors, formState } = useForm<Valores>({
    defaultValues: { nome: "", whatsapp: "", veiculo: inicial, autorizo: false, site: "" },
  });
  const { errors } = formState;
  const [enviado, setEnviado] = useState<string | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(v: Valores) {
    setAviso(null);
    setEnviado(null);
    clearErrors();
    setEnviando(true);
    try {
      const r = await contatoApi.enviar({
        nome: v.nome,
        // Só os dígitos: "(85) 98888-1234" e "85988881234" são o mesmo número.
        whatsapp: v.whatsapp.replace(/\D/g, ""),
        veiculo: v.veiculo,
        autorizo: v.autorizo,
        marca: formulario.marca,
        site: v.site,
      });
      setEnviado(r.mensagem);
      reset({ nome: "", whatsapp: "", veiculo: inicial, autorizo: false, site: "" });
      // A marca é de uso único: a página pede uma nova ao servidor para o próximo envio.
      router.refresh();
    } catch (e) {
      if (!(e instanceof ErroApi)) throw e;
      if (e.status === 400 && e.campos) {
        for (const campo of CAMPOS) {
          const msg = e.campos[campo];
          if (msg) setError(campo, { type: "api", message: msg });
        }
        if (e.campos.marca) {
          setAviso(e.campos.marca);
          router.refresh();
        }
      } else if (e.status === 409) {
        setAviso(e.message);
        setValue("veiculo", "");
        router.refresh();
      } else {
        setAviso(e.message);
      }
    } finally {
      setEnviando(false);
    }
  }

  return (
    <form className="form" id="formulario" noValidate onSubmit={handleSubmit(enviar)}>
      <h2>{titulo}</h2>
      {enviado && (
        <div className="ok" role="status">
          {enviado}
        </div>
      )}
      {aviso && (
        <div className="wl-note wl-note--critical" role="alert">
          {aviso}
        </div>
      )}
      <div className="linha">
        <TextField cheio rotulo="Nome" type="text" maxLength={80} autoComplete="name" erro={errors.nome?.message} {...register("nome")} />
        <TextField cheio rotulo="WhatsApp" type="tel" inputMode="tel" autoComplete="tel" placeholder="(85) 99999-0000" erro={errors.whatsapp?.message} {...register("whatsapp")} />
      </div>
      <SelectField
        cheio
        rotulo="Veículo de interesse"
        vazio="Escolha o veículo"
        opcoes={formulario.veiculos.map((o) => ({ valor: o.codigo, rotulo: o.rotulo }))}
        erro={errors.veiculo?.message}
        {...register("veiculo")}
      />
      <label className="aut">
        <input type="checkbox" aria-invalid={errors.autorizo ? true : undefined} {...register("autorizo")} />
        <span>{formulario.autorizacao}</span>
      </label>
      {errors.autorizo?.message && (
        <div className="wl-note wl-note--critical" role="alert">
          {errors.autorizo.message}
        </div>
      )}
      <p className="aviso">{formulario.aviso}</p>
      <div className="isca" aria-hidden="true">
        <label>
          Site
          <input type="text" tabIndex={-1} autoComplete="off" {...register("site")} />
        </label>
      </div>
      <button type="submit" className="btn btn--solido" disabled={enviando}>
        {formulario.botao}
      </button>
    </form>
  );
}
