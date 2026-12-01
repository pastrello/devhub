# Project state — 0.1.0 PoC

Implemented: per-user CLI installer; static provider inventory and executable presence detection; live Ollama model listing and explicit pull/generation; optional unauthenticated LiteLLM catalog endpoint; deterministic local selection; zero-additional-cloud-cost deny policy; SQLite discovery snapshots and action/status audit.

Evidence: 13/13 unit tests passed in Python 3.13.5 in the development container; bash -n passed. No real provider, GPU, Rocky 9/10 installation, authentication, API billing or network integration validated. No charges incurred by these tests. Installer and Python 3.12 runtime pending lab validation.

Not implemented: hardware detection, live catalog harvesting, automatic local model installs, provider onboarding, cloud CLI execution, paid budget accounting, benchmarks, intelligent routing, Git project access, portal, worker isolation, PostgreSQL, multi-agent scheduling.

Next safe test: non-root installation on Rocky; doctor/discover; verify a known local Ollama tag with plan then run. Do not enable cloud until permissions, quotas and billing are verified. SQLite is temporary for PoC; PostgreSQL remains the distributed design target.

## Laboratório GPU informado em 2026-11-22

O operador informou Proxmox VE 9, LXC Rocky Linux 9 e RTX 3060 Ti 8 GB, driver NVIDIA 620.73.04. `nvidia-smi` funciona dentro do contêiner, mas inferência GPU ainda não foi homologada. Um bootstrap experimental de Ollama e guia foram propostos em branch `feat/lxc-rocky9-ollama-lab` (PR pendente de revisão/merge). Prioridade explicitada: DevHub Engine Manager deve descobrir e instalar motores, pesquisar/baixar modelos, inventariar hardware e gerenciar lifecycle sem exigir CLI manual. Root apenas para instalação de serviços; execução dos agentes e motores sem root. O bootstrap foi validado somente por bash -n em ambiente de desenvolvimento não-Rocky, sem download nem instalação real.


## Incidente de homologação de inferência — 2026-11-22

O operador executou `bootstrap-ollama-lxc.sh --install` com serviço systemd ativo e download `qwen3:4b` bem-sucedido; a inferência devolveu HTTP 500 com `llama-server binary not found`. Causa imediata confirmada pelo erro: runtime não localizado nos caminhos esperados. A razão exata (pacote upstream incompleto versus extração/localização) ainda não foi comprovada. Corrigido o bootstrap para validar também `/usr/lib/ollama/llama-server`; criado reparo com download em staging e backup/rollback. Requer testes reais antes de merge. Nenhuma evidência de inferência GPU bem-sucedida ainda.

## Homologação inferência GPU — 2026-11-22

Operador confirmou `ollama run qwen3:4b` com resposta OK e `ollama ps` com `100% GPU`, runner `llamacpp`, contexto `4096`, consumo ~3.2 GB. NVIDIA RTX 3060 Ti reportou 3207/8192 MiB de VRAM. Primeiro teste de inferência GPU **APROVADO no laboratório IA-01**. Ainda não comprovamos causa raiz ou ação exata que eliminou erro anterior de `llama-server` nem a execução do CLI DevHub como usuário não-root. Evidência: `docs/evidence/2026-11-22-ia01-qwen3-gpu.md`. Manter PR #1 em draft até validação de instalador/segurança; não confundir inferência Ollama bem-sucedida com conclusão do Engine Manager.

## Engine Manager 0.1.1 — atualização em branch de laboratório

Implementado em `feat/lxc-rocky9-ollama-lab`: catálogo local curado de motores (Ollama suportado, LiteLLM inventário, llama.cpp/vLLM planejados); catálogo curado de modelos pequenos com busca e recomendação por tarefa; inventário NVIDIA por `nvidia-smi`; Ollama API version/tags/show/ps/pull/delete; inferência local curta; autorização explícita antes de download/exclusão/teste; instalador system-wide root -> runtime isolado devhub, diretório de releases e rollback; preservado instalador por usuário.

Validação de desenvolvimento: 29/29 testes unitários usando mocks e `bash -n` de instaladores no container de desenvolvimento (Python 3.13.5). Não houve execução dos novos recursos no LXC nem GitHub Actions comprovado. **Não** foram implementados busca dinâmica na web, benchmarks comparativos, descoberta autônoma de novos motores, download de motores pelo próprio aplicativo, instalação distribuída ou provedores cloud pagos.

Próxima evidência requerida: instalar `install-system.sh` no Rocky 9, validar `devhub gpu`, `engines status`, `models installed/search/test` com Ollama local. O Ollama qwen3:4b já foi homologado manualmente no LXC; esse fato é independente dos novos comandos do DevHub.


## DevHub 0.1.2 — pesquisa oficial e estimativa de adequação (branch de laboratório)

Criada branch `feat/model-discovery-0.1.2` a partir da branch Rocky 9 LXC, como evolução revisável (sem alterar main). Adicionado `online_catalog.py`: pesquisa pública na API Hugging Face, leitura de releases do GitHub oficial dos motores Ollama, llama.cpp, vLLM e LiteLLM, hosts/endpoints fixos, sem credenciais/proxies/redirects e resposta limitada a 1 MiB. CLI: `models online`, `models fit`, `engines releases`. Snapshots armazenados em SQLite para inspeção. Instaladores preparados para copiar o novo módulo e atualizar a versão 0.1.2.

