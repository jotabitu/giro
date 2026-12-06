# Painel da plataforma: mapa e ordem (T-525)

> Levantamento do produto em 05 dez 2026, a pedido do dono. Não é regra: as regras ficam em `docs/regras/plataforma.md` e nos outros arquivos de `docs/regras/`. Os sete pontos do dono (`docs/regras/pontos-em-aberto.md`, T-525 · 1 a 7) foram decididos em 05 dez 2026, no padrão A: o 1 está na `PLT-07` (sem chamados no Giro), o 2 a 5 nas `PLT-17` a `PLT-20`, e o 6 e o 7 na ordem abaixo.

O painel é o sistema da equipe Giro, no schema `public`, em `admin.<domínio>`. Hoje a equipe usa o Django Admin para quase tudo, e o grupo `(plataforma)` do frontend é só uma página "Telas na fase 2".

## O que existe, em resumo

- **Regras:** `PLT-01` a `PLT-16` (estados da empresa, teste, régua, limites, mudança de plano, cancelar e pausar, entrar como suporte, 2 etapas da equipe, funções, indicadores, catálogo, módulos, forma de pagamento, faturas, nota fiscal, compra de quem já foi cliente); `AUD-02`, `AUD-03`, `AUD-08`, `AUD-09`; `IMP-05` (funil das implantações).
- **Contrato:** `docs/api/plataforma.md` (fase 1 e as rotas da fase 2 já descritas), `contas.md` ("Modo suporte"), `assinatura.md`, `cancelamento.md`, `compra.md`.
- **Backend no host admin (`/api/plataforma/`):** login com 2 etapas, renovar, sair, `eu`, convite da equipe; `GET planos/`, `GET empresas/`, `GET empresas/{id}/`; `POST empresas/{id}/acessos-suporte/` (a rota da fase 2 já está feita e chama `abrir_acesso_suporte`); `GET auditoria/eventos/` (só o Dono). Serviços prontos: `criar_empresa`, `abrir_acesso_suporte`, `mudar_plano` (plano e ciclo), `reativar_empresa`.
- **Django Admin:** criar empresa, "Reativar", faturas de todas as empresas (só leitura, com "nota pendente"), pedidos da compra pública com "Liberar", uso do plano.
- **Frontend:** só a página vazia `(plataforma)/plataforma`. Não há tela de login do painel; por isso `admin.localhost` não tem por onde entrar no local (achado do QA de 05 dez).
- **Telas:** 11 telas antigas (`Plataforma`, `Plat-Login`, `Plat-Empresas`, `Plat-Empresa-Detalhe`, `Plat-Cobranca`, `Plat-Planos`, `Plat-Equipe`, `Plat-Implantacoes`, `Plat-Suporte`, `Plat-Suporte-Acesso`, `Plat-Auditoria`), com o menu lateral velho, e 29 novas da T-409 (48 arquivos contando desktop e celular).

### Divergências que o levantamento achou

1. **"Entrar como suporte" no Django Admin.** O contrato (`plataforma.md`, "Abrir o acesso de suporte pelo Django Admin", T-358) diz que a ação existe, com o teste `test_plt_07_admin_abre_suporte_pelo_servico`. O `admin.py` só tem "Reativar", e o teste não existe. Hoje a equipe não tem como entrar como suporte, nem pelo Admin nem pelo painel. Vai na leva 0 (ponto 7, decidido).
2. **"Mudar plano ou ciclo" no Django Admin.** O contrato diz que a ação existe ("Faturas de todas as empresas"); o serviço `mudar_plano` faz plano e ciclo, mas o Admin não tem a ação. A `PLT-04` diz que a mudança de ciclo é feita pela equipe a pedido do administrador. Vai na leva 0 (ponto 7, decidido).
3. **Rota da fase 2 já feita.** O contrato diz que rota da fase 2 responde 404 até ter tarefa, mas `acessos-suporte/` já responde. Não é problema: é a peça que falta para o painel abrir o acesso.
4. **Motivos do cancelamento.** A tela `Plat-Cancelamentos` agrupa por "Preço", "Parou de alugar ou fechou", "Faltou recurso", "Difícil de usar", "Foi para outro sistema" e "Outro". A `PLT-06` tem cinco motivos e não tem "Difícil de usar". Vale a regra: a tela sai com os cinco da `PLT-06`.
5. **Telas com o que as regras não têm.** "Sem multa até 10 out" (`Plat-Cobrar`; a assinatura não tem multa), "Pedir cartão para começar o teste" (`Plat-Configuracoes`; a `PLT-01` diz sem cartão), "Editar régua" (`Plat-Cobranca`; a régua é fixa na `PLT-02`), "Oferecer 20 min com o Caio" e o link de agenda (`Plat-Mandar-Ajuda`). Saem das telas: o "sem multa" pela `PLT-19`, o "Pedir cartão" e o "Editar régua" pela `PLT-20`, e o "Mandar ajuda" pela `PLT-07` ("Sem chamados no Giro").

