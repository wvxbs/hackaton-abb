# Interface de chat para diagnóstico industrial

Este repositório configura o [LibreChat v0.8.9](https://github.com/LibreChat-AI/LibreChat/releases/tag/v0.8.9) como interface do produto. O código da interface permanece no projeto original; aqui ficam somente as escolhas de implantação e apresentação, para que sejam fáceis de revisar. A licença MIT e seu aviso estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

O fluxo de ingestão, recuperação e geração está descrito em [`docs/data-flow.md`](docs/data-flow.md).

## Iniciar localmente

1. Copie `.env.example` para `.env`.
   No servidor, mantenha `APP_DATA_DIR=/srv/appdata/hackaton-abb`. Em outra máquina, defina um caminho absoluto gravável para o diretório persistente.
2. Gere os cinco segredos antes de iniciar:
   - `CREDS_KEY`: `openssl rand -hex 32`
   - `CREDS_IV`: `openssl rand -hex 16`
   - `JWT_SECRET`: `openssl rand -hex 32`
   - `JWT_REFRESH_SECRET`: `openssl rand -hex 32`
   - `FINGERPRINT_BRIDGE_TOKEN`: `openssl rand -hex 32`
3. Crie `APP_DATA_DIR/fingerprint` e copie para lá os arquivos XLSX e DOCX dos clientes. Para Resnick, os nomes esperados são `Cliente Resnick - todos os KPIs.xlsx` e `Cliente Resnick_Performance_Detailed_AllResults_English.docx`.
4. Execute `docker compose up -d --build`.
5. Abra <http://localhost:3080> e crie a primeira conta.
6. No LibreChat, informe sua chave da Gemini API ao selecionar o provedor Google. O acesso ao Gemini CLI não é usado como credencial da aplicação.
7. Abra um novo chat com **Diagnóstico Fingerprint**. A especificação do modelo seleciona o Gemini Flash-Lite, habilita o MCP e os Artifacts por padrão.

Para verificar a integração, pergunte: **"Liste os clientes disponíveis e mostre os KPIs de Performance com resultado Error para Resnick, citando arquivo, aba e linha de origem."** A resposta deve indicar 9 KPIs de Performance com Error para Resnick; a contagem de dispositivos é uma métrica separada.

Para gerar o primeiro resumo, peça: **"Use a ferramenta get_executive_report para Resnick e mostre o relatório retornado sem alterar os números nem as recomendações."**

Para analisar arquivos novos, anexe diretamente na mesma mensagem **um XLSX Fingerprint** e, para os cenários executivo e comercial, também o **DOCX de Performance** correspondente. Os nomes são livres; o conteúdo precisa seguir o layout Fingerprint. Peça **"Analise a planilha anexada e mostre os totais e as fontes."** Para comparar, indique a referência instalada, por exemplo **"Compare este anexo com Resnick."** A ferramenta lê somente os anexos da última mensagem com arquivos naquela conversa e associa os arquivos à conta autenticada. Um novo anexo não substitui o catálogo instalado.

Peça **"Monte um dashboard dos resultados de Resnick"** para gerar um Artifact visual a partir de `get_dashboard_data`. Peça **"Gere o relatório executivo HTML de Resnick"** para usar `get_html_report`; o tema é controlado por [`config/report_theme.json`](config/report_theme.json). As cinco cores são `brand`, `accent`, `background`, `surface` e `text`, em hexadecimal. Com arquivos anexados, os modos MCP correspondentes são `dashboard`, `executive_html` e `commercial_html`.

Para identidade própria por cliente, crie `APP_DATA_DIR/branding/<cliente>/brand.json` a partir de [`config/brand.example.json`](config/brand.example.json) e coloque ali as imagens de referência declaradas no JSON. O MCP expõe somente referências visuais que existam como arquivos; o relatório HTML usa a paleta do cliente. Veja o formato e os limites em [`docs/data-flow.md`](docs/data-flow.md).

A configuração atual publica a porta 3080 em todas as interfaces. Contas, conversas, uploads, MongoDB, arquivos Fingerprint e relatórios exportados persistem em subdiretórios de `APP_DATA_DIR`; `docker compose up -d --build` preserva esses dados. Faça backup desse diretório para conservar o estado entre servidores. Antes de compartilhar a instância fora de uma rede confiável, configure HTTPS e controle de cadastro e acesso.

Para exportar o resumo de Resnick pelo contêiner que já executa o MCP, use `docker compose exec -T fingerprint poetry run python -m backend.report Resnick`. Para gerar o PDF de uma página, use `docker compose exec -T fingerprint poetry run python -m backend.onepage Resnick`. Para gerar HTML com o tema configurado, use `docker compose exec -T fingerprint poetry run python -m backend.html_report executive Resnick` ou troque `executive` por `commercial`. Os arquivos serão gravados em `APP_DATA_DIR/reports/`. Ao substituir arquivos Fingerprint, reinicie o serviço com `docker compose restart fingerprint` para atualizar o catálogo em memória.

## Testar e validar

Execute estes comandos na raiz do repositório, depois de copiar os arquivos para `APP_DATA_DIR/fingerprint`:

```sh
docker compose up -d --build
docker compose ps
docker compose run --rm -T -v "$PWD/tests:/app/tests:ro" fingerprint poetry run python -m unittest discover -s tests
docker compose exec -T fingerprint poetry run python -m backend.report Resnick
docker compose exec -T fingerprint poetry run python -m backend.onepage Resnick
docker compose exec -T fingerprint poetry run python -m backend.html_report executive Resnick
docker compose exec -T fingerprint test -s /data/reports/resnick-executive.md
```

O esperado é ver `chat`, `fingerprint` e `mongodb` ativos, quatorze testes com `OK` e os arquivos `APP_DATA_DIR/reports/resnick-executive.md` e `APP_DATA_DIR/reports/resnick-onepage.pdf`. O PDF é gerado de forma determinística e deve ter exatamente uma página. No relatório, Resnick deve ter 306 KPIs registrados e 9 resultados `Error` em Performance. Para validar o fluxo completo com Gemini, use a pergunta de exemplo acima; confira os números e as fontes contra o arquivo exportado.

## Três cenários do hackathon

| Entrega | Base instalada | Arquivos anexados | Configuração | Instruções do agente |
| --- | --- | --- | --- | --- |
| Ferramenta de análise técnica | `get_technical_analysis` | `analyze_attached_fingerprint(scenario="analysis")` | [`analysis.json`](config/scenarios/analysis.json) | [`analysis.md`](prompts/analysis.md) |
| Resumo executivo para o cliente | `get_executive_report` | `analyze_attached_fingerprint(scenario="executive")` | [`executive.json`](config/scenarios/executive.json) | [`executive.md`](prompts/executive.md) |
| Estratégia comercial interna | `get_commercial_strategy` | `analyze_attached_fingerprint(scenario="commercial")` | [`commercial.json`](config/scenarios/commercial.json) | [`commercial.md`](prompts/commercial.md) |

O backend lê as regras dos JSON. Para criar um agente salvo no LibreChat, use o Agent Builder e configure nome, modelo, temperatura, limite de saída, ferramenta MCP e frase inicial conforme o JSON; cole o Markdown correspondente nas instruções. Esses arquivos não criam agentes automaticamente na conta. Cada agente usa uma ferramenta principal que devolve dados já resumidos, para reduzir tokens e evitar que o modelo conte planilhas ou invente resultados. O modelo padrão é `gemini-3.5-flash-lite`, validado com chamadas MCP nesta instância; isso não é fine-tuning de pesos do modelo.

O usuário pode complementar a análise com novos Fingerprints XLSX/DOCX e com objetivos, restrições e observações escritos na conversa. A base mista reúne arquivos instalados e anexos da conversa; o MCP recupera dados estruturados de ambos, com arquivo, aba/linha ou parágrafo de origem. O contexto livre aparece separado dos achados verificados, e a comparação exige uma referência instalada indicada pelo usuário. O LibreChat armazena os originais em `APP_DATA_DIR/uploads`, e o MCP acessa esse diretório somente para leitura, mediante token interno e vínculo com usuário e conversa. Para esses formatos, o LibreChat guarda o original para a ferramenta em vez de enviar o arquivo inteiro ao Gemini.

No cenário comercial, a contagem de nós vem do resumo do DOCX de Performance e as oportunidades são **hipóteses internas** ligadas a KPIs `Error` ou `Warning` com recomendação explícita. Pesos configuráveis ordenam os desvios para revisão, sem afirmar risco ou custo medido. Pacotes de 10, 20 e 40 horas são exemplos; o vendedor escolhe as horas. A ferramenta calcula um valor de oferta e um cenário hipotético de custo de parada apenas quando o usuário fornece as entradas. Serviços, preços e impacto ainda precisam de validação; não há ROI comprovado na amostra.

## Atualizar após alterações no repositório

No servidor, dentro do clone configurado com `.env`, execute `bash scripts/update.sh`. O script faz `git pull --ff-only`, valida o Compose, reconstrói a imagem do servidor Fingerprint e recria os serviços alterados. Se o pull falhar por alterações locais, resolva-as antes de repetir; o script não descarta arquivos nem remove volumes.

## Dados e limite desta etapa

O LibreChat usa um servidor MCP próprio e somente leitura para consultar os arquivos de KPIs. Eles ficam em `APP_DATA_DIR/fingerprint`, são montados no contêiner `fingerprint` como somente leitura e não são copiados para o repositório ou para a imagem Docker. A origem de cada KPI inclui arquivo, aba e linha.

As ferramentas disponíveis incluem consultas pontuais e as três ferramentas dos cenários. `get_detailed_findings` e `get_executive_report` leem os relatórios detalhados de Performance (DOCX) e devolvem achados e recomendações com referência ao arquivo e ao parágrafo XML. O resumo executivo combina os indicadores das planilhas com até cinco ações de Performance. A ordem de triagem e o limite de ações estão em [`config/scenarios/executive.json`](config/scenarios/executive.json); a regra é Error antes de Warning e, dentro de cada status, a ordem do relatório original. Essa ordem exige validação técnica antes de virar prioridade operacional.

O PDF de uma página é exportado pelo comando do contêiner, ainda não aparece como anexo gerado no chat. A aplicação não usa índice vetorial, não interpreta outras seções dos DOCX e não estima potencial comercial ou business case. Esses resultados exigem dados e regras adicionais. Ao usar Gemini, o conteúdo retornado pelas ferramentas pode ser enviado ao provedor do modelo. A instância atual não separa clientes por usuário: qualquer conta que acesse o MCP pode consultar os três conjuntos de dados.

Anexar uma nova planilha no chat não a adiciona ao catálogo instalado: a base de referência é carregada do volume `APP_DATA_DIR/fingerprint` ao iniciar o serviço. A ferramenta de anexos analisa os arquivos da conversa sem alterar essa referência. Os nomes são livres, mas outros formatos e layouts não são importados. A recuperação atual usa o escopo da conversa e leitura estruturada, sem índice vetorial; isso mantém contagens auditáveis na amostra. Busca semântica em textos livres extensos fica para uma próxima etapa, se houver corpus que a justifique.

Para executar a ingestão fora do Docker, use o ambiente Poetry da raiz do repositório:

```sh
poetry install --no-root
poetry run python -m backend.ingest "/caminho/Cliente Resnick - todos os KPIs.xlsx" > /tmp/resnick-kpis.json
poetry run python -m unittest discover -s tests
```

O importador lê a aba `Table of content`, preserva a origem de cada KPI e separa a contagem de KPIs da quantidade de dispositivos por resultado. KPIs sem status são marcados `NotReported`. O JSON é uma saída local de inspeção, não um índice RAG nem um relatório validado.

## Decisões

- **LibreChat em vez de Open WebUI:** a licença MIT permite adaptar e distribuir a interface comercialmente, desde que o aviso seja preservado. A licença atual do Open WebUI limita alterações de marca em certos cenários.
- **Imagem versionada:** `v0.8.9`, sem `latest`.
- **Stack mínima:** LibreChat, MongoDB e servidor MCP de consulta estruturada. A busca vetorial e os serviços de RAG do LibreChat ficam fora desta etapa porque os KPIs são tabulares e os achados detalhados já vêm estruturados no relatório.
