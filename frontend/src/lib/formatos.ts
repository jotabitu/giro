const MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

function paraData(iso: string): Date {
  return /^\d{4}-\d{2}-\d{2}$/.test(iso) ? new Date(`${iso}T12:00:00-03:00`) : new Date(iso);
}

/** Centavos em "R$ 1.250,00". */
export function dinheiro(centavos: number): string {
  return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(centavos / 100).replace(/ /g, " ");
}

/** "R$ 9.870" quando o valor é em reais cheios; com centavos ("R$ 329,50") sai completo. Nunca arredonda. */
export function dinheiroSemZeros(centavos: number): string {
  return centavos % 100 === 0 ? dinheiro(centavos).replace(/,00$/, "") : dinheiro(centavos);
}

/** Valor que a API pode não mandar (`null`): sem número, "—". Nunca "R$ 0". */
export function dinheiroSemZerosOuTraco(centavos: number | null | undefined): string {
  return centavos == null ? "—" : dinheiroSemZeros(centavos);
}

/** "06 out" para listas. Aceita AAAA-MM-DD ou instante UTC; o dia é o de America/Sao_Paulo. */
export function dataCurta(iso: string): string {
  const partes = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "numeric" }).formatToParts(paraData(iso));
  const dia = partes.find((p) => p.type === "day")?.value ?? "";
  const mes = Number(partes.find((p) => p.type === "month")?.value ?? "1");
  return `${dia} ${MESES[mes - 1]}`;
}

/** "07 out a 14 out"; com os dois extremos em anos diferentes, o ano aparece em cada um: "27 dez 2026 a 24 dez 2028". */
export function periodoCurto(inicio: string, fim: string): string {
  const [de, ate] = extremosCurtos(inicio, fim);
  return `${de} a ${ate}`;
}

/** Os dois extremos de um período no padrão do `periodoCurto`: ["07 out", "14 out"], ou com o ano quando cruzam o ano: ["27 dez 2026", "24 dez 2028"]. */
export function extremosCurtos(inicio: string, fim: string): [string, string] {
  const ano = (iso: string) => new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", year: "numeric" }).format(paraData(iso));
  if (ano(inicio) === ano(fim)) return [dataCurta(inicio), dataCurta(fim)];
  return [`${dataCurta(inicio)} ${ano(inicio)}`, `${dataCurta(fim)} ${ano(fim)}`];
}

/** "06/10/2026" para formulários. */
export function dataCompleta(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", day: "2-digit", month: "2-digit", year: "numeric" }).format(paraData(iso));
}

/** "18:00" de um instante UTC, na hora de America/Sao_Paulo. */
export function horaCurta(iso: string): string {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(iso));
}