## Mapa por área

Legenda: **sim** existe; **parcial** existe em parte; **não** falta. "Tela" é a referência em `docs/telas/html`.

| Área | Regra | Contrato | Código | Tela | O que falta |
| --- | --- | --- | --- | --- | --- |
| Login e equipe | sim: `PLT-08` (2 etapas, bloqueios), `PLT-09` (funções) | sim: auth fase 1; equipe interna fase 2 | parcial: login, 2 etapas e convite da equipe no backend; convite só por comando; sem tela | `Plat-Login`, `Plat-Login-Recuperar`, `Plat-Equipe`, `Plat-Equipe-Convidar`, `Plat-Equipe-Editar` | tela de login (e o login no `admin.localhost` local); moldura do painel com o menu novo; tela e rotas da equipe (`GET/POST equipe`, desativar, último dono); "Recuperar acesso" não tem regra (hoje a senha da equipe volta pelo Dono) |
| Visão geral | sim: `PLT-10` (receita recorrente, taxa de cancelamento) | não: não há rota de indicadores | não | `Plataforma` | rota dos indicadores e dos cartões "Precisam de você" (implantações paradas, atrasadas, perto do limite); sem o cartão de chamados (`PLT-07`) |
| Empresas | sim: tabela de estados, `PLT-01`, `PLT-03`, `PLT-16` | sim: lista e detalhe (fase 1), atividades e criar (fase 2) | parcial: lista e detalhe na API; criar só no Django Admin | `Plat-Empresas`, `Plat-Empresa-Detalhe`, `Plat-Empresa-Nova`, `Plat-Empresa-Acoes` | telas; `POST empresas/` (o serviço existe); `GET atividades/` |
| Ações sobre a empresa | sim: mudar plano (`PLT-04`), reativar (`PLT-06`), suspender pela equipe (`PLT-17`), estender teste (`PLT-18`) | sim: fase 2 | parcial: `mudar_plano` e `reativar_empresa` prontos; estender e suspender não | `Plat-Estender-Teste`, `Plat-Mudar-Plano`, `Plat-Suspender` | rotas de estender e suspender (o contrato já as descreve; o arquiteto confere com as `PLT-17` e `PLT-18`); telas |
| Planos | sim: `PLT-05`, `PLT-11`, `PLT-12` | sim: leitura fase 1; criar, editar e duplicar fase 2 | parcial: leitura; edição pelo Django Admin está travada (só leitura) | `Plat-Planos`, `Plat-Plano-Novo`, `Plat-Plano-Editar` | tela de leitura primeiro; editar plano depois (preço novo só para quem assina depois, `PLT-05`); adicionais parados (`PLT-03`, decisão de 30 out) |
| Cobrança e faturas | sim: `PLT-02`, `PLT-13`, `PLT-14`, `PLT-19` (cobrar à mão) | parcial: só o Django Admin (fase 1); `Plat-Cobranca` fase 2 sem rotas descritas | parcial: faturas no Admin, só leitura; régua automática pronta | `Plat-Cobranca`, `Plat-Fatura`, `Plat-Cobrar`, `Plat-Cobrar-Lote` | contrato e rotas da lista de faturas de todas as empresas e do "Cobrar" (`PLT-19`); telas |
| Suporte e acesso de suporte | sim: `PLT-07`, `AUD-03`, `AUD-09`; sem chamados no Giro (`PLT-07`) | sim | parcial: serviço e rota do acesso prontos; modo suporte do lado da empresa pronto; sem ação no Admin; chamados não existem | `Plat-Suporte-Acesso`, `Plat-Modo-Suporte`, `Plat-Suporte`, `Plat-Chamado-Resolver` | tela do acesso; ação do Admin (leva 0); as telas de chamados não entram (`PLT-07`) |
| Implantações | sim: `IMP-05` (funil, "precisam de ajuda"); `IMP-06` fase 2 | parcial: andamento só do lado da empresa (`GET /api/implantacao/`) | parcial: o andamento por empresa existe; a visão de todas, não | `Plat-Implantacoes`, `Plat-Mandar-Ajuda` | rota do funil de todas as empresas; tela, sem o "Mandar ajuda" (`PLT-07`) |
| Cancelamentos | sim: `PLT-06` (motivos, ofertas), `PLT-10` (taxa) | não | parcial: o motivo e as datas são gravados (`cancelamento.md`); sem visão da plataforma | `Plat-Cancelamentos` | rota e tela de leitura; motivos pela `PLT-06` (divergência 4) |
| Auditoria | sim: `AUD-02`, `AUD-03`, `PLT-07`, `PLT-08` | sim | sim: `GET auditoria/eventos/` (só o Dono) | `Plat-Auditoria`, `Plat-Auditoria-Filtros` | só a tela |
| Financeiro | não (fase 2, decisão de 30 out: o produto escreve a partir das telas) | não | não | `Plat-Financeiro` | regras, contrato, código e tela; depende de Despesas |
| Despesas | não (idem) | não | não | `Plat-Despesas`, `Plat-Despesa-Nova`, `Plat-Despesa-Detalhe`, `Plat-Despesa-Pagar` | regras, contrato, código e tela |
| Notas fiscais | sim: `PLT-15` (à mão até a T-197) | parcial: situação da nota e "Pedir a nota de novo" no Admin | parcial: só a situação na fatura | `Plat-Notas`, `Plat-Nota`, `Plat-Nota-Corrigir` | a T-197 (bloqueada até o contador e o cadastro municipal); depois, telas |
| Configurações | sim: `PLT-20` (só leitura) | não | não: os valores estão fixos nas regras e no código (14 dias, régua, conta Asaas) | `Plat-Configuracoes` | contrato, código e tela de leitura, sem o "Pedir cartão" |

