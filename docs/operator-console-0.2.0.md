# DevHub 0.2.0-lab — Central de Modelos (Operator Console)

**Status:** ramo experimental, somente IA-01. Não instalar via \`install.sh\` ou \`install-system.sh\`. A versão operacional 0.1.5.1 permanece inalterada. O console usa a biblioteca padrão do Python 3.12, sem TUI ou terminal de terceiros.

## Objetivos de experiência

A interface foi planejada para o operador que não quer memorizar dezenas de flags:

- Uma entrada \`devhub.py console\` com opções numeradas, títulos legíveis, tabelas com largura adaptada ao terminal e cabeçalhos coloridos somente se o terminal suportar. \`NO_COLOR=1\` desativa cores.
- Pesquisa local por nome/tarefa e consulta HTTP pública de metadados do Hugging Face. **ID Hugging Face não vira tag Ollama automaticamente.**
- Consulta, somente após escolha explícita, dos **metadados** de modelos \`:free\` da OpenRouter; requer tag com sufixo \`:free\` e preço declarado zero para prompt e conclusão. **Não comprova licença, custo futuro nem gratuidade operacional.** Zero inferência cloud; não utiliza chaves.
- Recomendação transparente por tarefa (coding, general, reasoning, vision) usando catálogo interno curado, não supõe performance comprovada.
- Preparação do download: selecionar item curado, escolher filesystem existente, conferir manifesto oficial, estimativa de armazenamento, URL de licença; confirmar com \`LI A LICENCA\` e \`BAIXAR nome:tag\`. Só então invoca os mesmos gates \`models preflight\` e \`models install\` já existentes, com rechecagem de manifesto e espaço.
- Listar modelos instalados e apagar somente após confirmação literal \`APAGAR nome:tag\`.
- Selecionar modelo por número, persistir em SQLite e conferir novamente disponibilidade e se é local antes de cada prompt.
- Sem seleção manual, sugerir automaticamente um modelo local instalado conforme palavras-chave do prompt, explicar a categoria e exigir \`SIM\` para inferência. **Essa heurística não é um ranking de qualidade.** Prompts limitados a 2.048 caracteres e respostas a 256 tokens; registra apenas hash do prompt e metadados em SQLite.
- Nenhum fallback para API/cloud, mesmo que nenhum modelo local esteja disponível. Sem execução de código gerado, sem mudança nos workers, kernel, LXC ou serviços.

## Primeiro teste no IA-01

\`\`\`bash
cd /software/devhub
git fetch origin
git switch feat/operator-console-0.2.0-lab
git pull --ff-only

python3.12 -m unittest discover -s tests -p 'test_operator_console.py' -v
python3.12 -m unittest discover -s tests -p 'test_cloud_catalog.py' -v
python3.12 -m unittest discover -s tests -v

LAB=$(mktemp -d /tmp/devhub-console.XXXXXXXX)
chown devhub:devhub "$LAB"
chmod 700 "$LAB"

runuser -u devhub -- /usr/bin/python3.12 \\
  /software/devhub/devhub.py --state "$LAB" console
\`\`\`

O operador pode escolher inicialmente **1 (Visão geral)**, **2 (catálogo local)**, **4 (instalados)**, **5 (recomendação)**, **8 (selecionar)**, **9 (prompt local)** e **0 (sair)** sem baixar nada. Para usar internet escolha **3 (Hugging Face)** ou **10 (OpenRouter, exige CONSULTAR)**. Para baixar escolha 6 e siga as duas confirmações. Para apagar, escolha 7 e digite exatamente o nome. O programa não faz compra nem exclusão automaticamente.

O \`LAB\` é um estado SQLite temporário: ao sair e entrar novamente usando o mesmo \`--state\`, preserva a seleção do modelo, sem manter o texto de prompts. Excluir esse diretório descarta as preferências e histórico de teste; **não apaga modelos do Ollama**.

### Exemplo de estrutura visual

\`\`\`text
==================================================================================
 DEVHUB | CENTRAL DE MODELOS | 0.2.0-lab
==================================================================================
 LOCAL PRIMEIRO | ASSINATURA DEPOIS | POR USO SO COM APROVACAO

    1  Visao geral / GPU e Ollama
    2  Procurar modelos locais (catalogo curado)
    3  Pesquisar modelos na internet (Hugging Face, leitura)
    4  Listar modelos instalados
    5  Recomendar modelo por tipo de tarefa
    6  Preparar e baixar modelo (Ollama oficial)
    7  Excluir modelo local (com confirmacao)
    8  Escolher modelo para prompts
    9  Enviar prompt ao modelo local escolhido
   10  Provedores cloud e modelos pagos (planejamento)
    0  Sair
\`\`\`

## Contrato de segurança, sem trabalho oculto

O acesso à internet na consulta de modelos é iniciado apenas pelo operador; não há agendamento, tarefas em background nem monitoramento. O programa não instala modelos sem confirmação humana, não exclui sem confirmação exata, não coloca credenciais em SQLite, não realiza inferência cloud nem seleciona um \`model:cloud\` como local. A busca no Hugging Face manda o texto da consulta ao provedor público; não use nomes de clientes, projetos secretos ou senhas.

O catálogo OpenRouter verifica metadados gratuitos em um endpoint oficial **fixo**, sem autenticação, sem redirecionamento e com resposta limitada. Um modelo gratuito pode ter pesos proprietários; um modelo de pesos abertos pode ter licença com restrições. **O DevHub não classifica um modelo como open source sem licença validada e não garante que a modalidade cloud permaneça gratuita.**

## Próximas fases — sem ativar APIs pagas

**0.2.1 — Experiência local:** indexação suportada de tags Ollama a partir do catálogo oficial (quando houver fonte verificável), pesquisa por modelo/quantização, compatibilidade VRAM/RAM/disco com pré-validação, opções de ordem/recursos, progresso de downloads, rechecks e rollback de model tags, testes reais no IA-01.

**0.2.2 — Modelos abertos em nuvem:** catálogo separado por provedor/endpoint, licença auditável, capacidade (contexto, função, ferramentas), termos, região, política de retenção; opcionalmente executar em provedor que permita modelos abertos/gratuitos **após** consentimento, chaves no cofre de segredos, confirmação de preço 0 no momento de cada requisição, limites de tokens e proibição de fallback pago. A lista de modelos não concede automaticamente direito de inferência.

**0.2.3 — Provedores pagos preparados, desativados:** OpenAI, Anthropic, Gemini, DeepSeek, OpenRouter, Hugging Face Inference Providers e LiteLLM com adaptadores oficiais. API keys e tokens de assinatura são credenciais/modalidades diferentes; nunca reutilizar indevidamente logins de chat. Credenciais no cofre (não SQLite/logs), orçamento padrão **US$ 0**, quota mensal e por chamada, aprovações por projeto/provedor, alerta e bloqueio ao atingir limite, transparência sobre cobrança efetiva e contratos. Não presumir que assinatura ChatGPT/Claude cobre consumo API.

**0.3 — Roteador de modelos:** avaliação de qualidade por benchmark repetível, capacidade, custo total, VRAM, latência, histórico de falhas, preferência humana e segurança de dados. Ordem \`local -> assinatura oficialmente autorizada -> uso por API após autorização\`. Mostrar ao operador \`modelo, motivo, custo previsto, destino dos dados\`, permitir pin/manual override e auditoria. Nunca transmitir dados internos para cloud em fallback silencioso.

**0.4+ — Gestão distribuída:** cadastro mTLS e inventário de workers autorizados, instalação em múltiplos nós com limites/locks, filas, health checks, políticas de atualização e um painel web somente após autenticação e autorização; sem abrir o LXC ao público.

### Limitações conhecidas (não disfarçar)

- O console desta revisão é terminal interativo, **não painel web** e não instala drivers/motores.
- Pesquisa Hugging Face e OpenRouter retorna **metadados**, não garante implantação no Ollama ou acesso gratuito à inferência.
- Recomendações são baseadas em categorias curadas ou palavras-chave de prompt, sem benchmarks automáticos ainda.
- O runner experimental \`tasks verify\` ainda compartilha interpretador com o código candidato; resultados de código não confiável não são prova de segurança. O console não usa esse runner.
- O gateway LiteLLM atual permanece somente leitura e sem cobrança.
