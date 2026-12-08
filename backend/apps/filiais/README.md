# app `filiais`

**Schema:** empresa
**Escopo:** Filiais, matriz, horário de funcionamento.
**Regras:** PLT-03 (limite) (ver `docs/regras-de-negocio.md`)
**Telas:** Filiais, Filial, Onboarding-Filial (ver `docs/telas/README.md`)

## Estrutura esperada

```
filiais/
├── models.py       dados
├── services.py     regras e mudanças de status (único lugar que muda status)
├── selectors.py    consultas
├── api/            serializers.py, views.py, urls.py (finos)
├── tasks.py        tarefas Celery deste domínio
├── admin.py
└── tests/          test_<regra>_*.py
```

Contrato da API: `docs/api/filiais.md` (escrito pelo arquiteto antes da implementação).

## Implementado (T-012)

- `models.py`: `Filial` (nome único sem diferenciar maiúsculas, uma matriz só por restrição no banco), `FeriadoFilial`, `UsuarioFilial`.
- `services.py`: `criar_filial` (primeira é matriz; quem criou fica ligado; `exigir_limite` e `atualizar_uso` na mesma transação; marca o passo `filial` da implantação), `editar_filial`, `tornar_matriz` (trava as filiais para nunca haver duas matrizes), `desativar` (FIL-06, todos os impedimentos de uma vez), `reativar` (PLT-03), `confirmar_feriados`, `remover_feriado`, `definir_filiais_do_usuario`.
- `calendario.py`: feriados nacionais de lei (com a Sexta-feira Santa pela Páscoa), validação e resumo do horário, cálculo de aberta e próxima abertura.
- `selectors.py`: `filiais_do_usuario`, `resumo_das_filiais` (`[{id, nome}]` para o `eu` de contas, registrada em `comum.permissoes`, T-011), `filial_da_requisicao`, `esta_aberta`, `proxima_abertura` (interface para os outros apps), representação e lista.
- `api/`: `/api/filiais/` (lista com `plano` e `indicadores`, criação), `/minhas/`, `/{id}/`, `tornar-matriz`, `desativar`, `reativar`, feriados e sugestões; `/api/enderecos/cep/{cep}/` (`integracoes/cep`, `GIRO_PROVEDOR_CEP` = `falso` ou `viacep`).

## Implementado (T-069)

- F-03 da T-064: `definir_filiais_do_usuario` grava o evento `usuario.alterar_filiais` (`seguranca`, antes e depois com id e nome), desativa o vínculo tirado (`UsuarioFilial.ativo=False`) em vez de apagar e recusa filial acrescentada inexistente ou inativa com 422 `filial_invalida`. `criar_filial` liga quem criou pelo mesmo caminho.
- USR-07 (T-067): o financeiro, como o administrador, vê todas as filiais ativas, recebe `pode_escolher_todas: true` e usa `X-Filial: todas` (`comum.permissoes.PERFIS_QUE_VEEM_TODAS`). Quem tem só a extra `relatorios_todas_filiais` usa `todas` apenas nas views com `escopo_de_relatorio = True` (painel e relatórios); nas outras, 403 `USR-07`.
- `GET /api/filiais/{id}/` de filial fora do escopo continua só para o administrador.

## Implementado (T-537, FIL-07)

- `models.py`: `Filial.excluido_em` e `excluido_por`. `objects` e `ativos` tiram a excluída; `todas` vê também as excluídas e só a conferência diária (`tasks.py`) a usa (B-1 da Segurança no #855; teste `test_fil_07_excluida_nao_aparece_pela_locadora`). `filial_nome_unico` vale só para as não excluídas; `filial_excluida_inativa` (CHECK) impede excluir a ativa ou a matriz.
- `exclusao.py`: os 14 tipos de uso na ordem da frase, o `usuario_ligado` (deste app), as frases da recusa, a comparação do nome (NFC, pontas, `casefold`) e `acoes.excluir` do detalhe.
- `services.py`: `excluir(filial, nome_confirmacao, por)` (conferências na ordem do contrato, com a filial em `FOR UPDATE`; feriados e vínculos ativos saem; publica `filiais.filial_excluida`; evento `filial.excluir` com os ids dos vínculos) e `travar_para_gravar(filial_id)` (relê pelo manager e responde 404 com a excluída), usado em editar, matriz, desativar, reativar, feriados e na vitrine.
- `tasks.py`: `filiais.conferir_filiais_excluidas`, no Beat às 03:30, manda ao Sentry (`logger.error`, `filial_excluida_com_uso`) a excluída que um registro passou a apontar.
- `comum.permissoes.filial_existe`: o `X-Filial` de filial que não existe ou foi excluída responde 404.

## Para os outros apps

- Filtrar pelo escopo de filial (`USR-07`): só com `selectors.filtrar_por_filial(queryset, request, campo="filial")`. Ninguém lê `filial_da_requisicao` e filtra por conta própria (teste de arquitetura em `tests/test_permissoes_das_rotas.py`). "Todas" é `TodasAsFiliais`, com ids das ativas e das desativadas, e nunca `None`. Pessoa sem filial recebe 403 `USR-07`.
- Na T-011, quem tem `relatorios_todas_filiais` só pode receber "todas" em painel e relatórios. A view marca isso (por exemplo, um atributo que `EscopoDeFilial` lê), para "todas" não valer em qualquer módulo.
- Permissões de view: `comum.permissoes.com_padrao(exige_perfil(...))`, nunca a lista à mão (F-01 da T-064).

- Operação que impede desativar (FIL-06): no `ready()`, `comum.leituras.registrar_contador("filiais.Filial", "veiculos" | "locacoes" | "caixas", contar)`, com `contar(filial_id) -> int`.
- Indicadores da lista: `comum.leituras.registrar_anotacao("filiais.Filial", "indicadores", anotar, montar)`, devolvendo `veiculos`, `locacoes_ativas` ou `ocupacao_pct`.
- Uso da filial (FIL-07): todo model com FK para `Filial` registra no `ready()` `comum.leituras.registrar_uso_da_filial("<tipo>", Model, "<campo>", ...)` e entra em `exclusao.USO` e em `FK_PARA_FILIAL` do teste `test_fil_07_todo_fk_de_filial_tem_contador`, que falha com FK sem contador.
- Vínculo das pessoas: `contas` publica `contas.filiais_do_usuario_definidas` (`usuario_id`, `filiais_ids`); `filiais` assina e grava.

## Eventos assinados

| Evento | O que faz |
| --- | --- |
| `contas.filiais_do_usuario_definidas` | troca as filiais da pessoa (`UsuarioFilial`) |

## Eventos publicados

| Evento | Quem assina |
| --- | --- |
| `filiais.filial_excluida(filial_id, matriz_id)` | `vendas`: a vitrine que guardava a filial passa a guardar a matriz (VEN-22) |
