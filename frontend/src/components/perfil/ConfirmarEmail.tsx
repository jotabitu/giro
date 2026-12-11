"use client";

import { TriangleAlert, Check } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Icone } from "@/design-system";
import { perfil, perfilPlataforma } from "@/lib/api";
import { mensagemDoErro } from "@/lib/erros";
import { useTokenDoFragmento } from "@/lib/fragmento";
import { Aviso } from "@/components/acesso/Aviso";
import { PaginaAcesso, Passo } from "@/components/acesso/PaginaAcesso";

// Página pública `/entrar/confirmar-email#<token>` (USR-12, docs/api/perfil.md). O token vem do fragmento, é apagado da barra e vai no corpo,
// nunca na URL. Sem sessão: a pessoa pode abrir o link em outro aparelho. Uma só resposta para link vencido, usado ou substituído.

type Estado = { tipo: "lendo" } | { tipo: "pronto"; mensagem: string } | { tipo: "erro"; mensagem: string };

/** `painel`: o link da equipe Giro (`/plataforma/entrar/confirmar-email`, PLT-22): confirma na API do painel e leva ao login do painel. */
export function ConfirmarEmail({ painel = false }: { painel?: boolean }) {
  const api = painel ? perfilPlataforma : perfil;
  const { pronto, token } = useTokenDoFragmento();
  const [estado, setEstado] = useState<Estado>({ tipo: "lendo" });
  const enviado = useRef(false);

  useEffect(() => {
    if (!pronto || enviado.current) return;
    enviado.current = true;
    if (token === null) {
      setEstado({ tipo: "erro", mensagem: "Este link venceu. Peça a troca de novo em Meu perfil." });
      return;
    }
    api
      .confirmarEmail(token)
      .then((r) => setEstado({ tipo: "pronto", mensagem: r.mensagem }))
      .catch((e: unknown) => setEstado({ tipo: "erro", mensagem: mensagemDoErro(e) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `api` só muda com `painel`, que não muda na vida da página
  }, [pronto, token]);

  if (estado.tipo === "lendo") {
    return (
      <PaginaAcesso titulo="Confirmar e-mail">
        <p className="text-body text-ink-muted" aria-busy="true">
          Confirmando…
        </p>
      </PaginaAcesso>
    );
  }
  const ok = estado.tipo === "pronto";
  return (
    <PaginaAcesso titulo="Confirmar e-mail">
      <Passo numero={<Icone de={ok ? Check : TriangleAlert} />} titulo={ok ? "E-mail confirmado" : "Não foi possível confirmar"}>
        <Aviso tipo={ok ? "info" : "erro"}>{estado.mensagem}</Aviso>
        <div className="grid md:flex">
          <Link className="wl-btn wl-btn--solid" href="/entrar">
            Entrar
          </Link>
        </div>
      </Passo>
    </PaginaAcesso>
  );
}
