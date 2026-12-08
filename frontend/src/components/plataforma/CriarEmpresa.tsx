"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { Check, LoaderCircle } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { Button, Escolha, Icone, TextField } from "@/design-system";
import { ErroApi, plataforma, type PlanoDaPlataforma, type CicloDoPainel, type SituacaoDoCnpjDoPainel } from "@/lib/api";
import { guardarAvisoDoDetalhe } from "@/lib/aviso-do-detalhe";
import { mensagemDoErro } from "@/lib/erros";
import { dinheiro, horaCurta, mascaraCnpj, mascaraCelular, soDigitos } from "@/lib/formatos";
import { limitesDoPlano, precoNoCiclo, ROTULO_DO_CICLO } from "@/lib/painel-plataforma";
import { ReconfirmacaoCancelada } from "@/lib/reconfirmar-2fa";
import { useSessaoDoPainel } from "@/lib/sessao-plataforma";
import { Nota } from "./FormularioDeAcao";

// Referência: docs/telas/html/Plat-Empresa-Nova-Desktop.dc.html e -Mobile. Contrato: docs/api/plataforma.md, "POST empresas/ · leva 2" (PLT-01, PLT-16, ADR 0040).
// A criação roda numa tarefa: o POST devolve 202 com a chave do pedido e a tela acompanha. A API decide o teste (situação do CNPJ); a tela só mostra.

const ESPERA_DA_CHECAGEM_MS = 400;
const CONSULTA_A_CADA_MS = 2000;
const CICLOS: CicloDoPainel[] = ["mensal", "anual"];

type Endereco = { subdominio: string; disponivel: boolean; endereco?: string; mensagem?: string; sugestao?: string | null };

/** Erro de campo do 400 `validacao`: a API pode mandar a chave solta ("cnpj") ou pontuada ("administrador.email"). */
const doCampo = (campos: Record<string, string>, chave: string): string | undefined => campos[chave] || campos[chave.split(".").pop() ?? chave] || undefined;

/** Segunda linha do cartão do ciclo: o que a API disse do plano (meses cobrados no anual e o preço por ano); a tela não calcula. */
function apoioDoCiclo(ciclo: CicloDoPainel, plano: PlanoDaPlataforma): string {
  if (ciclo === "mensal") return "Uma fatura por mês";
  const meses = plano.meses_cobrados_no_anual;
  return `${meses ? `${meses} mensalidades pagam 12 meses · ` : ""}${dinheiro(plano.preco_anual_centavos)} por ano`;
}

function Secao({ titulo, children }: { titulo: string; children: React.ReactNode }) {
  return (
    <section aria-label={titulo} className="flex flex-col gap-4">
      <h2 className="m-0 text-body font-semibold">{titulo}</h2>
      {children}
    </section>
  );
}

