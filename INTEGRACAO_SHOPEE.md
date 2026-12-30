# Achadinho da Bi · Integração Shopee Brasil

## Situação

O conector envia requisições assinadas à API de afiliados. A validação com conta autorizada ainda está pendente. O portal de documentação redirecionou o navegador sem sessão para o login. O [endpoint brasileiro](https://open-api.affiliate.shopee.com.br/graphql) respondeu a um POST sem autenticação com o erro 10020. Isso confirma o endereço e a exigência de autorização. Ainda é preciso verificar o esquema da conta e as permissões reais.

## Acesso e configuração

1. Entre no [Programa de Afiliados Shopee Brasil](https://affiliate.shopee.com.br/) com a conta responsável pelas publicações. Conclua o cadastro e confira a aprovação da conta.
2. Abra a [documentação da Open API](https://affiliate.shopee.com.br/open_api/document) com a sessão ativa. Confira se a conta possui acesso a productOfferV2 e generateShortLink. Se a Open API estiver indisponível, solicite a habilitação pelo atendimento do programa e aguarde a liberação. A aprovação como afiliado por si só não comprova acesso à API.
3. Obtenha o App ID numérico e o Secret da Open API de afiliados. Não use a senha pessoal ou as chaves de vendedor. Não envie esses valores pelo chat, Git ou arquivos do frontend.
4. No ambiente real, como administrador, abra **Parametrizações → Integrações → Shopee**. Informe o apelido da conta, o App ID e o Secret. Clique em **Salvar** e depois em **Testar conexão**. Os dois campos sigilosos são limpos após salvar. Deixe ambos vazios para mudar apenas o apelido. Para trocar as credenciais, informe o par completo. Configurações antigas em JSON precisam ser preenchidas novamente.
5. Mantenha HUB_KEY estável e protegida. O par é criptografado na coluna secret de marketplace_integrations usando a infraestrutura existente. Nenhuma variável nova, migração ou recriação de banco é necessária. Preserve DATABASE_URL, HUB_HOSTS e as demais variáveis. O início local continua pelo Iniciar.cmd.

## Como interpretar o teste

O estado mostrado em Integrações reflete o último teste explícito. Repita o teste após falhas ou mudanças de permissão.

| Estado | Significado e ação |
| --- | --- |
| Não configurada | Falta o par de credenciais no formato atual. |
| Não testada | O par foi salvo. Teste a conexão. |
| Credenciais inválidas | Falha de autenticação ou assinatura. Confira os dois valores e o relógio do servidor. |
| Aguardando autorização | Houve recusa de acesso ou indicação de permissão ausente. Confira o portal. O código HTTP 403 sozinho não comprova que há uma solicitação em análise. |
| Conectada | A consulta assinada devolveu uma lista válida, inclusive se vazia. A geração de links tem permissão independente. |
| Serviço indisponível | Falha de rede, limite, erro desconhecido ou resposta inesperada. Tente novamente depois. |
| Operação não suportada | Operação ausente ou incompatível com o esquema. Use o fluxo manual. |

## Novo Marketing

- Cole a URL e clique em **Buscar produto**. O catálogo local tem prioridade para preservar vínculos e edições. Ao reabrir produtos Shopee com identificador e integração configurada, o editor solicita atualização. Confira o aviso se a consulta falhar.
- São reconhecidos /product/loja/item, /opaanlp/loja/item, nomes terminados em -i.loja.item e os parâmetros shopid e itemid. O identificador externo usa loja:item. O resolvedor aceita s.shopee.com.br e shope.ee por HTTPS, valida cada destino, limita saltos e fixa um IP público validado mantendo Host e verificação TLS. Não envia credenciais aos links, não interpreta HTML nem executa JavaScript. Se houver bloqueio ou redirecionamento não reconhecido, cole a página completa.
- A busca usa productOfferV2 por itemId e confere shopId e itemId na resposta. A ausência de oferta elegível não comprova falta de estoque. Revise nome, imagem, preço mínimo entre variantes, desconto, IDs de categoria, avaliação e vendas. O preço máximo de uma variante não é preço original. Ao informar preço original, o desconto calculado pelos preços prevalece.
- O campo rápido de preço original é opcional. Em **Editar informações** ficam os detalhes. Se a disponibilidade for desconhecida, confirme ciência ao aprovar. A decisão permanece registrada com usuário e horário sem transformar o estoque em disponível.
- A identificação usa loja e item. O link de consulta é reconstruído sem os parâmetros recebidos. A entrada colada não é copiada para o campo de afiliado. O backend usa offerLink da resposta autenticada ou solicita generateShortLink para a URL canônica na consulta individual. A confirmação automática de ofertas novas depende de uma resposta da integração ou de comprovante criptografado com prazo de uma hora, vinculado ao usuário, à aplicação e à oferta consultada. Vínculos existentes são preservados. Confira a conta e o endereço dos links preenchidos manualmente.
- Selecione a rede e gere três textos. A OpenAI ativa recebe apenas a chamada para reescrita. O servidor mantém os fatos do produto e anexa o link. Falha ou saída inválida aciona os modelos locais. A IA não preenche o cadastro. Revise sempre o texto e os dados antes de compartilhar.
- Para recarregar o produto, use Atualizar dados do produto. A sincronização preserva o link salvo e as decisões da oferta. Não há consulta independente de estoque ou comissões.

## Busca por regras e tarefa

O conector usa o mesmo POST GraphQL assinado para consulta individual e por regra. Para descoberta usa keyword, productCatId, page e limit, conforme o [exemplo público de implementação](https://github.com/PedroGuilhermeSilv/mcp-shopee/blob/main/src/infrastructure/shopee/client.py). O contrato e os limites específicos da conta ainda exigem confirmação no portal autenticado. Nenhuma chave está no frontend.

Associe o nome comercial ao ID oficial em cada regra. Consulte os IDs no cadastro de uma oferta previamente identificada ou no portal do programa. Sem o ID, não é seguro comparar o texto comercial com uma lista de números. A regra informa que falta o mapeamento. Preço, avaliação, desconto, vendas, cupom, disponibilidade e exclusões são conferidos localmente. Na busca ampla padrão, a relevância vem da consulta específica da regra na Shopee. Um carrinho pode corresponder a Brinquedos mesmo sem essa palavra no título. A inteligente normaliza acentos e plurais comuns. A exata exige a expressão na ordem informada. Critérios vazios não restringem. Dados ausentes para filtros exigem conferência manual. Um valor comprovadamente fora do limite gera descarte.

Use Testar regra para consultar a API sem importar. Em Histórico de buscas, confira tentativas, códigos HTTP e erros GraphQL. Em Descartadas, confira o valor recebido e o esperado. A recuperação usa os dados registrados na busca. Atualize o produto antes de anunciar. O reprocessamento local por outra regra não presume a relevância de uma consulta que não foi feita.

O limite padrão é 30 por regra. O aplicativo aceita de 1 a 100 e pede páginas de até 15 resultados, com até dez chamadas por execução, pausa entre páginas e interrupção por limite do provedor. Esses valores são do aplicativo. Os filtros podem reduzir o total. Uma mesma oferta pode aparecer nos retornos de duas regras e conta apenas uma vez no total de produtos persistidos. A identificação usa marketplace, loja e item. O resultado externo não é substituído por uma filtragem local em caso de falha.

## Integridade e conferência do anúncio

Em 18/12/2026, a [página pública do helicóptero](https://shopee.com.br/Helic%C3%B3ptero-De-Controle-Remoto-Recarreg%C3%A1vel-Infantil-Brinquedo-i.322012311.21452818225) mostrou R$ 97,14 antes da promoção, R$ 57,00 na oferta e 41% de desconto. A consulta pública foi pontual para conferência, sem coletor de HTML no sistema. A loja é 322012311 e o item é 21452818225. O texto público consultado não mostrou a contagem de vendas do item. A nota da loja não corresponde à nota do produto.

| Campo | Uso e origem |
|---|---|
| priceMin | Preço mínimo atual da oferta. Confira a variante. |
| original | Preenchimento manual após conferência. Não usamos priceMax nem cálculo reverso sobre desconto arredondado. Se preço mudar ou desconto conflitar, o original anterior fica pendente de reconfirmação e sai da publicidade. |
| priceDiscountRate | Percentual da API. Quando há preço original, os dois preços conferidos determinam o desconto do cadastro. O valor retornado continua visível separadamente. |
| sales | Vendas da API, com hora da consulta. Não foi confirmada a janela temporal nem a equivalência ao acumulado da página. Os 54 informados pelo usuário não foram reproduzidos com autenticação. |
| acumuladas | Número exato informado manualmente com base em evidência do acumulado. |
| vendas_publicas | Texto literal da vitrine, inclusive aproximações como 2 mil+. A alegação de mais de duas mil vendas segue sem confirmação independente. |
| vendas | Campo de cadastro anterior. A origem histórica pode ser ambígua, portanto o sistema não o converte automaticamente para outra métrica. |
| ratingStar, productCatIds | Avaliação do item e identificadores de categoria. Quantidade de avaliações e estoque continuam sujeitos à conferência manual. |

Em Regras escolha API, Acumuladas ou Cadastro para as vendas Shopee. Os filtros ignoram aproximações e encaminham itens sem a métrica exigida para conferência. Abra **Fontes e conferência → Dados da API sem credenciais** após atualizar o produto para comparar os campos normalizados com a mesma variante, data, conta e condições da loja. A amostra não inclui cabeçalhos, assinatura, segredo ou link rastreável. A última sincronização é a última consulta efetiva gravada, mesmo se uma tentativa posterior falhar. O erro da nova tentativa é exibido. Dados manuais e correções são identificados separadamente.

Não foi identificada fonte autorizada de afiliados que garanta preço anterior, acumulado, período de sales ou estoque para qualquer anúncio. A documentação autenticada e a resposta real da conta continuam necessárias. Não usamos APIs privadas da vitrine, endpoints de vendedor sem permissão ou estimativas.

## Conferência do patinete em 29/12/2026

O [anúncio do patinete](https://shopee.com.br/product/1833054169/22395077082) redirecionou para verificação de tráfego. A documentação da conta exigiu login. O ambiente de desenvolvimento não tem a sessão de produção. Os valores relatados pelo operador permanecem sem confirmação independente.

A seleção atual de productOfferV2 solicita priceMin e priceDiscountRate. Não há um campo de preço anterior confirmado nessa seleção. O desconto arredondado não permite recuperar o preço original único e priceMax pode corresponder a outra variante. Não foi confirmada outra fonte autorizada para esse valor. Confira a variante na loja e informe o preço anterior no editor se estiver disponível. Sem confirmação, a mensagem omite o preço anterior. Para a homologação em produção, compare os campos sanitizados da consulta com a variante e confira a atribuição do link na conta.

## Validação

- Quinze testes passaram com python -m pytest -q. Cobrem identificação, assinatura sobre os bytes enviados, redirecionamentos, IPs privados, autenticação, falta de oferta, vínculos, geração e permissões. Os retornos autenticados são simulados.
- npm test e npm run build passaram. O teste scripts/browser.py passou no Edge com preenchimento simulado, edição manual, marketing e reinício. O Vite emitiu avisos sobre diretivas do lucide-react e o pytest avisou sobre a futura mudança do cliente de testes Starlette.
- scripts/check_cloud.py passou em PostgreSQL temporário com TLS. A oferta de teste persistiu após renovar a conexão, com identificador, desconto e link sem confirmação automática. Também passaram importação, recriptografia, autenticação, rotas e permissões.
- O build local vercel build --prod em cópia isolada terminou com código zero. O mapa da Function Python inclui backend/affiliate.py. Não houve deploy nem acesso ao Neon de produção.

## Pendências de homologação

Em ambiente autorizado, execute o teste de conexão, busque uma oferta inédita pelo link completo e outra pelo curto, compare preço e variante com a página oficial e confira a atribuição no painel de afiliados. Teste a geração sem vínculo salvo e a reabertura da oferta. Ainda não foram validados dados reais de produto, redirecionamentos reais de ofertas, geração e atribuição de comissão, OpenAI ao vivo ou execução remota na Vercel. Confira o contrato autenticado da Shopee antes da publicação. Como referências técnicas secundárias foram consultados o [SDK comunitário](https://www.nuget.org/packages/Shopee.Affiliate), um [exemplo de consulta](https://github.com/PedroGuilhermeSilv/mcp-shopee/blob/main/src/infrastructure/shopee/client.py) e um [exemplo de assinatura e mutação](https://github.com/bcat95/shopee-aff/blob/main/Code/php/index.php).

Amazon e Magalu permanecem manuais. A identificação de domínio e a extração de ASIN ou código em URLs completas já funcionam. Não há resolução automática dos encurtadores desses programas. A [Creators API](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/get-started/using-curl) exige credenciais, autorização e identificação do associado. Antes de persistir seu conteúdo, é preciso implementar as [regras de atualização, cache e imagens da Amazon Brasil](https://associados.amazon.com.br/help/operating/policies/). O [portal Magalu](https://developers.magalu.com/) documenta integrações de sellers. Não foi possível confirmar uma API pública equivalente para afiliados. Use o [fluxo do Influenciador Magalu](https://www.magazinevoce.com.br/blog/artigo/como-usar-os-codigos-de-produto).
