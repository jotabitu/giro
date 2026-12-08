# SeletorDeTema e TemaDaPessoa

Tema por pessoa (USR-16): **Claro**, **Escuro** e **Do sistema**. Vale só para quem escolheu; a cor da marca continua vindo de Empresa e marca, nos dois temas (`--brand`, `--on-brand` e `--brand-soft` são recalculados para o escuro em `cssDaMarca`, com contraste mínimo de 4,5:1).

## Peças

| Peça | Para que serve |
| --- | --- |
| `SeletorDeTema` | Controle de três opções em largura cheia, para o painel Aparência de Meu perfil. Controlado: recebe `valor` e `aoMudar`. Quem usa grava na API (`PATCH` do `tema`) e passa o valor novo. É um `SegmentedControl` com `cheio`. |
| `TemaDaPessoa` | Componente sem tela. Monte uma vez na casca autenticada com o `tema` do `eu`. Aplica `data-theme` em `<html>`, guarda a escolha no aparelho e, em `sistema`, acompanha a troca do aparelho (`prefers-color-scheme`). |
| `SCRIPT_DO_TEMA_INICIAL` | Script do `<head>` (já no `app/layout.tsx`, com o nonce da CSP) que lê a última escolha do aparelho antes da primeira pintura, para a página não piscar de claro para escuro. |
| `esquecerTemaGuardado()` | Chame ao sair da conta: apaga a escolha do aparelho e volta ao claro na tela de entrada. |
| `resolverTema`, `preferenciaValida` | Funções puras. Valor desconhecido vira `claro`. |

## Regras de uso

- Os valores da preferência são os do contrato: `claro`, `escuro`, `sistema` (`PreferenciaDeTema`). `sistema` é a única que segue o aparelho.
- A API é a fonte da escolha; o aparelho só guarda a última para abrir no tema certo. Ao trocar no seletor, passe o valor novo ao `TemaDaPessoa` antes de a API responder: o tema muda na hora. Se o `PATCH` falhar, volte ao valor anterior e mostre o erro.
- Nenhuma cor fixa nas telas: tudo é token. O escuro troca só os valores dos tokens (`[data-theme="dark"]` em `tokens.json`); nenhuma tela escolhe cor por tema.
- Status continuam em `success`, `info`, `warning` e `critical`, que têm versão para o escuro.

## Em React

Código em `frontend/src/design-system/components/SeletorDeTema/SeletorDeTema.tsx` e `frontend/src/design-system/tema.ts`; preview em `/design-system/seletor-de-tema`.

```tsx
import { SeletorDeTema, TemaDaPessoa } from "@/design-system";

// na casca, uma vez:
<TemaDaPessoa preferencia={tema} />

// em Meu perfil:
<SeletorDeTema valor={tema} aoMudar={(novo) => { setTema(novo); trocarTema.mutate(novo); }} />
```
