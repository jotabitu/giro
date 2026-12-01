// Extras da locação sem backend (LOC-02; docs/api/veiculos.md "Extras"). Os valores são os da tela de referência `Extras`.
import { ErroApi } from "@/lib/api/tipos";
import type { CorpoDoExtra, ExtraDePreco } from "@/lib/api/tipos-precos";
import { pausa } from "./falso";

type Estado = { extras: ExtraDePreco[]; proximoId: number };

function semente(): Estado {
  return {
    extras: [
      { id: 1, nome: "Capacete extra", valor_centavos: 300, cobranca: "por_periodo", ativo: true },
      { id: 2, nome: "Baú traseiro", valor_centavos: 200, cobranca: "por_periodo", ativo: true },
      { id: 3, nome: "Proteção contra roubo e furto", valor_centavos: 600, cobranca: "por_periodo", ativo: true },
      { id: 4, nome: "Condutor adicional", valor_centavos: 400, cobranca: "por_periodo", ativo: true },
    ],
    proximoId: 100,
  };
}

let estado = semente();

export function definirPrecosFalsos(novo: Estado | null) {
  estado = novo ?? semente();
}

const campo = (nome: string, mensagem: string) => new ErroApi(400, "validacao", "Confira os campos destacados", undefined, { [nome]: mensagem });

const achar = (id: number): ExtraDePreco => {
  const e = estado.extras.find((x) => x.id === id);
  if (!e) throw new ErroApi(404, "nao_encontrado", "Extra não encontrado");
  return e;
};

export const precosFalso = {
  async extras(f: { ativo?: boolean } = {}): Promise<ExtraDePreco[]> {
    await pausa(40);
    return estado.extras.filter((e) => f.ativo === undefined || e.ativo === f.ativo);
  },

  async criarExtra(corpo: CorpoDoExtra): Promise<ExtraDePreco> {
    await pausa(40);
    if (!corpo.nome.trim()) throw campo("nome", "Informe o nome do extra");
    if (!Number.isInteger(corpo.valor_centavos) || corpo.valor_centavos <= 0) throw campo("valor_centavos", "Informe o valor");
    const extra: ExtraDePreco = { id: estado.proximoId++, nome: corpo.nome.trim(), valor_centavos: corpo.valor_centavos, cobranca: corpo.cobranca, ativo: true };
    estado.extras.push(extra);
    return extra;
  },

  async alterarExtra(id: number, corpo: Partial<CorpoDoExtra>): Promise<ExtraDePreco> {
    await pausa(40);
    const e = achar(id);
    if (corpo.valor_centavos !== undefined && (!Number.isInteger(corpo.valor_centavos) || corpo.valor_centavos <= 0)) throw campo("valor_centavos", "Informe o valor");
    Object.assign(e, corpo, corpo.nome !== undefined ? { nome: corpo.nome.trim() } : {});
    return e;
  },

  async desativarExtra(id: number): Promise<ExtraDePreco> {
    await pausa(40);
    const e = achar(id);
    e.ativo = false;
    return e;
  },
};
