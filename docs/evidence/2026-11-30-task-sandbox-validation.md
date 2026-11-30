# DevHub 0.1.9-lab — referência positiva e diagnóstico de contenção

Data: 2026-11-30. PR #13, branch `feat/task-sandbox-validation-0.1.9`, Issue #10.

## Objetivo e evidência anterior

O IA-01 já executou a Tarefa #001 com `task_sandbox.verify` e Bubblewrap real: **141 casos, 19 falhas** para a saída original incorreta do Qwen2.5-Coder 3B (`generated_code_executed=true`, `acceptance_failed`). Os testes unitários da etapa 0.1.8-lab somaram 147/147 OK no IA-01 e no GitHub Actions. O preflight e namespaces com UID 318 também foram confirmados.

## Nova fixture positiva

`tests/fixtures/task001-reference.json` guarda código **desenvolvido e revisado para o experimento**, não uma resposta do Qwen. A função Python usa `re.fullmatch` com `^[a-z0-9][a-z0-9-]{0,62}$` e inclui três testes `unittest`. Resultado esperado: triagem AST `static_passed_review_required`, execução do oracle com `total_cases=141`, `failed_cases=0` e `acceptance_status=functional_passed_review_required`. Nenhuma execução real dessa fixture no IA-01 foi apresentada até o momento.

## Prova de contenção segura (trusted, não gerada por IA)

`sandbox_probe.py` monta o mesmo conjunto de argumentos de `task_sandbox.command`, substituindo **somente a entrada do script** por um `sandbox_probe_child.py` mantido no repositório. Usa confirmações explícitas via `tasks sandbox-check --confirm-isolation-probe`. Produz sentinela temporária de texto não secreto e listener TCP local no host; confirma a acessibilidade do listener no host antes de abrir o namespace.

O child inspeciona 13 condições:
1. arquivo sentinela privado do host não visível;
2. `/etc/passwd` não visível;
3. `/home` não visível;
4. `/var/lib/devhub` não visível;
5. `/dev/nvidia0` não visível;
6. listener `127.0.0.1` do host inacessível;
7. PID do processo pai no host ausente de `/proc`;
8. PID pequeno do processo no namespace;
9. UID devhub preservado e diferente de zero;
10. capabilities efetivas zero;
11. RLIMIT de CPU, memória, arquivo, descritores e processos aplicados;
12. ambiente isolado com somente três variáveis;
13. cwd do processo `/work`.

Falha de qualquer check gera `status=failed` e exit code diferente de zero; não há fallback fora do Bubblewrap. Não lê arquivos privados nem usa comandos de alteração de privilégios/kernel/rede/serviços.

## Testes CI

GitHub Actions `tests` run **#282 / ID 46347949515**, commit `92784d1a4fcdc9444c12aa6e8495a5a57c5383d5`, executou **159 testes OK** em Python 3.12 no Ubuntu runner, incluindo **12 testes `test_sandbox_validation`** (fixture positiva AST, negativa histórica, CLI opt-in, check-bool estrito, flags e parser do relatório). Bash syntax validation também passou.

CI: https://github.com/pastrello/devhub/actions/runs/46347949515

Os testes de CI para o processo Bubblewrap usam mocks e **não comprovam isolamento real no IA-01**. Ainda faltam os resultados de `tasks sandbox-check` e `tasks verify` com a referência correta no LXC.

## Restrição de segurança pendente

O oracle v0.1.8 importa o módulo do candidato dentro do **mesmo processo Python** que constrói o relatório de teste. Código malicioso pode tentar adulterar stdout, monkeypatches e o estado do interpretador. A nova prova de contenção testa apenas um processo **confiável** e inofensivo; ela não resolve esse risco de integridade. Assim, mesmo `functional_passed_review_required` não autoriza uso de código não revisado, integração Git ou execução autônoma de tarefas. Uma arquitetura futura deve isolar candidato/oracle em processos distintos e manter julgamento em processo confiável externo. PR #13 e PR #12 permanecem draft; DevHub global 0.1.5.1 no IA-01 segue inalterado.


## Resultados reais no IA-01 — 30/11/2026

O operador executou a suíte completa da branch `feat/task-sandbox-validation-0.1.9` no Rocky IA-01: **159 testes, OK (1,399s)**. Em seguida, como usuário não-root `devhub`, executou o probe confiável `tasks sandbox-check --confirm-isolation-probe`, obtendo **`status=failed`, 12/13 verificações aprovadas**. Todas as verificações reportadas como aprovadas: `host_sentinel_hidden`, `host_etc_hidden`, `host_home_hidden`, `host_var_hidden`, `host_gpu_hidden`, `host_loopback_isolated`, `host_parent_process_hidden`, `pid_namespace_active`, `uid_preserved`, `effective_capabilities_zero`, `resource_limits_applied`, `workdir_isolated`. Única reprovação: **`clean_environment=false`**. O relatório não mostrou as variáveis observadas, portanto **não é possível concluir a causa nem conceder exceção**. Pode ser uma variável acrescentada pela inicialização do Python/localidade; hipótese ainda não verificada.

O operador também importou a fixture de referência escrita/revisada (não gerada pelo modelo) para `task-ref-001`: AST `static_status=passed_pending_review`, 4/4 checks estruturais; depois executou `tasks verify` com Bubblewrap real: **`total_cases=141`, `failed_cases=0`, `functional_status=passed`, `acceptance_status=functional_passed_review_required`, `executed_in_sandbox=true`, `tests_executed=true`, `human_review_required=true`**. `provider_status=not_checked` é esperado porque não houve inferência. O resultado positivo está validado no IA-01, mas a prova de contenção como conjunto permanece **reprovada (12/13)**.

