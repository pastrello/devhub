# Roadmap

- 0.1.x: validate Rocky 9/10, Python 3.12, real Ollama and GPU workers; hardware inventory and documented local trust checks.
- 0.2: official provider onboarding and capability probes, authorized subscription adapters, explicit cost controls; LiteLLM inference only after local routing verification or explicit budget.
- 0.3: model discovery, validated catalogs, licenses, disk/VRAM limits, approved automatic installs and benchmarks.
- 0.4: PostgreSQL state, job queue, bounded concurrency, worker authentication, isolation and checkpoints.
- 0.5: Git project context, review and orchestration; isolated branches/worktrees, no production credentials.
- 0.6+: portal, intelligent scheduling, verified cross-review, recovery, security and operational hardening.

Version numbers are tentative; no release claims before tests.

## Progresso 0.1.1

- [x] Descoberta CLI do Ollama e catálogo de motores (os demais apenas planejados/inventário).
- [x] Catálogo curado de modelos com busca/recomendação offline.
- [x] Inventário NVIDIA e visibilidade GPU.
- [x] Listar/inspecionar/baixar/testar/excluir modelos Ollama com aprovação explícita.
- [x] Instalação global controlada root -> runtime devhub sem root; rollback.
- [ ] Homologação real dos comandos DevHub no LXC Rocky 9.
- [ ] Descoberta dinâmica de modelos e versões com fontes oficiais.
- [ ] Instalação assistida de motores pelo DevHub (além de fornecer instruções).
- [ ] Estimativa de requisitos baseada em variantes reais, contexto e hardware.
- [ ] Benchmarks executados automaticamente com métricas válidas.
- [ ] Controle remoto de outros workers, autenticação e isolamento distribuído.


## 0.1.2 implemented / next

- [x] Search public Hugging Face model metadata through official API (read-only).
- [x] Read current release tags for Ollama/llama.cpp/vLLM/LiteLLM through official GitHub API.
- [x] Persist discovery snapshots in existing SQLite registry.
- [x] Evaluate known Ollama tags against currently free VRAM and optional available disk (estimates only).
- [x] Deny automatic downloading of arbitrary discovered models and automatic engine upgrades.
- [ ] Validate live HTTPS responses and installer in Rocky 9 LXC.
- [ ] Search official Ollama library model/tag pages with a supported interface or vetted parser and provenance checks.
- [ ] Verify exact artifact, license, quantization, RAM/VRAM and storage before automated installation.
- [ ] Engine upgrade workflow with provenance, semantic compatibility, tested rollback and explicit administrator approval.
- [ ] Add authenticated remote workers and agent management, benchmark metrics, PostgreSQL queue.


## 0.1.3 implemented / pending

- [x] Read official registry model manifest with known default-library tag.
- [x] Validate layer names, SHA256 digest formatting and byte sizes; summarize estimated download footprint.
- [x] Explicit storage mount planning, estimated reserve and refusal on insufficient disk.
- [x] Plan fingerprint and 1-hour expiry, dual authorization plus license-review declaration.
- [x] Recheck mutable registry fingerprint before invoking model download; verify installed inventory.
- [x] Block remote endpoints for unattended installation until trusted worker protocol exists.
- [ ] Validate official API response against qwen2.5-coder:3b from IA-01.
- [ ] Support recent Ollama manifest lists and platform-specific runners.
- [ ] Verify actual downloaded digest, licensing, GPU memory and quantization.
- [ ] Implement authenticated worker agents and multi-LXC inventory.
- [ ] Create a streamlined interactive model search/choice/install UI.


## 0.1.4 deliverables and next steps

