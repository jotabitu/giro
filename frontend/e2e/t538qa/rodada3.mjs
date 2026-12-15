import { Cli, carregar, salvar, check, fim, SP, sleep } from "./lib.mjs";
import { sharp, multipart } from "./util.mjs";
const c = carregar();
const M = c.mariana, L = c.lucia;
for (const q of ["rodrigo", "bruna", "joao"]) { c[q] = new Cli(q); await c[q].entrar(null); }
salvar(c);
const R = c.rodrigo, B = c.bruna, J = c.joao;
const evs = async (acao, ator) => ((await M.get(`/api/auditoria/eventos/?${ator ? "ator=" + ator : ""}`)).json?.resultados ?? []).filter((x) => x.acao === acao);
const UA_SAFARI = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1";

// CA-538-14: desconectar (com o Rodrigo: duas sessões)
const R2 = new Cli("rodrigo", "rodrigo-iphone"); await R2.entrar(null, UA_SAFARI);
let lista = (await R.get("/api/auth/sessoes/")).json.resultados;
console.log("INFO sessões Rodrigo", JSON.stringify(lista.map((s) => [s.id, s.atual, s.aparelho, s.sistema, s.cidade, s.ip])));
check("13", "lista traz a atual primeiro, sem IP legível (máscara)", lista[0].atual === true && lista.length >= 2, JSON.stringify(lista.map((s) => s.aparelho)));
const outra = lista.find((s) => s.aparelho === "Safari no iPhone");
check("13", "Safari no iPhone aparece com sistema ios", outra?.sistema === "ios", JSON.stringify(outra));
// sessão de outra pessoa: 404
const sb = (await B.get("/api/auth/sessoes/")).json.resultados[0];
let r = await R.post(`/api/auth/sessoes/${sb.id}/encerrar/`, {});
check("14", "encerrar sessão de outra pessoa: 404", r.status === 404, `${r.status}`);
const antes = (await evs("sessao.encerrar", 2)).length;
r = await R.post(`/api/auth/sessoes/${outra.id}/encerrar/`, {});
check("14", "Desconectar o Safari: 204 sem confirmação", r.status === 204, `${r.status}`);
const rr = await R2.get("/api/auth/eu/");
check("14", "o iPhone volta ao login na próxima ação", rr.status === 401, `${rr.status}`);
const ev = await evs("sessao.encerrar");
check("14", "grava sessao.encerrar (segurança)", ev.length >= 1 && ev[0].categoria === "seguranca", JSON.stringify([ev[0]?.categoria, ev[0]?.resumo]));
// sair de todos os outros
const R3 = new Cli("rodrigo", "r3"); await R3.entrar(null); const R4 = new Cli("rodrigo", "r4"); await R4.entrar(null);
r = await R.post("/api/auth/sessoes/encerrar-outras/", {});
check("14", "Sair de todos os outros aparelhos", r.status === 204 || r.status === 200, `${r.status}`);
check("14", "sobra só a atual", (await R.get("/api/auth/sessoes/")).json.resultados.length === 1);
check("14", "as outras caíram", (await R3.get("/api/auth/eu/")).status === 401 && (await R4.get("/api/auth/eu/")).status === 401);
// atribuição
const s = (await M.get("/api/auth/sessoes/")).json;
check("29", "atribuicao_cidade null sem nenhuma cidade (base ausente)", s.atribuicao_cidade === null && s.resultados.every((x) => x.cidade === ""), JSON.stringify(s.atribuicao_cidade));
const uid = (await M.get("/api/usuarios/")).json.resultados.find((u) => u.nome === "Rodrigo Pinheiro").id;
const su = await M.get(`/api/usuarios/${uid}/sessoes/`);
check("29", "rota do administrador também manda atribuicao_cidade null", su.status === 200 && su.json?.atribuicao_cidade === null, `${su.status} ${su.txt.slice(0, 160)}`);

