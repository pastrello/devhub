# DevHub — Descoberta de IAs orientada por IA (AI Scout)

**Decisão de produto — 2026-12-01:** a Central de Modelos **não deve exigir que o operador pesquise manualmente modelos**. O DevHub recebe um objetivo em linguagem natural e pesquisa automaticamente alternativas locais ou disponíveis como serviço, usando conectores de fontes oficiais e um modelo de IA para interpretar, comparar, pontuar e recomendar. A lista atual de fontes é um começo, **não o universo máximo de descoberta**.

## Experiência ideal

Operador: **"Preciso de uma IA para programar Rust e Python, tenho uma RTX 3060 Ti com 8 GiB, priorize open source e custo zero."**

O DevHub:
1. Obtém GPU/RAM/storage e política de privacidade/custo, sem enviar dados sensíveis à nuvem.
2. Gera consultas e critérios com uma IA pesquisadora (`AI Scout`), iniciando por IA local disponível; pode aceitar um *pacote de pistas* elaborado pelo ChatGPT.
3. Consulta vários catálogos e repositórios **oficiais e explicitamente permitidos**, com timeout, rate limit e cache: Ollama, Hugging Face, ModelScope, OpenRouter, Replicate, Together AI, Groq, Cloudflare Workers AI etc. Cada conector informa capacidades distintas (discovery, artifacts, hosted API, pricing, licenses).
4. Identifica modelos únicos e suas ofertas (*mesmo modelo, tags, quantizações, locais/providers diferentes*), não confunde open weights com licença open source, nem grátis com sem custo garantido.
5. Verifica cada dado em **fonte primária**: tag/manifesto, formato de pesos, licença, tamanhos, quantização, requisitos, contexto, ferramentas, data/hora, região, preços e credenciais exigidas. Campos sem comprovação são `unknown`, nunca inventados.
6. Ranqueia por compatibilidade real da máquina, qualidade observada em tarefas representativas, privacidade, disponibilidade, licença e custo. A IA explica *por que* recomendou, mas a verificação objetiva prevalece.
7. Exibe um painel curto: `Instalados | Compatíveis | Só nuvem | Requer credencial | Desconhecido`, com motivos, fontes e data. Permite `Escolher melhor local`, `Comparar`, `Preparar download` ou `Planejar cloud`.
8. Apenas após aprovação, prepara o manifesto oficial e espaço; instalação/remoção exigem confirmação expressa. Execução cloud exige credenciais em cofre seguro, política de dados e consentimento por tarefa; default `US$ 0`, sem fallback pago.

A interface deve precisar de **uma frase do operador e uma confirmação só nas decisões de risco/custo**. Menus continuam como acesso alternativo e modo avançado.

## Como o ChatGPT contribui, sem ser obrigatório

Há dois papéis separados:
- **Pacote de pesquisa gerado pelo ChatGPT**: JSON de pistas assinado por proveniência lógica (gerador + data + fontes públicas, *não* assinatura criptográfica). O ChatGPT pode sugerir fontes novas, fabricantes, famílias de modelos, tarefas, hipóteses de compatibilidade e URLs **como dados não confiáveis**. DevHub importa por arquivo/recurso, valida schema e limites, **nunca executa comandos, scripts ou URLs arbitrárias sugeridas por uma IA**. Links externos só são utilizados após classificação e aprovação do adaptador.
- **AI Scout rodando no DevHub**: um modelo local formula buscas e classifica resultados oficiais; no futuro pode usar um provedor de pesquisa autorizado de modelos abertos na nuvem. Não requer ChatGPT em tempo real. O uso automático de uma assinatura de chat para a API **não é pressuposto**; caso APIs pagas sejam usadas, só com integração oficial e autorização/orçamento próprios.

Exemplo de esquema proposto (NÃO é um comando já implementado):

```json
{
  "schema": "devhub.research-leads.v1",
  "generated_by": "chatgpt",
  "generated_at": "2026-12-01T00:00:00Z",
  "goal": "descobrir modelos de codigo livres compatíveis com GPU de 8 GiB",
  "sources": [
    {"id": "ollama", "kind": "model_registry", "homepage": "https://ollama.com/search"},
    {"id": "huggingface", "kind": "model_registry", "homepage": "https://huggingface.co/models"},
    {"id": "modelscope", "kind": "model_registry", "homepage": "https://modelscope.ai/models"},
    {"id": "openrouter", "kind": "hosted_catalog", "homepage": "https://openrouter.ai/models"},
    {"id": "groq", "kind": "hosted_catalog", "homepage": "https://console.groq.com/docs/models"},
    {"id": "replicate", "kind": "hosted_catalog", "homepage": "https://replicate.com/explore"},
    {"id": "together", "kind": "hosted_catalog", "homepage": "https://www.together.ai/models"},
    {"id": "cloudflare-workers-ai", "kind": "hosted_catalog", "homepage": "https://developers.cloudflare.com/workers-ai/models/"}
  ]
}
```

O exemplo lista **fontes candidatas**, não afirma que já existam adaptadores seguros ou modelos gratuitos nelas. O campo `generated_by` informa autoria declarada pelo usuário, **não autentica a identidade do ChatGPT**. O sistema deve usar evidências verificadas em vez de confiar em autoria declarada. URLs do pacote são metadados de referência: nunca devem ir diretamente a clientes HTTP sem política de hosts e revisão de fontes.

