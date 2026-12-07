// Cliente HTTP (T-126): JWT, renovação, erros 401/403/409/422 no formato da API e cursores das listas.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ErroApi } from "./tipos";
import { accessAtual, aoPerderSessao, aoTerminarSuporte, chamar, chamarArquivo, chamarComStatus, cursoresDaLista, definirAccess, definirFilial, emModoSuporte, http, renovarAccess } from "./http";
import { contasApi } from "./contas";
import { locacoesApi } from "./locacoes";
import { financeiroApi } from "./financeiro";

type Resposta = { status?: number; corpo?: unknown };
let fetchMock: ReturnType<typeof vi.fn>;

function responder(...respostas: Resposta[]) {
  for (const r of respostas) {
    fetchMock.mockImplementationOnce(async () => new Response(r.status === 204 || r.corpo === undefined ? null : JSON.stringify(r.corpo), { status: r.status ?? 200, headers: { "content-type": "application/json" } }));
  }
}
const chamada = (n: number) => fetchMock.mock.calls[n] as [string, RequestInit & { headers: Record<string, string> }];

beforeEach(() => {
  definirFilial(null);
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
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

describe("reconfirmar as 2 etapas (USR-02, ADR 0032)", () => {
  it("manda o código com o access da sessão e troca o access em memória, sem tocar no cookie", async () => {
    definirAccess("antigo");
    responder({ corpo: { access: "novo" } });
    await contasApi.reconfirmar2fa({ codigo: "123456" });
    const [url, init] = chamada(0);
    expect(url).toBe("/api/auth/2fa/reconfirmar/");
    expect(init.headers.Authorization).toBe("Bearer antigo");
    expect(init.headers["X-Requested-With"]).toBeUndefined();
    expect(JSON.parse(init.body as string)).toEqual({ codigo: "123456" });
    expect(accessAtual()).toBe("novo");
  });

  it("código errado (400) mantém o access e devolve o erro no campo", async () => {
    definirAccess("antigo");
    responder({ status: 400, corpo: { codigo: "validacao", mensagem: "Confira os campos destacados", campos: { codigo: ["Código incorreto."] } } });
    const e = await falha(contasApi.reconfirmar2fa({ codigo: "000000" }));
    expect(e.status).toBe(400);
    expect(e.campos).toEqual({ codigo: "Código incorreto." });
    expect(accessAtual()).toBe("antigo");
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
});

describe("chamadas autenticadas", () => {
  it("manda o access em Authorization e a query sem valores vazios", async () => {
    definirAccess("abc");
    responder({ corpo: { resultados: [] } });
    await http.get("/api/veiculos/", { status: "alugado", busca: "", tipo_veiculo: undefined });
    const [url, init] = chamada(0);
    expect(url).toBe("/api/veiculos/?status=alugado");
    expect(init.headers.Authorization).toBe("Bearer abc");
  });

  it("access vencido: renova uma vez e repete a chamada", async () => {
    definirAccess("velho");
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } }, { corpo: { access: "novo" } }, { corpo: { id: 1 } });
    expect(await http.get("/api/auth/eu/")).toEqual({ id: 1 });
    expect(chamada(1)[0]).toBe("/api/auth/renovar/");
    expect(chamada(1)[1].headers["X-Requested-With"]).toBe("giro");
    expect(chamada(2)[1].headers.Authorization).toBe("Bearer novo");
  });

  it("várias chamadas vencidas juntas usam uma só renovação", async () => {
    definirAccess("velho");
    fetchMock.mockImplementation(async (url: string, init: { headers: Record<string, string> }) => {
      if (url === "/api/auth/renovar/") return new Response(JSON.stringify({ access: "novo" }), { status: 200 });
      if (init.headers.Authorization === "Bearer novo") return new Response(JSON.stringify({ ok: true }), { status: 200 });
      return new Response(JSON.stringify({ codigo: "nao_autenticado", mensagem: "x" }), { status: 401 });
    });
    await Promise.all([http.get("/api/a/"), http.get("/api/b/"), http.get("/api/c/")]);
    expect(fetchMock.mock.calls.filter((c) => c[0] === "/api/auth/renovar/")).toHaveLength(1);
  });

  it("renovação recusada: avisa que a sessão acabou e devolve o 401", async () => {
    definirAccess("velho");
    const aviso = vi.fn();
    const sair = aoPerderSessao(aviso);
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } }, { status: 401, corpo: { codigo: "sessao_encerrada", mensagem: "Sessão encerrada" } });
    const erro = await falha(http.get("/api/auth/eu/"));
    sair();
    expect(erro.status).toBe(401);
    expect(aviso).toHaveBeenCalledOnce();
  });

  it("sessao_encerrada na chamada não tenta renovar", async () => {
    definirAccess("a");
    const aviso = vi.fn();
    const sair = aoPerderSessao(aviso);
    responder({ status: 401, corpo: { codigo: "sessao_encerrada", mensagem: "Sessão encerrada" } });
    await falha(http.get("/api/clientes/"));
    sair();
    expect(fetchMock).toHaveBeenCalledOnce();
    expect(aviso).toHaveBeenCalledOnce();
  });
});