- [x] `workers local`: local inventory of Ollama, installed/running models, GPU and OS.
- [x] `models benchmark`: bounded fixed-prompt inference with timings/tokens/s and GPU residency snapshot.
- [x] `wizard`: interactive user-guided menu without implicit downloads or paid APIs.
- [x] Explicit finite model keep-alive to make post-test `models running` inspection meaningful.
- [ ] Live 0.1.4 test on Proxmox VE 9 Rocky Linux 9 LXC IA-01.
- [ ] Multi-run statistical benchmarking with cost, context and prompt-quality evaluation.
- [ ] Authenticated, authorized Worker Manager for multiple Linux/Windows nodes.
- [ ] Stream-safe model pull/status reporting and signed binary lifecycle manager.
- [ ] Browser-based portal to simplify search, downloads and worker management.


## 0.1.5 worker inventory milestones

- [x] Versioned strict metadata manifest for local worker snapshot export.
- [x] Explicit registration/import/replacement/removal with confirmation and audit via existing DevHub state.
- [x] Basic 15-minute stale snapshot reporting, never masquerading as a live authenticated heartbeat.
- [x] No remote endpoint, shell commands, cloud billing, API exposures or credentials during this phase.
- [ ] Test the 0.1.5 CLI on IA-01 and re-run full test suite.
- [ ] Add second LXC/VM inventory using manually transferred snapshot.
- [ ] Authenticated worker enrollment, TLS channel, key rotation and revocation.
- [ ] Verified heartbeats, device health, queueing, per-worker authorization and resource budgets.
- [ ] Integrated web portal and work distribution when remote transport is proven safe.


## Worker Manager: security foundation started

- [x] Final `workers show` and SQLite audit hotfix 0.1.5.1 reported operational on IA-01.
- [x] Draft mTLS identity/authz ADR with TLS 1.3, worker SAN and pinned certificates.
- [x] Experimental library: strict server/client TLS context and read-only worker authorization.
- [x] Negative unit tests for missing/wrong certificates and unauthorized actions (versioned, execution pending).
- [ ] Test entire new suite in Rocky Python 3.12; verify real mTLS handshake with test certs.
- [ ] Admin key/certificate provisioning and documented rotation/revocation.
- [ ] Authenticated read-only worker inventory service, initially bound to loopback for isolated tests.
- [ ] Explicit firewall rules and network-only-on-approval worker enrollment.
- [ ] Remote inference and scheduling only after independent security review.


## 0.1.6 loopback mutual TLS validation

- [x] 15 mTLS authorization-policy unit tests passed on IA-01 Python 3.12 (operator confirmed).
- [x] Real TLS 1.3 mutual handshake on loopback with ephemeral CA/server/worker certs and certificate pinning: 8/8 local development tests passed.
- [x] Negative tests: no client cert, unknown CA both sides, wrong SAN, invalid pin, wrong hostname and TLS 1.2.
- [ ] Repeat 8 live loopback tests and full suite in Rocky IA-01.
- [ ] Define strict bounded signed/authorized inventory-only message framing.
- [ ] Test enrollment/rotation/revocation, session teardown and replay protection.
- [ ] Deploy an explicitly approved authenticated inventory-only service on a private network after firewall/identity review.
- [ ] Remote inference remains blocked pending separate policy review.


## Decisão do laboratório: um único LXC até amadurecer o Worker Manager

- [x] OpenSSL 3.5.9 e **8/8 testes mTLS reais OK no Rocky IA-01** (Python 3.12) em 22/11/2026.
- [ ] Confirmar saída final da suíte geral no IA-01; a execução foi informada, mas não seu resultado final.
- [ ] Implementar framing JSON delimitado, tamanho máximo, versão e ação `inventory.read`, usando somente `127.0.0.1`.
- [ ] Diferenciar coordenador e worker em processos locais, com credenciais temporárias e armazenamento separado para teste (sem daemon persistente).
- [ ] Testar negações/replay, revogação de pin, rotação, timeouts e isolamento; não autorizar comandos/execução remota.
- [ ] Medir RAM, disco, VRAM e concorrência antes de propor aumento do LXC.
- [ ] **Marco para pedir novos LXCs**: protocolo autenticado validado no Rocky/CI, segurança das ações read-only, instaladores por papel, firewall e rollback documentados, perfil de recursos fundamentado em métricas. Enviar instruções e dimensionamento ao operador quando cumprido, antes de implantar outros contêineres.