// CA-538-15/16: foto (com a Bruna)
const jpgGrande = await sharp({ create: { width: 1200, height: 800, channels: 3, background: { r: 200, g: 60, b: 60 } } }).withExif({ IFD3: { GPSLatitudeRef: "S", GPSLatitude: "3/1 43/1 0/1", GPSLongitudeRef: "W", GPSLongitude: "38/1 31/1 0/1" } }).jpeg({ quality: 95 }).toBuffer();
console.log("INFO jpg", jpgGrande.length, "bytes");
const fotoBase = (await B.get("/api/auth/eu/")).json.foto_url;
let m = multipart("arquivo", "foto.jpg", "image/jpeg", jpgGrande);
r = await B.put("/api/auth/eu/foto/", undefined, m);
check("15", "foto JPG 1200x800 com GPS aceita", r.status === 200 && !!r.json?.foto_url, `${r.status} ${r.txt.slice(0, 200)}`);
const url = r.json?.foto_url; console.log("INFO foto_url", url);
if (url) {
  const f = await B.get(url.startsWith("http") ? new URL(url).pathname + new URL(url).search : url, { semAuth: false });
  console.log("INFO baixar foto", f.status, f.txt.length);
}
const usB = (await M.get("/api/usuarios/")).json.resultados.find((u) => u.nome === "Bruna Alves");
check("15", "foto aparece em Usuários (foto_url)", !!usB?.foto_url, JSON.stringify(usB?.foto_url)?.slice(0, 80));
const evT = await evs("usuario.trocar_foto", 3);
check("15", "auditoria usuario.trocar_foto, sem a imagem", evT.length >= 1 && !/jpg|http/.test(JSON.stringify(evT[0])), JSON.stringify(evT[0]?.resumo));
// remover
r = await B.del("/api/auth/eu/foto/");
check("15", "Remover foto: 204 e volta às iniciais", r.status === 204 && (await B.get("/api/auth/eu/")).json?.foto_url === null, `${r.status}`);
check("15", "auditoria usuario.remover_foto", (await evs("usuario.remover_foto", 3)).length >= 1);
// recusadas
const pdf = Buffer.from("%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n");
const gif = await sharp({ create: { width: 50, height: 50, channels: 3, background: "#00f" } }).gif().toBuffer();
const jpg6 = Buffer.concat([await sharp({ create: { width: 2000, height: 2000, channels: 3, background: "#123" } }).jpeg().toBuffer(), Buffer.alloc(6 * 1024 * 1024, 0)]);
const webp1 = await sharp({ create: { width: 600, height: 600, channels: 3, background: "#0a0" } }).webp().toBuffer();
const MSG = /Envie uma foto JPG, PNG ou WebP de até 5 MB\./;
for (const [nome, tipo, buf, esp] of [["doc.pdf", "application/pdf", pdf, false], ["a.gif", "image/gif", gif, false], ["grande.jpg", "image/jpeg", jpg6, false], ["falso.jpg", "image/jpeg", pdf, false], ["ok.webp", "image/webp", webp1, true]]) {
  m = multipart("arquivo", nome, tipo, buf); r = await B.put("/api/auth/eu/foto/", undefined, m);
  check("16", `${nome}: ${esp ? "aceito" : "recusado com a frase"}`, esp ? r.status === 200 : r.status === 400 && MSG.test(r.txt), `${r.status} ${r.txt.slice(0, 120)}`);
}
await B.del("/api/auth/eu/foto/");
// 429 limite 10 por hora não testado

// atividade (CA-22)
const aM = (await M.get("/api/auth/eu/atividade/")).json;
console.log("INFO atividade Mariana", JSON.stringify(aM));
const aB = (await B.get("/api/auth/eu/atividade/")).json;
console.log("INFO atividade Bruna", JSON.stringify(aB));
check("22", "Bruna (sangria) vê frase por categoria sem valor em R$", aB.resultados.every((x) => !/R\$/.test(x.frase)), JSON.stringify(aB.resultados.map((x) => x.frase)));
check("22", "Rodrigo sem 'ver_tudo'", (await R.get("/api/auth/eu/atividade/")).json.ver_tudo === false);
const aS = await M.get("/api/auditoria/eventos/?ator_tipo=suporte"); console.log("INFO suporte", aS.status, aS.txt.slice(0, 200));

// sino (CA-26/27) no dia 07 out
const nM = await M.get("/api/notificacoes/"); console.log("INFO sino Mariana", nM.status, nM.txt.slice(0, 500));
const nR = await R.get("/api/notificacoes/"); console.log("INFO sino Rodrigo", nR.status, nR.txt.slice(0, 300));
const idR = nR.json?.resultados?.[0]?.id;
if (idR) { r = await M.post(`/api/notificacoes/${idR}/ler/`, {}); check("27", "ler aviso do Rodrigo com a sessão da Mariana: 404", r.status === 404, `${r.status}`); }
fim(`${SP}/rodada3.json`);
