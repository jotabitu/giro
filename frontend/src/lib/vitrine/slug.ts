// O endereço do veículo é `/vitrine/<prefixo>-<código>` (VEN-24). A API resolve só pelo código, o último trecho depois do hífen;
// o prefixo nunca é consultado. Com o prefixo diferente do atual, a página responde 308 para o caminho canônico.

export function codigoDoSlug(slug: string): string {
  const i = slug.lastIndexOf("-");
  const codigo = i >= 0 ? slug.slice(i + 1) : slug;
  return codigo || slug;
}

export function slugLimpo(slug: string): string {
  try {
    return decodeURIComponent(slug);
  } catch {
    return slug;
  }
}

/** Verdadeiro quando o endereço pedido é o que a API manda como canônico. */
export function ehCaminhoCanonico(slug: string, caminho: string): boolean {
  return caminho === `/vitrine/${slugLimpo(slug)}`;
}
