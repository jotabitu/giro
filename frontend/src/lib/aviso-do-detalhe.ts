// Frase de sucesso de uma ação sobre a empresa ("Teste estendido até 28 out."): a página da ação a guarda e o detalhe a mostra uma vez.
// Fica só em memória, na aba: recarregar o detalhe ou abri-lo por outro caminho não repete a frase.
let aviso: string | null = null;

export function guardarAvisoDoDetalhe(texto: string): void {
  aviso = texto;
}

/** A frase guardada, sem esquecê-la (leitura pura, segura para o estado inicial de um componente). */
export function verAvisoDoDetalhe(): string | null {
  return aviso;
}

export function limparAvisoDoDetalhe(): void {
  aviso = null;
}
