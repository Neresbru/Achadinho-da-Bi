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

- Cole a URL e clique em **Buscar produto**. O catálogo local tem prioridade para preservar vínculos e edições. Produtos já cadastrados são reabertos sem sincronização automática.
- São reconhecidos /product/loja/item, /opaanlp/loja/item, nomes terminados em -i.loja.item e os parâmetros shopid e itemid. O identificador externo usa loja:item. O resolvedor aceita s.shopee.com.br e shope.ee por HTTPS, valida cada destino, limita saltos e fixa um IP público validado mantendo Host e verificação TLS. Não envia credenciais aos links, não interpreta HTML nem executa JavaScript. Se houver bloqueio ou redirecionamento não reconhecido, cole a página completa.
- A busca usa productOfferV2 por itemId e confere shopId e itemId na resposta. A ausência de oferta elegível não comprova falta de estoque. Revise nome, imagem, preço mínimo entre variantes, desconto, IDs de categoria, avaliação e vendas. O preço máximo de uma variante não é preço original. Ao informar preço original, o desconto calculado pelos preços prevalece.
- Complete manualmente preço original, descrição, disponibilidade, cupom e demais informações ausentes. Confira a variante antes de aprovar. Os dados adicionais ficam em **Foto e informações adicionais**.
- Um link curto colado ou com indicação de rastreamento é mantido como candidato e precisa ser conferido. Um link curto comum pode não atribuir comissão. Confira a conta e substitua manualmente se necessário. Para uma página comum, o sistema aproveita offerLink quando fornecido. Se o campo estiver vazio e o teste tiver passado, **Gerar link Shopee** solicita generateShortLink para a página canônica do produto aprovado. A operação não substitui vínculo salvo. Confirme o apelido e o link antes de compartilhar.
- Selecione a rede e gere três textos. A OpenAI ativa recebe os textos base para reescrita. Falha, repetição, link ou divergência dos números verificados acionam os modelos locais. A IA não preenche o cadastro. Revise sempre o texto e os dados antes de compartilhar.
- O escopo é a busca individual. Não há varredura de catálogo, consulta de estoque em tempo real ou sincronização de comissões.

## Validação

- Nove testes passaram com python -m pytest -q. Cobrem identificação, assinatura sobre os bytes enviados, redirecionamentos, IPs privados, autenticação, falta de oferta, vínculos, geração e permissões. Os retornos autenticados são simulados.
- npm test e npm run build passaram. O teste scripts/browser.py passou no Edge com preenchimento simulado, edição manual, marketing e reinício. O Vite emitiu avisos sobre diretivas do lucide-react e o pytest avisou sobre a futura mudança do cliente de testes Starlette.
- scripts/check_cloud.py passou em PostgreSQL temporário com TLS. A oferta de teste persistiu após renovar a conexão, com identificador, desconto e link sem confirmação automática. Também passaram importação, recriptografia, autenticação, rotas e permissões.
- O build local vercel build --prod em cópia isolada terminou com código zero. O mapa da Function Python inclui backend/affiliate.py. Não houve deploy nem acesso ao Neon de produção.

## Pendências de homologação

Em ambiente autorizado, execute o teste de conexão, busque uma oferta inédita pelo link completo e outra pelo curto, compare preço e variante com a página oficial e confira a atribuição no painel de afiliados. Teste a geração sem vínculo salvo e a reabertura da oferta. Ainda não foram validados dados reais de produto, redirecionamentos reais de ofertas, geração e atribuição de comissão, OpenAI ao vivo ou execução remota na Vercel. Confira o contrato autenticado da Shopee antes da publicação. Como referências técnicas secundárias foram consultados o [SDK comunitário](https://www.nuget.org/packages/Shopee.Affiliate), um [exemplo de consulta](https://github.com/PedroGuilhermeSilv/mcp-shopee/blob/main/src/infrastructure/shopee/client.py) e um [exemplo de assinatura e mutação](https://github.com/bcat95/shopee-aff/blob/main/Code/php/index.php).

Amazon e Magalu permanecem manuais. A identificação de domínio e a extração de ASIN ou código em URLs completas já funcionam. Não há resolução automática dos encurtadores desses programas. A [Creators API](https://affiliate-program.amazon.com/creatorsapi/docs/en-us/get-started/using-curl) exige credenciais, autorização e identificação do associado. Antes de persistir seu conteúdo, é preciso implementar as [regras de atualização, cache e imagens da Amazon Brasil](https://associados.amazon.com.br/help/operating/policies/). O [portal Magalu](https://developers.magalu.com/) documenta integrações de sellers. Não foi possível confirmar uma API pública equivalente para afiliados. Use o [fluxo do Influenciador Magalu](https://www.magazinevoce.com.br/blog/artigo/como-usar-os-codigos-de-produto).
