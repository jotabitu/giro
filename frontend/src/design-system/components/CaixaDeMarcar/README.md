# CaixaDeMarcar

Caixa de marcar para uma opção que só vale ao salvar: os módulos de um plano, "Sem limite" ao lado de um limite. Para o que vale na hora (ligar e desligar um plano de preço, um aviso), use `LigaDesliga`.

Referência: `docs/telas/html/Plat-Plano-Editar-Desktop.dc.html` (`chk`).

- **Caixa:** 20 px, raio 6 px, contorno de 1,5 px em `ink-muted`. Marcada, fica em `solid` com o visto em `on-solid`.
- **Rótulo** em 15/22 e **apoio** opcional em 13 px, `ink-muted` ("Todo plano tem.").
- **Desabilitada:** 60% de opacidade e não muda. É o caso dos módulos que todo plano tem (Locação e vistoria, Contas a receber, Contrato digital), que aparecem marcados.
- **Foco:** anel de 2 px (`--focus`) na caixa. É um `input type="checkbox"` de verdade, então teclado (espaço), formulário e leitor de tela funcionam sem código extra.
- **Grade:** `GradeDeCaixas` põe as caixas em duas colunas com 12 px entre elas (uma coluna no celular). `colunas={1}` para uma só. `rotulo` nomeia o grupo ("Módulos").

## Em React

Código em `frontend/src/design-system/components/CaixaDeMarcar/CaixaDeMarcar.tsx`; preview em `/design-system/caixa-de-marcar`.

```tsx
import { CaixaDeMarcar, GradeDeCaixas } from "@/design-system";

<GradeDeCaixas rotulo="Módulos">
  <CaixaDeMarcar marcado desabilitado rotulo="Locação e vistoria" apoio="Todo plano tem." aoMudar={() => {}} />
  <CaixaDeMarcar marcado={vendas} rotulo="Vendas e comissões" aoMudar={setVendas} />
</GradeDeCaixas>

<CaixaDeMarcar marcado={semLimite} rotulo="Sem limite" aoMudar={setSemLimite} />
```

Classes: `wl-check`, `wl-check__input`, `wl-check__box`, `wl-check__texto`, `wl-checks`, `wl-checks--2`.
