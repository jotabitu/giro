# LinhaDeLista

Linha de lista com título, apoio e ação à direita, para painéis do início ("Ver detalhes", "Cobrar", "Aprovar"). Padrão das telas `Gerente`, `Financeiro` e `Pos-Dashboard`.

- Altura mínima de 56px; divisor `line` entre linhas, sem divisor depois da última.
- `titulo` em peso 500; `apoio` em `ink-muted`, 14px. Ambos quebram linha em tela estreita; a ação não encolhe.
- `acao` recebe um `Button compacto` (ou `Link` com `wl-btn wl-btn--quiet wl-btn--sm`). No celular o compacto tem 44px de alvo de toque.
- Use `ListaDeLinhas` em volta, com `rotulo`.

## Em React

Código em `frontend/src/design-system/components/LinhaDeLista/LinhaDeLista.tsx`; preview em `/design-system/linha-de-lista`.

```tsx
import { Button, LinhaDeLista, ListaDeLinhas } from "@/design-system";

<ListaDeLinhas rotulo="Parcelas em atraso">
  <LinhaDeLista titulo="Carlos Souza" apoio="Parcela 2 de 5 · venceu em 30 set" acao={<Button variante="quieto" compacto>Cobrar</Button>} />
</ListaDeLinhas>
```

## Variantes de Meu perfil (T-538)

- `icone` na `LinhaDeLista` põe o ícone (`<Icone />`) num quadro de 44 px (`space-11`, `radius-md`, `surface-sunken`) à esquerda, com `space-4` de respiro: aparelhos conectados. Classes `wl-linha--icone` e `wl-linha__ic`.
- `compacta` na `ListaDeLinhas`: título em peso normal e apoio de 13 px, sem altura mínima, para linhas com `LigaDesliga compacto` (avisos para mim). Classe `wl-linhas--compacta`.
