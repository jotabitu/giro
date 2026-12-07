// Link de entrada do suporte de uso único (PLT-07; ADR 0013, adendo de 06 dez 2026): docs/api/contas.md, "Página de entrada".
import { afterEach, describe, expect, it, vi } from "vitest";
import { contas, ErroApi, type Eu } from "@/lib/api";
import { entrarPeloLinkDoSuporte, mensagemDaEntrada } from "./suporte";

const LINK_USADO = "Este link já foi usado. Abra um novo acesso de suporte.";

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("entrada pelo link do suporte (PLT-07, uso único)", () => {
  it("troca o código uma vez só, também com o efeito rodando duas vezes (modo estrito)", async () => {
    const trocar = vi.spyOn(contas, "trocarCodigoDoSuporte");
    const entrar = vi.spyOn(contas, "entrarComoSuporte");
    const troca: { current: Promise<Eu> | null } = { current: null };
    const primeira = entrarPeloLinkDoSuporte(troca, "codigo-valido");
    const segunda = entrarPeloLinkDoSuporte(troca, "codigo-valido");
    expect(segunda).toBe(primeira);
    const eu = await primeira;
    expect(trocar).toHaveBeenCalledOnce();
    expect(trocar).toHaveBeenCalledWith("codigo-valido");
    expect(entrar).toHaveBeenCalledWith("suporte-valido"); // o token que saiu da troca
    expect(eu.suporte).not.toBeNull();
  });

  it("nem o código nem o token vão para armazenamento", async () => {
    const armazenamento = { setItem: vi.fn(), getItem: vi.fn(), removeItem: vi.fn() };
    vi.stubGlobal("localStorage", armazenamento);
    vi.stubGlobal("sessionStorage", armazenamento);
    await entrarPeloLinkDoSuporte({ current: null }, "codigo-valido");
    expect(armazenamento.setItem).not.toHaveBeenCalled();
  });

  it("410 link_usado mostra a mensagem da API", async () => {
    const erro = await entrarPeloLinkDoSuporte({ current: null }, "codigo-usado").catch((e: unknown) => e);
    expect(erro).toMatchObject({ status: 410, codigo: "link_usado" });
    expect(mensagemDaEntrada(erro)).toBe(LINK_USADO);
  });

  it("429 mostra a mensagem da API; 401 PLT-07 cai em 'O acesso de suporte terminou'", async () => {
    expect(mensagemDaEntrada(new ErroApi(429, "muitas_requisicoes", "Muitas tentativas. Tente de novo em alguns minutos."))).toBe(
      "Muitas tentativas. Tente de novo em alguns minutos.",
    );
    const terminou = await entrarPeloLinkDoSuporte({ current: null }, "codigo-de-outra-empresa").catch((e: unknown) => e);
    expect(terminou).toMatchObject({ status: 401, codigo: "PLT-07" });
    expect(mensagemDaEntrada(terminou)).toBeNull();
  });
});
