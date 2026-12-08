# Avatar

Círculo com as iniciais da pessoa sobre `--brand` (texto em `--on-brand`) ou, quando há, a foto.

- **Tamanhos:** `md` (padrão) tem 40 px (`space-10`), com iniciais de 14 px; `lg` tem 88 px (`space-22`), com iniciais de 30 px e `letter-spacing` de -0.02em. O `lg` é o de Meu perfil.
- **Iniciais prontas:** a API devolve `iniciais` (USR-10). A tela não calcula nem corta o nome.
- **Foto:** `fotoUrl` é o link assinado de 15 minutos (`foto_url` do `eu`, USR-15). A imagem cobre o círculo (`object-fit: cover`). Link vencido: releia o `eu`.
- **Acessibilidade:** sem `nome`, o avatar é decorativo (`aria-hidden`) e deve ficar ao lado do nome escrito. Com `nome`, vira `role="img"` com `aria-label`.
- A cor vem da marca da empresa; não use o avatar para significado. O ponto verde de "sessão ativa" é só do `PerfilNoMenu`.

## Em React

Código em `frontend/src/design-system/components/Avatar/Avatar.tsx`; preview em `/design-system/avatar`.

```tsx
import { Avatar } from "@/design-system";

<Avatar iniciais={eu.iniciais} fotoUrl={eu.foto_url} tamanho="lg" nome={eu.nome} />
```

Classes: `wl-avatar`, `wl-avatar--lg`.