Não solicitar novos LXCs, GPU extra ou alteração Proxmox enquanto houver somente trabalho de protocolo, API local e autenticação.


## Task Manager 0.1.7-lab (Issue #10)

- [x] Receber uma tarefa versionada com ID, prompt fixo, provedor Ollama local e limites de tokens/saída.
- [x] Separar estado do provedor, resposta recebida e avaliação dos critérios (`acceptance_failed` vs `static_passed_review_required`).
- [x] Salvar resposta e trilha de até 5 avaliações com hashes e tempos em SQLite isolado.
- [x] Avaliação determinística somente AST do perfil Task #001, sem executar código gerado.
- [x] Fixture de regressão com a primeira resposta incorreta do Qwen.
- [ ] Teste da suíte completa no CI e no IA-01 nesta branch.
- [ ] Avaliar requisitos arbitrários fornecidos pelo operador sem aceitar critérios sugeridos pela própria IA.
- [ ] Executor sandbox com tempo/memória/CPU e sem rede, com testes adversariais externos ao prompt.
- [ ] Loop de correção supervisionado e limites de tentativas.
- [ ] Integração Git segura, aprovação humana e revisão cruzada.
- [ ] Integração com workers autenticados quando a etapa do Issue #5 amadurecer.


## 0.1.8-lab — functional acceptance with fail-closed sandbox (Issue #10)

- [x] Independent deterministic worker-ID oracle with >130 edge-case inputs unrelated to model-authored unit tests.
- [x] Explicit `tasks verify --confirm-untrusted-execution`, separate functional status and mandatory human review.
- [x] Experimental bubblewrap-only runner: non-root, user/network/PID/IPC/UTS namespaces, readonly mounts, limits and timeouts.
- [x] Fail closed when isolated runtime unavailable; system and user installers blocked in experimental branch.
- [ ] CI tests and Rocky IA-01 preflight/homologation of an actual bubblewrap execution, with no change to kernel restrictions.
- [ ] Security review of sandbox under Proxmox LXC and adversarial attempts at filesystem/network/process escape.
- [ ] Verify independent oracle on both the original failing answer and a correct candidate in an actual sandbox.
- [ ] Approve expansion to additional task profiles only after isolated code evaluation has been shown safe.
- [ ] Approval workflow before Git changes, task retries and multi-worker scheduling.

### Homologação da suíte Task Sandbox — IA-01 (30/11/2026)

- [x] Suíte Python3.12 `unittest discover -s tests -v` no Rocky IA-01: **147 testes, OK**, segundo retorno do operador (1,322s).
- [x] GitHub Actions run #243: 147 testes aprovados.
- [ ] Conferir de forma não invasiva se `/usr/bin/bwrap` existe, é confiável/não-setuid e se usuário `devhub` possui suporte a user namespaces no LXC.
- [ ] Validar isolamento real do bubblewrap, incluindo acesso indevido a rede e arquivos, antes de executar código gerado.
- [ ] Validar caso original incorreto e referência correta dentro do sandbox; aprovação humana permanece mandatória.

### Pré-requisito instalado no IA-01 (30/11/2026)

- [x] `/usr/bin/bwrap` disponível, pacote `bubblewrap-0.6.3-1.el9_8.1.x86_64`, root:root, modo 0755 sem setuid.
- [x] Usuário não-root `devhub` presente (UID/GID 318).
- [ ] Validar preflight do código `task_sandbox` executado como devhub.
- [ ] Executar comando benigno com namespaces reais `bubblewrap` no LXC e verificar que o kernel os permite.
- [ ] Só depois considerar teste funcional da Tarefa #001 com autorização explícita, ainda sem instalar a branch experimental.


### Evidência adicional do IA-01 — namespaces ativos (30/11/2026)

