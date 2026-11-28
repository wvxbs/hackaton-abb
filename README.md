# Interface de chat para diagnóstico industrial

Este repositório configura o [LibreChat v0.8.9](https://github.com/LibreChat-AI/LibreChat/releases/tag/v0.8.9) como interface do produto. O código da interface permanece no projeto original; aqui ficam somente as escolhas de implantação e apresentação, para que sejam fáceis de revisar. A licença MIT e seu aviso estão em [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## Iniciar localmente

1. Copie `.env.example` para `.env`.
2. Gere os quatro segredos antes de iniciar:
   - `CREDS_KEY`: `openssl rand -hex 32`
   - `CREDS_IV`: `openssl rand -hex 16`
   - `JWT_SECRET`: `openssl rand -hex 32`
   - `JWT_REFRESH_SECRET`: `openssl rand -hex 32`
3. Execute `docker compose up -d`.
4. Abra <http://localhost:3080> e crie a primeira conta.
5. No LibreChat, informe sua chave da Gemini API ao selecionar o provedor Google. O acesso ao Gemini CLI não é usado como credencial da aplicação.

O serviço escuta apenas em `127.0.0.1`. Os dados persistem em volumes do Docker. Esta configuração é para desenvolvimento local; antes de publicar, configure HTTPS, acesso de usuários e segredos próprios do ambiente.

## Limite desta etapa

O LibreChat oferece chat e autenticação. **Nenhum Fingerprint está conectado ao chat e nenhuma resposta técnica é gerada a partir dos arquivos ainda.** A próxima integração será um backend próprio para consultas auditáveis e geração de relatórios; seus dados não devem ser inferidos de uploads livres no chat.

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
- **Stack mínima:** LibreChat e MongoDB. A busca vetorial e os serviços de RAG do LibreChat ficam fora desta etapa porque a aplicação terá uma ingestão estruturada própria.
