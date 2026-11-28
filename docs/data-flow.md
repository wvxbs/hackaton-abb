# Fluxo de dados do produto Fingerprint

## Fontes e ingestão

| Fonte | Onde fica | Como entra | Escopo |
| --- | --- | --- | --- |
| Referência instalada XLSX/DOCX | `APP_DATA_DIR/fingerprint` | Operador copia arquivos e reinicia `fingerprint` | Todos os usuários da instância |
| Novo XLSX/DOCX | `APP_DATA_DIR/uploads` e metadados no MongoDB do LibreChat | Usuário anexa no campo da conversa | Usuário e conversa autenticados |
| Objetivos e restrições | Histórico de mensagens do LibreChat | Usuário escreve no chat | Conversa |

O MCP nunca altera a referência instalada. O XLSX é lido pela aba `Table of content`: cada KPI guarda categoria, status, contagem separada de dispositivos e linha de origem. O DOCX de Performance fornece achados, recomendações, cobertura e parágrafos XML de origem. O backend valida layout e vínculo do arquivo ao usuário antes de consultar qualquer dado. O nome do anexo é apenas um rótulo de fonte; qualquer nome com extensão XLSX ou DOCX é aceito se o conteúdo for compatível. Para associar XLSX e DOCX, ao menos um nome de KPI precisa aparecer em ambos.

## Recuperação e geração

1. O LibreChat seleciona `Diagnóstico Fingerprint` em cada chat novo. A especificação restringe o modelo ao Gemini Flash-Lite, inclui o MCP e habilita Artifacts.
2. Uma pergunta simples usa as ferramentas de consulta. Um pedido de dashboard usa `get_dashboard_data` ou `scenario=dashboard`; o MCP retorna dados compactos com fonte e o modelo monta a visualização.
3. Um pedido de relatório HTML usa `get_html_report` ou `scenario=executive_html/commercial_html`. O HTML sai de um template auditável e do tema em `config/report_theme.json`; o modelo o apresenta como Artifact.
4. A comparação com a referência instalada só ocorre quando `reference_client` é informado. O contexto livre do usuário permanece rotulado separadamente.

Essa é uma forma de recuperação aumentada por ferramentas: a recuperação é estruturada, com fontes, e não depende de busca vetorial para contar KPIs. Um índice semântico só deve entrar se forem adicionados documentos livres em volume suficiente para exigir busca por trechos; os números de planilha continuarão na via estruturada.

## Limites atuais

- O anexo consultado é o da última mensagem com arquivos na conversa. Para comparar várias rodadas de upload, o MCP precisará receber um identificador explícito de versão/arquivo.
- A base instalada é lida do volume e fica em cache no serviço até reiniciar; novos anexos são lidos sob demanda e não são promovidos automaticamente à referência.
- O relatório HTML exportado pelo CLI fica em `APP_DATA_DIR/reports`; o Artifact no chat depende do modelo apresentar o HTML retornado pela ferramenta. A interface ainda não oferece um botão próprio de download do relatório gerado por anexo.
- O cenário comercial apresenta evidências para qualificação, sem catálogo validado de serviços ABB, preço ou ROI.
