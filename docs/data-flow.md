# Fluxo de dados do produto Fingerprint

## Fontes e ingestão

| Fonte | Onde fica | Como entra | Escopo |
| --- | --- | --- | --- |
| Referência instalada XLSX/DOCX | `APP_DATA_DIR/fingerprint` | Operador copia arquivos e reinicia `fingerprint` | Todos os usuários da instância |
| Novo XLSX/DOCX | `APP_DATA_DIR/uploads` e metadados no MongoDB do LibreChat | Usuário anexa no campo da conversa | Usuário e conversa autenticados |
| Objetivos e restrições | Histórico de mensagens do LibreChat | Usuário escreve no chat | Conversa |
| Identidade visual | `APP_DATA_DIR/branding/<cliente>/brand.json` e imagens referenciadas | Operador salva paleta e arquivos de referência | Cliente na instância |

O MCP nunca altera a referência instalada. O XLSX é lido pela aba `Table of content`: cada KPI guarda categoria, status, contagem separada de dispositivos e linha de origem. O DOCX de Performance fornece achados, recomendações, cobertura e parágrafos XML de origem. O backend valida layout e vínculo do arquivo ao usuário antes de consultar qualquer dado. O nome do anexo é apenas um rótulo de fonte; qualquer nome com extensão XLSX ou DOCX é aceito se o conteúdo for compatível. Para associar XLSX e DOCX, ao menos um nome de KPI precisa aparecer em ambos.

## Recuperação e geração

1. O LibreChat seleciona `Diagnóstico Fingerprint` em cada chat novo. A especificação restringe o modelo ao Gemini Flash-Lite, inclui o MCP e habilita Artifacts.
2. Uma pergunta simples usa as ferramentas de consulta. Um pedido de dashboard usa `get_dashboard_data` ou `scenario=dashboard`; o MCP retorna dados compactos com fonte e o modelo monta a visualização.
3. Um pedido de dashboard HTML usa `get_dashboard_html` ou `scenario=dashboard_html`, com filtro opcional por termo de tecnologia. O backend monta os blocos aprovados em `config/visual_objects.json` e preserva a fonte de cada desvio. Um pedido de relatório HTML usa `get_html_report` ou `scenario=executive_html/commercial_html`. O modelo apresenta o HTML retornado como Artifact.
4. A comparação com a referência instalada só ocorre quando `reference_client` é informado. O contexto livre do usuário permanece rotulado separadamente.
5. Antes de criar um Artifact visual, o modelo consulta `get_visual_brief`. A ferramenta lista apenas imagens declaradas e existentes em arquivo. Quando precisa da aparência de uma referência, chama `get_visual_reference`, que retorna a imagem pelo MCP. O HTML usa a paleta do cliente quando ela existe.

## Identidade visual por cliente

Os temas incluídos em [`config/brands`](../config/brands) representam ABB e três identidades fictícias para demonstrar variações. Crie `APP_DATA_DIR/branding/resnick/brand.json` usando [`config/brand.example.json`](../config/brand.example.json) como ponto de partida para substituir o tema incluído. Para cada referência visual, salve a imagem no mesmo diretório (ou em subdiretório) e adicione um objeto `{"file":"layout.png","role":"layout","notes":"Descrição factual da composição"}` à lista `references`. São aceitos PNG, JPEG e WebP de até 5 MiB; o MCP rejeita caminhos fora da pasta, arquivos ausentes e mais de dez referências. As notas orientam o visual, mas não alteram regras nem números. Um cliente sem tema próprio usa a paleta ABB.

## Conversa comercial

O arquivo [`config/scenarios/commercial.json`](../config/scenarios/commercial.json) contém pesos explícitos para status, recomendação e faixas de dispositivos afetados. A soma ordena candidatos para revisão comercial e **não** é medida validada de risco, custo ou esforço. Pacotes de 10, 20 e 40 horas são exemplos configuráveis. O vendedor escolhe quantas horas apresentar ao cliente. Valor da oferta (`horas × tarifa`) e custo hipotético de parada (`horas de parada × custo/hora`) só aparecem quando o usuário fornece as entradas; essas contas não constituem economia nem business case comprovado.

Essa é uma forma de recuperação aumentada por ferramentas: a recuperação é estruturada, com fontes, e não depende de busca vetorial para contar KPIs. Um índice semântico só deve entrar se forem adicionados documentos livres em volume suficiente para exigir busca por trechos; os números de planilha continuarão na via estruturada.

## Limites atuais

- O anexo consultado é o da última mensagem com arquivos na conversa. Para comparar várias rodadas de upload, o MCP precisará receber um identificador explícito de versão/arquivo.
- A base instalada é lida do volume e fica em cache no serviço até reiniciar; novos anexos são lidos sob demanda e não são promovidos automaticamente à referência.
- O relatório HTML exportado pelo CLI fica em `APP_DATA_DIR/reports`; o Artifact no chat depende do modelo apresentar o HTML retornado pela ferramenta. A interface ainda não oferece um botão próprio de download do relatório gerado por anexo.
- O cenário comercial apresenta evidências para qualificação, sem catálogo validado de serviços ABB, preço ou ROI.
