# app `importacao`

**Schema:** empresa · **Nível:** 13 na ordem da ADR 0011 (ADR 0017): chama `veiculos`, `clientes`, `filiais`, `plataforma`, `contas` e `notificacoes`; ninguém depende dele.
**Regras:** IMP-02, IMP-03, IMP-05, IMP-08, IMP-09 a IMP-16, VEI-01, VEI-22, CLI-01, CLI-03, CLI-13, AUD-04, AUD-05, AUD-09
**Telas:** Importar-Veiculos, Importar-Clientes, Onboarding-Importar, Onboarding-Importar-Clientes
**Contrato:** `docs/api/importacao.md`

## Estrutura

```
importacao/
├── models.py       Importacao (máquina de estados, auditada) e LinhaImportacao (temporária)
├── planilha.py     leitura do .xlsx/.csv (limites, conteúdo): cabeçalhos e células cruas
├── colunas.py      os campos de cada planilha, os nomes comuns, a ligação das colunas e o modelo .csv (IMP-09, IMP-10)
├── linhas.py       dos valores por campo para o corpo do cadastro e a conferência da linha (IMP-02, IMP-11 a IMP-13)
├── services.py     enviar, validar, ajustar colunas, corrigir, ignorar, já cadastrados, importar/gravar, desfazer, cancelar, limpar
├── selectors.py    representações (contagens, resumo, desfazer); linha de cliente resumida para o suporte (AUD-09)
├── tasks.py        importacao_validar (5 min), importacao_importar e importacao_desfazer (15 min), importacao_limpar (diária, 04:00)
└── api/            serializers, views e urls (só administrador; o suporte lê e, com "ver e editar", importa e desfaz)
```

## Como funciona

- O envio confere o arquivo na hora (extensão, conteúdo, 5 MB, zip até 200 entradas e 50 MB, 5.000 linhas) e grava a planilha no storage privado com nome aleatório. A task liga cada coluna a um campo pelo nome do cabeçalho (`colunas.py`, `Importacao.colunas`) e confere as linhas, sem gravar nada nos cadastros. As células cruas ficam em `LinhaImportacao.celulas` (cifradas), para o "Ajustar" refazer a conferência sem reler o arquivo.
- Cada linha passa por `veiculos.services.validar_novo` ou `clientes.services.validar_novo` e pela repetição dentro da planilha (`chave_placa`, `chave_chassi`, `chave_documento` com o hash da ADR 0014). Cada erro tem a frase completa e o `resumo` ("placa incompleta", "chassi já é da QXA-4B21"); em clientes, nenhum cita o valor. O CPF de quem já é cliente vira `ja_cadastrado` (IMP-12) e a CNH vencida, aviso (IMP-13).
- Linhas de clientes ficam em `dados_cifrados` (JSON cifrado); o arquivo de clientes é apagado logo depois da validação (no S3, com todas as versões).
- Importar trava o `UsoEmpresa` (`plataforma.services.vagas_no_plano`) numa transação só e grava cada linha num savepoint, pelo `cadastrar` do app dono, com o ator de quem pediu. Quem já é cliente passa por `clientes.services.completar_cadastro` (ou fica ignorado, com "Pular"), e o que foi preenchido fica na linha (`_preenchidos`) para o desfazer.
- Desfazer (até 24 horas do primeiro Importar, `importada_em`): `excluir` de cada cadastro criado (VEI-22, CLI-13), quem tem histórico fica, e `clientes.services.esvaziar_completados` devolve a vazio o que o "Completar" preencheu.
- Arquivo e linhas saem 30 dias depois do envio (`apagar_em`); a importação que gravou cadastros fica, sem as linhas, nas "Importações anteriores".

Testes: `tests/aceitacao/test_t542_importacao.py` (IMP-09 a IMP-16), `test_t027_importacao.py` e `test_t440_importacao_sem_filial.py` (IMP-08).
