// Conferência T-539 (QA): cliente da API do painel da plataforma e checagens. Só leitura de código; não corrige nada.
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import http from "node:http";
function pedir(url, metodo, headers, body) {
  return new Promise((ok, erro) => {
    const u = new URL(url);
    if (body) headers = { ...headers, "Content-Length": Buffer.byteLength(body) };
    const rq = http.request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search, method: metodo, headers }, (res) => {
      const partes = []; res.on("data", (d) => partes.push(d));
      res.on("end", () => ok({ status: res.statusCode, txt: Buffer.concat(partes).toString("utf8"), setCookie: res.headers["set-cookie"] ?? [] }));
    });
    rq.on("error", erro); if (body) rq.write(body); rq.end();
  });
}
export const SP = process.env.QA_SP;
export const BASE = process.env.QA_BASE ?? "http://127.0.0.1:3000";
export const HOST = process.env.QA_HOST ?? "admin.localhost:3000";
export const SENHA = "giro-dev-2026";
export const EMAILS = { dono: "dono@giro.example", diego: "diego@giro.example", paula: "paula@giro.example", caio: "caio@giro.example" };
const ESTADO = `${SP}/t539-estado.json`;
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const resultados = [];
export function check(id, nome, ok, detalhe = "") {
  resultados.push({ id, nome, ok: !!ok, detalhe });
  console.log(`${ok ? "PASS" : "FAIL"} ${id} · ${nome}${detalhe ? " :: " + String(detalhe).slice(0, 400) : ""}`);
}
export class Cli {
  constructor(quem, base = BASE) { this.quem = quem; this.base = base; this.access = null; this.refresh = null; }
  async req(metodo, caminho, corpo, extra = {}) {
    const h = { Host: this.host ?? HOST, "X-Requested-With": "giro", ...(extra.headers ?? {}) };
    if (this.access) h.Authorization = `Bearer ${this.access}`;
    if (this.refresh) h.Cookie = `__Host-giro_refresh=${this.refresh}`;
    let body;
    if (corpo !== undefined) { body = JSON.stringify(corpo); h["Content-Type"] = "application/json"; }
    const r = await pedir(`${this.base}${caminho}`, metodo, h, body);
    const txt = r.txt; let json = null; try { json = JSON.parse(txt); } catch {}
    const sc = r.setCookie;
    for (const c of sc) { const m = c.match(/__Host-giro_refresh=([^;]*)/); if (m) this.refresh = m[1]; }
    return { status: r.status, json, txt };
  }
  get(c) { return this.req("GET", c); } post(c, b = {}) { return this.req("POST", c, b); }
  patch(c, b = {}) { return this.req("PATCH", c, b); } del(c) { return this.req("DELETE", c); }
  async entrar(codigoArquivo, tentativas = 900) {
    console.log(`PEDIR_CODIGO ${this.quem} ${new Date().toISOString()} ${codigoArquivo}`);
    let c = "";
    for (let i = 0; i < tentativas; i++) { if (existsSync(codigoArquivo)) { const s = readFileSync(codigoArquivo, "utf8").trim(); if (/^\d{6}$/.test(s)) { c = s; writeFileSync(codigoArquivo, ""); break; } } await sleep(1000); }
    if (!c) throw new Error(`sem código de ${this.quem}`);
    const r = await this.post("/api/plataforma/auth/entrar/", { email: EMAILS[this.quem], senha: SENHA, codigo: c });
    if (r.status !== 200) throw new Error(`login ${this.quem}: ${r.status} ${r.txt.slice(0, 200)}`);
    this.access = r.json.access; return r;
  }
  async renovar() { const r = await this.post("/api/plataforma/auth/renovar/"); if (r.status === 200) this.access = r.json.access; return r; }
}
export function salvar(clientes) { const o = {}; for (const [k, c] of Object.entries(clientes)) o[k] = { access: c.access, refresh: c.refresh }; writeFileSync(ESTADO, JSON.stringify(o)); }
export function carregar() { if (!existsSync(ESTADO)) return {}; return JSON.parse(readFileSync(ESTADO, "utf8")); }
export function fim(arquivo) { writeFileSync(arquivo, JSON.stringify(resultados, null, 1)); console.log(`\nRESUMO ${resultados.filter(r => r.ok).length} PASS / ${resultados.filter(r => !r.ok).length} FAIL`); }
