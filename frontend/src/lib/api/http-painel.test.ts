// Cliente HTTP do painel da plataforma (T-525 L1-F1; ADR 0046, itens 2, 3 e 5): sessão própria, separada da da empresa.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { accessAtual, definirAccess } from "./http";
import { accessDoPainel, aoPerderSessaoDoPainel, definirAccessDoPainel } from "./http-painel";
import { chaveDaUri, plataformaApi } from "./plataforma";
import { ErroApi } from "./tipos";

type Resposta = { status?: number; corpo?: unknown };
let fetchMock: ReturnType<typeof vi.fn>;

function responder(...respostas: Resposta[]) {
  for (const r of respostas) {
    fetchMock.mockImplementationOnce(async () => new Response(r.status === 204 || r.corpo === undefined ? null : JSON.stringify(r.corpo), { status: r.status ?? 200, headers: { "content-type": "application/json" } }));
  }
}
const chamada = (n: number) => fetchMock.mock.calls[n] as [string, RequestInit & { headers: Record<string, string> }];

beforeEach(() => {
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  definirAccessDoPainel(null);
  definirAccess(null);
});
afterEach(() => vi.unstubAllGlobals());

async function falha(p: Promise<unknown>): Promise<ErroApi> {
  try {
    await p;
  } catch (e) {
    if (e instanceof ErroApi) return e;
  }
  throw new Error("esperava um ErroApi");
}

const USUARIO = { id: 1, nome: "Você", email: "dono@giro.example", funcao: "dono", pode: {} };

describe("entrar", () => {
  it("manda e-mail, senha e código juntos, sem aparelho, e guarda o access só do painel", async () => {
    responder({ corpo: { etapa: "pronto", access: "painel-1", usuario: USUARIO } });
    const r = await plataformaApi.entrar({ email: "dono@giro.example", senha: "x", codigo: "123456" });
    expect(r.etapa).toBe("pronto");
    const [url, init] = chamada(0);
    expect(url).toBe("/api/plataforma/auth/entrar/");
    expect(JSON.parse(init.body as string)).toEqual({ email: "dono@giro.example", senha: "x", codigo: "123456" });
    expect(init.headers.Authorization).toBeUndefined();
    expect(accessDoPainel()).toBe("painel-1");
    expect(accessAtual()).toBeNull();
  });

  it("com código de recuperação, é o mesmo corpo com o outro campo", async () => {
    responder({ corpo: { etapa: "pronto", access: "p", usuario: USUARIO } });
    await plataformaApi.entrar({ email: "a@b.c", senha: "x", codigo_recuperacao: "K7QF-29XM" });
    expect(JSON.parse(chamada(0)[1].body as string)).toEqual({ email: "a@b.c", senha: "x", codigo_recuperacao: "K7QF-29XM" });
  });

  it("etapa configurar_2fa não guarda access", async () => {
    responder({ corpo: { etapa: "configurar_2fa", token_pre_2fa: "pre" } });
    const r = await plataformaApi.entrar({ email: "a@b.c", senha: "x", codigo: "123456" });
    expect(r).toEqual({ etapa: "configurar_2fa", token_pre_2fa: "pre" });
    expect(accessDoPainel()).toBeNull();
  });

  it("erro 401 de credenciais mostra a mensagem da API e não tenta renovar", async () => {
    responder({ status: 401, corpo: { codigo: "credenciais_invalidas", mensagem: "E-mail, senha ou código incorretos" } });
    const e = await falha(plataformaApi.entrar({ email: "a@b.c", senha: "x", codigo: "000000" }));
    expect(e.message).toBe("E-mail, senha ou código incorretos");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("configurar o autenticador", () => {
  it("usa o token pré-2FA no cabeçalho e tira a chave da otpauth_uri", async () => {
    responder({ corpo: { otpauth_uri: "otpauth://totp/Giro:dono@giro.example?secret=JBSWY3DP&issuer=Giro" } });
    const r = await plataformaApi.configurar2fa("pre-token");
    expect(chamada(0)[1].headers.Authorization).toBe("Bearer pre-token");
    expect(r.chave).toBe("JBSWY3DP");
  });

  it("chaveDaUri devolve null para texto que não é URI", () => {
    expect(chaveDaUri("isto não é uma uri")).toBeNull();
  });

  it("verificar guarda o access e devolve os códigos de recuperação", async () => {
    responder({ corpo: { etapa: "pronto", access: "painel-2", usuario: USUARIO, codigos_recuperacao: ["aaaa-bbbb"] } });
    const r = await plataformaApi.verificar2fa("pre-token", { codigo: "123456" });
    expect(r.etapa === "pronto" && r.codigos_recuperacao).toEqual(["aaaa-bbbb"]);
    expect(accessDoPainel()).toBe("painel-2");
  });
});

describe("renovar (cookie, X-Requested-With)", () => {
  it("chama a rota do painel, não a da empresa, com o cabeçalho e sem Authorization", async () => {
    responder({ corpo: { access: "novo" } });
    await plataformaApi.renovar();
    const [url, init] = chamada(0);
    expect(url).toBe("/api/plataforma/auth/renovar/");
    expect(init.method).toBe("POST");
    expect(init.headers["X-Requested-With"]).toBe("giro");
    expect(init.headers.Authorization).toBeUndefined();
    expect(accessDoPainel()).toBe("novo");
  });

  it("access vencido: renova uma vez e repete a chamada com o access novo", async () => {
    definirAccessDoPainel("vencido");
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "Entre de novo" } }, { corpo: { access: "novo" } }, { corpo: USUARIO });
    const eu = await plataformaApi.eu();
    expect(eu).toEqual(USUARIO);
    expect(chamada(0)[1].headers.Authorization).toBe("Bearer vencido");
    expect(chamada(1)[0]).toBe("/api/plataforma/auth/renovar/");
    expect(chamada(2)[1].headers.Authorization).toBe("Bearer novo");
  });

  it("várias chamadas que falham juntas esperam a mesma renovação", async () => {
    definirAccessDoPainel("vencido");
    responder(
      { status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } },
      { status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } },
      { corpo: { access: "novo" } },
      { corpo: { contadores: {} } },
      { corpo: USUARIO },
    );
    await Promise.all([plataformaApi.contadores(), plataformaApi.eu()]);
    expect(fetchMock.mock.calls.filter(([u]) => u === "/api/plataforma/auth/renovar/")).toHaveLength(1);
  });
});

