# Achadinho da Bi na Vercel

## Atualização V2 • 18/12/2026

Para o projeto existente na Vercel, mantenha o preset, diretórios, comandos e variáveis atuais. **Esta versão não requer migration, provisionamento, importação ou troca de HUB_KEY.** A revisão 002 existente basta. As instruções de inicialização abaixo atendem instalações novas. O diagnóstico inicial de 16/12 é histórico.

1. Revise o diff e inclua os arquivos novos backend/discovery.py, frontend/src/history.tsx e frontend/release.mjs na publicação que autorizar. Mantenha o frontend e o backend no mesmo deploy. O comando de build do frontend já executa a etapa de versionamento da PWA.
2. Confira DATABASE_URL, HUB_KEY, HUB_HOSTS e CRON_SECRET no ambiente de destino sem exportá-los. Em Preview, use uma base isolada e host autorizado. Valide /api/health, login, regras, aprovação, histórico, compartilhamento e atualização da PWA antes de promover a versão.
3. No ambiente real, execute o teste de conexão da Shopee. Valide primeiro uma regra pequena. Confira os retornos e os registros de preço. Só depois habilite Tarefa. Configure a chamada autenticada de /api/cron conforme a seção de agendamento. A presença do segredo não garante chamadas recorrentes.
4. Confira o plano no painel. O projeto define maxDuration de 60 segundos. A busca limita páginas e interrompe novas consultas após 32 segundos e novas gravações de produtos após 44 segundos. São limites preventivos locais sujeitos à latência da rede e do banco. Confira o resumo de lotes interrompidos. O agendamento tenta retomar a regra que ficou sem consulta. Veja os [limites de cron](https://vercel.com/docs/cron-jobs/usage-and-pricing) e de [Functions](https://vercel.com/docs/functions/limitations). Não foi possível inspecionar o plano contratado.
5. Com uma aba da versão anterior aberta, volte ao aplicativo e confira a atualização. Versões V2 avisam quando o novo worker assume o controle. Na primeira transição de um cliente antigo, recarregue a aba manualmente se necessário. A navegação usa rede e respostas privadas ficam fora do cache. Se ocorrer regressão, reverta o deployment e mantenha os dados e a chave.

### Guia original para instalação


Guia de implantação e validação de 16/12/2026. As mudanças estão no diretório local do projeto. Não houve push, publicação, criação de conta, alteração de domínio ou transferência de dados ao Neon.

**Diagnóstico.** Na consulta pública, tanto [a raiz](https://achadinho-da-bi.vercel.app/) quanto [a API](https://achadinho-da-bi.vercel.app/api/health) responderam HTTP 404 com `X-Vercel-Error: NOT_FOUND`. O projeto local não tinha configuração de deploy nem entrada de função em api/. Esse resultado não identifica sozinho qual configuração falhou na conta. Verifique também se o domínio está vinculado ao deployment de produção correto.

## 1. Configuração exata

Use o projeto existente e o repositório [Neresbru/Achadinho-da-Bi](https://github.com/Neresbru/Achadinho-da-Bi). A raiz Git é a pasta que contém vercel.json, api, backend, frontend e Iniciar.cmd. Não aponte para frontend ou backend.

| Campo no painel | Valor |
|---|---|
| Framework Preset | **Other** (framework null em vercel.json) |
| Root Directory | **./** (raiz do repositório, deixe o campo sem subpasta) |
| Install Command | `npm ci --prefix frontend` |
| Build Command | `npm --prefix frontend run build` |
| Output Directory | `frontend/dist` |
| Node.js Version | **24.x**, também em package.json na raiz |
| Python | **3.14**, definido em .python-version |
| Runtime | Vercel Functions, uma função ASGI em api/handler.py, 60 s |
| Domínio de produção | `achadinho-da-bi.vercel.app` |

O vercel.json já fornece os comandos. Remova overrides conflitantes no painel. Não use o preset FastAPI para a raiz inteira, o preset Vite com a raiz em frontend nem Vercel Services. O compilador Python instala o requirements.txt da raiz. requirements-dev.txt acrescenta os testes e o Playwright somente na estação de desenvolvimento.

O Vite publica index.html, assets e arquivos da PWA. O roteamento procura arquivos estáticos, encaminha /api/*, /media/*, /docs, /redoc e /openapi.json a api/handler.py e usa index.html para as demais rotas da interface. O frontend usa URLs relativas e cookies de mesma origem. Não defina uma URL de API no navegador. A cópia local continua servida pelo FastAPI em http://127.0.0.1:8080.

## 2. Banco Neon e variáveis

Crie um projeto PostgreSQL no Neon, pelo Marketplace da Vercel ou pelo painel Neon. Escolha uma região próxima à função. Separe os ambientes de produção e preview em bancos ou branches distintos. Selecione o banco e o usuário corretos no diálogo Connect.

Em **Settings → Environment Variables**, configure Production antes do deployment. Use valores sensíveis para chaves e URLs com senha. Não coloque segredos em arquivos versionados, nomes VITE_*, código React, logs ou capturas de tela.

| Variável | Obrigatoriedade e valor |
|---|---|
| DATABASE_URL | Obrigatória. URI PostgreSQL do Neon com pooling, host contendo -pooler e sslmode=require. Mantenha os parâmetros fornecidos pelo Neon, inclusive channel_binding se presente. Exemplo ilustrativo: `postgresql://USUARIO:SENHA@HOST-pooler.REGIAO.aws.neon.tech/BANCO?sslmode=require`. |
| HUB_KEY | Obrigatória. Chave Fernet exclusiva, 32 bytes aleatórios em Base64 URL-safe, incluindo o sinal de igual final. Guarde uma cópia em cofre. |
| HUB_HOSTS | Obrigatória. `achadinho-da-bi.vercel.app`. Use vírgulas para outros hosts exatos, sem https://, barras, caminhos ou curingas. |
| CRON_SECRET | Obrigatória para usar Tarefa na nuvem. Segredo aleatório de pelo menos 32 caracteres. Sem ele o endpoint de agendamento responde 401. |

Para preview, configure o host específico e segredos separados no ambiente Preview. A aplicação não autoriza todos os subdomínios vercel.app. Se usar outro domínio, inclua-o na lista. Alterações nas variáveis exigem novo deployment.

A função converte URIs postgres:// e postgresql:// para o driver psycopg 3 e utiliza NullPool e prepare_threshold=None. No servidor não há fallback para SQLite, geração de chave em disco ou pasta de dados gravável. HUB_DATA, POSTGRES_PASSWORD, REDIS_URL, HUB_SOURCE_KEY e HUB_INITIAL_PASSWORD não são variáveis necessárias no painel Vercel. Não defina VERCEL ou HUB_SERVERLESS no computador usado pelo Iniciar.cmd.

## 3. Criar as chaves

No PowerShell, abra a raiz do repositório. Se a instalação local já existe, use o ambiente virtual existente.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode('ascii'))"
.\.venv\Scripts\python -c "import secrets; print(secrets.token_urlsafe(48))"
```

O primeiro comando de geração produz HUB_KEY. O segundo produz CRON_SECRET. Execute em console privado, sem gravar a saída em arquivo. Guarde cada valor no campo correspondente e no cofre. Use a mesma HUB_KEY da produção durante a importação. Não gere outra chave em cada deploy. Uma chave diferente impede ler credenciais anteriores sem recriptografia.

## 4. Inicialização segura do PostgreSQL

Faça a inicialização pelo **computador de confiança**, antes de promover a aplicação. Não existe rota pública de criação do primeiro administrador nem necessidade de terminal na Vercel. O provisionador recusa SQLite, conexão sem TLS e banco que já possui usuários.

Use uma janela nova do PowerShell. Para a migração local, use a **URL direta** do mesmo banco Neon, sem -pooler, com sslmode=require e permissão de criar tabelas. Na Vercel permanece a URL com pooling. Para reduzir exposição no histórico do terminal, preencha valores em prompts ocultos.

```powershell
function Read-HubSecret([string]$Label) {
    $secure = Read-Host $Label -AsSecureString
    return [System.Net.NetworkCredential]::new('', $secure).Password
}
$env:DATABASE_URL = Read-HubSecret 'URI direta do Neon'
$env:HUB_KEY = Read-HubSecret 'Mesma HUB_KEY configurada na Vercel'
```

Escolha **somente uma** opção de primeiro acesso. Para preservar os dados atuais, escolha A. O comando aplica o Alembic até a revisão 002, prepara as permissões e pede a nova senha duas vezes no computador. Use uma senha exclusiva de pelo menos 16 caracteres. Não publique a senha local de teste.

### A. Importar o sistema atual, inclusive demonstração

Pare o servidor local para uma cópia consistente. Faça um backup protegido de data, incluindo hub.db, as imagens e master.key quando existir. Aponte --import-local para a pasta do backup ou para data com o sistema parado. O parâmetro --admin identifica um administrador ativo que já existe na origem.

```powershell
.\.venv\Scripts\python -m backend.provision --admin admin --import-local .\data
```

O SQLite é aberto para leitura. A cópia mantém IDs, produtos, regras, campanhas, links, aprovações, configurações, ambientes, usuários, papéis, histórico e imagens referenciadas. A senha do administrador escolhido é substituída somente no destino. As outras contas mantêm seus hashes. Revise e desative contas de teste antes da publicação. Sessões, contadores de login e uploads incompletos não são transferidos. A importação não sincroniza alterações posteriores do computador.

Credenciais antigas são decifradas com a chave de origem e recriptografadas com a HUB_KEY do Neon. Quando a instalação antiga usava chave de ambiente, informe-a apenas no processo local via `$env:HUB_SOURCE_KEY = Read-HubSecret 'Chave de origem'`. A falta de chave ou imagem necessária interrompe a transação. Não envie data ao GitHub, à Vercel nem ao chat.

### B. Criar banco novo sem os dados locais

```powershell
.\.venv\Scripts\python -m backend.provision --admin bi
```

Em automação de CI confiável, é possível fornecer HUB_INITIAL_PASSWORD ao processo de provisionamento como segredo temporário, em vez dos prompts. Não persista essa variável na Vercel. Não inicialize o administrador no build.

### Atualizações e encerramento

Para atualizações futuras de um banco já inicializado, faça backup no Neon e execute apenas as migrations com a URL direta no PowerShell. Não repita a importação.

```powershell
.\.venv\Scripts\python -m backend.db
```

Depois dos comandos, feche a janela do PowerShell ou limpe as variáveis antes de voltar ao uso local.

```powershell
Remove-Item Env:DATABASE_URL, Env:HUB_KEY, Env:HUB_SOURCE_KEY, Env:HUB_INITIAL_PASSWORD -ErrorAction SilentlyContinue
```

## 5. Publicação e verificação do domínio

1. Revise localmente os arquivos, inclusive os novos e ocultos. Em especial, confira .python-version, .vercelignore, vercel.json, package.json, requirements.txt, api/handler.py, backend/runtime.py e backend/migrations/versions/cloud_storage.py. O arquivo .gitignore exclui dados e segredos.
2. Após sua decisão de publicar, envie as alterações revisadas para a branch configurada em Settings → Git → Production Branch. Nenhum push foi feito por este trabalho. Um redeploy de commit antigo não inclui os novos arquivos.
3. Confira o commit no deployment, o resultado Ready e a função api/handler. Em Settings → Domains confirme que achadinho-da-bi.vercel.app aponta para a implantação de produção desse projeto. Verifique Deployment Protection antes de disponibilizar a URL.
4. Teste a tabela abaixo e confira o login. Ao importar os dados atuais, valide também os totais de demonstração e a leitura de imagens. Se houver falha, mantenha o ambiente local e o backup, verifique os logs de build e da função sem compartilhar segredos. Para reverter, restaure o deployment anterior e use um backup ou branch compatível do Neon se necessário.

## 6. Tarefas no ambiente serverless

No Windows o processo mantém o verificador de cinco segundos. Uma Function não deve manter um processo contínuo. Em produção, o endpoint **GET /api/cron** valida `Authorization: Bearer <CRON_SECRET>`, consulta os horários armazenados e usa bloqueio de linha no PostgreSQL. Verifica separadamente real e demo, executa apenas tarefas vencidas e preserva o intervalo após interrupções. A busca manual independe desse gatilho.

**É necessário configurar um acionador.** O vercel.json entregue não impõe um cron por minuto a projetos Hobby, que rejeitam essa frequência. Escolha uma das opções.

- Para manter todas as frequências, use um agendador HTTPS externo confiável que chame a URL de produção a cada minuto com o cabeçalho de autorização guardado como segredo. Não coloque o segredo na URL.
- Em plano Vercel que aceite agendamento por minuto, adicione a propriedade abaixo no nível superior de vercel.json, com a vírgula de separação adequada, e publique novamente. Vercel Cron envia o segredo configurado em CRON_SECRET. Não habilite dois acionadores ao mesmo tempo.

```json
"crons": [{ "path": "/api/cron", "schedule": "* * * * *" }]
```

No Hobby, o cron nativo é diário e a execução pode variar dentro da hora. Ele não atende tarefas horárias ou por minuto. Horários informados no aplicativo usam America/Sao_Paulo. O servidor registra os instantes em epoch. Chamadas sem tarefa vencida também consomem recursos do provedor e do banco. Verifique custos antes de ativar. Redis, Celery e Vercel Services não são necessários.

## 7. Endpoints e diagnóstico

| URL ou método | Resultado esperado |
|---|---|
| [Página inicial](https://achadinho-da-bi.vercel.app/) | 200, HTML e tela de login |
| [Demonstração](https://achadinho-da-bi.vercel.app/?demo) | Mesma interface com dados de demonstração após login |
| [Saúde](https://achadinho-da-bi.vercel.app/api/health) | 200 com `{"status":"ok","database":"connected"}` se a configuração e o esquema 002 estiverem prontos |
| [OpenAPI](https://achadinho-da-bi.vercel.app/openapi.json) e [documentação](https://achadinho-da-bi.vercel.app/docs) | Contrato JSON e documentação FastAPI |
| GET /api/products e GET /api/task | 401 sem sessão, 200 após login |
| POST /api/login | JSON com name e password, cabeçalho X-Hub com valor 1, cookie Secure, HttpOnly e SameSite Strict em produção |
| POST /api/state | Sessão, X-Hub com valor 1 e corpo JSON com space igual a real ou demo |
| GET /media/{nome}.png | Mídia autenticada, obtida do PostgreSQL |
| GET /api/cron | 401 sem segredo. Com segredo executa as buscas vencidas e retorna a contagem |

- 404 com X-Vercel-Error NOT_FOUND na raiz indica que é necessário verificar projeto, domínio, branch, deploy e diretório de saída. Se apenas a API falhar, confirme a presença da função e dos rewrites.
- 403 na API indica host, origem ou cabeçalho incorreto. Confira HUB_HOSTS e o domínio efetivo.
- 503 em /api/health indica configuração, conexão ou esquema indisponível. Confira DATABASE_URL, TLS, HUB_KEY e migrations. O endpoint não retorna dados privados.
- A Vercel limita o corpo padrão a 4,5 MB. A interface divide envios JSON grandes em duas chamadas autenticadas de até 4.000.000 bytes em /api/parts/{op}, com uma parte pendente por usuário e validade de cinco minutos. A aplicação mantém seu limite total de 8.000.000 bytes. Partes expiradas são limpas no próximo upload ou no cron. Imagens e estado podem ser enviados por streaming. O banco armazena arquivos binários em media_files. Monitore espaço e tráfego do Neon.

## 8. Validações realizadas

| Teste local | Resultado |
|---|---|
| Node 24.19.0, Python 3.14.7, TypeScript e build Vite | Aprovados. Avisos de diretivas do Lucide não bloquearam a compilação. |
| Vercel CLI 65.11.0 em modo Node, build de produção local isolado | Aprovado em pasta limpa. Gerou static/index.html, assets, manifesto, service worker, rotas e functions/api/handler.func com runtime python3.14. Não foi enviado à Vercel. |
| Pacotes de produção | Resolução de wheels Linux x86_64 para Python 3.14 aprovada. |
| API SQLite e regras operacionais | Seis testes pytest aprovados. Aviso de descontinuação do TestClient com httpx. |
| Edge via Playwright | Fluxos manual e por aprovação, tarefa, edição, imagem, permissões de interface e persistência após reinício. Foram verificadas larguras de 320, 375, 390, 768, 1024 e 1440 pixels. |
| PostgreSQL 17.10 temporário em loopback com TLS | Migrações, health, cookie seguro, host e origem, isolamento de permissões, rotas reescritas, upload dividido, leitura de imagem após reconexão, proteção e deduplicação de cron aprovados. |
| Importação de SQLite fictício para PostgreSQL | Aprovada com senha substituída, imagem preservada, segredo recriptografado e recusa de segunda inicialização. |
| Falta de configuração serverless | Health respondeu 503 sem criar pasta, banco ou chave local. |
| Cópia do SQLite existente | Revisão 001 para 002 sem alterar as contagens de 1 usuário, 32 produtos, 6 publicações, 3 regras, 43 registros de links e 13 versões de texto. Integridade SQLite verificada. |

A CLI nativa 69.2 encontrou restrição de symlinks no Windows. A CLI 65.11.0 com VERCEL_CLI_USE_NATIVE_BINARY=0 e configuração de projeto local isolada concluiu o build. Não use os artefatos Windows como deploy pré-compilado Linux. Para produção, envie o código-fonte após revisão e permita que a Vercel compile. Testes comuns locais usam requirements-dev.txt, `npm test`, `npm run build`, `python -m pytest -q` e `python scripts/browser.py`. O teste `python -m scripts.check_cloud` exige PostgreSQL descartável vazio em 127.0.0.1 com TLS, HUB_TEST_DATABASE_URL, HUB_KEY, CRON_SECRET e HUB_DATA apontando para pasta temporária inexistente. Não o execute contra o Neon real.

## 9. Pendências

A conta Vercel, o banco Neon real, os segredos, a importação definitiva, o acionador agendado, o push e a promoção para produção continuam pendentes. A validação pública final depende desses passos. Nenhuma integração de marketplace ganhou acesso externo com esta adaptação. O frontend e os menus foram preservados.

Fontes oficiais consultadas: [FastAPI](https://vercel.com/docs/frameworks/backend/fastapi), [Vite](https://vercel.com/docs/frameworks/frontend/vite), [Python](https://vercel.com/docs/functions/runtimes/python), [Node.js](https://vercel.com/docs/functions/runtimes/node-js/node-js-versions), [Postgres e Neon](https://vercel.com/docs/postgres), [pooling Neon](https://neon.com/docs/connect/connection-pooling), [limites de Functions](https://vercel.com/docs/functions/limitations), [configuração de projeto](https://vercel.com/docs/project-configuration/vercel-json), [segurança do Cron](https://vercel.com/docs/cron-jobs/manage-cron-jobs) e [limites por plano](https://vercel.com/docs/cron-jobs/usage-and-pricing).
