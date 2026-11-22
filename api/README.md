# NBViz API

API REST do NBViz para integrar, padronizar e analisar dados bibliográficos de **Scopus**, **Web of Science (WoS)** e **OpenAlex**. A aplicação usa Flask, PostgreSQL e Redis/RQ: o processamento de arquivos é executado em segundo plano para que a requisição não fique bloqueada.

## Recursos

- Cadastro e autenticação de usuários com JWT.
- Formatação de uma fonte bibliográfica ou integração de várias fontes em uma única análise.
- Normalização dos campos e remoção de duplicidades.
- Arquivo consolidado, arquivo com registros removidos e dados para diagrama de Venn.
- Geração de redes de coautoria e de palavras-chave, com download em formato Pajek (`.net`).
- Dados agregados para gráficos de autores, palavras-chave, fontes e anos.
- Limpeza automática de arquivos gerados após três horas.

## Requisitos

- Python 3.10 ou superior (a imagem Docker usa Python 3.11).
- PostgreSQL 15 ou compatível.
- Redis 7 ou compatível.
- `pip`.

## Configuração

Copie o arquivo `.env.example` para `.env` e preencha os valores adequados ao ambiente:

```bash
cp .env.example .env
```

No Windows (PowerShell):

```powershell
Copy-Item .env.example .env
```

## Banco de dados

Com o PostgreSQL em execução e o `.env` configurado, aplique as migrações:

```bash
flask --app main db upgrade
```

Para criar uma migração depois de alterar os modelos:

```bash
flask --app main db migrate -m "descricao da alteracao"
flask --app main db upgrade
```

Revise a migração gerada antes de aplicá-la, especialmente em renomeações e exclusões de colunas.

## Executando a aplicação

São necessários três processos: PostgreSQL, Redis, a API e o worker de processamento.

Inicie a API:

```bash
python main.py
```

Em outro terminal, inicie o worker RQ:

```bash
python worker.py
```

A API é exposta em `http://127.0.0.1:5009`. Para desenvolvimento com recarga automática, use:

```bash
flask --app main run --port 5009 --debug
```

### Docker

O `Dockerfile` cria a imagem da API; o `docker-compose.yml` sobe PostgreSQL, Redis e um worker. Antes de usar o Compose, configure o `.env` a partir do `.env.example` e execute:

```bash
docker compose up --build
```

O build usa a biblioteca local `nbviz_scientometric_tools` do repositório, garantindo que a API e o worker recebam a mesma versão. Após alterar o backend ou a biblioteca, recrie o worker com `docker compose up -d --build worker`.

O serviço HTTP `backend` está comentado no arquivo Compose. Para expor a API também pelo Compose, habilite esse serviço ou execute a imagem separadamente:

```bash
docker build -f Dockerfile -t nbviz-api ..
docker run --env-file .env -p 5009:5009 nbviz-api
```

## Autenticação

Crie uma conta e obtenha um token:

```bash
curl -X POST http://127.0.0.1:5009/users/create \
  -H "Content-Type: application/json" \
  -d '{"email":"usuario@exemplo.com","password":"uma-senha-segura"}'

curl -X POST http://127.0.0.1:5009/users/login \
  -H "Content-Type: application/json" \
  -d '{"email":"usuario@exemplo.com","password":"uma-senha-segura"}'
```

As rotas protegidas exigem o cabeçalho:

```http
Authorization: Bearer <access_token>
```

## Endpoints

| Método | Rota                      | Autenticação | Descrição                                                                                    |
| ------ | ------------------------- | ------------ | -------------------------------------------------------------------------------------------- |
| `GET`  | `/users`                  | Não          | Lista usuários e suas análises.                                                              |
| `POST` | `/users/create`           | Não          | Cria uma conta. Corpo JSON: `email`, `password`.                                             |
| `POST` | `/users/login`            | Não          | Retorna um token de acesso JWT. Corpo JSON: `email`, `password`.                             |
| `GET`  | `/users/me`               | JWT          | Retorna o usuário autenticado.                                                               |
| `POST` | `/unify_files`            | Não          | Junta vários arquivos da mesma base. Multipart: `files`, `databaseType` (`scopus` ou `wos`). |
| `POST` | `/standardize_authors`    | JWT          | Enfileira a padronização de autores com um tesauro.                                          |
| `POST` | `/process`                | JWT          | Cria uma análise assíncrona combinando fontes diferentes.                                    |
| `GET`  | `/analyses/<analysis_id>` | JWT          | Consulta o estado e os resultados de uma análise do usuário.                                 |
| `GET`  | `/download/<file_name>`   | Não          | Baixa um arquivo gerado que ainda não expirou.                                               |
| `POST` | `/graph`                  | Não          | Gera uma rede de coautoria ou palavras-chave.                                                |
| `POST` | `/chart_bar`              | Não          | Retorna contagens para gráficos de barras.                                                   |

### Padronizar autores

`POST /standardize_authors` recebe `multipart/form-data` com `file` (arquivo bibliográfico), `thesaurusFile` (tesauro UTF-8) e `databaseType` (`scopus` ou `wos`). A resposta é `202` com o identificador da análise e do trabalho na fila. Consulte `GET /analyses/<analysis_id>` ou a página Meu perfil para acompanhar o processamento e baixar o resultado (CSV para Scopus ou TXT tabulado para WoS). A comparação considera o nome completo, incluindo maiúsculas, minúsculas e pontuação.

O tesauro tem um cabeçalho e uma regra por linha, no formato:

```text
Nome a manter | Nomes substituídos
Bolfarini, N. L. | [Neves, B. L; Bolfarini, Leonardo]
```