## Proposta de ordem

A ideia é tirar o dono do Django Admin pelo que ele mais usa no dia a dia, aproveitando o backend que já existe, e deixar para o fim o que ainda não tem regra.

- **Leva 0, já (pequena, decidida pelo dono em 05 dez, ponto 7):** fechar o buraco do Django Admin, com as ações "Entrar como suporte" e "Mudar plano ou ciclo" que o contrato promete. Com clientes em produção, a equipe precisa entrar como suporte antes de o painel ficar pronto.
- **Leva 1, entrar e enxergar (para o Dono, ponto 6):** login do painel (com o local em `admin.localhost`), a moldura com o menu novo, `Plataforma` (indicadores da `PLT-10`), `Plat-Empresas` e `Plat-Empresa-Detalhe` (leitura), `Plat-Suporte-Acesso` e `Plat-Auditoria`. Quase todo o backend já existe; falta a rota dos indicadores.
- **Leva 2, agir sobre a empresa e cobrar (para o Dono, ponto 6):** criar empresa pela tela, mudar plano, reativar, estender teste (`PLT-18`) e suspender (`PLT-17`), `Plat-Cobranca` e `Plat-Fatura` com o "Cobrar" (`PLT-19`), `Plat-Cancelamentos` (leitura).
- **Leva 3, equipe e acompanhamento:** `Plat-Equipe` com as funções da `PLT-09` (até aqui, o convite da equipe segue por comando, ponto 6), `Plat-Implantacoes`, `Plat-Planos` (leitura e depois editar plano). As telas das levas 1 e 2 já respeitam o `pode` de cada função, que a API devolve.
- **Leva 4, finanças do Giro e o resto:** `Plat-Notas` (depois da T-197), `Plat-Financeiro` e `Plat-Despesas`, com as regras escritas antes e levadas ao dono, e `Plat-Configuracoes` só para ler (`PLT-20`); adicionais, quando o dono definir (`PLT-03`). Chamados e "Mandar ajuda" não entram (`PLT-07`).

Em cada leva, o produto escreve os critérios de aceite antes, o arquiteto completa o contrato, e o design-system passa o menu novo para as telas da leva (pedido de 30 out na T-409).
