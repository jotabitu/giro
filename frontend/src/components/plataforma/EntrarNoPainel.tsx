"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Aviso } from "@/components/acesso/Aviso";
import { Ativar2fa, type Api2fa } from "@/components/acesso/Ativar2fa";
import { Button, CodigoVerificacao, Dialogo, Icone, StatusBadge, TextField } from "@/design-system";
import { plataforma, type CorpoDoCodigoPlataforma, type UsuarioPlataforma } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { proximoSeguro } from "@/lib/host-plataforma";
import { CabecalhoDaPlataforma, LogoGiroClaro, RodapeDaPlataforma, SeloGiro } from "./MarcaDaPlataforma";

const esquema = z.object({
  email: z.string().trim().min(1, "Informe o e-mail").email("Confira o e-mail"),
  senha: z.string().min(1, "Informe a senha"),
});
type Campos = z.infer<typeof esquema>;

/** Configurar o autenticador do painel (`etapa: configurar_2fa`): as chamadas são as da plataforma, a tela é a mesma da empresa. */
export const API_2FA_DA_PLATAFORMA: Api2fa<UsuarioPlataforma> = {
  configurar: (tokenPre) => plataforma.configurar2fa(tokenPre),
  verificar: async (tokenPre, corpo) => {
    const r = await plataforma.verificar2fa(tokenPre, corpo);
    if (r.etapa !== "pronto") throw new Error("etapa inesperada");
    return r;
  },
};

/**
 * Login do painel (Plat-Login-Desktop|Mobile e Plat-Login-Recuperar, T-525 L1-F1; ADR 0046). E-mail, senha e código vão juntos
 * em `POST auth/entrar/`. Sem `aparelho`: a sessão do painel tem prazo próprio. O login não mostra número nenhum da plataforma.
 */
