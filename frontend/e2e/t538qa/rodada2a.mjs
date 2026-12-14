import { Cli, carregar, check, fim, SP, sleep } from "./lib.mjs";
import { logs } from "./util.mjs";
const c = carregar();
const R = c.rodrigo, B = c.bruna, J = c.joao;
const SENHA = "giro-dev-2026";
// Lê o e-mail impresso no log do backend (backend de console) e devolve { para, texto, token }
function emails(desde = "2m") {
  const t = logs(desde).replace(/=\r?\n/g, "").replace(/=3D/g, "=");
  const blocos = t.split(/Content-Type: text\/(?:plain|html)/).length ? t.split(/\n(?=Content-Type: multipart|Content-Type: text\/plain)/) : [t];
  return t;
}
function achar(t, para) {
  const re = new RegExp(`To: [^\\n]*${para.replace(/[.]/g, "\\.")}[^]*?(?=\\n-{10,}\\n|$)`, "g");
  return [...t.matchAll(re)].map((m) => m[0]);
}
async function novoLogin(quem, rotulo) { const x = new Cli(quem, rotulo); await x.entrar(null); return x; }
const pedir = (x, email) => x.post("/api/auth/eu/email/", { email_novo: email, senha: SENHA });
const tokenDe = (txt) => txt.match(/confirmar-email#([A-Za-z0-9_-]+)/)?.[1];

// CA-538-10: e-mail já usado
let r = await pedir(R, "bruna@motorapida.com.br");
check("10", "e-mail de outra pessoa da empresa: 409", r.status === 409 && /Este e-mail já é usado por outra pessoa desta empresa\./.test(r.txt), `${r.status} ${r.txt.slice(0, 160)}`);
r = await R.post("/api/auth/eu/email/", { email_novo: "rodrigo.novo@motorapida.com.br", senha: "errada" });
check("08", "senha errada recusa a troca", r.status === 400, `${r.status} ${r.txt.slice(0, 120)}`);
r = await pedir(R, "admin@pedalada.example");
check("10", "e-mail de pessoa de outra empresa é aceito", r.status === 202, `${r.status} ${r.txt.slice(0, 200)}`);
const msg = r.json?.mensagem;
check("08", "mensagem 'Enviamos um link para ...'", msg === "Enviamos um link para admin@pedalada.example. O e-mail só muda quando você confirmar.", msg);
let t = logs("1m").replace(/=\r?\n/g, "").replace(/=3D/g, "=");
const tok1 = tokenDe(t);
check("08", "e-mail novo recebe o link de confirmação", !!tok1, tok1 ? "token achado" : t.slice(-400));
check("08", "aviso ao e-mail antigo traz a frase de cancelar", /Se não foi você, troque sua senha: isso cancela a troca\./.test(t), "");
const eu = (await R.get("/api/auth/eu/")).json;
check("08", "troca_email_pendente preenchido, e-mail de acesso segue o antigo", eu.troca_email_pendente?.email_novo === "admin@pedalada.example", JSON.stringify(eu.troca_email_pendente));
const tent = await new Cli("rodrigo", "x").post("/api/auth/entrar/", { email: "admin@pedalada.example", senha: SENHA }, { semAuth: true });
check("08", "login com o e-mail novo falha antes de confirmar", tent.status >= 400, `${tent.status}`);
// pedido novo substitui o anterior
r = await pedir(R, "rodrigo.novo@motorapida.com.br");
const t2 = logs("1m").replace(/=\r?\n/g, "").replace(/=3D/g, "=");
const tok2 = [...t2.matchAll(/confirmar-email#([A-Za-z0-9_-]+)/g)].map((m) => m[1]).pop();
const pub = new Cli("rodrigo", "pub");
let cf = await pub.post("/api/auth/eu/email/confirmar/", { token: tok1 }, { semAuth: true });
check("10", "link substituído por pedido novo: 'Este link venceu...'", cf.status === 410 && /Este link venceu\. Peça a troca de novo em Meu perfil\./.test(cf.txt), `${cf.status} ${cf.txt.slice(0, 120)}`);
// CA-23 cancelamentos
// (a) "Desconectar" a sessão que pediu, feito de outra sessão
const R2 = await novoLogin("rodrigo", "rodrigo2");
const lista = (await R2.get("/api/auth/sessoes/")).json.resultados;
const pedinte = lista.find((s) => !s.atual && s.atual === false && s.aparelho === lista.find((z) => z.atual)?.aparelho) ?? lista.find((s) => !s.atual);
console.log("INFO sessões do Rodrigo", JSON.stringify(lista.map((s) => [s.id, s.atual, s.aparelho])));
// a sessão que pediu é a de R (c.rodrigo)
const meu = (await R.get("/api/auth/sessoes/")).json.resultados.find((s) => s.atual);
let d = await R2.post(`/api/auth/sessoes/${meu.id}/encerrar/`, {});
check("23", "Desconectar a sessão do pedido", d.status === 204 || d.status === 200, `${d.status} ${d.txt.slice(0, 100)}`);
cf = await pub.post("/api/auth/eu/email/confirmar/", { token: tok2 }, { semAuth: true });
check("23", "…cancela o pedido: link venceu", cf.status === 410, `${cf.status} ${cf.txt.slice(0, 100)}`);
// (b) Bruna: trocar senha cancela o pedido; CA-11 senha
r = await pedir(B, "bruna.nova@motorapida.com.br");
const t3 = logs("1m").replace(/=\r?\n/g, "").replace(/=3D/g, "=");
const tok3 = [...t3.matchAll(/confirmar-email#([A-Za-z0-9_-]+)/g)].map((m) => m[1]).pop();
const B2 = await novoLogin("bruna", "bruna2");
const stAntes = (await B.get("/api/auth/eu/")).json.senha_trocada_em;
r = await B.post("/api/auth/senha/trocar/", { senha_atual: "errada-123", senha_nova: SENHA + "x" });
check("11", "senha atual errada: nada muda", r.status === 400 && (await B2.get("/api/auth/eu/")).status === 200, `${r.status} ${r.txt.slice(0, 120)}`);
r = await B.post("/api/auth/senha/trocar/", { senha_atual: SENHA, senha_nova: "giro-dev-2027-QA" });
check("11", "trocar senha: 204", r.status === 204, `${r.status} ${r.txt.slice(0, 200)}`);
check("11", "as outras sessões da Bruna foram encerradas", (await B2.get("/api/auth/eu/")).status === 401, "");
const stDepois = (await B.get("/api/auth/eu/")).json?.senha_trocada_em;
check("11", "senha_trocada_em passa a hoje (07 out)", /^2026-10-07/.test(stDepois ?? ""), `${stAntes} -> ${stDepois}`);
cf = await pub.post("/api/auth/eu/email/confirmar/", { token: tok3 }, { semAuth: true });
check("23", "trocar a senha cancela o pedido de troca de e-mail", cf.status === 410, `${cf.status}`);
// volta a senha
r = await B.post("/api/auth/senha/trocar/", { senha_atual: "giro-dev-2027-QA", senha_nova: SENHA });
check("11", "volta a senha do seed", r.status === 204, `${r.status} ${r.txt.slice(0, 200)}`);
// (c) João: "Sair da conta" cancela
r = await pedir(J, "joao.novo@motorapida.com.br");
const t4 = logs("1m").replace(/=\r?\n/g, "").replace(/=3D/g, "=");
const tok4 = [...t4.matchAll(/confirmar-email#([A-Za-z0-9_-]+)/g)].map((m) => m[1]).pop();
r = await J.post("/api/auth/sair/", {});
check("01", "Sair da conta encerra a sessão", r.status === 204 || r.status === 200, `${r.status}`);
cf = await pub.post("/api/auth/eu/email/confirmar/", { token: tok4 }, { semAuth: true });
check("23", "encerrar a sessão do pedido cancela a troca", cf.status === 410, `${cf.status}`);
// limite 3 por hora (Rodrigo já fez 3 pedidos válidos: 202, 202; o 409 conta?)
const limites = [];
for (let i = 0; i < 3; i++) { const x = await pedir(R2, `rodrigo.lim${i}@motorapida.com.br`); limites.push(x.status); }
check("10", "o 4º pedido na mesma hora é recusado (429)", limites.includes(429), JSON.stringify(limites));
await R2.del("/api/auth/eu/email/");
fim(`${SP}/rodada2a.json`);
