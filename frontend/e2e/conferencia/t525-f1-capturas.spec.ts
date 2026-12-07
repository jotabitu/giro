import { test } from "@playwright/test";

const SAIDA = "../tarefas/handoffs/anexos/T-525";
const BASE = "http://admin.localhost:3100";

for (const [nome, largura, altura] of [["desktop", 1440, 900], ["celular", 390, 844]] as const) {
  test(`login ${nome}`, async ({ browser }) => {
    const pagina = await (await browser.newContext({ viewport: { width: largura, height: altura } })).newPage();
    const raiz = await pagina.goto(`${BASE}/`);
    console.log("raiz ->", pagina.url(), raiz?.status());
    await pagina.goto(`${BASE}/entrar`);
    console.log("/entrar ->", pagina.url());
    await pagina.goto(`${BASE}/plataforma`);
    await pagina.waitForURL(/\/plataforma\/entrar/);
    console.log("sem sessão ->", pagina.url());
    await pagina.waitForSelector("text=Entrar no painel");
    await pagina.waitForTimeout(1500);
    await pagina.screenshot({ path: `${SAIDA}/login-${nome}.png`, fullPage: true });
    await pagina.getByText("Perdi o acesso ao autenticador").click();
    await pagina.waitForSelector("text=Fale com o Dono da plataforma");
    await pagina.waitForTimeout(1000);
    await pagina.screenshot({ path: `${SAIDA}/login-recuperar-${nome}.png` });
  });
}

test("404 fora do host admin", async ({ request }) => {
  const r = await request.get("http://localhost:3100/plataforma/entrar");
  console.log("localhost /plataforma/entrar ->", r.status());
  const m = await request.get("http://motorapida.localhost:3100/plataforma");
  console.log("empresa /plataforma ->", m.status());
  const robots = await request.get("http://admin.localhost:3100/robots.txt");
  console.log("robots admin ->", (await robots.text()).replace(/\n/g, " | "));
});
