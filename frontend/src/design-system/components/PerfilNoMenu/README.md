# PerfilNoMenu

Perfil no pé da `Sidebar`, em todas as telas do sistema da locadora e para todos os perfis (USR-10). Mostra quem está logado e o perfil de acesso. Clicar no bloco abre Meu perfil; o ícone ao lado sai da conta. No celular, o mesmo cartão fica no topo de Mais (a tela de referência é `Menu-Mobile`).

Referência: `docs/telas/html/Componente-Perfil.dc.html` (4 estados lado a lado).

## Anatomia e classes

| Classe | O que é |
| --- | --- |
| `wl-profile` | Linha do pé do menu: `margin-top` e `padding-top` de `space-3`, filete `line` em cima. |
| `wl-profile__me` | Link do bloco clicável (avatar, nome, linha). Passando o mouse e em `aria-current="page"`, fundo `surface-sunken`. |
| `wl-profile__av` | Avatar de 40 px com iniciais na marca (ou foto) e o ponto verde (`success`) de sessão ativa neste aparelho. |
| `wl-profile__text` | Coluna com nome e linha de baixo. |
| `wl-profile__name` | Nome como a pessoa o preencheu (`cartao.nome`), 15/20, peso 500. Corta com reticências. |
| `wl-profile__role` | Linha de baixo pronta da API (`cartao.linha`): "Administradora · Filial Centro", "Financeiro · todas as filiais". Estilo `small` (13/18), `ink-muted`. |
| `wl-profile__out` | Sair da conta: botão (ou link) redondo de 44 px (`space-11`), sem confirmação. |

## Regras de uso

- O nome inteiro vai no `aria-label` do link ("Meu perfil: Lúcia Fernanda de Freitas"), porque o texto visível pode estar cortado.
- Os textos vêm do `cartao` do `eu`: o frontend não monta o perfil, não flexiona ("Administradora") e não calcula iniciais.
- Sair encerra só esta sessão e volta ao login. Passe `aoSair` (botão que chama a API) ou `hrefSair` (link). Sem nenhum dos dois, o ícone não aparece.
- Trocar de filial continua no seletor do topo do menu.
- Foto (`fotoUrl`) ocupa o círculo no lugar das iniciais; o ponto verde fica por cima.
- No modo suporte, monte o cartão com o `eu.suporte` (USR-10, "Modo suporte").

## Em React

Código em `frontend/src/design-system/components/PerfilNoMenu/PerfilNoMenu.tsx`; preview em `/design-system/perfil-no-menu`.

```tsx
import { PerfilNoMenu, Sidebar } from "@/design-system";
import Link from "next/link";

<Sidebar
  componenteLink={Link}
  marca={...}
  grupos={...}
  perfil={
    <PerfilNoMenu
      componenteLink={Link}
      nome={eu.cartao.nome}
      iniciais={eu.cartao.iniciais}
      fotoUrl={eu.cartao.foto_url}
      linha={eu.cartao.linha}
      href="/perfil"
      ativo={caminho === "/perfil"}
      aoSair={sair}
    />
  }
/>
```
