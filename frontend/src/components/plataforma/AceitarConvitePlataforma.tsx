"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type ReactNode } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Aviso } from "@/components/acesso/Aviso";
import { Ativar2fa } from "@/components/acesso/Ativar2fa";
import { PaginaAcesso, Passo } from "@/components/acesso/PaginaAcesso";
import { RegrasDeSenha } from "@/components/acesso/RegrasDeSenha";
import { Button, StatusBadge, TextField } from "@/design-system";
import { ErroApi, plataforma, type FuncaoPlataforma, type UsuarioPlataforma } from "@/lib/api";
import { campoDoErro, mensagemDoErro } from "@/lib/erros";
import { useTokenDoFragmento } from "@/lib/fragmento";
import { regrasDeSenha } from "@/lib/senha";
import { API_2FA_DA_PLATAFORMA } from "./EntrarNoPainel";
import { CabecalhoDaPlataforma, RodapeDaPlataforma } from "./MarcaDaPlataforma";

const ROTULO_DA_FUNCAO: Record<FuncaoPlataforma, string> = {
  dono: "Dono",
  suporte: "Suporte",
  financeiro: "Financeiro",
  sucesso: "Sucesso do cliente",
};

const esquema = z.object({ senha: z.string().min(1, "Crie uma senha") });
type Campos = z.infer<typeof esquema>;

function Fato({ rotulo, children }: { rotulo: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-3 border-b border-line py-3 text-body last:border-b-0">
      <span className="text-ink-muted">{rotulo}</span>
      <span className="text-right">{children}</span>
    </div>
  );
}

function Moldura({ titulo, descricao, children }: { titulo: string; descricao?: string; children: ReactNode }) {
  return (
    <PaginaAcesso titulo={titulo} descricao={descricao} cabecalho={<CabecalhoDaPlataforma />} rodape={<RodapeDaPlataforma />}>
      {children}
    </PaginaAcesso>
  );
}

/**
 * Aceite do convite da equipe (`/plataforma/convite#<token>`, ADR 0046, item 3). O token vem do fragmento, que a página apaga da barra
 * e guarda só em memória (T-072); a API o recebe sempre no corpo. Depois da senha, segue para configurar o autenticador.
 */
export function AceitarConvitePlataforma() {
  const { pronto, token } = useTokenDoFragmento();
  const router = useRouter();
  const cliente = useQueryClient();
  const [erro, setErro] = useState<string | null>(null);
  const [configurar, setConfigurar] = useState<string | null>(null);

  const convite = useQuery({ queryKey: ["plataforma", "convite"], queryFn: () => plataforma.consultarConvite({ token: token! }), enabled: token !== null, retry: false });
  const {
    register,
    handleSubmit,
    watch,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Campos>({ resolver: zodResolver(esquema), defaultValues: { senha: "" } });

  function concluir() {
    cliente.removeQueries({ queryKey: ["plataforma"] });
    router.replace("/plataforma");
  }

  async function criar(v: Campos) {
    setErro(null);
    try {
      const r = await plataforma.aceitarConvite({ token: token!, senha: v.senha });
      if (r.etapa === "configurar_2fa") setConfigurar(r.token_pre_2fa);
    } catch (e) {
      const doCampo = campoDoErro(e, "senha");
      if (doCampo) setError("senha", { message: doCampo });
      else setErro(mensagemDoErro(e));
    }
  }

  if (configurar) {
    return <Ativar2fa<UsuarioPlataforma> tokenPre={configurar} exige aoConcluir={concluir} api={API_2FA_DA_PLATAFORMA} cabecalho={<CabecalhoDaPlataforma />} rodape={<RodapeDaPlataforma />} />;
  }

  if (pronto && token === null) {
    return (
      <Moldura titulo="Convite não encontrado">
        <Aviso tipo="erro">Este link não tem o convite. Abra o link completo do e-mail ou peça um novo ao Dono da plataforma.</Aviso>
        <Link href="/plataforma/entrar" className="text-caption font-medium underline">
          Ir para entrar
        </Link>
      </Moldura>
    );
  }

  if (!pronto || convite.isPending) {
    return (
      <Moldura titulo="Crie seu acesso">
        <p className="text-body text-ink-muted" aria-busy="true">
          Carregando o convite…
        </p>
      </Moldura>
    );
  }

  if (convite.isError) {
    const vencido = convite.error instanceof ErroApi && convite.error.status === 410;
    return (
      <Moldura titulo={vencido ? "Convite vencido" : "Convite não encontrado"}>
        <Aviso tipo="erro">{mensagemDoErro(convite.error)}</Aviso>
        <Link href="/plataforma/entrar" className="text-caption font-medium underline">
          Ir para entrar
        </Link>
      </Moldura>
    );
  }

  const c = convite.data;
  return (
    <Moldura titulo="Crie seu acesso" descricao="Confira os dados do convite e escolha sua senha. Em seguida, você ativa o autenticador.">
      <Passo numero={1} titulo="Dados do convite">
        <div>
          <Fato rotulo="Nome">{c.nome}</Fato>
          <Fato rotulo="E-mail">{c.email}</Fato>
          <Fato rotulo="Função">
            <StatusBadge tom="solido" compacto>
              {ROTULO_DA_FUNCAO[c.funcao] ?? c.funcao}
            </StatusBadge>
          </Fato>
        </div>
      </Passo>
      <Passo numero={2} titulo="Sua senha">
        <form className="flex flex-col gap-4" onSubmit={handleSubmit(criar)} noValidate>
          <TextField cheio rotulo="Senha" type="password" autoComplete="new-password" dica="12 caracteres ou mais. A verificação em 2 etapas vem a seguir." erro={errors.senha?.message} {...register("senha")} />
          <RegrasDeSenha regras={regrasDeSenha(watch("senha"), c.email)} />
          {erro && <Aviso tipo="erro">{erro}</Aviso>}
          <div className="grid md:flex">
            <Button type="submit" variante="solido" disabled={isSubmitting}>
              {isSubmitting ? "Criando…" : "Criar senha e continuar"}
            </Button>
          </div>
        </form>
      </Passo>
    </Moldura>
  );
}
