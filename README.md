Integrantes do Grupo:
Gabriel Ferreira, Guilherme Castro, Diogo Fassina, Pedro Henrique Saraiva Arruda

# Interface de chat para diagnóstico industrial

Este repositório configura o [LibreChat v0.8.9](https://github.com/LibreChat-AI/LibreChat/releases/tag/v0.8.9) como interface do produto. O código da interface permanece no projeto original; aqui ficam somente as escolhas de implantação e apresentação, para que sejam fáceis de revisar. A licença MIT e seu aviso estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

O fluxo de ingestão, recuperação e geração está descrito em [`docs/data-flow.md`](docs/data-flow.md).

## Iniciar localmente

1. Execute `bash scripts/update.sh --init`. Ele cria o `.env` a partir de `.env.example` se necessário e gera os cinco segredos vazios. Nas execuções seguintes, preserva os valores existentes.
   No servidor, mantenha `APP_DATA_DIR=/srv/appdata/hackaton-abb`. Em outra máquina, defina um caminho absoluto gravável para o diretório persistente. `PORT` é a porta publicada no host; dentro do Compose, LibreChat continua em `chat:3080`, Fingerprint em `fingerprint:8000` e MongoDB em `mongodb:27017`. No homelab, por exemplo, use `PORT=10000` e `PUBLIC_BASE_URL=http://NOME-TAILSCALE:10000` (ou a URL HTTPS do proxy). A URL pública deve ser alcançável pelos navegadores dos usuários; ela não é usada para a comunicação entre contêineres.
2. Ajuste no `.env` a `GOOGLE_KEY` (chave Gemini compartilhada), `APP_DATA_DIR` e, se necessário, `PORT` e `PUBLIC_BASE_URL`. Não envie o `.env` ao grupo; cada membro terá segredos próprios.
3. Crie `APP_DATA_DIR/fingerprint` e copie para lá os arquivos XLSX e DOCX dos clientes. Para Resnick, os nomes esperados são `Cliente Resnick - todos os KPIs.xlsx` e `Cliente Resnick_Performance_Detailed_AllResults_English.docx`.
4. Execute `bash scripts/update.sh` novamente após copiar os arquivos.
5. Abra <http://localhost:3080> e crie a primeira conta.
6. Abra um novo chat com **Diagnóstico Fingerprint · chave da equipe** para usar `GOOGLE_KEY` do servidor. Quem preferir pagar a própria cota seleciona **Diagnóstico Fingerprint · minha chave** e cadastra a chave em **Configurações → Controles de dados → Chaves de API**. Os dois modos usam o mesmo Gemini Flash-Lite, MCP e Artifacts. O acesso ao Gemini CLI não é usado como credencial da aplicação.
7. O modo da equipe é o padrão. A escolha da chave própria é explícita no seletor; o LibreChat não troca automaticamente a chave por usuário dentro do mesmo endpoint.

Para verificar a integração, pergunte: **"Liste os clientes disponíveis e mostre os KPIs de Performance com resultado Error para Resnick, citando arquivo, aba e linha de origem."** A resposta deve indicar 9 KPIs de Performance com Error para Resnick; a contagem de dispositivos é uma métrica separada.

Para gerar o primeiro resumo, peça **"Relatório executivo de Resnick"**. O formato padrão é Artifact HTML.

Para analisar arquivos novos, anexe diretamente na mesma mensagem **um XLSX Fingerprint** e, para os cenários executivo e comercial, também o **DOCX de Performance** correspondente. Os nomes são livres; o conteúdo precisa seguir o layout Fingerprint. Peça **"Analise a planilha anexada e mostre os totais e as fontes."** Para comparar, indique a referência instalada, por exemplo **"Compare este anexo com Resnick."** A ferramenta lê somente os anexos da última mensagem com arquivos naquela conversa e associa os arquivos à conta autenticada. Um novo anexo não substitui o catálogo instalado.

Peça **"Mostre a situação de 800xA em Resnick como dashboard"** para gerar um Artifact HTML com `get_dashboard_html`; o painel permite buscar KPIs, filtrar Error/Warning, abrir a fonte e imprimir. Para um anexo, peça o mesmo usando `scenario="dashboard_html"`. O termo de tecnologia é buscado nos nomes e categorias dos KPIs; não é uma taxonomia de tecnologias. Peça **"Gere o relatório executivo HTML de Resnick"** para usar `get_html_report`. O tema base ABB está em [`config/report_theme.json`](config/report_theme.json), e os cinco campos de cor são `brand`, `accent`, `background`, `surface` e `text`.

O produto traz quatro temas em [`config/brands`](config/brands): ABB como base e Halliday, Laplace e Resnick como identidades **fictícias de demonstração**. Para trocar uma identidade sem reconstruir a imagem, crie `APP_DATA_DIR/branding/<cliente>/brand.json` a partir de [`config/brand.example.json`](config/brand.example.json); esse arquivo tem precedência. As imagens de referência declaradas devem existir nessa pasta. O catálogo auditável de blocos está em [`config/visual_objects.json`](config/visual_objects.json) e é exposto por `get_visual_objects`. Veja o fluxo em [`docs/data-flow.md`](docs/data-flow.md).

Na tela inicial do LibreChat, quatro sugestões clicáveis mostram consultas, dashboard, diagnóstico e pauta comercial. Se o usuário perguntar "o que posso fazer?", o assistente consulta `get_guided_actions` e oferece ações em linguagem comum. As respostas e explicações devem ser em português claro; nomes técnicos originais e fontes são preservados para auditoria. Os templates HTML têm rótulos em português. Os achados e recomendações de origem ainda estão em inglês no HTML determinístico; ao montar o Artifact, o modelo recebe instrução para traduzi-los e manter o original em um detalhe expansível.

A configuração publica a porta definida em `PORT` em todas as interfaces. Contas, conversas, uploads, MongoDB, arquivos Fingerprint e relatórios exportados persistem em subdiretórios de `APP_DATA_DIR`; `docker compose up -d --build` preserva esses dados. Faça backup desse diretório para conservar o estado entre servidores. Antes de compartilhar a instância fora de uma rede confiável, configure HTTPS e controle de cadastro e acesso.
O Compose aguarda MongoDB e Fingerprint ficarem prontos antes de iniciar o chat. Depois de mudar `PORT` ou `PUBLIC_BASE_URL`, execute `docker compose up -d --force-recreate chat` para aplicar a URL pública. `librechat.yaml` mantém o MCP em `http://fingerprint:8000/mcp`, independente da porta publicada no host.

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

O esperado é ver `chat`, `fingerprint` e `mongodb` ativos, os testes com `OK` e os arquivos `APP_DATA_DIR/reports/resnick-executive.md` e `APP_DATA_DIR/reports/resnick-onepage.pdf`. O PDF é gerado de forma determinística e deve ter exatamente uma página. No relatório, Resnick deve ter 306 KPIs registrados e 9 resultados `Error` em Performance. Para validar o fluxo completo com Gemini, use a pergunta de exemplo acima; confira os números e as fontes contra o arquivo exportado.

## Três cenários do hackathon

A estimativa comercial usa `config/scenarios/pricing_reference.json`. O arquivo registra a amostra observada, os fatores por família de desvio, a fórmula e as premissas de demonstração. A ferramenta `get_pricing_reference` expõe essa fonte no chat. A pauta abre com uma oferta indicativa preenchida a partir da estimativa e da tarifa de referência. O vendedor pode ajustar o pacote e a tarifa no HTML.

Os cartões da tela inicial abrem os três fluxos para Resnick e também permitem escolher outro cliente ou analisar um anexo. Para preparar as entregas sem prompts nem uso da cota Gemini, rode no servidor:

```sh
for kind in dashboard executive commercial; do
  docker compose exec -T fingerprint poetry run python -m backend.html_report "$kind" Resnick
done
docker compose exec -T fingerprint poetry run python -m backend.onepage Resnick
```

Os arquivos aparecem em `APP_DATA_DIR/reports`. A pauta comercial demonstra o custo dos desvios priorizados. A preparação entra uma vez; cada desvio soma uma base por status, uma parcela por dispositivo e tempo de validação. O custo usa uma tarifa de referência. As premissas e os pesos ficam em `config/scenarios/commercial.json`; a oferta do vendedor continua separada. Altere a versão da política junto com os parâmetros para identificar qual regra gerou o relatório.

| Entrega | Base instalada | Arquivos anexados | Configuração | Instruções do agente |
| --- | --- | --- | --- | --- |
| Ferramenta de análise técnica | `get_technical_analysis` | `analyze_attached_fingerprint(scenario="analysis")` | [`analysis.json`](config/scenarios/analysis.json) | [`analysis.md`](prompts/analysis.md) |
| Resumo executivo para o cliente | `get_html_report(kind="executive")` | `analyze_attached_fingerprint(scenario="executive_html")` | [`executive.json`](config/scenarios/executive.json) | [`executive.md`](prompts/executive.md) |
| Estratégia comercial interna | `get_commercial_strategy` | `analyze_attached_fingerprint(scenario="commercial")` | [`commercial.json`](config/scenarios/commercial.json) | [`commercial.md`](prompts/commercial.md) |

O backend lê as regras dos JSON. Para criar um agente salvo no LibreChat, use o Agent Builder e configure nome, modelo, temperatura, limite de saída, ferramenta MCP e frase inicial conforme o JSON; cole o Markdown correspondente nas instruções. Esses arquivos não criam agentes automaticamente na conta. Cada agente usa uma ferramenta principal que devolve dados já resumidos, para reduzir tokens e evitar que o modelo conte planilhas ou invente resultados. O modelo padrão é `gemini-3.5-flash-lite`, validado com chamadas MCP nesta instância; isso não é fine-tuning de pesos do modelo.

O usuário pode complementar a análise com novos Fingerprints XLSX/DOCX e com objetivos, restrições e observações escritos na conversa. A base mista reúne arquivos instalados e anexos da conversa; o MCP recupera dados estruturados de ambos, com arquivo, aba/linha ou parágrafo de origem. O contexto livre aparece separado dos achados verificados, e a comparação exige uma referência instalada indicada pelo usuário. O LibreChat armazena os originais em `APP_DATA_DIR/uploads`, e o MCP acessa esse diretório somente para leitura, mediante token interno e vínculo com usuário e conversa. Para esses formatos, o LibreChat guarda o original para a ferramenta em vez de enviar o arquivo inteiro ao Gemini.

No cenário comercial, a contagem de nós vem do resumo do DOCX de Performance e as oportunidades são **hipóteses internas** ligadas a KPIs `Error` ou `Warning` com recomendação explícita. Pesos configuráveis ordenam os desvios para revisão, sem afirmar risco ou custo medido. Pacotes de 10, 20 e 40 horas são exemplos; o vendedor escolhe as horas. A ferramenta calcula um valor de oferta e um cenário hipotético de custo de parada apenas quando o usuário fornece as entradas. Serviços, preços e impacto ainda precisam de validação; não há ROI comprovado na amostra.

## Atualizar após alterações no repositório

No servidor, execute `bash scripts/update.sh`. O script faz `git pull --ff-only`, cria `.env` se necessário, preenche somente os segredos ausentes ou vazios, valida o Compose, reconstrói a imagem do servidor Fingerprint e recria os serviços alterados. Ele nunca gira um segredo já preenchido. Se o pull falhar por alterações locais, resolva-as antes de repetir; o script não descarta arquivos nem remove volumes.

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
