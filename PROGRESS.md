# Plano de entrega
1. Fundação — banco, sessão, permissões, painel e navegação.
2. Catálogo — conectores, CSV, demonstração e perfis.
3. Curadoria — histórico, score, confirmação e versões.
4. Divulgação — textos, artes, validade e compartilhamento.
5. Gestão — campanhas, relatórios, comissões e auditoria.
6. Qualidade — validar API, persistência e tamanhos de tela, documentar operação.

Pasta inicialmente vazia. Usar React com Vite para servir uma única origem pelo FastAPI. SQLite local e PostgreSQL via Compose. Sem publicação externa.

## 1. Fundação

backend/db.py, migrations, main.py, frontend/src/main.tsx e ui.tsx implementam migração, login, sessões, perfis, navegação e painel. SQLite inicializado. Criação e recuperação verificadas com entrada simulada em base temporária. O console interativo do Windows não aceita a automação de getpass por pipe. Sem conta padrão. Próximo passo realizado na fase 2.

## 2. Catálogo

backend/connectors.py, service.py e frontend/src/catalog.tsx cobrem cadastro, importação, busca e perfis locais. Testados lote com duplicata, 32 registros de demonstração e isolamento. Corrigidas a verificação de indisponíveis e a versão usada na carga de demonstração. Dependem dos provedores as buscas externas, validação oficial, sincronização e agendamento. XLSX permanece futuro. Próxima etapa foi a revisão humana.

## 3. Curadoria

backend/domain.py e service.py implementam score, validação, histórico, estados e bloqueios. Verificadas duplicidade, alteração de preço, vencimento, domínio incorreto, ausência de confirmação e preservação da URL. A regra de disponibilidade usa o estado informado. Não há série de estabilidade de estoque fornecida por terceiros. Próxima etapa foi a produção de conteúdo.

## 4. Divulgação

frontend/src/marketing.tsx e backend/domain.py incluem modelos por canal, variações, revisão, arte Canvas e registro manual. Edge testou upload, geração, edição, arte salva, aprovação e mensagem capturada por substituto da área de transferência. Não houve compartilhamento real. A IA depende de chave, modelo e revisão humana e não foi acionada. A demonstração não libera envio pelos controles do app. Próxima etapa foi a gestão.

## 5. Gestão

frontend/src/manage.tsx, backend/service.py e worker.py incluem campanhas, lançamentos, importação de relatório, exportação, logs e tarefa opcional de teste. Campanha e importação de comissões passaram na API. Os indicadores de campanha contam publicações. Não há atribuição automática de vendas. Parte das entidades usa JSON e algumas tabelas reservadas ainda não têm fluxo próprio. Fila não exercitada. Próxima etapa foi a validação integrada.

## 6. Qualidade e entrega local

backend/test_flow.py passou em três testes. scripts/browser.py passou em 14 telas nas larguras 320, 375, 390, 768, 1024 e 1440, sem estouro horizontal. Confirmada a leitura do registro após reiniciar o servidor e reabrir as conexões. O teste de cópia passou a consultar o resultado sem reduzir a segurança da política CSP. Compilação Vite e TypeScript aprovados. Avisos não bloqueantes do cliente HTTP de testes e de diretivas do pacote de ícones.

Iniciar.cmd, README.md, Dockerfile e docker-compose.yml preparados. Docker e PostgreSQL não estavam disponíveis para execução. Não foram verificados instalação em telefone físico, firewall, compartilhamento externo, recuperação de backup, carga ou auditoria de segurança independente. Próximos passos para produção incluem testar Compose e restauração, HTTPS, validação do fluxo com contas autorizadas e homologação dos conectores oficiais. Não publicar diretamente o servidor local.

## Refatoração operacional • 16/12/2026

1. Revisados arquivos do projeto, componentes, comandos, rotas FastAPI, relacionamentos e dependências. Análise, filtros de Marketing e Divulgar eram variações da listagem. A navegação era por estado local, sem rotas de página independentes.
2. frontend/src/main.tsx e style.css agora apresentam o menu agrupado e uma única opção de saída por dispositivo. Alternância de tema por usuário e navegador. Mantidos / e /?demo.
3. ui.tsx e catalog.tsx concentram os indicadores, ProductForm, ProductSummary, ProductHistory e decisões em Ofertas. Favoritos anteriores foram reaproveitados em Acompanhando. Importação, edição, seleção em lote e histórico de preços passaram a opções internas. Atualização local de regras sem alterar decisões.
4. marketing.tsx unifica a fila e a entrada por URL em Studio e MarketingEditor. AffiliateLinkManager, SocialNetworkSelector e Art atendem aos dois caminhos. backend/domain.py, service.py e operations.py tratam as três variações, confirmação, verificação de validade, cópia e divulgação em operações distintas.
5. settings.tsx e manage.tsx reúnem regras, integração por provedor, administração, relatórios e histórico. Contas e chaves ficam em campos diferentes. Alterações em preferências usam uma chave por usuário em system_settings. Não houve migration adicional, exclusão de tabelas ou recarga da demonstração existente.
6. Verificações em backend/test_flow.py e scripts/browser.py. Cinco testes de API aprovados, incluindo isolamento e permissões, bloqueios de validade, mudança de preço, reutilização de links, critérios de vendas, múltiplas regras e cópia sem publicação. TypeScript e Vite passaram. Edge em banco temporário percorreu os dois caminhos e verificou largura em 320, 375, 390, 768, 1024 e 1440 px. Histórico após reinício confirmado. Cópia capturada no teste sem alterar a área de transferência do computador. Sem disparo externo.

