# T-418 · Vitrine · conferência do QA (01 dez 2026)

Base: origin/develop 689aa567, seed Moto Rápida em 07 out, 1440 e 390 px. Profissional primeiro; depois Completo (trocado pelo orquestrador) com o seed limpo (12 à venda, PVE-1A07 a R$ 12.900,00). Logs: `_sonda.log`, `_profissional.log`, `_completo.log`, `_gravando.log`. Specs: `frontend/e2e/t418/`.

## Conferido, aprovado
- CA-01: item "Vitrine" ao lado de "Vendas" (Bruna: "Minhas vendas" + "Vitrine", como o menu dela já era), abre /vendas/vitrine com título "Vitrine"; /vendas como era; João e Lúcia sem o item, tela "Seu perfil não tem acesso a esta página." e API 403.
- CA-02, 03: 12 cartões na ordem PVE-1A07, PVF-2B18, PVG-3C29 e 9 pela placa; PVE-1A07 "9.120 km" "R$ 12.900,00"; PVG-3C29 "Sem foto"; a API não manda compra, custo, margem nem FIPE (Mariana, Rodrigo e Bruna).
- CA-05: tela cheia com frente e lateral ("Foto 2 de 2"), nome, ano, km, placa, preço, "Fechar"; PVG-3C29 "Este veículo ainda não tem fotos.".
- CA-06, 07: PDF de uma página (PVE-1A07, PVG-3C29), PDF de 3 páginas na ordem do mostruário; avisos "PDF de Honda Biz 125 (PVE-1A07) baixado." e "PDF com 3 veículos baixado."; só o final da placa; sem custo, margem, FIPE; barra "Escolha veículos para mandar juntos" / "3 escolhidos"; recarregar limpa.
- CA-08: no Profissional só "Mostrar ao cliente", "PDF" e "Baixar PDF"; rotas de controle e seleção 403 `PLT-12`.
- CA-09, 10 (no Completo): link de um no formato /vitrine/<prefixo>-<código> (copiado, sem placa), de vários /vitrine/selecao/<código>, "Link copiado com 2 veículos. 1 escolhido não está no site e ficou fora.", PVG travado "Este veículo não está no site.", vitrine fora do ar trava com "A vitrine está fora do ar.".
- CA-11: Mariana e Rodrigo veem faixa, "Configurar vitrine", "Ver site", "Destacar" e "No site"; Bruna não vê, a API não manda os campos e responde 403.
- CA-12 a 14, 16, 17: faixa "2 de 12", desligar e ligar a chave, "No site" do PVE-1A07 ("1 de 12"), PVG-3C29 recusado ("Envie uma foto do veículo antes de colocá-lo no site."), destaque troca de veículo, configuração salva ("Alterações salvas"), limites 400, auditoria com os textos esperados, incluindo "Mudou a configuração da vitrine" com título antigo e novo. O seed foi restaurado depois (exceto o que está em "Efeito colateral").
- CA-15: PVF-2B18 sai de à venda, some do mostruário (11 cartões), sai do site, o site fica sem destaque, evento "PVF-2B18 saiu do site" em nome do Sistema; recolocado volta com "No site" desligado e sem destaque.
- CA-20: sem simulador, juros, garantia, troca nem cor; "Configurar vitrine" diz "Logo e cor vêm de Administração › Marca.".
- 1440 e 390 sem rolagem lateral.

## Divergências
1. **CA-10, só o PVG-3C29 escolhido:** a tela mostra "Este veículo não está no site." sob a barra; o critério pede "Nenhum dos escolhidos está no site.". O botão fica travado. O código usa o motivo comum quando todos os escolhidos têm o mesmo (`frontend/src/lib/mostruario.ts`). Produto decide: ajustar o critério (com 1 escolhido o motivo do cartão serve) ou o texto.
2. **Aviso antigo fica na tela:** depois de "Link copiado com 2 veículos...", a mensagem verde continua ao escolher outros veículos e até travar o botão (visto em `link-so-pvg-1440.png`). Menor.
3. **PDF:** a linha da placa sai "Placa  Placa final 1A07" (rótulo repetido). Menor.
4. **Cartão com 3 colunas (1440):** o texto "PVE-1A07 · 2023 · 9.120 km" quebra a linha antes de "km" por causa do preço ao lado. Menor.

## Não conferido
CA-18 (duas filiais), CA-19 (sair e voltar ao Completo), CA-21 (suporte), CA-22 e CA-23 (filial exibida desativada, destaque com duas filiais): pedem troca de plano, modo suporte ou desativar filial; ficam com os testes do backend (`test_ven_22_filial_exibida_desativada`, `test_ven_23_saindo_e_voltando_ao_completo`, `test_ven_21_suporte_nao_gera_link`, `test_ven_20_filial_do_mostruario_e_dos_controles`, `test_ven_22_destaque_e_da_empresa`). Os PDFs foram lidos como texto: logo e foto só dá para ver abrindo o arquivo; a PVE-1A07 traz 2 imagens, a PVG-3C29 nenhuma.

## Efeito colateral na base local
Ao conferir o CA-15 o PVF-2B18 foi recolocado à venda hoje (01 dez), então perdeu "à venda desde 06 set 2026" e passou a sair depois do PVG-3C29 na ordem do mostruário (era 2º). "No site" e destaque foram restaurados. Quem quiser o seed exato precisa acertar a data de entrada à venda.