describe("erros no formato da API", () => {
  it("403 mantém código e mensagem", async () => {
    definirAccess("a");
    responder({ status: 403, corpo: { codigo: "permissao", mensagem: "Você não pode fazer isto" } });
    const e = await falha(http.post("/api/locacoes/1/cancelar/", {}));
    expect([e.status, e.codigo, e.message]).toEqual([403, "permissao", "Você não pode fazer isto"]);
  });

  it("409 e 422 trazem `detalhes`", async () => {
    definirAccess("a");
    responder({ status: 409, corpo: { codigo: "troca_pendente", mensagem: "m", detalhes: { troca_id: 4 } } }, { status: 422, corpo: { codigo: "vistoria_pendente", mensagem: "m", detalhes: { pendencias: [{ codigo: "km" }] } } });
    expect((await falha(http.post("/api/x/"))).detalhes).toEqual({ troca_id: 4 });
    expect((await falha(http.post("/api/y/"))).detalhes).toEqual({ pendencias: [{ codigo: "km" }] });
  });

  it("400 validacao: `campos` da API (lista de textos) vira texto por campo", async () => {
    definirAccess("a");
    responder({ status: 400, corpo: { codigo: "validacao", mensagem: "Confira os campos destacados", campos: { cnpj: ["CNPJ inválido", "outro"], endereco: { cep: ["CEP inválido"] } } } });
    const e = await falha(http.post("/api/clientes/", {}));
    expect(e.campos).toEqual({ cnpj: "CNPJ inválido", endereco: "CEP inválido" });
  });

  it("resposta que não é JSON (proxy fora do ar) vira mensagem genérica", async () => {
    definirAccess("a");
    fetchMock.mockResolvedValueOnce(new Response("<html>Bad Gateway</html>", { status: 502 }));
    const e = await falha(http.get("/api/x/"));
    expect([e.status, e.codigo]).toEqual([502, "erro_servidor"]);
    expect(e.message).toBe("Não foi possível concluir agora. Tente de novo.");
  });

  it("sem rede responde sem_conexao", async () => {
    definirAccess("a");
    fetchMock.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect((await falha(http.get("/api/x/"))).codigo).toBe("sem_conexao");
  });
});