Testes locais: 41/41 unitários (Python 3.13.5), e `bash -n` dos instaladores; fixtures simuladas, sem consulta web real e sem instalação no LXC. O operador havia confirmado testes do 0.1.1 em IA-01, mas **não** houve homologação da versão 0.1.2.

Status: catálogo online **somente descoberta**, não instala automaticamente resultados do Hugging Face; a lista curada de tags Ollama permanece a única permitida para download. Verificações de VRAM/disco são aproximadas, sem benchmark de qualidade ou consumo real. Pesquisa na biblioteca web oficial do Ollama, downloads/atualizações de motores, dependências/licenças automatizadas e múltiplos workers com autenticação seguem pendentes.

Segurança: nenhum recurso cloud pago ativado, nenhuma alteração no serviço Ollama existente, orçamento extra inicial US$ 0.


## 0.1.3 — Oficial Ollama Registry Preflight (branch de trabalho)

Implementado em `feat/registry-preflight-0.1.3`: `ollama_registry.py` com validação de tags locais, consulta pública read-only ao registry.ollama.ai, validação da estrutura de camadas e hashes SHA256, cálculo de tamanho dos blobs e estimativa de espaço em filesystem explicitamente informado. Adicionados comandos `devhub models preflight TAG --storage-path PATH` (guarda plano com validade de uma hora) e `devhub models install TAG --confirm-download --license-reviewed --trust-local-endpoint` (consulta de novo manifesto; rejeita mudança, orçamento de disco insuficiente, endpoint remoto, aprovação ausente ou tag divergente). Valida após download que o modelo aparece em Ollama /api/tags. Instalação dos novos componentes adaptada em `install.sh` e `install-system.sh`; versão 0.1.3.

Validação: 15 testes de unidade do parser/preflight em ambiente Python local; testes adicionais de CLI versionados no GitHub para executar no CI. *Não* foi efetuado download real da API pública do registry neste ambiente e não há homologação real de 0.1.3 no LXC IA-01. O operador confirmou a versão 0.1.1 e a inferência GPU do Ollama. Consulta remota pode requerer autenticação do registry ou usar uma lista de manifestos não suportada pelo parser; o programa deve falhar fechado nessas situações.

Ainda não implementado: descoberta web oficial completa de tags Ollama, conversão confiável HF -> Ollama, resolução multi-plataforma de manifestos, revisão automática de licença/arquivos/quantização, atualização administrativa de motores, workers remotos autenticados, controle de filas PostgreSQL e benchmarks comparativos. Nenhuma despesa adicional autorizada.


## 0.1.4 — Worker local, benchmark e wizard

Operador confirmou no IA-01 `devhub models test qwen2.5-coder:3b --trust-local-endpoint` com `status:ok`, resposta `OK`, `runner_size_vram_bytes:2163568803`, RTX 3060 Ti 8192 MiB (5615 MiB livres durante snapshot); `models running` e `ollama ps` estavam vazios na observação posterior. Isso confirma inferência local e telemetria parcial; a lista vazia é compatível com unload por `keep_alive`, sem causa exata demonstrada. Não se deve classificar esta segunda observação como falha GPU. A primeira inferência GPU comprovada com `100% GPU` foi Qwen3 4B.

Implementada em `feat/local-worker-benchmark-0.1.4`: módulo `local_worker.py`; `devhub workers local` inventário sem registro remoto, `models benchmark` com limites fixos e `keep_alive` finito, resultado persistido em SQLite com métricas da API do Ollama, `devhub wizard` interativo (sem compras, downloads implícitos ou privilégios). Instaladores atualizados para módulo novo e versão 0.1.4. Testes novos adicionados para autorização e telemetria, aguardando validação completa em CI e LXC real. Os dois PRs de base seguem draft até homologação.

Ainda não implementado: servidor de worker remoto, autenticação mTLS, comunicação segura entre LXCs, pesquisas web interativas ricas, benchmarks com controle de qualidade e repetição, registro automático de novos motores, portal web.

## IA-01 — homologação 0.1.4 confirmada em 2026-11-22

Operador enviou `devhub --version=0.1.4`, `workers local` detectando RTX 3060 Ti 8192 MiB, Ollama 0.40.17 e modelos `qwen2.5-coder:3b`/`qwen3:4b`. `models benchmark qwen2.5-coder:3b --trust-local-endpoint --keep-alive 5m` retornou resposta válida, 112,73 tokens/s geração, 554,98 tokens/s avaliação do prompt, total 2,6702 s, carga do modelo 2,2583 s, 36 tokens gerados, 2.163.568.803 bytes reportados tanto em size quanto size_vram. `models running` confirmou modelo em memória após execução, expiry 2026-11-23 01:07 UTC. Evidência: `docs/evidence/2026-11-22-ia01-qwen25-coder3b-benchmark.md`. A GPU foi inferida da telemetria reportada e do teste local; métricas não substituem benchmark estatístico. O wizard interativo não foi homologado nesta evidência.


## 0.1.5 — Worker Registry passivo

Implementado na branch `feat/worker-registry-0.1.5` a partir da 0.1.4 homologada: `worker_registry.py` com manifesto versionado `schema:1`, ID explícito, horário UTC, sistema, arquitetura, dados Ollama e GPUs, formatos estritos e limite de arquivo de 32 KiB. `devhub workers snapshot --id` exporta inventário local sem registro; `enroll-local`, `import-file` com confirmação explícita, `list`, `show`, `forget` gerenciam metadados SQLite. Reclassificação de snapshots com mais de 900 segundos como `stale_snapshot`. Importação nunca autoriza execução remota, não abre portas nem grava credenciais.

