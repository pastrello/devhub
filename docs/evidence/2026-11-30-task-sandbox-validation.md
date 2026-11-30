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
