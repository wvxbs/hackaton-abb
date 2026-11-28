# Interface de chat para diagnóstico industrial

Este repositório configura o [LibreChat v0.8.9](https://github.com/LibreChat-AI/LibreChat/releases/tag/v0.8.9) como interface do produto. O código da interface permanece no projeto original; aqui ficam somente as escolhas de implantação e apresentação, para que sejam fáceis de revisar. A licença MIT e seu aviso estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Iniciar localmente

1. Copie `.env.example` para `.env`.
   No servidor, mantenha `APP_DATA_DIR=/srv/appdata/hackaton-abb`. Em outra máquina, defina um caminho absoluto gravável para o diretório persistente.
2. Gere os quatro segredos antes de iniciar:
   - `CREDS_KEY`: `openssl rand -hex 32`
   - `CREDS_IV`: `openssl rand -hex 16`
   - `JWT_SECRET`: `openssl rand -hex 32`
   - `JWT_REFRESH_SECRET`: `openssl rand -hex 32`
3. Execute `docker compose up -d --build`.
4. Abra <http://localhost:3080> e crie a primeira conta.
5. No LibreChat, informe sua chave da Gemini API ao selecionar o provedor Google. O acesso ao Gemini CLI não é usado como credencial da aplicação.
6. Na conversa, habilite o servidor MCP **Fingerprint KPIs** no menu de ferramentas e selecione um modelo Gemini com suporte a ferramentas.

Para verificar a integração, pergunte: **"Liste os clientes disponíveis e mostre os KPIs de Performance com resultado Error para Resnick, citando arquivo, aba e linha de origem."** A resposta deve indicar 9 KPIs de Performance com Error para Resnick; a contagem de dispositivos é uma métrica separada.

A configuração atual publica a porta 3080 em todas as interfaces. Contas, conversas, uploads e MongoDB persistem em subdiretórios de `APP_DATA_DIR`; `docker compose up -d --build` preserva esses dados. Faça backup desse diretório para conservar o estado entre servidores. Antes de compartilhar a instância fora de uma rede confiável, configure HTTPS e controle de cadastro e acesso.

## Atualizar após alterações no repositório

No servidor, dentro do clone configurado com `.env`, execute `bash scripts/update.sh`. O script faz `git pull --ff-only`, valida o Compose, reconstrói a imagem do servidor Fingerprint e recria os serviços alterados. Se o pull falhar por alterações locais, resolva-as antes de repetir; o script não descarta arquivos nem remove volumes.

## Dados e limite desta etapa

O LibreChat usa um servidor MCP próprio e somente leitura para consultar os três arquivos de KPIs. Os arquivos são montados no contêiner `fingerprint` como somente leitura e não são copiados para o repositório ou para a imagem Docker. A origem de cada KPI inclui arquivo, aba e linha. Se os arquivos estiverem em outro lugar, defina `FINGERPRINT_SOURCE_DIR` no `.env` com o caminho absoluto da pasta.

As ferramentas disponíveis são `list_clients` e `get_findings`. Elas ainda não consultam os relatórios DOCX, não criam um índice RAG e não geram relatórios técnicos validados. Ao usar Gemini, o conteúdo retornado pelas ferramentas pode ser enviado ao provedor do modelo. A instância atual não separa clientes por usuário: qualquer conta que acesse o MCP pode consultar os três conjuntos de KPIs.

O primeiro passo da ingestão já pode ser executado localmente, sem enviar dados a um modelo:

```sh
python3 -m pip install -r requirements.txt
python3 -m backend.ingest "/caminho/Cliente Resnick - todos os KPIs.xlsx" > /tmp/resnick-kpis.json
python3 -m unittest discover -s tests
```

O importador lê a aba `Table of content`, preserva a origem de cada KPI e separa a contagem de KPIs da quantidade de dispositivos por resultado. KPIs sem status são marcados `NotReported`. O JSON é uma saída local de inspeção, não um índice RAG nem um relatório validado.

## Decisões

- **LibreChat em vez de Open WebUI:** a licença MIT permite adaptar e distribuir a interface comercialmente, desde que o aviso seja preservado. A licença atual do Open WebUI limita alterações de marca em certos cenários.
- **Imagem versionada:** `v0.8.9`, sem `latest`.
- **Stack mínima:** LibreChat, MongoDB e servidor MCP de consulta estruturada. A busca vetorial e os serviços de RAG do LibreChat ficam fora desta etapa porque os KPIs já são tabulares.