describe("formatos", () => {
  it("204 não tem corpo", async () => {
    definirAccess("a");
    responder({ status: 204 });
    expect(await chamar("DELETE", "/api/vistorias/1/avarias/2/")).toBeUndefined();
  });

  it("FormData vai como multipart, sem Content-Type fixo", async () => {
    definirAccess("a");
    responder({ status: 201, corpo: {} });
    const f = new FormData();
    f.set("posicao", "frente");
    await chamarComStatus("POST", "/api/vistorias/1/fotos/", { corpo: f });
    expect(chamada(0)[1].body).toBe(f);
    expect(chamada(0)[1].headers["Content-Type"]).toBeUndefined();
  });

  it("proximo e anterior viram o cursor puro", () => {
    const r = cursoresDaLista({ resultados: [], proximo: "http://motorapida.localhost:3000/api/veiculos/?cursor=cD0y&status=alugado", anterior: null }) as { proximo: string; anterior: null };
    expect(r.proximo).toBe("cD0y");
    expect(r.anterior).toBeNull();
  });
});

describe("contas", () => {
  it("entrar sem 2 etapas guarda o access em memória; as chamadas seguintes o usam", async () => {
    responder({ corpo: { etapa: "pronto", access: "tok", usuario: { id: 1 } } }, { corpo: { id: 1 } });
    const r = await contasApi.entrar({ email: "a@b.com", senha: "x", aparelho: "desktop" });
    expect(r.etapa).toBe("pronto");
    expect(chamada(0)[1].headers.Authorization).toBeUndefined();
    await contasApi.eu();
    expect(chamada(1)[1].headers.Authorization).toBe("Bearer tok");
  });

  it("2 etapas: o código vai com o token pré-2fa e o access só vale depois do `pronto`", async () => {
    responder({ corpo: { etapa: "verificar_2fa", token_pre_2fa: "pre" } }, { corpo: { etapa: "pronto", access: "final", usuario: {} } });
    await contasApi.entrar({ email: "a@b.com", senha: "x", aparelho: "celular" });
    expect(accessAtual()).toBeNull();
    await contasApi.verificar2fa("pre", { codigo: "123456" });
    expect(chamada(1)[1].headers.Authorization).toBe("Bearer pre");
    expect(JSON.parse(chamada(1)[1].body as string)).toEqual({ codigo: "123456" });
    expect(accessAtual()).toBe("final");
  });

  it("sair apaga o access mesmo se a API falhar", async () => {
    definirAccess("a");
    responder({ status: 500, corpo: {} });
    await falha(contasApi.sair());
    expect(chamada(0)[1].headers["X-Requested-With"]).toBe("giro");
    expect(accessAtual()).toBeNull();
  });

  it("renovar troca o cookie por um access novo", async () => {
    responder({ corpo: { access: "n" } });
    expect(await renovarAccess()).toBe("n");
    expect(accessAtual()).toBe("n");
  });
});

describe("locações", () => {
  it("cancelar com 202 devolve o pedido de aprovação", async () => {
    definirAccess("a");
    responder({ status: 202, corpo: { pedido_aprovacao: { id: 88, tipo: "APR-02", status: "pendente" } } });
    const r = await locacoesApi.cancelar(1, { motivo: "m", forma_devolucao: "pix" });
    expect(r).toEqual({ status: 202, pedido: { id: 88, tipo: "APR-02", status: "pendente" } });
  });

  it("cancelar com 200 devolve a locação", async () => {
    definirAccess("a");
    responder({ corpo: { id: 1, status: "cancelada" } });
    const r = await locacoesApi.cancelar(1, { motivo: "m", forma_devolucao: "pix" });
    expect(r.status).toBe(200);
  });

  it("listar manda os filtros e o cursor", async () => {
    definirAccess("a");
    responder({ corpo: { resultados: [], proximo: null, anterior: null } });
    await locacoesApi.listar({ aba: "abertas", busca: "lucas", cursor: "xyz" });
    expect(chamada(0)[0]).toBe("/api/locacoes/?aba=abertas&busca=lucas&cursor=xyz");
  });
});

describe("contas a receber (T-511)", () => {
  it("listarContas manda o cursor da página com os filtros", async () => {
    definirAccess("a");
    responder({ corpo: { resultados: [], proximo: null, anterior: null } });
    await financeiroApi.listarContas({ periodo: "mes", situacao: "a_vencer", cursor: "cD0y" });
    expect(chamada(0)[0]).toBe("/api/financeiro/contas-receber/?periodo=mes&situacao=a_vencer&cursor=cD0y");
  });
});

