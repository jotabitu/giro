// 2ª rodada: texto do evento usuario.editar_meus_dados, com o Rodrigo (sem código). Grava e restaura nome/celular/como_chamar.
import { Cli } from "./lib.mjs";
const R = new Cli("rodrigo"); await R.entrar(null);
const antes = (await R.get("/api/auth/eu/")).json;
console.log("antes", JSON.stringify([antes.nome, antes.como_chamar, antes.celular]));
let r = await R.patch("/api/auth/eu/", { nome: antes.nome, apelido: "Rod", celular: "(85) 97777-0000" });
console.log("patch", r.status, r.txt.slice(0, 200));
const a = (await R.get("/api/auth/eu/atividade/")).json;
console.log("atividade", JSON.stringify((a.resultados ?? a).slice?.(0, 3)));
r = await R.patch("/api/auth/eu/", { nome: antes.nome, apelido: antes.apelido ?? "", celular: antes.celular ?? "" });
console.log("restaura", r.status, JSON.stringify([r.json?.como_chamar, r.json?.celular]));