export function EntrarNoPainel() {
  const router = useRouter();
  const cliente = useQueryClient();
  const proximo = proximoSeguro(useSearchParams().get("proximo"));
  const [codigo, setCodigo] = useState("");
  const [codigoRec, setCodigoRec] = useState("");
  const [recuperacao, setRecuperacao] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [tokenPre, setTokenPre] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<Campos>({ resolver: zodResolver(esquema), defaultValues: { email: "", senha: "" } });

  function concluir() {
    // O `eu` de quem estava antes não pode sobreviver a este login.
    cliente.removeQueries({ queryKey: ["plataforma"] });
    router.replace(proximo ?? "/plataforma");
  }

  async function enviar(v: Campos, corpo: CorpoDoCodigoPlataforma) {
    setErro(null);
    try {
      const r = await plataforma.entrar({ email: v.email.trim(), senha: v.senha, ...corpo });
      if (r.etapa === "pronto") concluir();
      else setTokenPre(r.token_pre_2fa);
    } catch (e) {
      setErro(mensagemDoErro(e));
      setCodigo("");
      setCodigoRec("");
      setRecuperacao(false);
    }
  }

  const entrar = handleSubmit((v) => enviar(v, { codigo }));
  // Falhou o e-mail ou a senha: fecha o diálogo para a pessoa ver o campo destacado.
  const entrarComRecuperacao = handleSubmit(
    (v) => enviar(v, { codigo_recuperacao: codigoRec.trim() }),
    () => setRecuperacao(false),
  );

  if (tokenPre) {
    return <Ativar2fa<UsuarioPlataforma> tokenPre={tokenPre} exige aoConcluir={concluir} api={API_2FA_DA_PLATAFORMA} cabecalho={<CabecalhoDaPlataforma />} rodape={<RodapeDaPlataforma />} />;
  }

  return (
    <div className="flex min-h-screen flex-col gap-4 bg-canvas p-4 md:flex-row md:gap-6 md:p-6">
      <section className="hidden flex-1 flex-col justify-between rounded-xl bg-solid p-10 text-on-solid md:flex md:basis-[560px]">
        <div className="flex flex-col gap-2">
          <LogoGiroClaro />
          <div className="text-caption text-on-solid-muted">Painel da plataforma</div>
        </div>
        <p className="max-w-[520px] text-display">Todas as locadoras que usam o sistema, num lugar só.</p>
        <div className="text-caption text-on-solid-muted">Não é aqui que seus clientes entram. Este painel é só da sua equipe.</div>
      </section>

      <section className="flex flex-1 flex-col justify-center gap-6 md:basis-[480px] md:items-center md:rounded-xl md:bg-surface md:p-10">
        <header className="flex items-center gap-3 pt-2 md:hidden">
          <SeloGiro />
          <div className="flex flex-col">
            <span className="text-heading">Giro</span>
            <span className="text-caption text-ink-muted">Painel da plataforma</span>
          </div>
        </header>

        <div className="flex w-full max-w-[400px] flex-col gap-7">
          <div className="flex flex-col gap-2 px-1 md:px-0">
            <div>
              <StatusBadge tom="solido">Área interna</StatusBadge>
            </div>
            <h1 className="text-title md:text-display">Entrar no painel</h1>
            <p className="text-body text-ink-muted">
              <span className="md:hidden">E-mail da equipe e código de 2 etapas.</span>
              <span className="hidden md:inline">Use o e-mail da equipe e o código de 2 etapas.</span>
            </p>
          </div>

          <form className="wl-panel flex flex-col gap-4 md:bg-transparent md:p-0" onSubmit={entrar} noValidate>
            <TextField cheio rotulo="E-mail da equipe" type="email" autoComplete="username" erro={errors.email?.message} {...register("email")} />
            <TextField cheio rotulo="Senha" type="password" autoComplete="current-password" erro={errors.senha?.message} {...register("senha")} />
            <div className="flex flex-col gap-2">
              <CodigoVerificacao rotulo="Código do autenticador" valor={codigo} aoMudar={setCodigo} disabled={isSubmitting} />
              <span className="text-caption text-ink-muted">Obrigatório para toda a equipe. Abra o app autenticador no celular.</span>
            </div>
            {erro && <Aviso tipo="erro">{erro}</Aviso>}
            <div className="grid">
              <Button type="submit" variante="solido" disabled={isSubmitting || codigo.length !== 6}>
                {isSubmitting ? "Entrando…" : "Entrar no painel"}
              </Button>
            </div>
            <button type="button" className="min-h-[44px] text-caption underline" onClick={() => setRecuperacao(true)}>
              Perdi o acesso ao autenticador
            </button>
          </form>

          <div className="flex items-start gap-3 rounded-lg bg-surface-sunken p-4 text-caption text-ink-muted">
            <Icone de={Lock} />
            <span>Acesso restrito à equipe do Giro. Clientes entram pelo endereço da própria empresa. Toda tentativa fica registrada com IP e horário.</span>
          </div>
        </div>
      </section>

      {recuperacao && (
        <Dialogo
          aberto
          aoFechar={() => setRecuperacao(false)}
          titulo="Perdi o acesso ao autenticador"
          descricao="Entre com um código de recuperação"
          tamanho="pequeno"
          fecharAoClicarFora={false}
          acoes={
            <>
              <Button variante="quieto" onClick={() => setRecuperacao(false)}>
                Voltar ao login
              </Button>
              <Button variante="solido" disabled={isSubmitting || codigoRec.trim() === ""} onClick={() => void entrarComRecuperacao()}>
                {isSubmitting ? "Entrando…" : "Entrar com o código"}
              </Button>
            </>
          }
        >
          <form
            className="flex flex-col gap-4"
            onSubmit={(e) => {
              e.preventDefault();
              if (codigoRec.trim() !== "" && !isSubmitting) void entrarComRecuperacao();
            }}
          >
            <TextField
              cheio
              mono
              rotulo="Código de recuperação"
              value={codigoRec}
              onChange={(e) => setCodigoRec(e.target.value)}
              autoComplete="off"
              autoFocus
              dica="Um dos códigos que você guardou ao ativar as 2 etapas. Cada um vale uma vez."
            />
            <div>
              <div className="text-caption font-medium text-ink-muted">Não tem os códigos?</div>
              <p className="m-0 text-body">Fale com o Dono da plataforma.</p>
            </div>
          </form>
        </Dialogo>
      )}
    </div>
  );
}