Evidência de laboratório existente: 0.1.4 `workers local`, `models benchmark` e `models running` homologados com Qwen2.5-Coder 3B e RTX 3060 Ti, descrita em `docs/evidence/2026-11-22-ia01-qwen25-coder3b-benchmark.md`. Novos testes de 0.1.5 foram escritos e versionados; execução completa do CI, o instalador 0.1.5 no LXC e importação real de segundo worker permanecem pendentes.

NÃO implementado: registro remoto autenticado, heartbeat/TTL de conectividade real, job scheduler, sincronização de modelos, invocação de APIs externas, gerenciamento de serviços nos workers, mTLS/PSK e quotas distribuídas. O cadastro não deve ser representado como autorização de tráfego ou cluster funcional.


## DevHub 0.1.5.1 — hotfix SQLite no comando workers show

Operador confirmou `workers enroll-local --id ia-01 --confirm-enroll` e `workers list` funcionando (worker IA-01, 2 modelos, 1 GPU, snapshot recente). O comando `workers show ia-01` falhou com `sqlite3.ProgrammingError: Error binding parameter 2: type 'dict' is not supported`. Causa: `worker_registry.show` devolvia objeto em `out['status']`, e `main` encaminhava o dicionário para a coluna TEXT da tabela de auditoria. A resposta agora usa `status: ok` e `worker: {...}`; a camada comum de auditoria normaliza estados não-textuais para `ok`. Dois testes de regressão reproduzem o comando com SQLite real em memória temporária e protegem contra regressões futuras. Release identificada como 0.1.5.1 em `devhub --version`, apenas na branch de laboratório. **Não requer recriação do banco ou cadastro já existente**. Execução da suíte no LXC ainda pendente.


## Validação de testes 0.1.5.1 — IA-01

O operador confirmou que `python3.12 -m unittest discover -s tests -v` terminou com `OK` no laboratório. Isso valida a suíte de testes disponível na árvore de trabalho do IA-01, conforme relato do operador; quantidade exata e execução no GitHub Actions não foram informadas. **A execução pós-hotfix de `devhub workers show ia-01` ainda não foi demonstrada neste registro**. A raiz do checkout no contêiner é **`/software/devhub`** (não `/root/software/devhub`); utilizar esse caminho nos próximos comandos. A instalação global em `/opt/devhub` e o estado em `/var/lib/devhub` são caminhos distintos e não foram alterados por essa correção documental.

## IA-01: Worker Registry 0.1.5.1 homologado

O operador confirmou `devhub --version` retornando `0.1.5.1` e `devhub workers show ia-01` retornando `status: ok` sem exceção SQLite. O manifesto cadastrado é `schema=1`, `worker_id=ia-01`, `hostname=IA-01`, arquitetura `x86_64`, Ollama `0.40.17`, modelos `qwen2.5-coder:3b` e `qwen3:4b`, GPU `NVIDIA GeForce RTX 3060 Ti` (8192 MiB, driver 620.73.04). Snapshot `observed_at=2026-11-23T01:18:05.242914+00:00`, `age_seconds=382`, `freshness=recent_snapshot`, `remote_execution=disabled`, `trust=metadata_only_unverified`. A suíte `python3.12 -m unittest discover -s tests -v` foi relatada como OK anteriormente. Conclusão: worker registry local, persistência do snapshot, auditoria de texto e consulta `show` homologados; sem comprovação de comunicação remota ou identidade autenticada. Checkout `/software/devhub`.


## Identidade criptográfica para Worker Manager — branch de segurança

Após confirmação do operador, o DevHub 0.1.5.1 foi homologado no IA-01: `workers show ia-01` devolveu `status: ok`, manifesto com 2 modelos e RTX 3060 Ti 8 GiB; testes unitários completos reportados `OK`. Documento de arquitetura mTLS iniciado em `docs/adr/0001-worker-mtls.md`, código experimental `worker_mtls.py` e testes `tests/test_worker_mtls.py` na branch `feat/worker-mtls-security-foundation`, derivada da 0.1.5.1. O código exige TLS 1.3, certificados dos dois lados, SAN por worker e fingerprint aprovado por operador, e só autoriza metadados de inventário/saúde.

**Este código não possui listener, servidor, cliente nem integração ativa com DevHub CLI; não está homologado em rede e não deve ser instalado em produção.** Nenhum firewall, Ollama, driver, porta, certificado ou segredo foi modificado. Execução dos novos testes TLS no IA-01 e integração real mTLS permanecem pendentes. Cadastro de snapshots continua sem autenticação.


## Hotfix mTLS — correção da política remote_execution em 2026-11-22

No IA-01, o operador executou `python3.12 -m unittest discover -s tests -p 'test_worker_mtls.py' -v`: 14 testes, 12 OK e 2 FAIL (`test_post_handshake_peer` e `test_valid_pinned_identity_only_allows_inventory`). Causa: `verify_worker_identity` devolvia string `remote_execution: 'disabled'` enquanto a autorização exigia booleano `remote_execution is False` e um teste esperava `False`. Corrigido `worker_mtls.py` para emitir booleano `False` nas identidades mTLS; registros passivos do worker existentes continuam usando texto e seguem sem autoridade. Adicionado teste de regressão rejeitando valor textual `'disabled'`, numérico 0 e booleano True na autorização. Nenhuma porta, certificado ou serviço alterado. **A correção ainda aguarda resultado da suíte no IA-01**; tentativa de executar no ambiente de desenvolvimento via clone GitHub indisponível por DNS.