/** Acompanhamento do pedido: consulta a cada 2 s enquanto `criando`; no `pronto`, leva ao detalhe da empresa com a frase de sucesso. */
function Acompanhamento({ chave, frase, aoVoltar }: { chave: string; frase: string; aoVoltar: () => void }) {
  const router = useRouter();
  const consulta = useQuery({
    queryKey: ["plataforma", "pedido-de-empresa", chave],
    queryFn: () => plataforma.pedidoDaNovaEmpresa(chave),
    refetchInterval: (q) => (q.state.data?.status === "criando" ? CONSULTA_A_CADA_MS : false),
    retry: false,
    staleTime: 0,
  });
  const a = consulta.data;
  const empresaId = a?.status === "pronto" ? a.empresa?.id : undefined;

  useEffect(() => {
    if (empresaId === undefined) return;
    guardarAvisoDoDetalhe(frase);
    router.replace(`/empresas/${empresaId}`);
  }, [empresaId, frase, router]);

  if (consulta.isError || a?.status === "falhou") {
    return (
      <div className="mx-auto flex w-full max-w-[560px] flex-col gap-4">
        <section className="wl-panel flex flex-col gap-4">
          <h1 className="m-0 text-title">Não deu certo</h1>
          <p role="alert" className="m-0 text-body text-critical-ink">
            {a?.status === "falhou" ? a.mensagem : mensagemDoErro(consulta.error)}
          </p>
          <div className="flex justify-end">
            <Button variante="solido" onClick={aoVoltar}>
              Voltar ao formulário
            </Button>
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="mx-auto flex w-full max-w-[560px] flex-col gap-4">
      <section className="wl-panel flex flex-col gap-4" aria-live="polite">
        <div>
          <h1 className="m-0 text-title">{a?.status === "pronto" ? "Empresa criada" : "Criando a empresa"}</h1>
          <p className="mt-1 mb-0 text-caption text-ink-muted">{a?.status === "pronto" ? "Abrindo o detalhe da empresa." : "Isso leva alguns segundos."}</p>
        </div>
        {a?.empresa && <p className="wl-mono m-0 text-body">{a.empresa.endereco}</p>}
        {a?.passos && (
          <ul className="m-0 flex list-none flex-col gap-2 p-0">
            {a.passos.map((p) => (
              <li key={p.passo} className="flex items-center gap-3 text-body">
                <Icone de={p.feito_em ? Check : LoaderCircle} />
                <span className="flex-1">{p.texto}</span>
                {p.feito_em && <span className="text-caption text-ink-muted">{horaCurta(p.feito_em)}</span>}
              </li>
            ))}
          </ul>
        )}
        {!a && (
          <p className="m-0 text-body text-ink-muted" aria-busy="true">
            Criando…
          </p>
        )}
      </section>
    </div>
  );
}

/** Criar empresa (`Plat-Empresa-Nova`): só o Dono (`pode.criar_empresa`). Pede 2 etapas recentes no envio (ADR 0046, item 5). */
export function CriarEmpresa() {
  const router = useRouter();
  const { eu, executarComReconfirmacao } = useSessaoDoPainel();
  const podeCriar = eu.pode.criar_empresa;
  const planos = useQuery({ queryKey: ["plataforma", "planos"], queryFn: () => plataforma.planos(), enabled: podeCriar });

  const [razao, setRazao] = useState("");
  const [nome, setNome] = useState("");
  const [cnpj, setCnpj] = useState("");
  const [cidade, setCidade] = useState("");
  const [uf, setUf] = useState("");
  const [subdominio, setSubdominio] = useState("");
  const [editouEndereco, setEditouEndereco] = useState(false);
  const [admNome, setAdmNome] = useState("");
  const [email, setEmail] = useState("");
  const [celular, setCelular] = useState("");
  const [whatsapp, setWhatsapp] = useState(false);
  const [planoId, setPlanoId] = useState<number | null>(null);
  const [ciclo, setCiclo] = useState<CicloDoPainel>("mensal");
  const [situacao, setSituacao] = useState<SituacaoDoCnpjDoPainel | null>(null);
  const [endereco, setEndereco] = useState<Endereco | null>(null);
  const [erros, setErros] = useState<Record<string, string>>({});
  const [chave, setChave] = useState<string | null>(null);
  const preenchido = useRef(false);

  // Quem não pode criar (função sem `criar_empresa`) volta à lista: a tela não mostra o que a API recusa.
  useEffect(() => {
    if (!podeCriar) router.replace("/empresas");
  }, [podeCriar, router]);

  // CNPJ completo: a API diz a situação (PLT-16) e devolve os dados da Receita para preencher (ADR 0039).
  const digitos = soDigitos(cnpj);
  useEffect(() => {
    setSituacao(null);
    if (digitos.length !== 14) return;
    let vale = true;
    plataforma
      .checarCnpjDaNovaEmpresa(digitos)
      .then((r) => {
        if (!vale) return;
        setSituacao(r);
        setErros((e) => ({ ...e, cnpj: "" }));
        const dados = r.dados;
        if (dados && !preenchido.current) {
          preenchido.current = true;
          setRazao((v) => v || dados.razao_social);
          setNome((v) => v || dados.nome_fantasia || dados.razao_social);
          setCidade((v) => v || dados.cidade);
          setUf((v) => v || dados.uf);
        }
      })
      .catch((erro: unknown) => {
        if (vale) setErros((e) => ({ ...e, cnpj: erro instanceof ErroApi ? (erro.campos?.cnpj ?? erro.message) : mensagemDoErro(erro) }));
      });
    return () => {
      vale = false;
    };
  }, [digitos]);

  // Endereço: sugerido pelo nome fantasia até a pessoa editar; depois, só conferido.
  const alvoDoEndereco = editouEndereco ? subdominio : nome.trim();
  useEffect(() => {
    if (!alvoDoEndereco) return;
    let vale = true;
    const espera = setTimeout(() => {
      plataforma
        .checarEnderecoDaNovaEmpresa(editouEndereco ? { subdominio: alvoDoEndereco } : { nome: alvoDoEndereco })
        .then((r) => {
          if (!vale) return;
          setEndereco(r);
          if (!editouEndereco) setSubdominio(r.subdominio);
          setErros((e) => ({ ...e, subdominio: "" }));
        })
        .catch((erro: unknown) => {
          if (vale) setErros((e) => ({ ...e, subdominio: erro instanceof ErroApi ? (erro.campos?.subdominio ?? erro.message) : mensagemDoErro(erro) }));
        });
    }, ESPERA_DA_CHECAGEM_MS);
    return () => {
      vale = false;
      clearTimeout(espera);
    };
  }, [alvoDoEndereco, editouEndereco]);

  const aVenda = (planos.data ?? []).filter((p) => p.a_venda === true);
  const plano = aVenda.find((p) => p.id === planoId) ?? aVenda[0];
  const precoDe = (p: PlanoDaPlataforma, c: CicloDoPainel) => (c === "anual" ? p.preco_anual_centavos : p.preco_mensal_centavos);
  const bloqueado = situacao?.pode_comprar === false;
  const semTeste = situacao?.teste_gratis === false;
  const primeiroNome = admNome.trim().split(/\s+/)[0] ?? "";

  const criar = useMutation({
    mutationFn: () => {
      if (!plano) throw new Error("sem plano");
      return executarComReconfirmacao(() =>
        plataforma.criarEmpresa({
          razao_social: razao.trim(),
          nome_exibicao: nome.trim(),
          cnpj: digitos,
          subdominio,
          ...(cidade.trim() ? { cidade: cidade.trim() } : {}),
          ...(uf.trim() ? { uf: uf.trim().toUpperCase() } : {}),
          plano_id: plano.id,
          ciclo,
          preco_centavos: precoDe(plano, ciclo),
          administrador: { nome: admNome.trim(), email: email.trim(), celular: soDigitos(celular), aceita_whatsapp: whatsapp },
        }),
      );
    },
    onSuccess: (r) => setChave(r.pedido.chave),
    onError: (erro) => {
      if (erro instanceof ReconfirmacaoCancelada) return;
      // 409 `preco_mudou` (ADR 0047): a frase da API aparece embaixo e os preços da tela são lidos de novo; nenhum pedido foi criado.
      if (erro instanceof ErroApi && erro.codigo === "preco_mudou") void planos.refetch();
      if (erro instanceof ErroApi && erro.campos) setErros({ ...erro.campos });
      else if (erro instanceof ErroApi && erro.codigo === "subdominio_em_uso") setErros({ subdominio: erro.message });
      else if (erro instanceof ErroApi && (erro.codigo === "cnpj_em_uso" || erro.codigo === "fatura_anterior_em_atraso")) setErros({ cnpj: erro.message });
    },
  });

  function enviar() {
    const vazios: Record<string, string> = {};
    const exigir = (campo: string, valor: string) => {
      if (!valor.trim()) vazios[campo] = "Preencha este campo.";
    };
    exigir("razao_social", razao);
    exigir("nome_exibicao", nome);
    exigir("cnpj", cnpj);
    exigir("subdominio", subdominio);
    exigir("administrador.nome", admNome);
    exigir("administrador.email", email);
    exigir("administrador.celular", celular);
    setErros(vazios);
    if (Object.keys(vazios).length > 0 || !plano) return;
    criar.mutate();
  }

  if (!podeCriar) return null;

  if (chave) {
    const frase = semTeste ? "Empresa criada sem teste grátis: este CNPJ já foi cliente. A 1ª fatura vence hoje." : `Empresa criada. O convite foi para ${email.trim()}.`;
    return <Acompanhamento chave={chave} frase={frase} aoVoltar={() => { setChave(null); criar.reset(); }} />;
  }

  const erroGeral = criar.isError && !(criar.error instanceof ReconfirmacaoCancelada) && !(criar.error instanceof ErroApi && (criar.error.campos || ["subdominio_em_uso", "cnpj_em_uso", "fatura_anterior_em_atraso"].includes(criar.error.codigo))) ? mensagemDoErro(criar.error) : null;
  const erroDoCnpj = doCampo(erros, "cnpj") ?? (bloqueado ? (situacao?.mensagem ?? undefined) : undefined);
  const dicaDoEndereco = endereco && subdominio && endereco.subdominio === subdominio ? (endereco.disponivel ? `${endereco.endereco ?? ""} · disponível` : undefined) : undefined;
  const erroDoEndereco = doCampo(erros, "subdominio") ?? (endereco && endereco.subdominio === subdominio && !endereco.disponivel ? endereco.mensagem : undefined);

  return (
    <div className="mx-auto w-full max-w-[640px]">
      <form
        role="dialog"
        aria-label="Criar empresa"
        className="wl-panel flex flex-col gap-6"
        onSubmit={(ev) => {
          ev.preventDefault();
          if (!criar.isPending && !bloqueado) enviar();
        }}
      >
        <div>
          <h1 className="text-title">Criar empresa</h1>
          <p className="mt-1 mb-0 text-caption text-ink-muted">Para venda feita pela equipe. Quem compra pelo site não passa por aqui.</p>
        </div>

        <Secao titulo="1 · Empresa">
          <TextField cheio rotulo="CNPJ" mono inputMode="numeric" value={cnpj} onChange={(ev) => setCnpj(mascaraCnpj(ev.target.value))} erro={erroDoCnpj} />
          <TextField cheio rotulo="Razão social" value={razao} onChange={(ev) => setRazao(ev.target.value)} erro={doCampo(erros, "razao_social")} />
          <TextField cheio rotulo="Nome fantasia" value={nome} onChange={(ev) => setNome(ev.target.value)} erro={doCampo(erros, "nome_exibicao")} />
          <div className="grid grid-cols-[minmax(0,1fr)_96px] gap-4 [&>*]:min-w-0">
            <TextField cheio rotulo="Cidade" value={cidade} onChange={(ev) => setCidade(ev.target.value)} erro={doCampo(erros, "cidade")} />
            <TextField cheio rotulo="UF" value={uf} maxLength={2} onChange={(ev) => setUf(ev.target.value.toUpperCase())} erro={doCampo(erros, "uf")} />
          </div>
          <TextField
            cheio
            rotulo="Endereço no Giro"
            mono
            value={subdominio}
            autoComplete="off"
            onChange={(ev) => {
              setEditouEndereco(true);
              setSubdominio(ev.target.value.toLowerCase());
            }}
            dica={dicaDoEndereco}
            erro={erroDoEndereco}
          />
          {endereco && !endereco.disponivel && endereco.sugestao && (
            <div>
              <Button compacto onClick={() => { setEditouEndereco(true); setSubdominio(endereco.sugestao ?? ""); }}>
                Usar {endereco.sugestao}
              </Button>
            </div>
          )}
        </Secao>

        <Secao titulo="2 · Responsável">
          <TextField cheio rotulo="Nome" value={admNome} onChange={(ev) => setAdmNome(ev.target.value)} erro={doCampo(erros, "administrador.nome")} />
          <div className="grid gap-4 md:grid-cols-2">
            <TextField cheio rotulo="E-mail" type="email" value={email} onChange={(ev) => setEmail(ev.target.value)} erro={doCampo(erros, "administrador.email")} />
            <TextField cheio rotulo="Celular" inputMode="tel" value={celular} onChange={(ev) => setCelular(mascaraCelular(ev.target.value))} erro={doCampo(erros, "administrador.celular")} />
          </div>
          <label className="flex min-h-11 items-start gap-3 text-body">
            <input type="checkbox" className="mt-1" checked={whatsapp} onChange={(ev) => setWhatsapp(ev.target.checked)} />
            <span>
              Aceita mensagens pelo WhatsApp
              <span className="block text-caption text-ink-muted">Marque só se a pessoa aceitou receber a cobrança da assinatura pelo WhatsApp.</span>
            </span>
          </label>
        </Secao>

        <Secao titulo="3 · Plano">
          {planos.isError && (
            <p role="alert" className="m-0 text-body text-critical-ink">
              {mensagemDoErro(planos.error)}
            </p>
          )}
          {planos.isPending && (
            <p className="m-0 text-body text-ink-muted" aria-busy="true">
              Carregando os planos…
            </p>
          )}
          {plano && (
            <>
              <Escolha
                rotulo="Plano"
                opcoes={aVenda.map((p) => ({
                  valor: String(p.id),
                  titulo: p.nome,
                  apoio: `${precoNoCiclo(precoDe(p, ciclo), ciclo, dinheiro)} · ${limitesDoPlano({ veiculos: p.limite_veiculos ?? null, filiais: p.limite_filiais ?? null, usuarios: p.limite_usuarios ?? null })}`,
                }))}
                valor={String(plano.id)}
                aoMudar={(v) => setPlanoId(Number(v))}
              />
              <Escolha
                rotulo="Ciclo"
                opcoes={CICLOS.map((c) => ({ valor: c, titulo: ROTULO_DO_CICLO[c], apoio: apoioDoCiclo(c, plano) }))}
                valor={ciclo}
                aoMudar={(v) => setCiclo(v as CicloDoPainel)}
              />
            </>
          )}
          {doCampo(erros, "plano_id") && (
            <p role="alert" className="m-0 text-body text-critical-ink">
              {doCampo(erros, "plano_id")}
            </p>
          )}
          <Nota>{semTeste ? (situacao?.aviso ?? "Este CNPJ já usou o teste grátis. A 1ª fatura vence hoje.") : "Teste grátis de 14 dias, sem cartão. A 1ª fatura vence no dia seguinte ao fim do teste."}</Nota>
        </Secao>

        {erroGeral && (
          <p role="alert" className="m-0 text-body text-critical-ink">
            {erroGeral}
          </p>
        )}
        <p className="m-0 text-caption text-ink-muted">{primeiroNome ? `${primeiroNome} recebe` : "O responsável recebe"} um e-mail para criar a senha e seguir o assistente.</p>
        <div className="flex flex-wrap justify-end gap-2">
          <Link href="/empresas" className="wl-btn">
            Cancelar
          </Link>
          <Button type="submit" variante="solido" disabled={criar.isPending || bloqueado || !plano}>
            {criar.isPending ? "Criando…" : "Criar e enviar convite"}
          </Button>
        </div>
      </form>
    </div>
  );
}
