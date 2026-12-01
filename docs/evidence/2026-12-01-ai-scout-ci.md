# Evidência CI e veredito técnico — AI Scout 0.2.1-lab

Data: 2026-12-01. Branch `feat/ai-scout-research-0.2.1-lab` / PR #15 draft, sobre a Central de Modelos 0.2.0-lab.

## Viabilidade verificada

A decisão foi **não** criar um web crawler/agent irrestrito. Catálogos oficiais oferecem interfaces próprias de consulta: Hugging Face Hub, OpenRouter GET /api/v1/models e ModelScope OpenAPI GET /models. A API local Ollama /api/tags e o catálogo curado permitem descobrir modelos disponíveis e candidatos aprováveis. A inteligência local é restrita a interpretar intenção e devolver um par JSON categoria/termo conhecido; o código determinístico confere retorno e políticas. Isso é viável na infraestrutura atual do IA-01 (Python 3.12 e Ollama local) sem novos pacotes, serviços ou credenciais.

Referências oficiais:
- https://huggingface.co/docs/huggingface_hub/en/guides/cli
- https://openrouter.ai/docs/api/api-reference/models/get-models
- https://github.com/modelscope/modelscope-skills/blob/main/skills/ms-hub/SKILL.md
- https://modelscope.cn/docs/openapi
- https://docs.ollama.com/api

**Risco conhecido:** ModelScope pode exigir autorização em algumas consultas e mudar esquema de resposta. O Scout relata fonte indisponível/schema desconhecido e segue com as restantes, sem inventar hit. HF e ModelScope não fornecem tags para `ollama pull`. OpenRouter free não implica licença open source nem ausência garantida de cobrança futura. O ranking prioriza disponibilidade local e não a qualidade do modelo.

## Testes automáticos

- GitHub Actions **#394**, run ID `46773229408`, `success`.
- **223 testes**, `OK` em Python 3.12. Novos testes `test_ai_scout.py`: **20/20**; regressões anteriores continuaram passando. `bash -n` de instaladores aprovado.
- URL e parâmetros oficiais fixos, sem Bearer token e timeout 12 segundos no ModelScope.
- JSON malicioso do LLM é rejeitado e retorna classificação determinística, nunca comando ou URL arbitrária.
- Modelo local de interpretação exige aprovação explícita, instalado e Ollama HTTP loopback.
- Amostras de terceiros/ChatGPT não podem criar provedores, HTTP targets ou ativar inferência.
- Limites de query, source, goal, arquivo JSON, resposta e controle de rede exercitados com mocks.
- CLI `models research --offline` e versão autorizada do Scout foram exercitados sem rede real.
- Nenhuma instalação, deleção, acesso a nuvem paga, modificação de GPU/LXC ou execução de código gerado foi realizada.
- Run: https://github.com/pastrello/devhub/actions/runs/46773229408

O CI não comprova navegação e formato efetivo da resposta pública no IA-01. É necessária validação manual com `models research` e opção 11 do menu, primeiro offline, depois internet com fontes distintas; verificar `source_errors` e resultados com URL oficial.

## Próxima decisão racional

Se as três fontes responderem, comparar resultados, licenças declaradas e compatibilidade, e implementar somente os validadores cuja ausência esteja causando escolhas erradas no laboratório. Evitar multiplicar conectores sem evidências de valor. Melhorar o Scout em incrementos: 1) evidências, 2) preflight de tags, 3) benchmark local real, 4) custo/privacidade de cloud, 5) roteamento e orquestração. Não adicionar APIs pagas antes de implementar cofre de segredos, política de custos, consentimento e logs adequados.

**Não promover PR #15 nem instalar em produção antes de smoke IA-01.** Instalação 0.1.5.1 intacta; sandbox 0.1.9 e console 0.2.0 continuam como branches experimentais independentes.
