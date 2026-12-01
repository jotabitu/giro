"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useId, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Aviso, Button, SelectField, TextField } from "@/design-system";
import { vendas, ErroApi, type ConfiguracaoDaVitrine } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { mascaraCelular, soDigitos } from "@/lib/formatos";
import { contagemDeCaracteres, LIMITES_DA_VITRINE } from "@/lib/mostruario";

// "Configurar vitrine" (VEN-22). Os limites são os da regra; a validação final é a da API e o erro dela cai no campo certo.

const esquema = z.object({
  etiqueta: z.string().max(LIMITES_DA_VITRINE.etiqueta, `Use até ${LIMITES_DA_VITRINE.etiqueta} caracteres.`),
  titulo: z.string().max(LIMITES_DA_VITRINE.titulo, `Use até ${LIMITES_DA_VITRINE.titulo} caracteres.`),
  texto_apoio: z.string().max(LIMITES_DA_VITRINE.texto_apoio, `Use até ${LIMITES_DA_VITRINE.texto_apoio} caracteres.`),
  mostrar_km_revisoes: z.boolean(),
  whatsapp: z.string().refine((v) => v === "" || soDigitos(v).length === 11, "Informe o WhatsApp com DDD e 9 dígitos."),
  filial_exibida: z.string(),
});
type Campos = z.infer<typeof esquema>;

const doServidor = (c: ConfiguracaoDaVitrine): Campos => ({
  etiqueta: c.etiqueta,
  titulo: c.titulo,
  texto_apoio: c.texto_apoio,
  mostrar_km_revisoes: c.mostrar_km_revisoes,
  whatsapp: c.whatsapp_texto,
  filial_exibida: c.filial_exibida ? String(c.filial_exibida.id) : "",
});

const CAMPOS_DA_API = ["etiqueta", "titulo", "texto_apoio", "whatsapp", "filial_exibida"] as const;

