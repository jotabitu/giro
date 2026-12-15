// 2ª rodada: lê na auditoria (Mariana, com código) o texto dos eventos usuario.editar_meus_dados do Rodrigo.
import { Cli, SP } from "./lib.mjs";
const M = new Cli("mariana"); await M.entrar(`${SP}/codigo-mariana-r2.txt`);
const ev = ((await M.get("/api/auditoria/eventos/?ator=2")).json?.resultados ?? []).filter((x) => x.acao === "usuario.editar_meus_dados").slice(0, 2);
console.log("EVENTOS", JSON.stringify(ev.map((e) => [e.ocorrido_em, e.resumo, e.detalhe])));
