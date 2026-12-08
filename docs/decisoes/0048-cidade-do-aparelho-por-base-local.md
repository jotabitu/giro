# Cidade do aparelho conectado por base local de IP

**Status:** proposta · 08 dez 2026 · T-538 (Meu perfil, pedido do dono de 08 dez 2026) · aguarda o parecer da Segurança · complementa a 0014 (sessões) e a 0033 (hospedagem)

## Contexto

A tela Meu perfil (referência do dono, T-538) mostra os aparelhos conectados com a cidade: "Chrome no Windows · Fortaleza, CE · agora". A `contas.Sessao` (ADR 0014) guarda `aparelho` (navegador e sistema) e `ip`, mas nada diz de onde é o IP.

Achar a cidade pelo IP tem três caminhos:

1. **Serviço de terceiros por requisição** (ip-api, ipinfo e afins). Manda o IP de cada funcionário de cada locadora a uma empresa de fora, a cada login. O IP é dado pessoal (LGPD); seria um operador novo, sem contrato, e um ponto de falha no login. Os planos gratuitos são de uso não comercial.
2. **Base local de IP para cidade**, lida do disco pelo backend. Nenhum IP sai do servidor. Precisa de um arquivo de 60 a 80 MB e de atualização periódica (os blocos de IP mudam de dono).
3. **Não mostrar cidade.** A tela do dono pede a cidade.

## Decisão

1. **Base local GeoLite2 City (MaxMind)**, formato `.mmdb`, lida pela biblioteca `geoip2` (leitor `maxminddb`, só leitura em memória mapeada). A alternativa, se a licença da MaxMind não servir ao DevOps, é a DB-IP "IP to City Lite" (CC BY 4.0), no mesmo formato e com o mesmo leitor; trocar uma pela outra não muda código.
2. **Onde fica o arquivo:** fora da imagem e fora do git, num volume só leitura montado no `backend` e no `celery` (`GIRO_GEOIP_ARQUIVO`, caminho do `.mmdb`). O DevOps atualiza uma vez por mês (`geoipupdate` ou download do arquivo) na VPS e no desenvolvimento; a chave de licença da MaxMind fica no Doppler, nunca no repositório. Sem o arquivo (variável vazia ou arquivo ausente), o sistema funciona e a cidade fica vazia: a falta da base não derruba o login.
3. **Quando calcula:** uma vez, ao criar a `Sessao` (login completo, ADR 0014), em `contas.sessoes`, por uma função `comum.geoip.cidade_do_ip(ip) -> str`. Guarda o texto pronto em `Sessao.cidade` (texto(80), vazio por padrão): "Fortaleza, CE" para o Brasil (cidade e sigla da UF), "Lisboa, Portugal" fora do Brasil, e vazio quando a base não acha, quando o IP é privado ou de rede local, ou quando a base só sabe o país. O `renovar` não recalcula.
4. **O que não se guarda:** latitude, longitude, raio de precisão, CEP, provedor e a resposta inteira da base. Só o texto da cidade.
5. **Privacidade:** nenhum IP sai do servidor. A cidade é dado pessoal derivado do IP; segue a sessão: aparece só para a própria pessoa (`GET /api/auth/sessoes/`) e para o administrador da empresa nas sessões do usuário (`GET /api/usuarios/{id}/sessoes/`), como o `aparelho`. Não vai para evento de auditoria nem para log; o evento `usuario.entrar` já guarda o IP do ator (ADR 0014, item 3) e continua igual.
6. **Atribuição:** a licença da base pede atribuição. Ela vai na página de licenças de terceiros do Giro (rodapé "Tecnologia Giro"), nunca na tela da locadora.

## Consequências

- Dependência nova de backend: `geoip2` (registrar no PR). Dependência de infraestrutura: o arquivo `.mmdb`, o volume e a atualização mensal (DevOps), e a conta MaxMind (ou nenhuma, com a DB-IP).
- Migração só de acréscimo: `Sessao.cidade`, vazia nas sessões que já existem (elas aparecem sem cidade até o próximo login).
- A cidade é aproximada: IP de operadora de celular costuma cair na capital do estado. A tela mostra como vem; não é dado de segurança e não serve para bloquear acesso.
- Testes: `test_usr_15_cidade_da_sessao_pela_base_local` (com um `.mmdb` de teste pequeno, gerado no próprio teste, ou com a função trocada por um falso), `test_usr_15_sem_base_a_sessao_nasce_sem_cidade`, `test_usr_15_ip_privado_sem_cidade` e um teste que confere que nenhum cliente HTTP é chamado no login.
