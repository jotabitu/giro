# T-525 leva 1: conferência de QA (develop d033ec89, data simulada 07 out)

Roteiros Playwright em `frontend/e2e/t525qa/` (config `playwright.t525qa.config.ts`). Capturas nesta pasta. Dono local `dono@giro.example`.

## Por critério

| Critério | Resultado |
| --- | --- |
| Visão geral (PLT-10, IMP-05): R$ 290,00, 2 pagantes, 3 em teste, 1 com 1ª locação, 1 inadimplente, cancelamentos 0 e 0,00%, funil 3-1-1-1-1, Precisam de você 2/1/1 (sem a linha "serão suspensas"), menu Empresas 5 | passa |
| Login com 2 etapas, campos e erro genérico "E-mail, senha ou código incorretos" (desktop e celular) | passa |
| Bloqueio PLT-08: 3 códigos errados bloqueiam ("até 07:21"); senha e código certos também são recusados no painel e no Admin (mesma contagem); eventos `entrar falhou`, "Login bloqueado após 3 códigos errados ... PLT-08 · 172.18.x.x" e "destravar" na auditoria; entrar de novo depois de destravar | passa |
| "Perdi o acesso ao autenticador": "Não tem os códigos? Fale com o Dono da plataforma." | passa |
| Menu por função | **não conferido na tela**: só há o Dono com 2 etapas pronta. Dono vê Visão geral, Empresas (5) e Auditoria; fica o `test_plt_09_menu_da_plataforma` |
| Empresas: lista de 5, filtro Estado (inadimplente→Roda Vida, ativa→Pedalada, em teste→3, suspensa e cancelada→vazio com mensagem), URL `?status=` | passa |
| Detalhe (Moto Rápida, Roda Vida, Pedalada, Estrada Fácil) | passa, com as observações 2 a 4 |
| Entrar como suporte: 403 `2fa_recente` → pede o código na própria tela → repete sem recarregar; 201 abre aba nova já na empresa com a faixa "Modo suporte"; tela só guarda o fim do acesso | passa |
| Link de uso único (painel e Admin): 1ª abertura entra; 2ª e 3ª, em outro navegador, mostram "Este link já foi usado. Abra um novo acesso de suporte."; o link tem o código no fragmento (`#`), query vazia; no Admin só aparece na resposta da ação, e recarregar a resposta não o mostra de novo | passa |
| Auditoria: abas, filtro Empresa (`?empresa=`, chip com o nome), cartões (Acessos de suporte 1→2), eventos `suporte.entrar`, `suporte.link_usado`, `suporte.link_reusado` | passa |
| PLT-04 desfazer o ciclo agendado (Admin, Pedalada): agenda "Essencial anual vale a partir de 17 out"; o formulário mostra "Ciclo anual agendado a partir de 17 out."; voltar ao mensal dá "A mudança para o anual foi desfeita. A empresa continua no mensal."; de novo, "Este já é o seu plano." | passa (a Pedalada ficou no mensal, com 2 eventos de auditoria a mais) |
| Celular 390 px: Visão geral, Empresas, Detalhe, Suporte, Auditoria, menu | passa, sem rolagem horizontal |
| PLT-07: a 201 com `Cache-Control: no-store` | **não confirmado**, ver 1 |

## Observações (para quem decide; não mexi)

1. **`Cache-Control` da 201 de `acessos-suporte/`**: lido pelo navegador (`response.headers()`) veio vazio. Pode ser o proxy do Next engolindo o cabeçalho ou a API não mandar. Confirmar direto na API (fora da minha alçada: não rodo curl com token no compose).
2. **Moto Rápida, detalhe**: o cartão diz "Locações 0, ainda não fez a 1ª" e o passo "1ª locação" está feito em 01 out; a Visão geral conta 1 com 1ª locação. Os três deveriam concordar.
3. **"Cliente desde 07/12/2026"** em todas as empresas (data real, não a simulada); Roda Vida e Pedalada têm faturas de ago/set.
4. **Cartão "Teste grátis 0 dias, termina em 31 jul / 16 ago"** aparece em Roda Vida (inadimplente) e Pedalada (ativa), que não estão em teste.
5. **Rótulos crus na auditoria**: "Usuário: entrar", "Usuário: entrar falhou", "Usuário: destravar", "Criou o fatura assinatura FAT-0001" (gênero), "Fatura assinatura FAT-0003: atrasar", "Empresa: inadimplente". Para o dono ler, pedem texto de tela.
6. Na auditoria há eventos das 07:00 "Convidou Larissa Melo" e "Caio Ribeiro" que não vieram do meu roteiro.
