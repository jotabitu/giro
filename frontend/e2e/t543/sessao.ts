// Sessão sem digitar senha: o login por senha é limitado por IP e o código de 2 etapas vem do Orquestrador.
// O roteiro responde à renovação do navegador (`/api/auth/renovar/`) com o cookie de renovação guardado no arquivo
// de `QA_TOKENS` (a renovação gira o cookie, então o arquivo é regravado a cada chamada).
import { readFileSync, writeFileSync } from "node:fs";
import http from "node:http";
import type { BrowserContext } from "@playwright/test";

const ARQ = process.env.QA_TOKENS ?? "";

function renovar(quem: string): Promise<{ status: number; corpo: string }> {
  const t = JSON.parse(readFileSync(ARQ, "utf8"));
  return new Promise((ok, ko) => {
    const r = http.request(
      { host: "127.0.0.1", port: 8000, path: "/api/auth/renovar/", method: "POST", headers: { Host: "motorapida.localhost:8000", "Content-Type": "application/json", "X-Requested-With": "giro", Cookie: t[quem].ck, Origin: "http://motorapida.localhost:3000", "Content-Length": 2 } },
      (res) => {
        let corpo = "";
        res.on("data", (c) => (corpo += c));
        res.on("end", () => {
          const sc = res.headers["set-cookie"]?.[0]?.split(";")[0];
          if (sc) {
            t[quem].ck = sc;
            writeFileSync(ARQ, JSON.stringify(t));
          }
          ok({ status: res.statusCode ?? 500, corpo });
        });
      },
    );
    r.on("error", ko);
    r.write("{}");
    r.end();
  });
}

export async function entrarComo(context: BrowserContext, quem: string) {
  await context.route("**/api/auth/renovar/**", async (route) => {
    const { status, corpo } = await renovar(quem);
    await route.fulfill({ status, contentType: "application/json", body: corpo });
  });
}

export async function guardarSessao(_context: BrowserContext, _quem: string) {
  /* o cookie já é regravado a cada renovação */
}
