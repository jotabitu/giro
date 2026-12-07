// Temporário (T-523): cria o caso de teste pela API com a sessão guardada. Não entra no commit.
import { readFileSync } from "node:fs";
import { test } from "@playwright/test";

test("api", async ({ browser, baseURL }) => {
  const sessao = process.env.T523_SESSAO!;
  const ctx = await browser.newContext({ baseURL, storageState: sessao });
  const page = await ctx.newPage();
  await page.goto("/api/nada/");
  const token = await page.evaluate(async () => (await (await fetch("/api/auth/renovar/", { method: "POST", headers: { "X-Requested-With": "giro" } })).json()).access as string);
  await ctx.storageState({ path: sessao });
  const api = async (metodo: string, caminho: string, corpo?: unknown) => {
    const r = await page.evaluate(
      async ([m, c, b, t]) => {
        const r = await fetch(c!, { method: m!, headers: { Authorization: `Bearer ${t}`, ...(b ? { "Content-Type": "application/json" } : {}) }, body: b ?? undefined });
        return { status: r.status, texto: await r.text() };
      },
      [metodo, caminho, corpo === undefined ? null : JSON.stringify(corpo), token] as const,
    );
    let json: any = r.texto;
    try { json = JSON.parse(r.texto); } catch {}
    return { status: r.status, json };
  };
  const foto = async (vistoria: number, posicao: string) =>
    page.evaluate(
      async ([v, pos, t]) => {
        const c = document.createElement("canvas");
        c.width = 1200; c.height = 900;
        const g = c.getContext("2d")!;
        g.fillStyle = "#c9c9cf"; g.fillRect(0, 0, 1200, 900);
        g.fillStyle = "#111114"; g.font = "64px sans-serif"; g.fillText(`Foto fictícia · ${pos}`, 220, 470);
        const blob: Blob = await new Promise((r) => c.toBlob((b) => r(b!), "image/jpeg", 0.8));
        const f = new FormData();
        f.set("posicao", pos!); f.set("arquivo", new File([blob], `${pos}.jpg`, { type: "image/jpeg" }));
        return (await fetch(`/api/vistorias/${v}/fotos/`, { method: "POST", headers: { Authorization: `Bearer ${t}` }, body: f })).status;
      },
      [vistoria, posicao, token] as const,
    );
  const passos = new Function("api", "log", "foto", `return (async () => { ${readFileSync(process.env.T523_PASSOS!, "utf8")} })()`);
  await passos(api, (...a: unknown[]) => console.log(...a.map((x) => JSON.stringify(x))), foto);
});
