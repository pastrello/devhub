# Task Manager 0.1.8-lab — verificação de proteção e CI

Data: 2026-11-30. Branch: `feat/task-sandbox-gated-0.1.8`, PR #12, Issue #10.

## Motivação

O DevHub executou a Tarefa #001 no IA-01 usando `qwen2.5-coder:3b`; a inferência teve sucesso, porém o código Python foi incorreto. A fase 0.1.7-lab já distingue estado do modelo e aprovação de tarefa, utilizando uma análise AST determinística. Esta fase 0.1.8-lab acrescenta a possibilidade de validar comportamento com testes funcionais independentes, mas **somente** mediante isolamento real e autorização explícita.

## Componentes versionados

- `task_sandbox_oracle.py`: casos de validação do padrão real de worker ID `^[a-z0-9][a-z0-9-]{0,62}$`, incluindo hífens, Unicode, tamanhos limite e pontuação.
- `task_sandbox.py`: executor `bubblewrap` fail-closed, sem shell, root proibido, somente binário `/usr/bin/bwrap` ELF root-owned não gravável por outros e não-setuid. Checagem de Python confiável em `/usr`. Isolamento de rede, PID, usuário, IPC e UTS; filesystem vazio exceto runtime read-only e workdir temporário; sem rede externa, GPU, segredos, diretórios `/home`, `/root`, `/var`, `/etc`; limites RLIMIT e timeout.
- `task_manager.verify`: exige `--confirm-untrusted-execution`; armazena teste funcional e preserva aprovação humana.
- Instaladores experimentalmente bloqueados (`install.sh` e `install-system.sh --install`) para preservar DevHub 0.1.5.1 operacional.

## Evidência confirmada em CI

GitHub Actions `tests` run **#239 / 46346108070**, commit `278e5809ce96e6365fa3076279ea5d442c84afe2`: execução em Ubuntu Python 3.12, **147 testes OK**, incluindo **15 testes `test_task_sandbox`** de bloqueio, autorização, parâmetros, integridade do retorno, casos adversariais, armazenamento e recusa de instalação. Etapa de sintaxe Bash também passou.

https://github.com/pastrello/devhub/actions/runs/46346108070

**Limite essencial:** esses testes usam mocks para a execução do subprocesso e verificam o bloqueio por falta de `bwrap`. Eles **não comprovam uma execução de Python gerado dentro de um bubblewrap real**. O ambiente CI tampouco foi usado como worker de IA. A homologação de isolamento no IA-01 Rocky Linux 9 (LXC) continua pendente e pode ser impedida por user namespaces restritos. Se o isolamento não estiver disponível, o DevHub deve falhar fechado; não habilitar namespace privilegiado nem executar código gerado no host.

## Próxima validação

Apenas testes de unidade no IA-01, sem instalar a branch:

```bash
cd /software/devhub
git fetch origin
git switch feat/task-sandbox-gated-0.1.8
git pull --ff-only
python3.12 -m unittest discover -s tests -p 'test_task_sandbox.py' -v
python3.12 -m unittest discover -s tests -v
command -v bwrap || echo 'bubblewrap ausente; execução bloqueada'
```

A execução funcional real exigirá usuário `devhub` sem privilégios, estado SQLite temporário, confirmação explícita e uma inspeção adicional da compatibilidade `bubblewrap` / LXC. Não executar a branch experimental com `install-system.sh --install`.

## Homologação complementar no IA-01 (relato do operador)

O operador confirmou a execução da suíte completa no IA-01 Rocky Linux com Python 3.12, incluindo os testes de `test_task_sandbox`:

```text
Ran 147 tests in 1.322s

OK
```

Esta confirmação valida **testes automatizados no LXC**; não implica teste real de execução dentro do isolamento bubblewrap. Disponibilidade do `/usr/bin/bwrap` e compatibilidade com user namespaces do LXC ainda não foram informadas. Não instalar, elevar privilégios ou alterar o kernel do contêiner para forçar o sandbox. A próxima ação segura é inspecionar `command -v bwrap`, `rpm -q bubblewrap`, `ls -l /usr/bin/bwrap` e `id devhub` apenas para diagnóstico.

