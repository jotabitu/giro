// Conferência T-538 e T-525 planos (QA): cliente da API da locadora (Moto Rápida) e do painel. Só confere; não corrige nada.
import { esperarCodigo } from "./codigo.mjs";
import { readFileSync, writeFileSync, existsSync } from "node:fs";
import http from "node:http";
function pedir(url, metodo, headers, body) {
  return new Promise((ok, erro) => {
    const u = new URL(url);
    if (body) headers = { ...headers, "Content-Length": Buffer.byteLength(body) };
    const rq = http.request({ hostname: u.hostname, port: u.port, path: u.pathname + u.search, method: metodo, headers }, (res) => {
      const partes = []; res.on("data", (d) => partes.push(d));
      res.on("end", () => ok({ status: res.statusCode, buf: Buffer.concat(partes), setCookie: res.headers["set-cookie"] ?? [] }));
    });
    rq.on("error", erro); if (body) rq.write(body); rq.end();
  });
}
export const SP = process.env.QA_SP;
export const BASE = process.env.QA_BASE ?? "http://127.0.0.1:3000";
export const SENHA = "giro-dev-2026";
export const HOSTS = { loc: "motorapida.localhost:3000", plat: "admin.localhost:3000" };
export const PESSOAS = {
  mariana: ["loc", "mariana@motorapida.com.br"], rodrigo: ["loc", "rodrigo@motorapida.com.br"], bruna: ["loc", "bruna@motorapida.com.br"],
  joao: ["loc", "joao@motorapida.com.br"], lucia: ["loc", "lucia@motorapida.com.br"], dono: ["plat", "dono@giro.example"],
};
const ESTADO = `${SP}/t538-estado.json`;
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
export const resultados = [];
export function check(id, nome, ok, detalhe = "") {
  resultados.push({ id, nome, ok: !!ok, detalhe: String(detalhe).slice(0, 400) });
  console.log(`${ok ? "PASS" : "FAIL"} ${id} · ${nome}${detalhe ? " :: " + String(detalhe).slice(0, 400) : ""}`);
}
export class Cli {
  constructor(quem, rotulo = quem) { this.quem = quem; this.rotulo = rotulo; this.access = null; this.refresh = null; this.base = BASE; this.ua = null; }
  get host() { return HOSTS[PESSOAS[this.quem][0]]; }
  get prefixo() { return PESSOAS[this.quem][0] === "plat" ? "/api/plataforma" : "/api"; }
  async req(metodo, caminho, corpo, extra = {}) {
    const r0 = await this.req1(metodo, caminho, corpo, extra);
    if (r0.status === 401 && this.refresh && !extra.semAuth && !caminho.includes("/auth/renovar") && !caminho.includes("/auth/entrar") && /expirado|token/i.test(r0.txt)) { const rr = await this.req1("POST", `${this.prefixo}/auth/renovar/`, {}, {}); if (rr.status === 200 && rr.json?.access) { this.access = rr.json.access; return this.req1(metodo, caminho, corpo, extra); } }
    return r0;
  }
  async req1(metodo, caminho, corpo, extra = {}) {
    const h = { Host: this.host, "X-Requested-With": "giro", ...(this.ua ? { "User-Agent": this.ua } : {}), ...(extra.headers ?? {}) };
    if (this.access && !extra.semAuth) h.Authorization = `Bearer ${this.access}`;
    if (this.refresh && !extra.semAuth) h.Cookie = `__Host-giro_refresh=${this.refresh}`;
    let body;
    if (extra.raw !== undefined) { body = extra.raw; } else if (corpo !== undefined) { body = JSON.stringify(corpo); h["Content-Type"] = "application/json"; }
    const r = await pedir(`${this.base}${caminho}`, metodo, h, body);
    const txt = r.buf.toString("utf8"); let json = null; try { json = JSON.parse(txt); } catch {}
    for (const c of r.setCookie) { const m = c.match(/__Host-giro_refresh=([^;]*)/); if (m) { this.refresh = m[1]; this.persistir(); } }
    return { status: r.status, json, txt };
  }
  persistir() { if (!existsSync(ESTADO)) return; try { const o = JSON.parse(readFileSync(ESTADO, "utf8")); if (o[this.rotulo]) { o[this.rotulo].refresh = this.refresh; o[this.rotulo].access = this.access; writeFileSync(ESTADO, JSON.stringify(o)); } } catch {} }
  get(c, e) { return this.req("GET", c, undefined, e); } post(c, b = {}, e) { return this.req("POST", c, b, e); }
  patch(c, b = {}, e) { return this.req("PATCH", c, b, e); } put(c, b, e) { return this.req("PUT", c, b, e); } del(c, e) { return this.req("DELETE", c, undefined, e); }
  // Login: sem 2 etapas entra direto; com 2 etapas espera o código num arquivo (gravado pelo Orquestrador).
  async entrar(codigoArquivo, ua = null) {
    this.ua = ua;
    const [, email] = PESSOAS[this.quem];
    if (this.prefixo === "/api/plataforma") return this.entrarPlat(email, codigoArquivo);
    const r = await this.post(`${this.prefixo}/auth/entrar/`, { email, senha: SENHA, aparelho: "desktop" }, { semAuth: true });
    if (r.status !== 200) throw new Error(`login ${this.rotulo}: ${r.status} ${r.txt.slice(0, 200)}`);
    if (r.json.etapa === "pronto" || r.json.access) { this.access = r.json.access; return r; }
    if (!codigoArquivo) throw new Error(`${this.rotulo} pede código`);
    console.log(`PEDIR_CODIGO ${this.rotulo} ${email} ${new Date().toISOString()} ${codigoArquivo}`);
    let c = "";
    c = await esperarCodigo(codigoArquivo);
    if (!c) throw new Error(`sem código de ${this.rotulo}`);
    const v = await this.post(`${this.prefixo}/auth/2fa/verificar/`, { codigo: c }, { semAuth: true, headers: { Authorization: `Bearer ${r.json.token_pre_2fa}` } });
    if (v.status !== 200) throw new Error(`2fa ${this.rotulo}: ${v.status} ${v.txt.slice(0, 200)}`);
    this.access = v.json.access; return v;
  }
  async entrarPlat(email, codigoArquivo) {
    console.log(`PEDIR_CODIGO ${this.rotulo} ${email} ${new Date().toISOString()} ${codigoArquivo}`);
    let c = "";
    c = await esperarCodigo(codigoArquivo);
    if (!c) throw new Error("sem código");
    const r = await this.post("/api/plataforma/auth/entrar/", { email, senha: SENHA, codigo: c }, { semAuth: true });
    if (r.status !== 200) throw new Error(`login ${this.rotulo}: ${r.status} ${r.txt.slice(0, 200)}`);
    this.access = r.json.access; return r;
  }
  async renovar() { const r = await this.post(`${this.prefixo}/auth/renovar/`); if (r.status === 200) this.access = r.json.access; return r; }
}
export function salvar(clientes) { const o = {}; for (const [k, c] of Object.entries(clientes)) o[k] = { quem: c.quem, rotulo: c.rotulo, access: c.access, refresh: c.refresh, ua: c.ua }; writeFileSync(ESTADO, JSON.stringify(o)); }
export function carregar() { if (!existsSync(ESTADO)) return {}; const o = JSON.parse(readFileSync(ESTADO, "utf8")); const c = {}; for (const [k, v] of Object.entries(o)) { c[k] = new Cli(v.quem, v.rotulo); Object.assign(c[k], v); } return c; }
export function fim(arquivo) { writeFileSync(arquivo, JSON.stringify(resultados, null, 1)); console.log(`\nRESUMO ${resultados.filter(r => r.ok).length} PASS / ${resultados.filter(r => !r.ok).length} FAIL`); }
export { writeFileSync, readFileSync, existsSync };
