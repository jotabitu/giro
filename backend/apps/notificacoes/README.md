# app `notificacoes`

**Schema:** empresa
**Escopo:** Envio por WhatsApp, e-mail e push com a marca da locadora; preferências por pessoa; sino.
**Regras:** AUT (canais) (ver `docs/regras-de-negocio.md`)
**Telas:** todas (sino e push) (ver `docs/telas/README.md`)

## Estrutura esperada

```
notificacoes/
├── models.py       dados
├── services.py     regras e mudanças de status (único lugar que muda status)
├── selectors.py    consultas
├── api/            serializers.py, views.py, urls.py (finos)
├── tasks.py        tarefas Celery deste domínio
├── admin.py
└── tests/          test_<regra>_*.py
```

Contrato da API: `docs/api/notificacoes.md` (escrito pelo arquiteto antes da implementação).

## Implementado (T-079, mínimo)

- `Notificacao`: o aviso do sino, com `urgente` (tarefa urgente) e `chave` (um aviso por pessoa e chave).
- `services.avisar(destinatarios, tipo=, titulo=, link=, urgente=, chave=)`, usado pela `AUT-06` de `veiculos`.

## Implementado (T-538, Backend 3: avisos, `docs/api/perfil.md`)

- `PreferenciaAviso` (`usuario`, `grupo`, `ligado`): só a linha do grupo que a pessoa mudou; sem
  linha, o padrão (`USR-17`: os quatro avisos ligados, o resumo do dia desligado).
- `avisar(..., grupo=)`: tira quem desligou o grupo antes de gravar o aviso e o e-mail, numa
  consulta só. `urgente=True` ignora a preferência. Sem `grupo`, chega sempre.
- `avisar(..., cobre=)` e `ja_avisados(pessoas, chaves)`: o aviso agrupado guarda em
  `Notificacao.chaves_cobertas` as chaves que ele junta; `avisar` com uma `chave` coberta não
  grava de novo para quem já a recebeu agrupada (AUT-21, T-538 · 6, B: acima de 5 parcelas por
  pessoa numa execução, "{N} parcelas atrasadas hoje").
- `GET`/`PATCH /api/auth/eu/avisos/` (`api/`): só os grupos que o perfil recebe
  (`selectors.recebe`); `manutencao_chegando` fica fora até o módulo de manutenção ter as
  preventivas (decisão do dono de 08 dez 2026). 403 `PLT-07` ao suporte, sem auditoria.
- Quem passa `grupo`: `documento_vencendo` (`veiculos`, AUT-06, agora também aos
  administradores), `aprovacao_pedida` (`aprovacoes.pedir`, a quem pode aprovar, menos quem
  pediu; a diferença no caixa, APR-04, mantém o aviso próprio), `parcela_atrasada`
  (`financeiro`, AUT-21, janela de 7 dias, leitura do Produto no #861).
- `tasks.aut_20_resumo_do_dia` (Beat, 19:00) e `services.mandar_resumo_do_dia`: o e-mail do
  resumo a quem ligou a chave, uma vez por pessoa por dia (marca `resumo:<aaaa-mm-dd>` no cache
  da empresa), só com movimento do dia. Os números são montados por `relatorios`
  (`relatorios/resumo_do_dia.py`), pela porta `comum.resumo_do_dia` (ADR 0011).

## Implementado (T-538, Backend 4: o sino, `AUT-22`)

- `GET /api/notificacoes/?nao_lidas=true&pagina=`: só os avisos da própria pessoa, mais recentes
  primeiro, 20 por página, com `nao_lidas` (o número do sino; o "9+" é da tela) e `proxima`.
- `POST /api/notificacoes/{id}/ler/` (de outra pessoa ou inexistente, 404; ler de novo não muda
  a hora) e `POST /api/notificacoes/ler-todas/`, 204. Abrir a lista não marca como lida.
- `link` sempre interno (`comum.links.link_interno`, a mesma regra do sino do painel, T-539): o `avisar()` grava vazio no lugar de link de
  fora, e a leitura limpa o que foi gravado antes. 403 `PLT-07` ao suporte nas três rotas.

## Falta

- Push e WhatsApp.