## Arquitetura modular

```text
Pedido natural / objetivo
          |
     AI Scout (LLM)
          | gera termos e criterios
     Source Registry
          | descoberta por conectores conhecidos
   +------+-------------------------------+
   | Ollama | Hugging Face | ModelScope    |
   | OpenRouter | Groq | Replicate | ...    |
   +------+-------------------------------+
          |
     Evidence Verifier (origem / timestamp / licenca / manifestos)
          |
     Model + Offering Graph (modelo != versao != quantizacao != host)
          |
     Policy & Hardware Filter (8 GiB / storage / autorizacoes / custo)
          |
     Ranker + Explicacao pela IA
          |
     Aprovacao humana -> download ou inferencia autorizada
```

Modelo de dados mínimo:
- `model_family`, `model_version`, `distribution` (format, quant, digest, weight_bytes), `offering` (provider, mode=local/hosted, endpoint class, account requirement)
- `evidence`: exact source URL/id, fetched_at, verified_at, trust_level, schema_version, raw_hash, stale_after
- `license`: declared vs verified, tipo, restricoes, ambiguidade
- `resources`: min/recommended RAM, VRAM, disk, context and estimated KV-cache, confidence
- `price`: request/token/time price with currency/timestamp and free-tier quota, all possibly `unknown`
- `security`: data residency, retention, transport requirements, secret reference (never secret value)
- `evaluation`: benchmark cases, latency, token/s, score, cost, evaluation host and date

## Regras essenciais para evitar alucinações

- **Separar indicação gerada por IA de fato verificado.** Nunca deduzir compatibilidade, licença ou custo apenas da família do modelo.
- Evitar registros estáticos definitivos: sincronizar somente quando autorizado; invalidar caches; avaliar variantes e quantização.
- Fontes sugeridas por IA não podem abrir qualquer URL por conta própria: proteção SSRF, DNS rebinding, redirecionamentos, tamanho/tempo de resposta, lista de domínios oficiais, autenticação separada por provedor e limites de tráfego.
- A descoberta nunca aceita comandos do texto remoto, scripts de instalação, `pip install`/shell, tokens em logs ou execução implícita. Nunca encaminhar o prompt interno para metadados públicos.
- Preferir endpoints/documentação oficiais e retirar conectores para serviços descontinuados. Exemplo confirmado: **GitHub Models foi aposentado em 30/07/2026**; não incluí-lo como fornecedor operacional apesar de ainda haver referências históricas.
- Resultado de `:free` no OpenRouter significa oferta marcada grátis naquele instante, **não** licença aberta nem acesso permanente.
- Modelos pagos são parte do planejamento, mas a primeira execução cloud exige controles de segurança, consentimento, política de dados e orçamento explícito. Não assumir que assinaturas de chat dão acesso a APIs.

## Fases e critérios de aceite

**0.2.1 — Scout somente leitura, valor imediato.**
- Menu `Descobrir automaticamente para minha tarefa`, com a entrada em linguagem natural, sem digitar palavras-chave de modelos; prompt local/embarcado para gerar critérios.
- Fonte Ollama + Hugging Face + OpenRouter já disponível como base; adicionar pelo menos **ModelScope e uma fonte hospedada oficial adicional** usando adaptadores seguros.
- Normalização/deduplicação, evidência e data; ranking por filtros conservadores, licença desconhecida sempre identificada.
- `devhub models research "objetivo"` e `devhub models compare` são **propostas de interface, não comandos atuais**.
- Integração opcional de JSON de pistas do ChatGPT com validação estrita de schema, nenhum efeito externo sobre política ou permissões.
- Testes unitários com fontes simuladas, negativa de entrada maliciosa, e inspeção no IA-01 antes de ativar downloads.

**0.2.2 — Descoberta e gestão local integrada:** seleção com modelo recomendado, manifesto Ollama e preflight, comparação de quantizações e download após aprovação; benchmark local repetível e reversão segura. Configuração de motor não é implícita.

**0.2.3 — Cloud open models**: descoberta de capacidades/condições, opção de inferência somente com credenciais em cofre e limite, sem gasto por padrão e nenhum fallback pago.

**0.2.4 — Provedores pagos planejados:** adaptadores oficiais separados para API/subscrição, cofre de credenciais, cotas e orçamentos mensais/por tarefa, alertas, segregação entre grupos/projetos, sem ativação automática.

**0.3+ — Orquestração real:** tarefa -> decomposição -> escolha de IA(s) -> execução supervisionada -> revisão por outra IA -> métricas, aprendizado e auditabilidade. O console é porta de entrada; o AI Scout é um serviço do orquestrador, não o produto final.

## Aceite de produto: "usuário preguiçoso"

**Teste do sucesso:** o operador deve poder dizer *"Quero uma IA para Rust que rode na minha GPU sem custo"* e obter opções verificadas e uma recomendação, sem conhecer nomes de provedores, tags, parâmetros CLI ou navegar vários sites. A IA pesquisa; DevHub verifica; operador aprova ações de risco. Se nenhuma alternativa estiver comprovadamente adequada, responder **"não encontrei opção verificada"** e explicar o bloqueio, não improvisar instalação.

A implementação 0.2.0-lab (PR #14) ainda exige busca manual e tem roteamento local heurístico. Este documento corrige o direcionamento do produto sem alegar implementação do AI Scout.