- [x] `task_sandbox.preflight()` como `devhub`: `PREFLIGHT_OK`; binário `/usr/bin/bwrap` e interpretador `/usr/bin/python3.12` aprovados.
- [x] Bubblewrap em processo real não-root: `--unshare-user/net/pid/uts/ipc`, `--cap-drop ALL` e Python isolado concluíram com `NAMESPACES_OK 318 2`.
- [ ] Avaliar com segurança a resposta **conhecida** da Tarefa #001 via `tasks verify --confirm-untrusted-execution` em estado SQLite de laboratório, sem novas permissões nem instalação.
- [ ] Testar também bloqueio real de acesso a arquivos, rede, subprocessos e escape de sandbox antes de generalizar execução de código gerado.
- [ ] Executar a mesma bateria para código de referência correto e examinar estados/histórico; revisão humana obrigatória.


### Task #001 — teste funcional real concluído (30/11/2026)

- [x] Criar tarefa em estado SQLite temporário no IA-01, importar fixture original do Qwen e reprovar triagem AST.
- [x] Executar `tasks verify --confirm-untrusted-execution` como `devhub` com Bubblewrap real: `executed_in_sandbox=true`, `tests_executed=true`, **141 casos, 19 falhas**, `acceptance_failed` e revisão humana mantida.
- [ ] Testar contenção de arquivos, rede, processos e recursos com fixtures adversariais em laboratório sem segredos.
- [ ] Rodar oracle funcional contra implementação correta de referência e verificar status `functional_passed_review_required`.
- [ ] Revisar defesa contra escapes e modos de falha do sandbox; não promover PR #12 para produção enquanto persistirem lacunas.


## 0.1.9-lab — validação positiva e smoke de contenção (PR #13)

- [x] Fixture positiva **revisada e não gerada por IA** para `validate_worker_id`.
- [x] Comando `tasks sandbox-check --confirm-isolation-probe` que executa apenas programa de diagnóstico confiável em Bubblewrap, com as mesmas opções do verificador.
- [x] Controle positivo de socket de loopback do host antes de testar isolamento da rede; sentinela privada temporária de arquivo.
- [x] Verificações de UID, PID, capabilities, RLIMIT, ambiente e diretórios do host não montados.
- [x] Testes unitários da estrutura do comando, autorização, parsing de relatório e fixture de referência.
- [ ] Confirmar GitHub Actions nesta branch.
- [ ] Confirmar 13/13 checks de contenção com Bubblewrap real no IA-01.
- [ ] Confirmar `141/141` casos no IA-01 para referência positiva e estado `functional_passed_review_required`.
- [ ] Segregar oracle e código não confiável em processos diferentes, evitando manipulação/forja de relatório pelo código gerado.
- [ ] Adicionar provas de isolamento sob comportamentos adversariais controlados; revisão formal de segurança antes de qualquer tarefa ou commit autônomo.


### Evidência CI de 0.1.9-lab

- [x] GitHub Actions `tests` run #282, Python 3.12: **159 testes OK**, incluindo 12 testes novos de fixture positiva e prova de contenção.
- [ ] Homologar `tasks sandbox-check --confirm-isolation-probe` como usuário devhub no IA-01: objetivo 13/13.
- [ ] Homologar `tasks verify task-ref-001 --confirm-untrusted-execution` com fixture revisada: objetivo 141/141 e revisão humana obrigatória.


### Resultados reais 0.1.9-lab (30/11/2026)

- [x] Suíte inteira no IA-01: **159 testes, OK**.
- [x] Referência correta revisada `task-ref-001` executada no Bubblewrap: **141/141 casos, nenhuma falha**, triagem estática aprovada e `functional_passed_review_required`.
- [ ] Probe de contenção 13/13: **12/13 observados**, única falha `clean_environment`; **não considerar concluído**.
- [ ] Diagnosticar somente os nomes de variáveis inesperadas/ausentes, preservando falha fechada e sem reconfigurar Proxmox.
- [ ] Depois de resolver ambiente, auditar integridade do oracle separado do código candidato, e testar segurança contra comportamentos adversariais sem segredos.


