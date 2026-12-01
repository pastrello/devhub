# CI e escopo de validação — DevHub 0.2.0-lab Operator Console

Data: 2026-12-01. PR #14, branch `feat/operator-console-0.2.0-lab`.

## Evidência CI

GitHub Actions run **#366 / ID 46720053205** concluiu com `success`. Suíte executada no Ubuntu/Python 3.12: **203 testes, OK**, sendo **29 testes de `test_operator_console`** e **7 de `test_cloud_catalog`**; os demais são regressões da base. Comandos de `bash -n` também aprovados. Log:

https://github.com/pastrello/devhub/actions/runs/46720053205

A primeira tentativa do CI nesta branch falhou em dois testes do console (dados de entrada simulados e busca literal no cabeçalho truncado), que foram corrigidos. Uma revisão posterior detectou um bug real de integração: o console enviava `SimpleNamespace` sem `cmd='models'` para `devhub.manage`; isso impedia as ações de `preflight`, `install` e `delete` no runtime. A correção incluiu `cmd='models'` e **testes de integração executando `devhub.manage` real** com registry/Ollama simulados, incluindo manifesto pinado e rechecagem do storage. Ao final, a suíte completa passou.

## Funcionalidades da primeira entrega

- Menu TTY com numeração, títulos e tabelas legíveis; sem instalar bibliotecas.
- Modelos locais: inventário, catálogo curado, recomendação por tarefa, seleção persistente; prompt curto com rota local recomendada e confirmação explícita.
- Busca de metadados Hugging Face, sem interpretar IDs como tags de Ollama.
- Busca opt-in de metadados OpenRouter `:free` com preços de texto zero informados no snapshot, sem credenciais ou execução cloud.
- Gerenciamento: `models preflight/install` existente, com duas confirmações literais de licença/download; exclusão pelo `models delete` existente, com confirmação do nome exato.
- Fail-closed: sem Ollama em HTTP loopback, sem inferência; sem alteração de host, kernel, GPU, worker ou versão operacional.
- Cloud pago e uso de assinatura não habilitados, orçamento adicional `US$ 0`.

## Limitações e testes pendentes

**Não foi realizado teste TTY real no IA-01 nesta etapa.** CI cobre funções e integração com dependências externas simuladas; não comprova download/exclusão/consulta de internet ou GPU no LXC. O operador deve testar primeiro as opções read-only e um prompt local; só então, se quiser, validar preflight/download e exclusão com sua aprovação. Nenhum download ou deleção real foi solicitado nesta implementação.

A lista OpenRouter `:free` não comprova licença open source e preço momentâneo não é garantia de cobrança zero futura. A execução de API cloud continua desabilitada; modelo cloud pode ser marcado apenas para planejamento. Modelos pagos e assinaturas dependem de adaptadores oficiais, cofre de segredos, quotas e autorizações, conforme `docs/operator-console-0.2.0.md`. Os PRs #12/#13 continuam com o bloqueio independente de integridade do oracle para código não confiável.

**Manter PR #14 draft e não executar instaladores da branch.**