## Teste de handshake mTLS real em loopback — branch 0.1.6 experimental

O operador concluiu **15/15 testes unitários da política mTLS no Rocky IA-01** (`python3.12 -m unittest discover -s tests -p 'test_worker_mtls.py' -v` com OK). Derivada a branch `feat/worker-mtls-loopback-0.1.6` da `feat/worker-mtls-security-foundation`. Criados `tests/test_worker_mtls_loopback.py`: testes de integração com OpenSSL emitindo CA, servidor e certificados de worker temporários com EKUs e SANs explícitos; socket apenas em `127.0.0.1` com porta do kernel, TLS 1.3, pin SHA256 e checagem da política somente de leitura. Oito cenários (1 aceitação, 7 recusas) **8/8 OK** em Python 3.13.5/OpenSSL 3.5.5 de desenvolvimento; CI passa a exigir `openssl version` para não ignorar testes silenciosamente. **Não há ainda comprovação desta nova suíte no Rocky IA-01** nem teste de rede entre hosts. Nenhum daemon, serviço, token, PKI persistente, download ou configuração de firewall ativados. DevHub instalado no IA-01 permanece 0.1.5.1.


### CI confirmado para a branch de handshake real

GitHub Actions `tests` executou no commit `5249948a0999047a7b7d2f3a02bd842b6c66cbb2`, run #161 / ID `45097214967`, no Ubuntu runner com Python 3.12.16: **111 testes, OK**. Os oito casos reais de `test_worker_mtls_loopback` aparecem como `ok`, sem skip, e a etapa `bash -n` passou. O executável OpenSSL também foi verificado. CI: https://github.com/pastrello/devhub/actions/runs/45097214967 . Ainda é obrigatório testar o mesmo cenário no IA-01 Rocky 9 antes de aprovar o transporte para rede interna.

## Decisão de laboratório — IA-01 como coordenador e worker (2026-11-22)

O operador confirmou no IA-01: OpenSSL **3.5.9** (29/09/2026), Python 3.12 e **8/8 testes de handshake mTLS real em loopback OK** (`Ran 8 tests in 0.094s`), abrangendo identidade válida, ausência de certificado, CA inválida, SAN inválida, pin inválido, hostname incorreto e TLS 1.2. Também informou ter iniciado a suíte completa `python3.12 -m unittest discover -s tests -v`, mas **não informou a linha final/total dessa execução**, portanto não atribuir resultado a ela ainda. No GitHub Actions houve `111 tests OK` no commit anterior; isso é evidência de CI, não da execução completa no Rocky.

**Decisão explícita:** utilizar **somente o contêiner IA-01** (`/software/devhub`) como laboratório de coordenador e workers simulados em processos/sockets locais, com loopback `127.0.0.1` e isolamentos de estado/credenciais de teste. Não pedir nem provisionar novos LXCs, GPUs, instalações do Ollama ou dependências no Proxmox neste momento. A instalação operacional do DevHub permanece `0.1.5.1`; usar branch experimental apenas no checkout para testes. Nenhuma porta não-loopback, serviço de rede persistente ou API Ollama externa sem autorização.

Aumentar RAM/disco **apenas se medição demonstrar necessidade** (uso real, dados, logs, modelos, contextos e picos), preservando snapshot e checando cgroups/LXC e espaço do Ollama/DevHub antes de alterar recursos. Não presumir que o laboratório com uma GPU simula paralelismo real de vários nós.

**Marco para recomendar novos contêineres**: protocolo de inventário autenticado com framing/limites, integração local coordenador↔worker real, testes negativos para replay/revogação/rotatividade, TLS e hostname verificados fim a fim, documentação de instalação por função, ausência de exposição do Ollama, benchmark/limites dimensionados, rollback seguro, CI e IA-01 aprovados. Somente então apresentar ao operador proposta concreta de separar coordenador (sem GPU obrigatória) e workers de inferência (GPU opcional por função), tamanhos de RAM/disco dimensionados por métricas, rede e firewall, instalação automatizada e modelos recomendados; solicitar aprovação antes de mudanças. Manter Issue #5 como controle desse marco.


## Task #001 — Primeiro teste de tarefa de geração de código

O operador enviou ao DevHub `run "$TASK" --provider ollama --trust-local-endpoint` com `--approve-local qwen2.5-coder:3b`; obteve `status: ready`, `provider: ollama` e código Python gerado, confirmando o caminho CLI → modelo local → resposta. **Qualidade reprovada** em análise estática: `isalnum()` rejeita hífens (ID `ia-01` é indevidamente falso), limitação indevida a um hífen, IDs com pontos classificados como válidos nos testes, letras maiúsculas aceitas e somente dois métodos unittest de três solicitados. Evidência: `docs/evidence/2026-11-22-task001-worker-id-quality.md`. Não foi executado código arbitrário: somente gerado texto. Não confundir `status=ready` com aprovação da tarefa. Criado Issue #10 para Task Manager com critérios independentes, avaliação objetiva, sandbox e revisão antes de qualquer commit. IA-01 permanece o único laboratório; mTLS remoto continua experimental.