### Contenção — diferença de ambiente identificada (30/11/2026)

- [x] Diagnóstico real: `clean_environment=false` decorre de **`PWD` como única variável inesperada** (12/13; todas as demais proteções observadas).
- [x] Código revisado para fixar explicitamente `PWD=/work` no Bubblewrap e conferir *nomes e valores exatos* de 4 variáveis, sem exceções abertas.
- [x] Regressões para valores e nomes de ambiente ausentes/alterados, sem reportar conteúdo de variáveis.
- [ ] Confirmar nova suíte CI e repetição `sandbox-check` no IA-01: alvo 13/13.
- [ ] Segregar oracle de código não confiável em processo separado; continuar proibindo execução irrestrita e integração Git automática.


### Homologação da prova de contenção no IA-01 (30/11/2026)

- [x] Suite do módulo `test_sandbox_validation.py`: **20/20 testes OK** no LXC Rocky IA-01, após correção do contrato de `PWD=/work`.
- [x] Smoke real `tasks sandbox-check` como `devhub`: **13/13 verificações aprovadas**, `status=passed`, `clean_environment=true`, listas de nomes divergentes vazias.
- [x] CI da mesma correção: GitHub Actions #321 com **167 testes OK**.
- [x] Teste de referência de código correto em Bubblewrap: 141 casos, zero falhas, revisão humana pendente.
- [ ] Segregar oracle/avaliador e código gerado em processos independentes com julgamento fora do processo não confiável.
- [ ] Validar robustez contra execução adversarial, adulteração de saída, subprocessos, arquivos, rede e limites, sob laboratório supervisionado.
- [ ] Revisar limites do namespace e ameaças do kernel; não tratar smoke como homologação para execução arbitrária nem promover PRs experimentais sem auditoria.


## Operator UX 0.2.0-lab — Central de Modelos (PR #14)

- [x] Console Python 3.12 stdlib com menu por números, largura legível, tabelas e cor opcional em terminal.
- [x] Busca Hugging Face e modelos locais curados, leitura de GPUs, inventário Ollama e recomendação por tarefa.
- [x] Prova de conceito de pesquisa de modelos `:free` na OpenRouter por API oficial **somente metadados**; rótulos de preço zero e licença não verificada.
- [x] Downloads por `models preflight/install`, duas autorizações literais; exclusão por `models delete` com confirmação do tag completo.
- [x] Modelo escolhido persistido; seleção automática **heurística** para prompts locais com aprovação `SIM`; sem API cloud ou fallback pago.
- [x] Testes unitários de interface, ações destrutivas, ausência de cloud, schema/custo em resultados externos.
- [ ] Confirmar CI e experiência do console diretamente no IA-01, sem instalação global.
- [ ] 0.2.1: ampliar descoberta oficial de tags Ollama, mostrar progresso real, benchmark comparativo, compatibilidade RAM/VRAM/disco e licenças confirmadas.
- [ ] 0.2.2: execução supervisionada em provedores de modelos abertos na nuvem, com cofre de segredos, consentimento por prompt, política de custo e limites/fail-closed.
- [ ] 0.2.3: integração opt-in de modelos pagos/assinaturas oficiais e APIs pagas, quotas por projeto e custo zero como padrão.
- [ ] 0.3: roteador por capacidade, qualidade, velocidade, latência, privacidade e custo, com explicação do motivo e override humano.
- [ ] 0.4: painel web e workers remotos autenticados, após maturação de segurança. Documento: `docs/operator-console-0.2.0.md`.


### Evidência CI Console

- [x] GitHub Actions #351, **199 testes OK**, 25 testes `test_operator_console` e 7 testes `test_cloud_catalog`.
- [ ] Operador testar menu, listagem, recomendações, seleção e prompt local com IA-01 em um `--state` separado.
- [ ] Operador validar preflight e escolher se autoriza download real de um modelo novo; não fazer download automaticamente.
- [ ] Testar pesquisa cloud com token livre apenas para metadados; inferência cloud continua desativada até nova autorização/implementação.