describe("filial escolhida (USR-07, T-161)", () => {
  it("manda X-Filial com o id ou com \"todas\" em toda chamada da sessão", async () => {
    definirAccess("abc");
    definirFilial("2");
    responder({ corpo: { resultados: [] } }, { corpo: { resultados: [] } });
    await http.get("/api/financeiro/contas-receber/");
    definirFilial("todas");
    await http.post("/api/financeiro/caixas/", { troco_centavos: 20000 });
    expect(chamada(0)[1].headers["X-Filial"]).toBe("2");
    expect(chamada(1)[1].headers["X-Filial"]).toBe("todas");
  });

  it("sem escolha, sem cabeçalho; e as rotas de conta, seletor, login e renovação nunca levam", async () => {
    definirAccess("abc");
    responder({ corpo: {} });
    await http.get("/api/veiculos/");
    expect(chamada(0)[1].headers["X-Filial"]).toBeUndefined();

    definirFilial("1");
    responder({ corpo: { id: 1 } }, { corpo: { pode_escolher_todas: false, resultados: [] } }, { corpo: { etapa: "verificar_2fa" } }, { corpo: { access: "novo" } });
    await contasApi.eu();
    await chamar("GET", "/api/filiais/minhas/", { semFilial: true });
    await contasApi.entrar({ email: "a@b.c", senha: "x", aparelho: "desktop" });
    await renovarAccess();
    for (const n of [1, 2, 3, 4]) expect(chamada(n)[1].headers["X-Filial"], String(n)).toBeUndefined();
  });

  it("sessão perdida esquece a filial", async () => {
    definirAccess("abc");
    definirFilial("1");
    const sair = aoPerderSessao(() => {});
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } }, { status: 401, corpo: { codigo: "token_invalido", mensagem: "x" } });
    await falha(http.get("/api/veiculos/"));
    sair();
    definirAccess("outro");
    responder({ corpo: {} });
    await http.get("/api/veiculos/");
    expect(chamada(2)[1].headers["X-Filial"]).toBeUndefined();
  });
});

describe("sair e entrar de novo (T-161)", () => {
  it("depois de sair com uma filial escolhida, o login seguinte sai na hora, sem cabeçalho de filial", async () => {
    definirAccess("abc");
    definirFilial("todas");
    responder({ status: 204 });
    await contasApi.sair();
    expect(accessAtual()).toBeNull();

    responder({ corpo: { etapa: "pronto", access: "novo", usuario: { id: 4 } } });
    const r = await contasApi.entrar({ email: "bruna@motorapida.com.br", senha: "x", aparelho: "desktop" });
    expect(r.etapa).toBe("pronto");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(chamada(1)[0]).toBe("/api/auth/entrar/");
    expect(chamada(1)[1].headers.Authorization).toBeUndefined();
    expect(chamada(1)[1].headers["X-Filial"]).toBeUndefined();
    expect(accessAtual()).toBe("novo");

    responder({ corpo: {} });
    await http.get("/api/veiculos/");
    expect(chamada(2)[1].headers["X-Filial"]).toBeUndefined();
  });

  it("sair com a API falhando e uma renovação recusada no meio não prende o login seguinte", async () => {
    definirAccess("abc");
    definirFilial("1");
    const fora = aoPerderSessao(() => {});
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "x" } }, { status: 401, corpo: { codigo: "token_invalido", mensagem: "x" } }, { status: 500 });
    await falha(http.get("/api/filiais/minhas/"));
    await falha(contasApi.sair());
    fora();

    responder({ corpo: { etapa: "pronto", access: "novo", usuario: { id: 4 } } });
    await expect(contasApi.entrar({ email: "bruna@motorapida.com.br", senha: "x", aparelho: "desktop" })).resolves.toMatchObject({ etapa: "pronto" });
    expect(chamada(3)[0]).toBe("/api/auth/entrar/");
  });
});

