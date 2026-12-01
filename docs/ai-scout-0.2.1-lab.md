# DevHub AI Scout 0.2.1-lab — pesquisa automática com verificação determinística

## Avaliação de viabilidade (01/12/2026)

**Veredito:** viável e útil, com um MVP bem menor que um agente navegador irrestrito. A descoberta exige lógica determinística para consultar APIs oficiais. A IA só é necessária para interpretar objetivos livres e, futuramente, explicar comparações. Nenhuma inferência cloud é necessária para pesquisar metadados.

**Evidências primárias verificadas:**
- Hugging Face Hub: API pública de catálogo, já utilizada pelo DevHub 0.2.0-lab.
- OpenRouter: GET https://openrouter.ai/api/v1/models com metadados e preços; \`:free\` não comprova licença aberta ou garantia de custo.
- ModelScope: OpenAPI oficial GET https://modelscope.cn/openapi/v1/models (documentação oficial em https://github.com/modelscope/modelscope-skills/blob/main/skills/ms-hub/SKILL.md); a forma exata de alguns campos pode mudar. O adaptador rejeita respostas não reconhecidas e registra erro, sem inventar resultados.
- Ollama: \`/api/tags\` e catálogo interno curado; o endpoint de registro \`manifest\` continua necessário para download.

**Não é viável prometer:** identificação automática de *todos* os modelos existentes, equivalência perfeita entre variantes, licenças abertas garantidas por nomes, benchmark de qualidade só por descrição, ou GPU fit garantido sem testar. Esse escopo deve permanecer faseado.

## O que funciona agora

A partir da raiz do checkout experimental, sem instalação:

\`\`\`bash
python3.12 devhub.py models research \
  "Quero uma IA para desenvolver Rust e Python com GPU de 8 GB"
\`\`\`

Por padrão:
1. Classifica o objetivo por palavras-chave **locais**, convertendo em um único termo genérico aprovado, como \`coder\`. Texto completo da solicitação não é enviado para catálogos públicos.
2. Lê modelos Ollama já instalados, modelos do catálogo interno curado para a categoria e VRAM livre (quando disponível).
3. Consulta, somente porque o operador executou a pesquisa, os catálogos oficiais Hugging Face, ModelScope e OpenRouter \`:free\` em HTTPS, com limites/timeout. Se uma fonte falhar, marca erro; não altera o resultado para fingir que teve sucesso.
4. Expõe ofertas por \`source + id\`; não confunde o mesmo modelo hospedado em provedores distintos. Cada entrada informa fonte, evidência de licença declarada vs não verificada, fit estimado (ou \`unknown\`), se está instalado e motivo da pontuação.
5. Retorna \`review_required\`. Nunca baixa, apaga ou executa códigos de modelo; não faz API cloud, não altera o orçamento padrão US$ 0.

O score desta fase é apenas **priorização operacional** (\`instalado antes de curado antes de oferta remota\`), **não ranking de qualidade**.

### Deixar uma IA local classificar o pedido

Se quiser usar o Qwen já instalado, com confirmação explícita de que o endpoint 127.0.0.1 é local:

\`\`\`bash
python3.12 devhub.py \
  --approve-local qwen3:4b \
  models research "Quero uma IA para revisar SQL e Python" \
  --scout-model qwen3:4b \
  --trust-local-endpoint
\`\`\`

A resposta do Qwen precisa ser JSON **exatamente** com \`task\` e \`query\`, cujos valores devem formar um par da lista permitida. Um JSON inválido, palavras arbitrárias, URLs ou instruções de execução são descartados e a classificação conservadora é usada. Isso evita converter um palpite da IA em autoridade de sistema. O objetivo só é enviado ao **Ollama local** autorizado; as buscas externas recebem apenas categoria genérica.

### Modo offline, sem acesso aos catálogos externos

\`\`\`bash
python3.12 devhub.py models research \
  "Quero IA para programacao Rust" --offline
\`\`\`

### Importar pistas geradas pelo ChatGPT (opcional)

O DevHub aceita um JSON de **identificadores de adaptadores conhecidos**. Ele **não segue links ou comandos** passados pelo ChatGPT. Arquivo exemplo em \`docs/examples/ai-scout-chatgpt-leads.json\`:

\`\`\`bash
python3.12 devhub.py models research \
  "Preciso de IA para Python" \
  --leads-file docs/examples/ai-scout-chatgpt-leads.json
\`\`\`

A origem indicada no JSON não é autenticada pelo campo \`generated_by\`. Para incluir **um novo catálogo**, primeiro é necessário implementar e homologar seu adaptador, com host e esquema fixos; não basta a IA escrever um URL. Isso evita SSRF e execução de código remoto.

### Via menu no IA-01

\`\`\`bash
cd /software/devhub
git fetch origin
git switch feat/ai-scout-research-0.2.1-lab
git pull --ff-only
python3.12 -m unittest discover -s tests -v

LAB=$(mktemp -d /tmp/devhub-scout.XXXXXXXX)
chown devhub:devhub "$LAB"
chmod 700 "$LAB"

runuser -u devhub -- /usr/bin/python3.12 \
  /software/devhub/devhub.py --state "$LAB" console
\`\`\`

Selecione **11 — AI Scout: descobrir IAs automaticamente para uma tarefa**. Descreva a tarefa. Opcionalmente autorize o uso de um modelo local instalado para interpretação. Receba tabela de ofertas, origem, estado de instalação, score operacional e indicação explícita de limitações.

## Limitações de segurança e próximas etapas

- A pesquisa é de **metadados**. O DevHub ainda não validou licenças por leitura automática dos arquivos de licença, identidade da distribuição, contextos maiores ou performance real.
- A indicação \`estimated_weights_fit\` usa tamanho aproximado dos pesos + 1 GiB como referência. **Não é garantia de execução GPU** e não ativa pull automático.
- O pesquisador local pode classificar uma intenção incorretamente; a busca pode perder bons modelos. A consequência é uma recomendação incompleta, não autorização de instalação.
- O ModelScope pode mudar campos/versões; erro deve ser registrado e exposto, não contornado por scraping indiscriminado.
- A pesquisa HF e ModelScope não converte seus IDs em tags Ollama e nunca faz download automático de pesos.
- O OpenRouter só é usado para preço declarado zero e metadados no momento da consulta. **Não fornece inferência**, nem API key; isso exige autorização e controles de custo separados.
- Nenhuma fonte pode ser cadastrada pelo LLM a partir de URL: adaptadores com hosts fixos, tamanho máximo, timeout, sem redirecionamentos e sem credenciais.
- Tarefas do DevHub que **executam código gerado** continuam bloqueadas pela pendência independente de integridade do oracle e do sandbox. Este Scout **não executa código gerado**.
- Próximas fases: expandir adaptadores oficiais conforme evidências, resolver licenças com hashes e datas, benchmarks repetíveis, sugestões de instalação com preflight já existente e filtro de hardware melhor. Só depois conectar APIs cloud abertas/gratuitas sob controle de orçamento. Modelos pagos continuam planejados, não habilitados.

**Critério de aceite:** solicitar em português "quero uma IA para Rust em GPU de 8 GB" e obter opções locais/externas com fontes, falhas explícitas e indicação de incertezas em uma operação; não ter que saber nomes das IAs. A prova final exige rodar no terminal IA-01 e comparar as respostas com catálogos reais. GitHub CI usa mocks e não comprova conexão pública no IA-01.

**Não instalar esta branch:** PR experimental; \`install-system.sh\` e \`install.sh\` permanecem fora do ciclo. A versão operacional segue 0.1.5.1.