## 0.1.7-lab — Task Manager Fase 1, tarefa #001

O operador executou a primeira tarefa real (`qwen2.5-coder:3b`) no DevHub: houve inferência e resposta, porém o código gerado tem problemas semânticos visíveis (`isalnum()` rejeita hífen, hífens múltiplos indevidamente rejeitados, exemplo com ponto marcado válido e apenas dois testes quando eram pedidos três). A evidência textual está em `docs/evidence/2026-11-22-task001-worker-id-quality.md`. Originou-se o Issue #10.

Criada branch `feat/task-manager-0.1.7-lab`, baseada no laboratório mTLS, com `task_manager.py` e comandos `tasks create|evaluate|run|show|list`. Primeiro perfil versionado `worker-id-validator-v1`, modelo Ollama local explícito, aprovação obrigatória, nenhuma execução do código gerado, histórico de até 5 tentativas e SHA256 da saída; critérios AST estáticos independentes da saída da IA. Capturada a resposta do usuário em fixture `tests/fixtures/task001-original.json` para regressão que deve reprovar. A execução ao vivo no IA-01 e CI para esta branch ainda precisam ser comprovados; instalação em `/opt/devhub` deve permanecer 0.1.5.1 até homologação explícita.

Escopo deliberadamente restrito: somente uma tarefa-padrão aceita; `static_passed_review_required` não equivale a passar testes. Não há sandbox, execução de scripts/pytest, revisões por outra IA, edição Git, persistência PostgreSQL nem distribuir trabalhos entre workers. Próximo passo: executor isolado e testes adversariais independentes (Issue #10), enquanto rede/autenticação de workers segue Issue #5.


### Task Manager: CI aprovado, homologação no IA-01 pendente

GitHub Actions run #192 / ID `45104026687` concluiu com **132 testes OK**, incluindo **21 testes** `test_task_manager` na branch experimental (Python 3.12 Ubuntu). Teste da fixture real da Tarefa #001, comandos CLI com SQLite temporário, recusa de endpoint remoto e não execução de código gerado foram exercitados. Evidência: `docs/evidence/2026-11-23-task001-manager-acceptance.md`. Os commits posteriores são apenas refinamentos da fixture original, limite de resposta persistida e documentação, cuja nova execução de CI deve ser verificada. A versão operacional de `/opt/devhub` continua 0.1.5.1; nenhuma instalação da versão de laboratório foi solicitada ao operador.


## 0.1.8-lab — Gated functional testing (branch only)

O operador solicitou prosseguir após a Fase 1 do Task Manager; implementada em `feat/task-sandbox-gated-0.1.8`, derivada de `feat/task-manager-0.1.7-lab`. A versão operacional no IA-01 continua **0.1.5.1**; nenhuma instalação foi realizada. Novo módulo `task_sandbox.py` somente com `bubblewrap` e isolamento Linux, `task_sandbox_oracle.py` com casos funcionais adversariais independentes e comando `tasks verify ID --confirm-untrusted-execution`. O estado funcional é separado de status do provedor, análise estática e aprovação humana. Sem bwrap, com root, ou quando namespaces falharem, nenhuma execução desprotegida é permitida; status inconclusivo não é aceitação. A branch bloqueia instaladores para impedir substituição acidental da versão operacional. Código e testes estão no PR #12, **homologação real do sandbox no IA-01 pendente**. O único LXC continua IA-01; não foram criados serviços, portas, certificados ou alterações de kernel.


### CI confirmado — Task Manager 0.1.8-lab

GitHub Actions `tests` run **#239 / 46346108070** (commit `278e5809ce96e6365fa3076279ea5d442c84afe2`) terminou com **147 testes OK** no runner Ubuntu/Python 3.12, incluindo **15 casos de `test_task_sandbox`** que testam fail-closed, bloqueio de root e de binário bwrap falso no PATH, comando com namespaces obrigatórios, validação de relatório, estados e recusa dos instaladores experimentais. `bash -n` dos instaladores também passou. Evidência: `docs/evidence/2026-11-30-task-sandbox-ci.md`.

**Ainda não houve execução real de código gerado dentro de bubblewrap no IA-01 ou no CI.** Os testes usam mocks para o subprocesso e não comprovam isolamento real contra código hostil. Em caso de falha do namespace no LXC, manter bloqueio; não habilitar privilégios. IA-01 é o único laboratório, e DevHub global permanece em 0.1.5.1.

### Homologação IA-01 — 147 testes automatizados (30/11/2026)

O operador executou no LXC Rocky Linux IA-01 a suíte `python3.12 -m unittest discover -s tests -v` da branch experimental Task Sandbox 0.1.8-lab, informando resultado final `Ran 147 tests in 1.322s — OK`. Confirmada homologação da suíte automatizada nesse LXC, adicional ao GitHub Actions run #243 (147 testes). **Ainda não há evidência de `command -v bwrap`, permissões reais do executável, suporte a user namespaces no LXC ou execução de candidato dentro de bubblewrap.** Não habilitar execução funcional até checagem não invasiva do pré-requisito; nenhuma alteração em sysctl, privilégios, instalação ou serviços. A versão operacional instalada continua sendo considerada 0.1.5.1, conforme último dado validado; checkout experimental em `/software/devhub`.

### IA-01 — bubblewrap instalado, isolamento ainda não comprovado (30/11/2026)

Operador informou: `command -v bwrap` → `/usr/bin/bwrap`; `rpm -q bubblewrap` → `bubblewrap-0.6.3-1.el9_8.1.x86_64`; `ls -l /usr/bin/bwrap` → `-rwxr-xr-x 1 root root 78112 Oct 20 13:48 /usr/bin/bwrap`; `id devhub` → `uid=318(devhub) gid=318(devhub) groups=318(devhub)`. Isso confirma presença do pacote e propriedade/permissões sem setuid, compatíveis **em princípio** com o gate de binário da versão 0.1.8-lab. **Não comprova** que o LXC permite `--unshare-user --unshare-net --unshare-pid`, nem que o isolamento real funcionou. Próximo passo: preflight `task_sandbox.preflight()` como devhub e um comando benigno em bwrap com namespaces, sem código gerado; não alterar sysctl, user namespace config, privilégio do contêiner nem instalar experimental.


### IA-01 — preflight e namespaces reais aprovados (30/11/2026)

O operador executou `runuser -u devhub -- /usr/bin/python3.12 -c 'import task_sandbox; ... task_sandbox.preflight()'` no checkout `/software/devhub`. Saída: `PREFLIGHT_OK`; `Bubblewrap: /usr/bin/bwrap`; `Python: /usr/bin/python3.12`. Executou também como usuário `devhub` um comando benigno `/usr/bin/bwrap` com `--unshare-user --unshare-net --unshare-pid --unshare-uts --unshare-ipc --die-with-parent --new-session --cap-drop ALL --clearenv`, montagens isoladas e Python `-I -S -B`, obtendo `NAMESPACES_OK 318 2`. Isso comprova preflight real e criação de namespaces sem alterar configurações Proxmox/LXC. **Não comprova resistência a escapes, isolamento de filesystem/rede sob ataques, nem execução do oracle funcional para código da IA.** Próxima prova de conceito restrita à Tarefa #001 importada de fixture: execução opt-in `tasks verify` como `devhub` e com SQLite descartável; sem instalar versão experimental e sem confiar em respostas geradas. PR #12 permanece draft e 0.1.5.1 operacional preservada.


### IA-01 — primeira execução funcional Task #001 com Bubblewrap real (30/11/2026)

O operador importou a resposta original e incorreta do Qwen para um estado SQLite descartável `$LAB`, pertencente a `devhub` (UID 318), com `tasks create --id task-001 --model qwen2.5-coder:3b` e `tasks evaluate task-001 --response-file .../tests/fixtures/task001-original.json`. Triagem AST: `acceptance_failed`; assinatura da função aprovada, porém somente 2 métodos unittest de 3 exigidos, regex oficial não encontrada, `fullmatch` ausente. SHA256 de código informado: `f4ef046222c44567b76f77524b4f38fd00e0d2b0101e56876343898b244152fd`.

O operador executou **`tasks verify task-001 --confirm-untrusted-execution`** via `runuser -u devhub`. Saída real: `task_status=functional_evaluated`, `generated_code_executed=true`, `functional_status=failed`, `acceptance_status=acceptance_failed`, `executed_in_sandbox=true`, `tests_executed=true`, `total_cases=141`, `failed_cases=19`, `reason=independent_cases`, `human_review_required=true`. Exemplos de falsos negativos: `ia-01`, `ia--01`, `a-b-c`, `123-456-7890`; falsos positivos: `ABC`, `abcDEF`, `Ü`, `á`. **Primeiro teste funcional real da fixture conhecida no sandbox do LXC aprovado como fluxo de execução e detecção de falhas.** Sem nova inferência Ollama, sem instalar a branch, sem commit automático.

Limite: um oracle rodar com sucesso no Bubblewrap **não comprova isolamento contra código hostil, escapes, leitura de filesystem host ou rede**. Próximos critérios: testes adversariais de contenção, validação de um candidato funcionalmente correto e revisão de segurança; manter PR #12 draft e instalação operacional 0.1.5.1 intacta.


## 0.1.9-lab — fixture positiva e prova de contenção controlada (PR #13)

A partir do primeiro teste funcional real Task #001 (**141 casos; 19 falhas** na saída incorreta do Qwen, Bubblewrap funcional no IA-01), criada branch `feat/task-sandbox-validation-0.1.9`. Inclui:
- `tests/fixtures/task001-reference.json`: código de referência revisado, **não é resposta do Qwen**, com função correta e três testes `unittest`.
- `sandbox_probe_child.py` e `sandbox_probe.py`: diagnóstico não destrutivo que usa a configuração de namespaces `task_sandbox.command`, verifica sentinela/host filesystem, loopback do host, PID, UID, capabilities, recursos, ambiente e `/work`. Não executa código produzido por modelo.
- `devhub.py tasks sandbox-check --confirm-isolation-probe`: prova de isolamento com confirmação explícita e falha fechada.
- `tests/test_sandbox_validation.py`: regressões de segurança e da fixture positiva.

**Estado:** código em PR #13 experimental; resultados de execução real no IA-01 ainda não recebidos. A execução funcional do oracle e código gerado ocorre no mesmo interpretador; um candidato malicioso pode interferir na avaliação/saída. Essa limitação é registrada como bloqueio de expansão para tarefas arbitrárias e integração Git. DevHub operacional 0.1.5.1 permanece intacto, sem novos contêineres, portas, modelos ou alterações no Proxmox.


### CI confirmado: 0.1.9-lab, primeira etapa de referência/isolamento

GitHub Actions run #282 / ID `46347949515` executou no Ubuntu/Python 3.12 **159 testes, OK**, incluindo **12 novos testes `test_sandbox_validation`**. Inclui triagem estática da referência, CLI de contenção e interpretação do relatório com retorno de erro quando reprovado. Evidência: `docs/evidence/2026-11-30-task-sandbox-validation.md`. Faltam ambos os testes **reais no IA-01**: (1) probe confiável com 13 checks, (2) referência positiva dentro de Bubblewrap. Nenhum código do modelo deve ser executado fora do sandbox, e o resultado funcional não constitui homologação de segurança contra código hostil.


### 0.1.9-lab — primeiro teste positivo no IA-01, contenção 12/13 (30/11/2026)

Confirmação do operador: `python3.12 -m unittest discover -s tests -v` -> **159 testes OK em 1,399s**. Teste funcional real da referência revisada `task-ref-001`: triagem AST 4/4, oracle Bubblewrap **141 casos, 0 falhas**, `functional_passed_review_required`, revisão humana mantida, sem Ollama nem alteração Git. **Prova de contenção falhou**: `tasks sandbox-check` informou 12/13 checks, com isolamento observado de sentinela, `/etc`, `/home`, `/var`, GPU, loopback host, PID, UID, capabilities, RLIMIT e cwd; `clean_environment=false`. Não classificar sandbox como homologado. Evidência: `docs/evidence/2026-11-30-task-sandbox-validation.md`.

Acrescentado diagnóstico com **nomes exclusivamente** das variáveis de ambiente extras/ausentes, preservando validação estrita e status failed. Aguardar novo teste em IA-01, sem alterar LXC, permissões, sistema ou executar código arbitrário. PR #13 permanece draft e versão operacional 0.1.5.1 intacta.


### Correção de bug no probe real (30/11/2026)

Após atualizar a branch para incluir `environment_diagnostics`, o operador obteve **15/15 testes de `test_sandbox_validation.py` aprovados**, mas `tasks sandbox-check --confirm-isolation-probe` passou a retornar repetidamente `{"status":"error","reason":"Bubblewrap containment probe failed closed"}`. A revisão do exato `sandbox_probe_child.py` em GitHub identificou **dois textos literais `\\n` fora de string** na instrução `print(json.dumps(...))`, causando `SyntaxError` antes da emissão do relatório. O subprocesso terminou com exit code não-zero e o supervisor recusou interpretar resultado, conforme política fail-closed.

Correção aplicada: reescrita da instrução `print(json.dumps(...))` em uma linha sintaticamente válida; adicionado teste `test_trusted_probe_child_compiles_before_launch` que chama `compile(source, filename, 'exec')` sobre o **arquivo realmente usado no namespace**, sem executar o programa. Isso cobre uma lacuna dos testes anteriores, que simulavam `Popen` e não compilavam o filho. A falha original `clean_environment=false` **continua sem explicação** e será diagnosticada por listas de nomes `environment_diagnostics.unexpected_names` e `missing_names` depois de confirmação CI e novo teste no IA-01.

Nenhuma mudança em Bubblewrap, sysctl, permissões, regras de isolamento, LXC ou sistema operacional. Não interpretar esse bug de sintaxe como prova de falha de namespace.


### IA-01 — origem do último check reprovado: PWD (30/11/2026)

O operador confirmou no `tasks sandbox-check` real, após a correção do SyntaxError, **16 testes unitários OK**, 12/13 verificações de contenção aprovadas e diagnóstico seguro `environment_diagnostics: {"unexpected_names":["PWD"],"missing_names":[]}`. Todas as demais 12 verificações permanecem verdadeiras. Isso identifica a causa da divergência no contrato de ambiente: o processo isolado recebe `PWD`, variável usual de diretório atual. Sua **origem exata no runtime ainda não foi instrumentada**, mas é compatível com a inicialização `--chdir /work`.

Correção conservadora na branch 0.1.9-lab: `task_sandbox.command()` fixa explicitamente `--setenv PWD /work`, ainda após `--clearenv`. `sandbox_probe_child.check_environment()` valida **exatamente** o dicionário `HOME=/nonexistent`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE=1`, `PWD=/work`. Variáveis extras, ausentes ou com valores incorretos continuam causando `clean_environment=false`. Relatório mostra apenas **nomes** das diferenças, incluindo a lista `wrong_value_names` (nunca valores). O supervisor valida nomes estritamente. Novos testes unitários verificam `PWD` ausente/incorreto, HOME/LANG alterados, variável adicional e opções Bubblewrap. **Aguarda CI e novo smoke real no IA-01**; ainda não foi homologado 13/13. PR #13 permanece draft, DevHub 0.1.5.1 instalado intacto.


### IA-01 — prova de contenção real 13/13 aprovada (30/11/2026)

O operador atualizou o checkout `feat/task-sandbox-validation-0.1.9` no IA-01 até o commit `dbd84f7` e executou `python3.12 -m unittest discover -s tests -p 'test_sandbox_validation.py' -v`: **20 testes OK**. Em seguida, executou `tasks sandbox-check --confirm-isolation-probe` como usuário `devhub`, obtendo **`status=passed`, `checks_total=13`, `checks_passed=13`**, inclusive `clean_environment=true`. Todas as listas de `environment_diagnostics` (`unexpected_names`, `missing_names`, `wrong_value_names`) estavam vazias. `generated_code_executed=false` no smoke de contenção. O resultado confirma as verificações controladas de filesystem, loopback do host, PID, UID, capabilities, limites de recursos e ambiente, sem executar código da IA. A correção `PWD=/work` resolveu o único check que falhava. O CI GitHub Actions #321 já aprovara **167 testes** da revisão.

**Marco:** smoke básico de contenção do Bubblewrap homologado no IA-01, além da referência correta **141/141 casos funcionais** e do código original errado **19/141 falhas** demonstrados anteriormente. **Limitação:** smoke confiável não prova resistência a exploits/escapes; o oracle ainda compartilha processo Python com o candidato e permite potencial manipulação do relatório por código hostil. Próximo desenvolvimento: separar execução de candidato e julgamento em processos de confiança distintos, com testes adversariais e aprovação humana. PR #13 deve permanecer draft; não instalar em produção nem ativar autonomia ou integração Git.


## 0.2.0-lab — Console do operador, modelos abertos local/cloud, pagos planejados

Branch experimental `feat/operator-console-0.2.0-lab` a partir de `feat/task-sandbox-validation-0.1.9`; PR #14 draft. Implementados `devhub_console.py` e `cloud_catalog.py`: menu TTY em português com tabelas/cores opcionais, acesso read-only a catálogos local/Hugging Face/OpenRouter :free, avaliação GPU, seleção por categoria, preflight e instalação autorizada usando gates existentes, exclusão com confirmação literal, seleção persistida em SQLite e prompt local com sugestão heurística por tarefa, sem guardar conteúdo do prompt. Suíte nova `tests/test_operator_console.py` e `tests/test_cloud_catalog.py`. Sem novos pacotes, serviços, permissões, alterações no Ollama, LXC, Proxmox ou kernel; instalação global 0.1.5.1 preservada.

**Política:** orçamento adicional cloud US$ 0; pesquisa cloud **somente metadados**, não habilita inferência ou credenciais. `*:free` indica preço declarado zero num snapshot e não garante licença open source, disponibilidade ou ausência de cobrança futura. Modelos de API pagos e assinaturas são separados e planejados para etapas 0.2.2/0.2.3. O operador deve testar o console no IA-01 após CI, sem executar instaladores. Não promova PR #14 nem PRs sandbox enquanto a arquitetura do oracle continuar insegura contra código adversarial.


### CI da Central de Modelos 0.2.0-lab

GitHub Actions **#351 / ID 46719452925** concluiu com **199 testes OK** em Python 3.12 no Ubuntu runner, abrangendo **25 testes do console do operador e 7 testes do catálogo cloud gratuito read-only**, além da regressão completa existente. Validação de sintaxe Bash também aprovada. A implementação de menu e fluxo de gerenciamento ainda aguarda teste humano em TTY real do IA-01; nenhum download, deleção ou chamada à API cloud foi feito pelos testes do CI. PR #14 segue draft.


### Central de Modelos 0.2.0-lab — CI final candidato (01/12/2026)

GitHub Actions #366 / 46720053205: **203 testes OK** (29 novos do menu de operador, 7 novos da API cloud read-only). Testes reais da integração do console com `devhub.manage` foram adicionados após detectar e corrigir a ausência de `cmd='models'` no despacho de preflight/install/delete. `docs/evidence/2026-12-01-operator-console-ci.md` documenta o teste e as limitações. Menu pronto para **testes manuais sem instalação** no IA-01; cloud ainda somente metadados, não inferência. Não promover PR #14 antes de smoke real, revisão de UI e política de segredos/cloud.


### AI Scout 0.2.1-lab — execução de arquitetura racional (01/12/2026)

PR #15 `feat/ai-scout-research-0.2.1-lab` baseado no PR #14. Implementado `ai_scout.py` com pesquisa por objetivo `models research`, suporte a IA local para classificação JSON validado, busca por termo genérico sem divulgar o objetivo completo a serviços públicos, quatro fontes aprovadas (Ollama curado/instalado, Hugging Face, ModelScope, OpenRouter Free metadata), deduplicação por provedor+ID, origem/tempo/licença explícitos e priorização operacional. Integração no menu 11 do console. `docs/ai-scout-0.2.1-lab.md` documenta limitações; JSON de pistas do ChatGPT em `docs/examples/ai-scout-chatgpt-leads.json`.

**Limites:** conhecimento externo e modelo local não concedem autorização para novos hosts, comandos, instalações ou chamadas cloud. Scores não são benchmark; `fit` não garante GPU. OpenRouter `:free` não comprova open source ou despesa zero futura. ModeloScope parse desconhecido falha com erro explícito. Sem instalação global, alterações nos serviços ou mudanças no sandbox; DevHub 0.1.5.1 operacional intacto. CI e testes ao vivo no IA-01 ainda necessários.


### CI do AI Scout (01/12/2026)

GitHub Actions **#394**, `46773229408`, passou **223 testes** em Python 3.12, incluindo **20 novos em `test_ai_scout.py`**. Testes usam serviços externos simulados, preservam segurança e não comprovam a disponibilidade HTTP real no IA-01. Registro em `docs/evidence/2026-12-01-ai-scout-ci.md`. **Pendente:** smoke com `models research --offline`, consulta internet e menu 11 no IA-01. PR #15 draft; DevHub operacional 0.1.5.1 não alterado.