## Pré-requisitos bubblewrap observados no IA-01

O operador forneceu o seguinte diagnóstico (somente leitura):

```text
command -v bwrap
/usr/bin/bwrap
rpm -q bubblewrap
bubblewrap-0.6.3-1.el9_8.1.x86_64
ls -l /usr/bin/bwrap
-rwxr-xr-x 1 root root 78112 Oct 20 13:48 /usr/bin/bwrap
id devhub
uid=318(devhub) gid=318(devhub) groups=318(devhub)
```

Pacote existe e o binário tem proprietário root, modo 0755, não-setuid. A existência do binário não é homologação do isolamento: testes de namespace e `preflight()` real sob UID 318 ainda pendentes. Nenhum novo contêiner ou ajuste de privilégios solicitado.


## Teste real de inicialização de namespaces no IA-01

Após confirmar instalação do pacote, o operador executou o preflight `task_sandbox.preflight()` como `devhub`, obtendo:

```text
PREFLIGHT_OK
Bubblewrap: /usr/bin/bwrap
Python: /usr/bin/python3.12
```

Depois executou `bwrap` como `devhub` (UID 318) usando `--unshare-user`, `--unshare-net`, `--unshare-pid`, `--unshare-uts`, `--unshare-ipc`, `--cap-drop ALL`, ambiente limpo e montagens restritas; o Python isolado devolveu:

```text
NAMESPACES_OK 318 2
```

**Interpretação:** o Rocky Linux 9 LXC IA-01 permitiu criar os namespaces necessários e iniciar um processo Python de teste sem root e sem alterações no Proxmox. Esta evidência **não** prova que código gerado não pode acessar arquivos, rede ou explorar falhas no isolamento; tampouco executa o oracle real. Somente a primeira verificação de infraestrutura está homologada. O teste funcional original permanece pendente; não executar código desconhecido em produção.


## Primeira execução funcional real da Tarefa #001 — IA-01 (30/11/2026)

Operador relatou no LXC Rocky 9, checkout `/software/devhub`, com usuário `devhub` e estado SQLite temporário:

1. `tasks create --id task-001 --model qwen2.5-coder:3b`: `status=created`, `provider_status=not_checked`.
2. `tasks evaluate task-001 --response-file tests/fixtures/task001-original.json`: `status=evaluated`, `acceptance_status=acceptance_failed`, `static_status=failed`, assinatura da função aceita, apenas 2 testes unittest, sem regex aprovada nem fullmatch, `generated_code_executed=false`. SHA256 da fonte: `f4ef046222c44567b76f77524b4f38fd00e0d2b0101e56876343898b244152fd`.
3. `tasks verify task-001 --confirm-untrusted-execution` como usuário não-root: **`functional_evaluated`, `generated_code_executed=true`, `executed_in_sandbox=true`, `tests_executed=true`, `total_cases=141`, `failed_cases=19`, `functional_status=failed`, `acceptance_status=acceptance_failed`, `human_review_required=true`**.

O relatório apresentou exemplos de entradas válidas indevidamente rejeitadas (`ia-01`, `ia-01-`, `ia--01`, `a--b`, `a-b-c`, `123-456-7890`, `bob456-789`) e inválidas aceitas (`ABC`, `abcDEF`, `A`, `Ü`, `á`), correspondendo ao defeito conhecido do modelo. Esse resultado demonstra integração ponta a ponta para **uma resposta já conhecida**. A etapa não fez inferência adicional do Ollama e não instalou versão global.

**Escopo da evidência:** prova observada de execução funcional por oracle dentro do sandbox reportado e recusa correta do código incorreto; não demonstra segurança contra escape malicioso de namespace, exfiltração, abuso de recursos ou persistência. Antes de automatizar outras tarefas, adicionar testes de contenção de filesystem/rede/processos e referência correta. PR #12 permanece draft.