export function ConfigurarVitrine() {
  const idCaixa = useId();
  const cliente = useQueryClient();
  const consulta = useQuery({ queryKey: ["vendas", "vitrine"], queryFn: () => vendas.vitrine() });
  const [salvo, setSalvo] = useState(false);
  const [erroGeral, setErroGeral] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    reset,
    setValue,
    setError,
    watch,
    formState: { errors, isDirty },
  } = useForm<Campos>({ resolver: zodResolver(esquema), defaultValues: { etiqueta: "", titulo: "", texto_apoio: "", mostrar_km_revisoes: false, whatsapp: "", filial_exibida: "" } });

  useEffect(() => {
    if (consulta.data) reset(doServidor(consulta.data));
  }, [consulta.data, reset]);
  useEffect(() => {
    if (isDirty) setSalvo(false);
  }, [isDirty]);

  const salvar = useMutation({
    mutationFn: (v: Campos) =>
      vendas.configurarVitrine({
        etiqueta: v.etiqueta,
        titulo: v.titulo,
        texto_apoio: v.texto_apoio,
        mostrar_km_revisoes: v.mostrar_km_revisoes,
        whatsapp: v.whatsapp,
        ...(v.filial_exibida ? { filial_exibida: Number(v.filial_exibida) } : {}),
      }),
    onSuccess: (nova) => {
      cliente.setQueryData(["vendas", "vitrine"], nova);
      reset(doServidor(nova));
      setSalvo(true);
      setErroGeral(null);
      // O endereço, o PDF e o link podem ter mudado com a filial exibida.
      void cliente.invalidateQueries({ queryKey: ["vendas", "mostruario"] });
    },
    onError: (e) => {
      setSalvo(false);
      const campos = e instanceof ErroApi ? (e.campos ?? {}) : {};
      let achou = false;
      for (const campo of CAMPOS_DA_API) {
        if (campos[campo]) {
          setError(campo, { message: campos[campo] });
          achou = true;
        }
      }
      setErroGeral(achou ? null : mensagemDoErro(e));
    },
  });

  const valores = watch();
  const filiais = consulta.data?.filiais ?? [];

  return (
    <section id={idCaixa} aria-label="Configurar vitrine" className="wl-panel flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="m-0 text-heading md:text-[24px] md:leading-[30px]">Configurar vitrine</h2>
          <p className="m-0 text-body text-ink-muted">
            O que o site mostra além dos veículos. Logo e cor vêm de <Link href="/admin/marca">Administração › Marca</Link>.
          </p>
        </div>
        <Button variante="solido" type="submit" form={`${idCaixa}-form`} disabled={!consulta.data || salvar.isPending}>
          {salvo ? "Alterações salvas" : "Salvar alterações"}
        </Button>
      </div>

      {consulta.isPending && (
        <p className="m-0 text-body text-ink-muted" aria-busy="true">
          Carregando a configuração…
        </p>
      )}
      {consulta.isError && (
        <p role="alert" className="m-0 text-body">
          {mensagemDoErro(consulta.error)}
        </p>
      )}
      {erroGeral && <Aviso tom="critico">{erroGeral}</Aviso>}

      {consulta.data && (
        <form id={`${idCaixa}-form`} noValidate onSubmit={handleSubmit((v) => salvar.mutate(v))} className="flex flex-wrap items-start gap-6">
          <div className="flex min-w-0 flex-[3_1_420px] flex-col gap-3">
            <h3 className="m-0 text-[18px] font-semibold leading-6">Textos do destaque</h3>
            <TextField cheio rotulo="Etiqueta" dica={`${contagemDeCaracteres(valores.etiqueta ?? "", LIMITES_DA_VITRINE.etiqueta)} Opcional.`} erro={errors.etiqueta?.message} {...register("etiqueta")} />
            <TextField cheio rotulo="Título" dica={contagemDeCaracteres(valores.titulo ?? "", LIMITES_DA_VITRINE.titulo)} erro={errors.titulo?.message} {...register("titulo")} />
            <div className={`wl-field wl-field--cheio ${errors.texto_apoio ? "wl-field--error" : ""}`}>
              <label className="wl-field__label" htmlFor={`${idCaixa}-apoio`}>
                Texto de apoio
              </label>
              <textarea id={`${idCaixa}-apoio`} rows={2} className="wl-input h-auto min-h-[88px] resize-y py-3 leading-[22px]" aria-invalid={errors.texto_apoio ? true : undefined} {...register("texto_apoio")} />
              <span className="wl-field__hint">{errors.texto_apoio?.message ?? `${contagemDeCaracteres(valores.texto_apoio ?? "", LIMITES_DA_VITRINE.texto_apoio)} Opcional.`}</span>
            </div>
            <label className="flex min-h-[44px] items-center gap-2.5 text-[15px]">
              <input type="checkbox" className="m-0 size-5" {...register("mostrar_km_revisoes")} />
              Mostrar km e revisões
            </label>
          </div>

          <div className="flex min-w-0 flex-[2_1_280px] flex-col gap-3">
            <h3 className="m-0 text-[18px] font-semibold leading-6">Contato e interessados</h3>
            <TextField
              cheio
              rotulo="WhatsApp da vitrine"
              type="tel"
              inputMode="tel"
              dica="Com DDD e 9 dígitos."
              erro={errors.whatsapp?.message}
              {...register("whatsapp", { onChange: (e) => setValue("whatsapp", mascaraCelular(e.target.value), { shouldDirty: true }) })}
            />
            <SelectField cheio rotulo="Filial exibida" erro={errors.filial_exibida?.message} opcoes={filiais.map((f) => ({ valor: String(f.id), rotulo: f.nome }))} {...register("filial_exibida")} />
            <Aviso tom="info">Cada contato do formulário entra em Vendas como interessado, com o veículo escolhido, e avisa vendedores, gerentes e administradores.</Aviso>
          </div>
        </form>
      )}
    </section>
  );
}
