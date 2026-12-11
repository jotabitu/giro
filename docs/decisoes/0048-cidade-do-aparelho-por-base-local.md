# Cidade do aparelho conectado por base local de IP

**Status:** aceita · 08 dez 2026 · T-538 (Meu perfil, pedido do dono de 08 dez 2026) · aprovada pela Segurança no #859 (M-8) · complementa a 0014 (sessões) e a 0033 (hospedagem). Mostrar a cidade na tela depende do ponto T-538 · 4 do dono (`pontos-em-aberto.md`); até a resposta, vale a opção A (com cidade)

## Contexto

A tela Meu perfil (referência do dono, T-538) mostra os aparelhos conectados com a cidade: "Chrome no Windows · Fortaleza, CE · agora". A `contas.Sessao` (ADR 0014) guarda `aparelho` (navegador e sistema) e `ip`, mas nada diz de onde é o IP.

Achar a cidade pelo IP tem três caminhos:

1. **Serviço de terceiros por requisição** (ip-api, ipinfo e afins). Manda o IP de cada funcionário de cada locadora a uma empresa de fora, a cada login. O IP é dado pessoal (LGPD); seria um operador novo, sem contrato, e um ponto de falha no login. Os planos gratuitos são de uso não comercial.
2. **Base local de IP para cidade**, lida do disco pelo backend. Nenhum IP sai do servidor. Precisa de um arquivo de 60 a 80 MB e de atualização periódica (os blocos de IP mudam de dono).
3. **Não mostrar cidade.** A tela do dono pede a cidade.

## Decisão

1. **Base local DB-IP "IP to City Lite"** (CC BY 4.0), formato `.mmdb`, lida pela biblioteca `maxminddb` (leitor direto, só leitura em memória mapeada). Preferida pela Segurança (#859, M-8): não pede conta nem chave de licença, então não há segredo novo no Doppler. A alternativa é a GeoLite2 City (MaxMind), no mesmo formato e com o mesmo leitor; ela pede conta, chave e que as versões antigas sejam apagadas na atualização. Trocar uma pela outra não muda código; a escolha final é do DevOps.
2. **Onde fica o arquivo:** fora da imagem e fora do git, num volume só leitura montado no `backend` e no `celery` (`GIRO_GEOIP_ARQUIVO`, caminho do `.mmdb`). O DevOps atualiza uma vez por mês, na VPS e no desenvolvimento, e apaga a versão anterior. Sem o arquivo (variável vazia ou arquivo ausente), o sistema funciona e a cidade fica vazia: a falta da base não derruba o login.
3. **Quando calcula:** uma vez, ao criar a `Sessao` (login completo, ADR 0014), em `contas.sessoes`, por uma função `comum.geoip.cidade_do_ip(ip) -> str`. O IP é o mesmo da `Sessao.ip`, resolvido pelos proxies confiáveis, nunca o `X-Forwarded-For` cru. Guarda o texto pronto em `Sessao.cidade` (texto(80), vazio por padrão): "Fortaleza, CE" para o Brasil (cidade e sigla da UF), "Lisboa, Portugal" fora do Brasil, e vazio quando a base não acha, quando o IP é privado ou de rede local, ou quando a base só sabe o país. O `renovar` não recalcula.
4. **O que não se guarda:** latitude, longitude, raio de precisão, CEP, provedor e a resposta inteira da base. Só o texto da cidade.
5. **Privacidade:** nenhum IP sai do servidor. A cidade é dado pessoal derivado do IP; segue a sessão: aparece só para a própria pessoa (`GET /api/auth/sessoes/`) e para o administrador da empresa nas sessões do usuário (`GET /api/usuarios/{id}/sessoes/`), como o `aparelho`. Não vai para evento de auditoria nem para log; o evento `usuario.entrar` já guarda o IP do ator (ADR 0014, item 3) e continua igual. Como o administrador passa a ver uma cidade aproximada de cada sessão (hoje vê o IP mascarado), o Produto põe a cidade no aviso de privacidade dos funcionários.
6. **Atribuição** (emenda de 08 dez 2026, decisão do dono, opção A, pelo M1 da Segurança no #863): a licença da DB-IP Lite pede, em aplicação web, um link para o DB-IP.com nas páginas que mostram resultados da base. O link pequeno "IP Geolocation by DB-IP" (`https://db-ip.com`) fica no rodapé do bloco Aparelhos conectados, em Meu perfil, e da lista de sessões do usuário vista pelo administrador, só quando alguma sessão tem cidade. O texto e o link vêm da API (`atribuicao_cidade` nas duas rotas de sessões, `docs/api/perfil.md`), de uma constante de `comum.geoip` ligada à base; trocar de base troca a constante, sem mudar a tela. A marca é de terceiro, não da Giro, então não fere o white label. A tela só mostra a cidade com a atribuição. ~~Ela vai na página de licenças de terceiros do Giro, nunca na tela da locadora.~~ (texto original, substituído)

## Escolha do DevOps (T-538, 08 dez 2026)

DB-IP "IP to City Lite", como a Segurança preferiu. Conferido na base de dezembro de 2026: download público sem cadastro (59 MB; 125 MB descompactada), o estado vem só pelo nome em inglês, sem sigla (a função traduz para a UF), e a cidade vem com acento. O leitor é a biblioteca `maxminddb` direta, sem o `geoip2`: o `geoip2` arrasta `aiohttp` e `requests` só para o serviço web da MaxMind, que o Giro não usa e que contraria a regra de nenhum cliente HTTP no caminho do login. Operação em `infra/README.md`, "Base de IP para cidade".

## Consequências

- Dependência nova de backend: `maxminddb` (registrada no PR; sem o `geoip2`). Dependência de infraestrutura: o arquivo `.mmdb`, o volume e a atualização mensal (DevOps); com a DB-IP, sem conta nem segredo.
- Migração só de acréscimo: `Sessao.cidade`, vazia nas sessões que já existem (elas aparecem sem cidade até o próximo login).
- A cidade é aproximada: IP de operadora de celular costuma cair na capital do estado. A tela mostra como vem; não é dado de segurança e não serve para bloquear acesso.
- Testes: `test_usr_14_cidade_da_sessao_pela_base_local` (com um `.mmdb` de teste pequeno, gerado no próprio teste, ou com a função trocada por um falso), `test_usr_14_sem_base_a_sessao_nasce_sem_cidade`, `test_usr_14_ip_privado_sem_cidade`, `test_usr_14_cidade_usa_o_ip_dos_proxies_confiaveis` e um teste que confere que nenhum cliente HTTP é chamado no login.