/** Saudação pela hora de Brasília. */
export function saudacao(agora = new Date()): string {
  const h = Number(new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", hour: "2-digit", hour12: false }).format(agora)) % 24;
  return h < 12 ? "Bom dia" : h < 18 ? "Boa tarde" : "Boa noite";
}

/** "12.430 km". */
export function km(valor: number): string {
  return `${new Intl.NumberFormat("pt-BR").format(valor)} km`;
}

/** Placa sem hífen da API para "SAK-1D39". */
export function placa(p: string): string {
  return p.length === 7 ? `${p.slice(0, 3)}-${p.slice(3)}` : p;
}

/**
 * Troca o hífen de toda placa no texto (SAK-1D39, antiga ou Mercosul) pelo hífen sem quebra (U+2011), para a linha
 * nunca partir "QXA-" / "4B21". O resto do texto continua quebrando normal. Só para texto exibido: não use em valor
 * que vai para a API, busca ou área de transferência.
 */
export function placaSemQuebra(texto: string): string {
  return texto.replace(/\b([A-Z]{3})-(\d[A-Z0-9]\d{2})\b/g, "$1‑$2");
}

/**
 * Como `placaSemQuebra`, para os códigos legíveis (LOC-2812, VEN-0177, OS-118, FAT-2209, MOV-0001; T-467): o hífen vira o
 * sem quebra (U+2011), e a linha nunca parte "LOC-" / "2812". Só para texto exibido.
 */
export function codigoSemQuebra(texto: string): string {
  return texto.replace(/\b([A-Z]{2,4})-(\d{2,})\b/g, "$1‑$2");
}

/** "mar 2026" para "cliente desde" e datas de compra. */
export function mesAno(iso: string): string {
  const d = paraData(iso);
  const partes = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", month: "numeric", year: "numeric" }).formatToParts(d);
  const mes = Number(partes.find((p) => p.type === "month")?.value ?? "1");
  return `${MESES[mes - 1]} ${partes.find((p) => p.type === "year")?.value ?? ""}`;
}

export function soDigitos(t: string): string {
  return t.replace(/\D/g, "");
}

/** "85988771203" para "(85) 98877-1203". Número incompleto sai como veio. */
export function celular(n: string): string {
  const d = soDigitos(n);
  if (d.length === 11) return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  if (d.length === 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return n;
}

/** Máscaras enquanto a pessoa digita; a API recebe só os dígitos. */
export function mascaraCelular(t: string): string {
  const d = soDigitos(t).slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 7) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

export function mascaraCpf(t: string): string {
  const d = soDigitos(t).slice(0, 11);
  return d.replace(/^(\d{3})(\d)/, "$1.$2").replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1-$2");
}

export function mascaraCnpj(t: string): string {
  const d = soDigitos(t).slice(0, 14);
  return d.replace(/^(\d{2})(\d)/, "$1.$2").replace(/^(\d{2})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d)/, ".$1/$2").replace(/(\d{4})(\d)/, "$1-$2");
}

export function mascaraCep(t: string): string {
  const d = soDigitos(t).slice(0, 8);
  return d.length > 5 ? `${d.slice(0, 5)}-${d.slice(5)}` : d;
}

/** Percentual que a API manda como texto ("86.00") para "86%". */
export function percentual(texto: string): string {
  return `${Math.round(Number(texto))}%`;
}

/** "Carlos Menezes" para "Carlos M." (cartão do celular). */
export function nomeCurto(nome: string): string {
  const partes = nome.trim().split(/\s+/);
  const ultimo = partes.length > 1 ? partes[partes.length - 1] : undefined;
  return ultimo ? `${partes[0]} ${ultimo.charAt(0)}.` : (partes[0] ?? "");
}

/** "Lucas Ferreira" para "LF" (avatar da lista de clientes). */
export function iniciais(nome: string): string {
  const partes = nome.trim().split(/\s+/).filter(Boolean);
  const primeira = partes[0]?.charAt(0) ?? "";
  const ultima = partes.length > 1 ? (partes[partes.length - 1]?.charAt(0) ?? "") : "";
  return (primeira + ultima).toUpperCase();
}

/** "30 set, 09:10": data e hora de um instante, em America/Sao_Paulo (linha do tempo). */
export function dataHoraCurta(iso: string): string {
  return `${dataCurta(iso)}, ${horaCurta(iso)}`;
}

/** Dia (AAAA-MM-DD) de um instante em America/Sao_Paulo. */
export function diaDe(iso: string): string {
  const p = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date(iso));
  const v = (t: string) => p.find((x) => x.type === t)?.value ?? "";
  return `${v("year")}-${v("month")}-${v("day")}`;
}

/** "2026-10-07T09:30" (campo datetime-local, hora de Brasília) para o instante UTC que a API recebe. Vazio ou inválido: `null`. */
export function instanteDeLocal(texto: string): string | null {
  if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(texto)) return null;
  const d = new Date(`${texto}:00-03:00`);
  return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/** Instante UTC da API para o valor do campo datetime-local, na hora de Brasília. */
export function localDeInstante(iso: string): string {
  const p = new Intl.DateTimeFormat("pt-BR", { timeZone: "America/Sao_Paulo", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }).formatToParts(new Date(iso));
  const v = (t: string) => p.find((x) => x.type === t)?.value ?? "";
  return `${v("year")}-${v("month")}-${v("day")}T${v("hour") === "24" ? "00" : v("hour")}:${v("minute")}`;
}

/** "07/10/2026 09:30" para texto de formulário. */
export function dataHoraCompleta(iso: string): string {
  return `${dataCompleta(iso)} ${horaCurta(iso)}`;
}