Cópia SQLite local em data/pre-refatoracao-*.bak verificada com integrity_check. Servidor reiniciado somente em 127.0.0.1:8080. Conferidas 32 ofertas, 6 publicações e 3 regras na demonstração e nenhuma dessas entradas no ambiente real. Para iniciar novamente, abra Iniciar.cmd. Instruções adicionais em README.md.

Pendências externas mantidas: APIs de marketplace, geração e validação oficial de links, agendamento e sincronização remota. O teste cobriu geração local, sem chamadas pagas à OpenAI, publicação em redes sociais, dispositivo físico, Docker ou PostgreSQL. As regras indicam compatibilidade no catálogo local, não autoria de uma coleta externa.

## Tarefa e busca manual • 16/12/2026

- Parametrizações → Tarefa no desktop e Mais → Tarefa no celular. Intervalo numérico por minuto, hora ou dia, início no horário de Brasília, pausa e indicação das execuções.
- frontend/src/task.tsx, main.tsx, settings.tsx, catalog.tsx e style.css. Ofertas → Buscar agora substitui Atualizar ofertas. Os campos de frequência antigos permaneceram nos dados de regras, mas a programação passa a ser única por ambiente.
- backend/scheduler.py executa a rotina durante o ciclo de vida do FastAPI em main.py. POST /api/task salva e GET /api/task consulta. service.py e operations.py compartilham a busca. Persistência em system_settings sem nova migration. Os registros de execução usam search_executions e synchronization_jobs.
- Seis testes de API aprovados, incluindo relógio controlado para intervalos, atrasos, persistência e pausa. TypeScript e Vite aprovados. Edge executou uma tarefa em base temporária, pausou a rotina, buscou manualmente e validou as seis larguras. Servidor local reiniciado. Nenhuma frequência foi ativada nos ambientes do usuário. Sem consulta remota aos marketplaces.


## Refatoração operacional V2 e integridade • 18/12/2026

A busca por palavra-chave e ID de categoria usa o conector Shopee para descoberta, atualização manual e tarefas. O serviço compartilhado aplica os critérios locais, contabiliza retornos e descartes, evita duplicação por loja e item, preserva o vínculo de afiliado e registra preços. A informação da vitrine e a contagem de vendas da API ficam separadas. A edição de campos retornados exige optar pela correção. Mudanças relevantes invalidam a divulgação corrente.

Ofertas, publicidade e confirmação de divulgação têm estados próprios. Histórico de Marketing saiu de Administração. A fila de criação prioriza pendentes. A prévia usa foto original, preço e link. Há aprovação, reprovação com motivo, reabertura e versões anteriores. A PWA identifica versões pelo HTML compilado e avisa quando o novo worker assume o controle.

### Evidências locais

- 12 testes do backend aprovados. Incluem paginação, duas regras, limitação de chamadas, filtros de vendas, reconsulta, histórico e rejeição, além dos fluxos anteriores. A Shopee autenticada foi simulada.
- TypeScript, build Vite e build local da CLI Vercel passaram. O mapa de arquivos da função Python inclui backend/discovery.py. Permanecem avisos de dependências do lucide-react e do cliente de teste Starlette.
- PostgreSQL temporário com TLS passou em migração de teste, importação, recriptografia, persistência, deduplicação após consulta manual e cron autenticado. A troca de conexão preservou o cadastro. Não houve migration nova ou acesso ao Neon de produção.
- Edge com Playwright passou nas larguras 320, 375, 390, 768, 1024 e 1440 px, na substituição local do service worker, no formulário, na geração, aprovação, cópia, compartilhamento de arquivo com legenda simulado, confirmação explícita e reinício. Os testes substituem a área de transferência e a Web Share API. Nenhum envio externo ocorreu.
- O anúncio público confirmou os preços e o desconto indicados pelo usuário. O período das vendas, o acumulado, o esquema da conta, o retorno oficial autenticado e a atribuição de comissão continuam pendentes. Consulte INTEGRACAO_SHOPEE.md para o procedimento de comparação sanitizada.

### Publicação pendente

Revisar arquivos, publicar frontend e backend juntos apenas quando autorizado, conferir o plano, testar o acionador em ambiente controlado e validar a PWA e o compartilhamento em aparelho real. Não houve push ou deploy. A V2 preserva o esquema atual e utiliza os campos JSON das tabelas existentes.