describe("401 atrasado da sessão que acabou (T-161)", () => {
  it("não derruba a sessão de quem entrou depois; a chamada repete com o access novo", async () => {
    definirAccess("antigo");
    const perdeu = vi.fn();
    const fora = aoPerderSessao(perdeu);
    let soltar: (r: Response) => void = () => {};
    fetchMock.mockImplementationOnce(() => new Promise<Response>((res) => (soltar = res)));
    const chamadaAntiga = http.get("/api/painel/contadores/");
    definirAccess("novo");
    responder({ corpo: { ok: true } });
    soltar(new Response(JSON.stringify({ codigo: "nao_autenticado", mensagem: "x" }), { status: 401 }));
    await expect(chamadaAntiga).resolves.toEqual({ ok: true });
    expect(chamada(1)[1].headers.Authorization).toBe("Bearer novo");
    expect(perdeu).not.toHaveBeenCalled();
    expect(accessAtual()).toBe("novo");
    fora();
  });
});

describe("modo suporte (PLT-07, ADR 0013)", () => {
  const euComSuporte = { id: 1, suporte: { acesso_suporte_id: 31, nome: "Diego Santos", permissao: "ver", fim: "2026-10-07T15:30:00Z", motivo: "Chamado #1042" } };

  it("troca o código do link pelo token sem mandar sessão nem cookie (PLT-07, uso único)", async () => {
    definirAccess("access-de-outra-aba");
    responder({ corpo: { access: "tok-suporte" } });
    const token = await contasApi.trocarCodigoDoSuporte("codigo-do-link");
    const [url, init] = chamada(0);
    expect(url).toBe("/api/auth/suporte/entrar/");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({ codigo: "codigo-do-link" });
    expect(init.headers.Authorization).toBeUndefined();
    expect(token).toBe("tok-suporte");
    expect(accessAtual()).toBe("access-de-outra-aba");
  });

  it("410 link_usado na troca devolve a mensagem da API, sem renovar", async () => {
    responder({ status: 410, corpo: { codigo: "link_usado", mensagem: "Este link já foi usado. Abra um novo acesso de suporte." } });
    const erro = await falha(contasApi.trocarCodigoDoSuporte("codigo-do-link"));
    expect(erro.codigo).toBe("link_usado");
    expect(erro.status).toBe(410);
    expect(erro.message).toBe("Este link já foi usado. Abra um novo acesso de suporte.");
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("entra com o token do link, manda como Bearer e não usa o cookie de refresh", async () => {
    responder({ corpo: euComSuporte });
    const eu = await contasApi.entrarComoSuporte("tok-suporte");
    const [url, init] = chamada(0);
    expect(url).toBe("/api/auth/eu/");
    expect(init.headers.Authorization).toBe("Bearer tok-suporte");
    expect(init.headers["X-Requested-With"]).toBeUndefined();
    expect(eu.suporte?.nome).toBe("Diego Santos");
    expect(emModoSuporte()).toBe(true);
  });

  it("401 PLT-07 não chama renovar: apaga o token, sai do modo suporte e avisa", async () => {
    responder({ corpo: euComSuporte });
    await contasApi.entrarComoSuporte("tok-suporte");
    const aviso = vi.fn();
    const perdeu = vi.fn();
    const sairSuporte = aoTerminarSuporte(aviso);
    const sairSessao = aoPerderSessao(perdeu);
    responder({ status: 401, corpo: { codigo: "PLT-07", mensagem: "O acesso de suporte terminou" } });
    const erro = await falha(http.get("/api/clientes/"));
    sairSuporte();
    sairSessao();
    expect(erro.codigo).toBe("PLT-07");
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls.some((c) => c[0] === "/api/auth/renovar/")).toBe(false);
    expect(accessAtual()).toBeNull();
    expect(emModoSuporte()).toBe(false);
    expect(aviso).toHaveBeenCalledOnce();
    expect(perdeu).not.toHaveBeenCalled();
  });

  it("401 de outra empresa na entrada: apaga o token e devolve o erro", async () => {
    responder({ status: 401, corpo: { codigo: "nao_autenticado", mensagem: "Entre para continuar" } });
    await falha(contasApi.entrarComoSuporte("tok-de-outra-empresa"));
    expect(accessAtual()).toBeNull();
    expect(emModoSuporte()).toBe(false);
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("resposta sem `suporte` não é modo suporte: o token não fica na memória", async () => {
    responder({ corpo: { id: 1, suporte: null } });
    const erro = await falha(contasApi.entrarComoSuporte("access-comum"));
    expect(erro.codigo).toBe("PLT-07");
    expect(accessAtual()).toBeNull();
  });

  it("403 PLT-07 mostra a mensagem da API e continua no modo suporte", async () => {
    responder({ corpo: euComSuporte });
    await contasApi.entrarComoSuporte("tok-suporte");
    responder({ status: 403, corpo: { codigo: "PLT-07", mensagem: "No modo só ver você não pode fazer isto" } });
    const erro = await falha(http.post("/api/clientes/", {}));
    expect(erro.status).toBe(403);
    expect(erro.message).toBe("No modo só ver você não pode fazer isto");
    expect(emModoSuporte()).toBe(true);
    expect(accessAtual()).toBe("tok-suporte");
  });

  it("sair do suporte chama a rota e limpa a memória", async () => {
    responder({ corpo: euComSuporte }, { status: 204 });
    await contasApi.entrarComoSuporte("tok-suporte");
    await contasApi.sairDoSuporte();
    const [url, init] = chamada(1);
    expect(url).toBe("/api/auth/suporte/sair/");
    expect(init.method).toBe("POST");
    expect(init.headers.Authorization).toBe("Bearer tok-suporte");
    expect(accessAtual()).toBeNull();
    expect(emModoSuporte()).toBe(false);
  });

  it("sair com 401 (acesso já encerrado) também deixa a memória limpa", async () => {
    responder({ corpo: euComSuporte }, { status: 401, corpo: { codigo: "PLT-07", mensagem: "O acesso de suporte terminou" } });
    await contasApi.entrarComoSuporte("tok-suporte");
    const erro = await falha(contasApi.sairDoSuporte());
    expect(erro.status).toBe(401);
    expect(accessAtual()).toBeNull();
  });

  it("login comum depois do suporte volta ao ciclo de renovação", async () => {
    responder({ corpo: euComSuporte });
    await contasApi.entrarComoSuporte("tok-suporte");
    definirAccess("access-comum");
    expect(emModoSuporte()).toBe(false);
  });
});

describe("arquivo com mensagem (T-418, VEN-21)", () => {
  it("devolve o PDF e a mensagem decodificada de Giro-Mensagem", async () => {
    definirAccess("tk");
    fetchMock.mockImplementationOnce(async () => new Response("%PDF-1.4", { status: 200, headers: { "content-type": "application/pdf", "Giro-Mensagem": encodeURIComponent("PDF com 3 veículos baixado.") } }));
    const r = await chamarArquivo("POST", "/api/vendas/mostruario/pdf/", { veiculos: [41, 42, 43] });
    expect(r.mensagem).toBe("PDF com 3 veículos baixado.");
    expect(r.arquivo.size).toBe(8);
    expect(JSON.parse(chamada(0)[1].body as string)).toEqual({ veiculos: [41, 42, 43] });
  });

  it("sem o cabeçalho a mensagem é nula", async () => {
    definirAccess("tk");
    fetchMock.mockImplementationOnce(async () => new Response("x", { status: 200 }));
    expect((await chamarArquivo("POST", "/api/vendas/mostruario/pdf/", { veiculos: [41] })).mensagem).toBeNull();
  });
});