```bash
curl -X POST http://127.0.0.1:5009/standardize_authors \
  -H 'Authorization: Bearer <access_token>' \
  -F 'file=@trabalhos.csv' \
  -F 'thesaurusFile=@tesauro.txt' \
  -F 'databaseType=scopus'
```

### Processar e integrar fontes

`POST /process` recebe `multipart/form-data`. Informe pelo menos uma fonte dentre `scopusFile`, `wosFile` e `searchTerm`. Uma fonte é formatada e desduplicada; duas ou mais também são combinadas.

| Campo          | Tipo    | Obrigatório | Descrição                                                              |
| -------------- | ------- | ----------- | ---------------------------------------------------------------------- |
| `scopusFile`   | arquivo | Condicional | Exportação Scopus em CSV.                                              |
| `wosFile`      | arquivo | Condicional | Exportação Web of Science.                                             |
| `searchTerm`   | texto   | Condicional | Consulta para recuperar trabalhos no OpenAlex.                         |
| `outputFormat` | texto   | Sim         | `scopus`, `openalex` ou `wos`. Define o formato do arquivo resultante. |
| `limit`        | inteiro | Não         | Limite de resultados ao consultar o OpenAlex.                          |
| `fullReferences` | texto | Não | `true` consulta os metadados das referências da OpenAlex. Faz chamadas adicionais, aumentando o tempo e o consumo da cota de API. Identificadores não encontrados são preservados. |

Exemplo:

```bash
curl -X POST http://127.0.0.1:5009/process \
  -H "Authorization: Bearer <access_token>" \
  -F "scopusFile=@scopus.csv" \
  -F "wosFile=@wos.txt" \
  -F "outputFormat=scopus"
```

Os arquivos gerados podem ser baixados no formato original ou em ZIP por `GET /download/<arquivo>?format=zip`. O ZIP é preparado durante o processamento; para arquivos mais antigos ou gerados por outras funções, é criado no primeiro download. A API aceita requisições parciais para permitir a retomada quando o navegador ou cliente oferecer suporte.

A resposta é `202 Accepted` e contém os identificadores da análise e do job. Consulte `GET /analyses/<analysis_id>` até que `status` seja `finished` ou `error`.

```json
{
  "id": "2f96e9d6-5c95-4b4f-b8ed-bcd63cf72d04",
  "job_id": "rq-job-id",
  "status": "pending"
}
```

Enquanto estiver pendente ou em processamento, `created_at` e `expires_at` são `null`. Ao concluir, ambos são definidos a partir daquele momento; os arquivos são removidos automaticamente após o período de retenção.

### Redes bibliométricas

`POST /graph` recebe `multipart/form-data`:

| Campo       | Valores                                  |
| ----------- | ---------------------------------------- |
| `graphFile` | Arquivo Scopus (`.csv`) ou WoS (`.txt`). |
| `graphType` | `coauthorship` ou `keywords`.            |

A resposta inclui `nodes`, `edges`, `download_url` e `file_name`. Para manter a visualização responsiva, redes muito grandes são simplificadas para no máximo 5.000 nós e 12.000 arestas na prévia; o arquivo `.net` baixável preserva a rede completa.

### Dados para gráfico de barras

Envie `chartBarFile` para `POST /chart_bar`. A resposta contém contagens de autores, palavras-chave, fontes e anos, usando os campos equivalentes da base enviada.

## Armazenamento e retenção

- Entradas temporárias: `storage/processing/`.
- Resultados: `storage/analyses/`.
- Os arquivos de saída expiram após três horas. O registro da análise permanece no banco com suas URLs, que podem então apontar para arquivos indisponíveis.
- Deixe `START_FILE_CLEANUP=true` em apenas um processo da implantação para evitar rotinas de limpeza duplicadas.

## Medição de desempenho

As mensagens `[TEMPO]` aparecem na saída da API ou do worker (no terminal local ou nos logs do contêiner). Cada linha indica operação, etapa, resultado e duração em segundos, medida com `perf_counter`. Mesclagem e tesauro incluem o identificador da análise para relacionar as etapas.

- A API registra o tempo de envio para a fila, a unificação de arquivos, a geração de redes e as estatísticas, com tempos das etapas relevantes.
- O worker registra leitura e tratamento por base, consulta à OpenAlex, fusão e desduplicação, gravação e tempo total da mesclagem. Também registra padronização e gravação do tesauro.
- O total do worker começa quando ele recebe a tarefa: não inclui a espera na fila. O tempo de envio à API e o tempo do worker são medições separadas. A consulta à OpenAlex inclui tempo de rede e resposta do serviço.
- As medições de redes e estatísticas são do backend: não incluem transferência completa ao navegador nem renderização no frontend. O tempo de unificação e gravação inclui a execução adiada do Polars.

Para comparar ambientes, utilize os mesmos arquivos, fontes e formatos, execute várias vezes e registre as configurações do computador e servidor. Evite incluir chaves, termos de busca ou dados pessoais nos registros dos resultados.

## Estrutura

```text
api/
├── main.py                 # Aplicação Flask e configuração de extensões
├── worker.py               # Worker RQ da fila "processing"
├── src/
│   ├── routes/             # Rotas HTTP
│   ├── tasks/              # Processamento assíncrono
│   ├── models/             # Modelos SQLAlchemy
│   ├── extensions/         # PostgreSQL e Redis/RQ
│   └── utils/              # Constantes e limpeza de arquivos
├── migrations/             # Migrações Alembic
├── Dockerfile
└── docker-compose.yml
```
