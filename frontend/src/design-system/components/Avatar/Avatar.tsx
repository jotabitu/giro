export type AvatarProps = {
  /** Iniciais prontas, como a API devolve em `iniciais` (até 2 letras). A tela não calcula. */
  iniciais: string;
  /** Foto da pessoa (link assinado da API). Sem foto, ficam as iniciais na cor da marca. */
  fotoUrl?: string | null;
  /** `md` tem 40 px (menu, listas); `lg` tem 88 px (Meu perfil). */
  tamanho?: "md" | "lg";
  /** Nome para o leitor de tela. Sem nome o avatar é decorativo (use ao lado do nome escrito). */
  nome?: string;
};

/** Avatar redondo: foto quando houver, senão as iniciais sobre `--brand`. */
export function Avatar({ iniciais, fotoUrl, tamanho = "md", nome }: AvatarProps) {
  const classe = tamanho === "lg" ? "wl-avatar wl-avatar--lg" : "wl-avatar";
  const a11y = nome ? { role: "img" as const, "aria-label": nome } : { "aria-hidden": true as const };
  return (
    <span className={classe} {...a11y}>
      {fotoUrl ? (
        // eslint-disable-next-line @next/next/no-img-element -- link assinado de 15 min da API (USR-15)
        <img src={fotoUrl} alt="" />
      ) : (
        iniciais
      )}
    </span>
  );
}
