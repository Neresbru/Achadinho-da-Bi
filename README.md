# Achadinho da Bi

Central web para cadastrar, selecionar e divulgar ofertas por decisão humana. Funciona sem chaves externas. Não existe cadastro público nem senha padrão.

Para publicar na Vercel com PostgreSQL Neon, siga [DEPLOY_VERCEL.md](DEPLOY_VERCEL.md). A execução local continua disponível.

## Começar no Windows

No computador de desenvolvimento, abra **Iniciar.cmd** nesta pasta. Na primeira execução, escolha o nome do administrador e uma senha de pelo menos 10 caracteres. A senha não aparece ao digitar. Confirme a senha e aguarde o navegador. Mantenha a janela aberta. Use Ctrl+C para parar.

- Aplicação em http://127.0.0.1:8080
- API interativa em http://127.0.0.1:8080/docs e contrato em /openapi.json
- Pré-requisitos para instalação nova: Python 3.14, Node.js 24 com npm, ambos no PATH, e internet para baixar pacotes. Git para versionamento. Edge para o teste de navegador.

### Instalação manual em PowerShell

Execute na raiz do projeto. O banco SQLite é criado em data/hub.db. O Alembic aplica as revisões pendentes. O comando admin é necessário apenas na instalação inicial.

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\.venv\Scripts\python -m backend.db
.\.venv\Scripts\python -m backend.db admin bi
.\.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8080
```

Depois de editar o front-end, repita a compilação. Alternativamente, execute `.\.venv\Scripts\python -m backend.start` após a compilação. Para redefinir uma senha, o responsável pelo computador executa `.\.venv\Scripts\python -m backend.db recuperar bi`, substituindo bi pelo usuário. Essa ação encerra as sessões dele. Não existe recuperação por e-mail. Restrinja o acesso à pasta e ao terminal.

### Uso diário após a simplificação

A Home exibe cinco atalhos por indicador, última sincronização e situação das integrações. No celular use Home, Ofertas, Criar Marketing, Novo Marketing e Mais. No computador, as parametrizações ficam na lateral. Tema permite claro, escuro ou automático, salvo por usuário neste navegador. Sair encerra a sessão.

1. **Ofertas** reúne cadastro, busca, importação, análise e favoritos. A fila inicial considera as regras ativas. Em Filtros e opções, marque a inclusão de itens fora das regras ou escolha Todas. Também é possível cadastrar sem link, baixar o modelo CSV, importar até 500 linhas, comparar e decidir em lote. O modelo usa UTF-8 e datas AAAA-MM-DDTHH:mm. O campo vendas é independente de avaliações.
2. **Aprovar** envia o produto à fila de Criar Marketing. **Acompanhar** reúne ofertas monitoradas e favoritos anteriores. **Reprovar** conserva o histórico. A aba Reprovadas permite recuperar uma oferta. Uma redução de preço acima do limite configurado, ou igual a ele, e o retorno da disponibilidade permitem reavaliação no registro de uma mudança. Use nome ou imagem para ver cadastro, score, links, preços e decisões.
3. **Criar Marketing** parte de uma oferta aprovada. Em **Novo Marketing** cole o link, consulte o produto e preencha o preço anterior apenas se estiver confirmado. Os campos opcionais ficam em Editar informações. A integração pode fornecer o link oficial. Confira links manuais antes de usar.
4. Selecione a rede, gere e escolha uma das três opções. A foto original é o padrão. Em Personalizar imagem, é possível criar, salvar e baixar uma arte. Para usar a arte salva, marque a opção correspondente. Estoque não informado exige ciência expressa. Indisponibilidade confirmada e validade expirada bloqueiam a aprovação.
5. Use **Aprovar e copiar publicidade** ou **Aprovar e compartilhar** no próprio editor. Nenhum rascunho prévio é necessário. Se o navegador bloquear o envio conjunto, copie o texto e baixe a foto. **Histórico de Marketing** registra versões, cópias e compartilhamentos. Só use Registrar divulgação após publicar de fato.
6. **Regras** permite combinar nome comercial de categoria e ID da Shopee. Com a integração autorizada, execute uma regra ou use **Ofertas → Buscar agora** para todas as ativas. O resultado distingue retornos, correspondências, novos, existentes, repetidos e descartes. Consulte os motivos em Gerenciar regra. Valores aproximados da vitrine ficam fora de comparações numéricas. Produtos legados seguem com vendas de cadastro sem reclassificação automática.
7. **Administração** agrupa Minha conta, Campanhas e, para administradores, Usuários, Logs, Configurações gerais, Relatórios e Comissões. Para trocar de ambiente, use Minha conta. A demonstração também abre em http://127.0.0.1:8080/?demo e bloqueia o compartilhamento externo. A limpeza da demonstração é opcional e afeta somente esse ambiente. As contas de usuário e configurações gerais são compartilhadas.
8. **Integrações** abre os campos de cada provedor sob demanda. Informe apenas um apelido público no campo da conta. Use exclusivamente o campo protegido para segredos de API. Os marketplaces ainda dependem de homologação. Nos lançamentos de comissões não reimporte o mesmo relatório.

No computador atual a conta local já existe. O inicializador só pede a criação de administrador em uma base vazia. Troque a senha local temporária em Administração → Minha conta → Segurança antes de qualquer acesso em rede.

### Agendar a busca de ofertas

No celular, abra **Mais → Tarefa**. No computador, entre em **Parametrizações → Tarefa**. Preencha Valor com um inteiro positivo, escolha Minuto, Hora ou Dia e informe a data e a hora inicial de Brasília. Marque Tarefa ativa e salve. Exemplo: 1 e Hora a partir de 08:30 executa às 08:30, 09:30, 10:30 e assim por diante. Para uma busca diária às 09:00 use 1 e Dia, com início às 09:00. Para pausar, desmarque Tarefa ativa e salve.

Existe uma programação compartilhada por ambiente, separada entre real e demonstração. A rotina requer regras ativas e usa o mesmo serviço de busca manual. Na nuvem, configure o acionador protegido do guia de implantação. Ela registra totais sem duplicar produtos, aprovar ou publicar. A tela mostra o último acionamento, a última busca bem-sucedida e a próxima execução. Use Testar regra antes de importar e consulte Histórico de buscas e Descartadas para conferir os resultados. O servidor local precisa estar em execução, mas o navegador pode ficar fechado. Ao voltar de uma interrupção, executa uma única busca atrasada e mantém o intervalo original. Se o usuário responsável for desativado, a tarefa é pausada na próxima execução. Mantenha apenas uma instância do servidor local.

## Arquitetura e configurações

- frontend/src contém React, TypeScript, Lucide, CSS responsivo e o editor Canvas. Vite gera arquivos estáticos. frontend/public contém o manifesto e o service worker, que não guarda respostas privadas.
- backend/main.py serve a interface e a API FastAPI na mesma origem. db.py contém SQLAlchemy Core, sessões, contas e chaves. migrations usa Alembic. service.py concentra transações e permissões. operations.py trata a avaliação de regras, consulta individual, acompanhamento, vínculo de links e preferências. domain.py valida produtos, imagens, URLs, score e templates. connectors.py contém contratos e adaptadores. discovery.py realiza busca, mesclagem e atualização. Parte dos atributos e históricos é persistida em JSON com referências relacionais. Preços usam Numeric e cálculos Decimal. Comissões são armazenadas em texto decimal nos lançamentos.
- Use um único processo de aplicação. O controle de concorrência e os limites de requisições são locais ao processo. A interface traz o catálogo local em memória para filtrar e paginar. Antes de escalar, migrar buscas, paginação e agregações para o servidor, rever o esquema, mover limites e locks para infraestrutura compartilhada e separar tarefas demoradas.
- Requisições POST exigem JSON, cabeçalho X-Hub com valor 1 e origem permitida. Use /api/login com name e password, mantenha o cookie HttpOnly, depois /api/state com space real ou demo. /api/products aceita GET paginado com offset, limit e q e POST para cadastro. /api/products/{id} consulta o produto. A interface também usa POST /api/{op} para comandos como save, decide, confirm, verify, generate, draft, asset, approve, share, publish e logout. A refatoração preserva as URLs / e /?demo e os comandos anteriores. Não havia URLs separadas para os itens do menu antigo. Os comandos lookup, manual, link, watch, refresh, execute, prepare, copied, preferences e editUser também usam /api/{op}. Exemplos em backend/test_flow.py. A revisão 003 acrescenta search_items para auditoria. Consulte DEPLOY_VERCEL.md antes da atualização. As regras, preferências, vendas e eventos usam as estruturas já existentes.
- Sem Docker, configure variáveis pelo PowerShell antes de executar. O arquivo .env é lido pelo Compose. HUB_DATA define a pasta de uploads e banco local. DATABASE_URL permite postgresql+psycopg://usuario:senha@servidor/banco em um banco já criado. HUB_HOSTS lista host:porta permitidos, sem espaços. HUB_KEY aceita chave Fernet. Sem ela, na primeira gravação de um segredo o sistema cria data/master.key. Guarde a chave fora do banco e do Git, com acesso restrito. A perda da chave exige recadastrar credenciais.
- Use Administração para os usuários, limite inicial de três, parâmetros e atividades. Sessões duram 12 horas. O operador não recebe chaves ou configurações administrativas. Senhas usam Argon2. Imagens locais são decodificadas e regravadas em PNG. URLs externas são carregadas pelo navegador, sem proxy de imagens no servidor.

### APIs

Consulte [INTEGRACAO_SHOPEE.md](INTEGRACAO_SHOPEE.md) para configurar a busca individual e por regra, entender os dados e homologar com a conta autorizada. Amazon e Magalu seguem manuais. Não há confirmação automática de comissão.

OpenAI é opcional. Em Integrações, informe um modelo disponível na conta e a chave da API, salve, teste e ative. O teste verifica acesso à [lista de modelos](https://developers.openai.com/api/reference/resources/models/methods/list). A geração envia a chamada inicial do modelo local ao [serviço de respostas](https://developers.openai.com/api/reference/resources/responses/methods/create) e pode gerar cobrança. Não inclua dados pessoais nas descrições. O link e a identificação de publicidade são anexados localmente. A revisão humana é obrigatória. Para continuar sem IA deixe a opção desmarcada.

### Docker e PostgreSQL

Com Docker Desktop e Compose, gere .env somente se ainda não existir. Use uma senha aleatória exclusiva. O banco do Compose é separado do SQLite local. A porta publicada está restrita ao próprio computador.

```powershell
if (!(Test-Path .env)) { python -c "from pathlib import Path; import secrets; Path('.env').write_text('POSTGRES_PASSWORD='+secrets.token_hex(32))" }
docker compose up --build -d
docker compose exec app python -m backend.db admin bi
docker compose logs app
docker compose stop
```

Para iniciar com fila opcional use `docker compose --profile fila up --build -d`. Redis e Celery incluem uma tarefa de teste de conector. Não há agendamentos externos ativos. O agendamento local funciona sem Redis ou Celery.

### Rede local e PWA

Para acesso de desenvolvimento, verifique o IPv4 privado com ipconfig. Exemplo para uma máquina que tenha o endereço 192.168.1.20, com o servidor padrão parado.

```powershell
$env:HUB_HOSTS='192.168.1.20:8080,127.0.0.1:8080,localhost:8080'
.\.venv\Scripts\python -m uvicorn backend.main:app --host 192.168.1.20 --port 8080
```

Permita TCP 8080 no Firewall do Windows apenas no perfil privado e na sub-rede local. Conecte o celular ao mesmo Wi-Fi e acesse o IP com a porta. Não encaminhe portas no roteador. HTTP em rede serve apenas para testes isolados com dados descartáveis. Para uso com credenciais reais, instalação da PWA, cópia e compartilhamento nativo no celular, use HTTPS confiável, configurando o host autorizado e o proxy reverso. Abra o menu do navegador e escolha instalar ou adicionar à tela inicial. A aplicação requer conexão com o servidor.

### Backup e restauração

Pare o servidor antes de copiar SQLite. Copie data para armazenamento protegido e guarde a chave em cofre separado. Exemplo de backup local com o servidor desligado.

```powershell
$destino = Join-Path $env:USERPROFILE ("BackupAchadinhoDaBi-" + (Get-Date -Format yyyyMMdd-HHmmss))
Copy-Item -LiteralPath .\data -Destination $destino -Recurse
```

Para restaurar, pare o serviço, renomeie a pasta data existente para preservá-la, copie o backup como data, recupere a chave correspondente e execute as migrations. Verifique as imagens e o histórico. No Compose pare app, execute `docker compose exec db pg_dump -U hub -Fc -f /tmp/hub.dump ofertas` e `docker compose cp db:/tmp/hub.dump ./hub.bak`. Copie também o volume arquivos e proteja a chave separadamente. Restaure com pg_restore em banco vazio de teste, recupere o volume e valide antes de substituir a instalação. Evite docker compose down -v.

### Testes e diagnóstico

```powershell
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
.\.venv\Scripts\python scripts/browser.py
```

Os testes usam bancos temporários. O teste visual usa Edge sem janela, porta 18082 e intercepta a cópia. Não envia mensagens. Porta 8080 ocupada indica que pode já existir uma instância. Erro 403 pode indicar host ou origem incorreta. Se o navegador não mostrar a versão atual, recompile o front-end e recarregue a página. Caso a arte falhe por restrição de origem, envie imagem autorizada de até 5 MB. Não use o ambiente de desenvolvimento como serviço público sem endurecimento, testes de recuperação e revisão independente de segurança.