describe("sessão que acaba", () => {
  it("401 sessao_encerrada leva ao login sem tentar renovar", async () => {
    definirAccessDoPainel("a");
    const perdeu = vi.fn();
    const sai = aoPerderSessaoDoPainel(perdeu);
    responder({ status: 401, corpo: { codigo: "sessao_encerrada", mensagem: "Sua sessão terminou" } });
    const e = await falha(plataformaApi.eu());
    sai();
    expect(e.codigo).toBe("sessao_encerrada");
    expect(perdeu).toHaveBeenCalledTimes(1);
    expect(accessDoPainel()).toBeNull();
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });

  it("renovação recusada (cookie vencido) leva ao login", async () => {
    definirAccessDoPainel("a");
    const perdeu = vi.fn();
    const sai = aoPerderSessaoDoPainel(perdeu);
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } }, { status: 401, corpo: { codigo: "sessao_encerrada", mensagem: "Sua sessão terminou" } });
    await falha(plataformaApi.eu());
    sai();
    expect(perdeu).toHaveBeenCalledTimes(1);
    expect(accessDoPainel()).toBeNull();
  });

  it("sair chama a rota do painel com o cabeçalho e apaga o access mesmo se a chamada falhar", async () => {
    definirAccessDoPainel("a");
    responder({ status: 500, corpo: { codigo: "erro", mensagem: "x" } });
    await falha(plataformaApi.sair());
    expect(chamada(0)[0]).toBe("/api/plataforma/auth/sair/");
    expect(chamada(0)[1].headers["X-Requested-With"]).toBe("giro");
    expect(accessDoPainel()).toBeNull();
  });
});

describe("reconfirmar as 2 etapas (A1, ADR 0046, item 5)", () => {
  it("manda o código com o access do painel e troca o access em memória", async () => {
    definirAccessDoPainel("antigo");
    responder({ corpo: { access: "novo" } });
    await plataformaApi.reconfirmar2fa({ codigo: "123456" });
    const [url, init] = chamada(0);
    expect(url).toBe("/api/plataforma/auth/2fa/reconfirmar/");
    expect(init.headers.Authorization).toBe("Bearer antigo");
    expect(init.headers["X-Requested-With"]).toBeUndefined();
    expect(accessDoPainel()).toBe("novo");
  });

  it("código errado (401 credenciais_invalidas) é erro do campo: não renova e não derruba a sessão", async () => {
    definirAccessDoPainel("a");
    const perdeu = vi.fn();
    const sai = aoPerderSessaoDoPainel(perdeu);
    responder({ status: 401, corpo: { codigo: "credenciais_invalidas", mensagem: "Código incorreto" } });
    const e = await falha(plataformaApi.reconfirmar2fa({ codigo: "000000" }));
    sai();
    expect(e.codigo).toBe("credenciais_invalidas");
    expect(perdeu).not.toHaveBeenCalled();
    expect(accessDoPainel()).toBe("a");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("separação da sessão da empresa", () => {
  it("o access da empresa nunca vai nas rotas do painel, e o do painel nunca vai nas da empresa", async () => {
    definirAccess("da-empresa");
    definirAccessDoPainel("do-painel");
    responder({ corpo: USUARIO });
    await plataformaApi.eu();
    expect(chamada(0)[1].headers.Authorization).toBe("Bearer do-painel");
    expect(chamada(0)[1].headers["X-Filial"]).toBeUndefined();
    expect(accessAtual()).toBe("da-empresa");
  });
});

describe("convite", () => {
  it("consultar e aceitar mandam o token no corpo, sem sessão", async () => {
    definirAccessDoPainel("a");
    responder({ corpo: { email: "l@g.com", nome: "Larissa", funcao: "suporte", expira_em: "2026-12-13" } }, { corpo: { etapa: "configurar_2fa", token_pre_2fa: "pre" } });
    await plataformaApi.consultarConvite({ token: "t-1" });
    const r = await plataformaApi.aceitarConvite({ token: "t-1", senha: "uma senha longa 123" });
    expect(chamada(0)[0]).toBe("/api/plataforma/convites/consultar/");
    expect(JSON.parse(chamada(0)[1].body as string)).toEqual({ token: "t-1" });
    expect(chamada(0)[1].headers.Authorization).toBeUndefined();
    expect(chamada(1)[0]).toBe("/api/plataforma/convites/aceitar/");
    expect(JSON.parse(chamada(1)[1].body as string)).toEqual({ token: "t-1", senha: "uma senha longa 123" });
    expect(r).toEqual({ etapa: "configurar_2fa", token_pre_2fa: "pre" });
    // Aceitar não abre a sessão: só o 2fa/verificar guarda o access.
    expect(accessDoPainel()).toBe("a");
  });
});