## Revisão de direção — pesquisa de IAs feita por IA, não pelo operador (01/12/2026)

**Decisão:** o usuário informa apenas seu objetivo, restrições de hardware, privacidade e custo. Um serviço `AI Scout` do DevHub formula pesquisas, consulta vários catálogos e produtores oficiais, deduplica ofertas, valida evidências e recomenda. A experiência atual com busca manual Hugging Face/OpenRouter deve virar modo secundário, não a interface padrão.

- [ ] Primeira entrega AI Scout 0.2.1: `Descobrir automaticamente para minha tarefa`, pesquisa multiorigem (incluindo Ollama, Hugging Face, ModelScope e provedores hospedados), critérios gerados por LLM local, verificações e fontes datadas.
- [ ] Aceitar opcionalmente **pistas estruturadas geradas pelo ChatGPT** ou outro assistente como dados não confiáveis, usando JSON schema e validação; não executar comandos nem visitar URLs arbitrárias por indicação de IA.
- [ ] Normalizar modelo-versão-quantização-oferta; separar `open source`, `open weights`, `free tier`, `paid`, e `unknown` com evidências verificáveis.
- [ ] Ranking objetivo por hardware, latência, testes de qualidade, licença, disponibilidade, privacidade e custo; explicar recomendação em linguagem natural e pedir autorização somente para ações de risco/custo.
- [ ] Seguir com modelos locais e cloud abertos; preparar conectores pagos sem habilitar execução, credenciais nem orçamento além de US$ 0.
- [ ] AI Scout é parte da arquitetura maior de orquestração multiagente, não um desvio do objetivo original.
- [x] Especificação da próxima fase em `docs/ai-driven-model-discovery.md`, incluindo produto, segurança e critérios de aceite.


### AI Scout 0.2.1-lab — pesquisa automática com política verificável

- [x] Escolha arquitetural: IA interpreta objetivo em JSON restrito; consultas e políticas são determinísticas; sem agente de scraping genérico.
- [x] Comando `models research`, modo offline, seleção de fontes aprovadas e estado SQLite sem objetivo textual.
- [x] Consulta de Hugging Face, ModelScope OpenAPI oficial, OpenRouter `:free` somente metadados e inventário local Ollama.
- [x] `--scout-model` autorizado em HTTP loopback, sem credenciais/uso cloud; retorno JSON restrito e fallback determinístico.
- [x] `--leads-file` com formato versionado de pistas criadas por ChatGPT, sem requisições para URLs fornecidas pela IA.
- [x] Opção 11 da Central de Modelos para pesquisa automática por objetivo, sem precisar de nomes de modelos.
- [x] Testes automatizados de interfaces, privacidade, validação de dados, proveniência e fail-closed.
- [ ] Validar consultas oficiais ao vivo no IA-01, inclusive o esquema ModelScope e possíveis limitações de rede.
- [ ] Enriquecer licença com verificação de arquivos de modelo, dimensionamento quantizado e benchmarks locais.
- [ ] Criar conectores adicionais só após avaliar custo-benefício e estabilidade das APIs.
- [ ] Cloud open models somente com política de dados, cofres de credenciais e orçamento explícito; modelos pagos permanecem desativados.
- [ ] Integrar Scout ao orquestrador: roteamento de tarefas, validação de resultados e revisão multiagente, mantendo o bloqueio de oracle para código não confiável.


### Marco de CI AI Scout

- [x] GitHub Actions #394: **223 testes OK**, dos quais 20 para AI Scout, sem regressões.
- [ ] Smoke IA-01 de `models research --offline` e consulta pública oficial às fontes aprovadas.
- [ ] Confirmar que respostas externas com esquema diferente da expectativa são reportadas, sem falsa recomendação.