### Correção diagnóstica sem afrouxar a política

Modificado `sandbox_probe_child.py` para retornar **apenas nomes** das variáveis inesperadas e ausentes (`environment_diagnostics`), sem expor valores, truncados a 16 nomes por categoria. `sandbox_probe.py` valida esses nomes e o relatório. **`clean_environment` continuará false enquanto houver diferença; nenhuma exceção ou bypass automático foi incluído.** Após CI, repetir somente `tasks sandbox-check` como devhub, usando estado temporário, coletar `unexpected_names` e `missing_names`; investigar antes de aceitar 13/13.

**Bloqueio principal:** oracle/candidato ainda compartilham processo Python, permitindo potencial adulteração por código hostil. Manter PR #13 draft, sem instalar release, código arbitrário, commits automáticos, novas capacidades ou novos contêineres.


### Correção de bug no probe real (30/11/2026)

Após atualizar a branch para incluir `environment_diagnostics`, o operador obteve **15/15 testes de `test_sandbox_validation.py` aprovados**, mas `tasks sandbox-check --confirm-isolation-probe` passou a retornar repetidamente `{"status":"error","reason":"Bubblewrap containment probe failed closed"}`. A revisão do exato `sandbox_probe_child.py` em GitHub identificou **dois textos literais `\\n` fora de string** na instrução `print(json.dumps(...))`, causando `SyntaxError` antes da emissão do relatório. O subprocesso terminou com exit code não-zero e o supervisor recusou interpretar resultado, conforme política fail-closed.

Correção aplicada: reescrita da instrução `print(json.dumps(...))` em uma linha sintaticamente válida; adicionado teste `test_trusted_probe_child_compiles_before_launch` que chama `compile(source, filename, 'exec')` sobre o **arquivo realmente usado no namespace**, sem executar o programa. Isso cobre uma lacuna dos testes anteriores, que simulavam `Popen` e não compilavam o filho. A falha original `clean_environment=false` **continua sem explicação** e será diagnosticada por listas de nomes `environment_diagnostics.unexpected_names` e `missing_names` depois de confirmação CI e novo teste no IA-01.

Nenhuma mudança em Bubblewrap, sysctl, permissões, regras de isolamento, LXC ou sistema operacional. Não interpretar esse bug de sintaxe como prova de falha de namespace.


## Divergência da variável PWD e correção segura (30/11/2026)

Depois da correção da sintaxe do filho, o operador executou `test_sandbox_validation.py` no IA-01: **16 testes OK**. O `tasks sandbox-check --confirm-isolation-probe` retornou `status=failed` e `checks_passed=12/13`, com as doze verificações restantes verdadeiras. A evidência `environment_diagnostics` indicou:

```json
{"unexpected_names":["PWD"],"missing_names":[]}
```

Isso isola a discrepância na variável convencional `PWD`, consistente com o diretório isolado `/work`. **Não há evidência de vazamento de ambiente host ou de falha das 12 outras proteções.** A presença isolada do nome não comprova seu valor; por isso a correção não aceita `PWD` indiscriminadamente.

A nova política coloca `PWD=/work` explicitamente no comando Bubblewrap e exige correspondência *exata* de quatro variáveis: `HOME=/nonexistent`, `LANG=C.UTF-8`, `PYTHONDONTWRITEBYTECODE=1`, `PWD=/work`. Variáveis inesperadas, ausentes ou valores divergentes reprovam. O relatório só informa nomes nas listas `unexpected_names`, `missing_names`, `wrong_value_names`, nunca os valores. Testes de regressão cobrem a política; **a homologação 13/13 com runtime real ainda precisa ser repetida**. Não executar código gerado irrestrito nem modificar LXC para contornar controles.


## Homologação do smoke real do Bubblewrap — 13/13 (30/11/2026)

Após aplicar o commit `dbd84f7` da branch `feat/task-sandbox-validation-0.1.9`, o operador forneceu a execução real no IA-01:

```text
Ran 20 tests in 0.085s
OK
```

```json
{
  "status": "passed",
  "scope": "non_destructive_namespace_smoke_test",
  "checks_total": 13,
  "checks_passed": 13,
  "checks": {
    "host_sentinel_hidden": true,
    "host_etc_hidden": true,
    "host_home_hidden": true,
    "host_var_hidden": true,
    "host_gpu_hidden": true,
    "host_loopback_isolated": true,
    "host_parent_process_hidden": true,
    "pid_namespace_active": true,
    "uid_preserved": true,
    "effective_capabilities_zero": true,
    "resource_limits_applied": true,
    "clean_environment": true,
    "workdir_isolated": true
  },
  "environment_diagnostics": {
    "unexpected_names": [],
    "missing_names": [],
    "wrong_value_names": []
  },
  "generated_code_executed": false
}
```

A correção segura define explicitamente `PWD=/work` e exige valores exatos de quatro variáveis. O smoke não executou código gerado; confirmou treze propriedades controladas no Bubblewrap real, sem modificar configuração de Proxmox/LXC. O resultado elimina a pendência técnica de `clean_environment`.

**Limitação de segurança:** não há provas contra escape malicioso, vulnerabilidades de kernel, adulteração do oracle ou interferência de código adversarial. O oracle e a implementação candidata ainda compartilham interpretador; a execução arbitrária, autonomia de tarefas e integração Git permanecem bloqueadas até segregação e revisão. Evidência adicional: CI da correção no GitHub Actions #321 (167 testes OK). PR #13 permanece draft.
