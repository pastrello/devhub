"""Interactive, readable local-first operator console (experimental 0.2.0-lab).

Only interactive user gestures can authorize model download/deletion. The hub
never executes cloud requests, auto-installs models, changes system settings or
runs generated source. Stdlib only, compatible with Python 3.12.
"""
import hashlib
import json
import os
import re
import shutil
import sys
import cloud_catalog
import ai_scout
from datetime import datetime, timezone
from types import SimpleNamespace
from urllib.parse import urlsplit

MAX_PROMPT = 2048

class ConsoleBlocked(Exception):
    """Fallback typed error for isolated menu testing."""
    pass
MENU_OPTIONS = (
    ('1', 'Visao geral / GPU e Ollama'),
    ('2', 'Procurar modelos locais (catalogo curado)'),
    ('3', 'Pesquisar modelos na internet (Hugging Face, leitura)'),
    ('4', 'Listar modelos instalados'),
    ('5', 'Recomendar modelo por tipo de tarefa'),
    ('6', 'Preparar e baixar modelo (Ollama oficial)'),
    ('7', 'Excluir modelo local (com confirmacao)'),
    ('8', 'Escolher modelo para prompts'),
    ('9', 'Enviar prompt ao modelo local escolhido'),
    ('10', 'Provedores cloud e modelos pagos (planejamento)'),
    ('11', 'AI Scout: descobrir IAs automaticamente para uma tarefa'),
    ('0', 'Sair'),
)
CAPABILITIES = ('coding', 'reasoning', 'general', 'vision')
CLOUD_PLAN = (
    ('Hugging Face Hub', 'Pesquisa publica de metadados; nao habilita inferencia'),
    ('Hugging Face Inference Providers', 'APIs requerem token/quotas; inferencia desativada'),
    ('OpenRouter free / modelos abertos', 'Requer chave e limites externos; inferencia desativada'),
    ('LiteLLM privado', 'Inventario somente; gateway autenticado nao configurado'),
    ('Provedores pagos', 'Planejados: consentimento, credenciais, cotas e orcamento'),
)

def short(value, max_chars=48):
    """Sanitize remote strings to avoid terminal control sequences and huge rows."""
    text = str(value)
    text = ''.join(c if c.isprintable() and c not in '\x1b\x7f' else '?' for c in text)
    return text[:max_chars - 1] + '…' if len(text) > max_chars else text

def render_table(headers, rows, *, width=94):
    """Terminal-friendly bordered table with graceful truncation."""
    if len(headers) == 0:
        return ''
    columns = len(headers)
    widths = [min(30, max(8, len(str(h)))) for h in headers]
    for row in rows[:35]:
        for index, cell in enumerate(row[:columns]):
            widths[index] = max(widths[index], min(38, len(short(cell, 150))))
    maximum = max(40, width)
    while sum(widths) + 3 * columns + 1 > maximum:
        widest = max(range(columns), key=lambda i: widths[i])
        if widths[widest] <= 8:
            break
        widths[widest] -= 1
    def line(cells):
        return '| ' + ' | '.join(short(v, widths[i]).ljust(widths[i]) for i, v in enumerate(cells)) + ' |'
    bar = '+' + '+'.join('-' * (n + 2) for n in widths) + '+'
    return '\n'.join([bar, line(headers), bar, *[line(row) for row in rows], bar])

class Hub:
    def __init__(self, ollama, state, engines, online, registry, manager,
                 *, input_fn=input, output=print, cloud_source=None,
                 blocked_error=ConsoleBlocked):
        self.ollama = ollama
        self.state = state
        self.engines = engines
        self.online = online
        self.registry = registry
        self.manager = manager
        self.cloud_source = cloud_source or cloud_catalog
        self.blocked_error = blocked_error
        self.input = input_fn
        self.output = output
        self.color = getattr(sys.stdout, 'isatty', lambda: False)() and not os.getenv('NO_COLOR')
        self.width = min(116, max(66, shutil.get_terminal_size((94, 24)).columns))
        saved = self.state.snapshot('console:selected_model')
        self.selected = saved.get('model') if isinstance(saved, dict) and isinstance(saved.get('model'), str) else None

    def say(self, text=''):
        self.output(text)

    def heading(self, title):
        border = '=' * min(self.width, 86)
        styled = f'\033[1;36m{title}\033[0m' if self.color else title
        self.say('\n' + border)
        self.say(' ' + styled)
        self.say(border)

    def prompt(self, message, *, default=''):
        answer = self.input(message).strip()
        return answer if answer else default

    def choose(self, title, options):
        """Never interpret unlisted choices as a command or URL."""
        self.heading(title)
        for number, label in options:
            self.say(f'  {number:>2}  {label}')
        available = {str(n) for n, _ in options}
        choice = self.prompt('\nEscolha: ')
        if choice not in available:
            self.say('Opcao nao reconhecida; nenhuma operacao executada.')
            return None
        return choice

    def table(self, headers, rows):
        self.say(render_table(headers, rows, width=self.width))

    def safe_inventory(self):
        try:
            return [m for m in self.ollama.inventory() if isinstance(m, dict)
                    and isinstance(m.get('name'), str)]
        except (OSError, ValueError, KeyError, TypeError) as exc:
            self.say(f'Ollama indisponivel: {type(exc).__name__}')
            return []

    def local_endpoint(self):
        url = urlsplit(self.ollama.http.base)
        return url.scheme == 'http' and url.hostname in ('127.0.0.1', '::1', 'localhost') \
            and not url.username and not url.password

    def pick(self, names, prompt='Selecione numero (0 cancela): '):
        names = list(names)[:30]
        if not names:
            self.say('Nenhum modelo disponivel.')
            return None
        for index, name in enumerate(names, 1):
            self.say(f' {index:2}. {short(name, 75)}')
        selected = self.prompt(prompt)
        if not selected.isdecimal() or not 1 <= int(selected) <= len(names):
            self.say('Selecao cancelada.')
            return None
        return names[int(selected) - 1]

    def overview(self):
        self.heading('Resumo do laboratorio')
        try:
            version = self.ollama.version()
        except (OSError, ValueError, KeyError, TypeError):
            version = 'indisponivel'
        gpu = self.engines.gpu_inventory()
        models = self.safe_inventory()
        self.say(f'Ollama: {short(version)} | Modelos instalados: {len(models)}')
        self.say('Politica: LOCAL primeiro | CLOUD sem inferencia | PAGOS sem autorizacao')
        self.say(f'Modelo escolhido: {self.selected or "(nenhum)"}')
        if gpu.get('gpus'):
            for card in gpu['gpus']:
                self.say(f"GPU {short(card.get('name','?'))}: "
                         f"{card.get('memory_free_mib','?')}/{card.get('memory_total_mib','?')} MiB livres/total")
        else:
            self.say('GPU nao detectada; nao significa que inferencia por CPU esteja aprovada.')

    def local_catalog(self):
        self.heading('Catalogo local curado (nao e consulta online)')
        query = self.prompt('Filtrar nome/tarefa (Enter para todos): ')
        installed = {m['name'] for m in self.safe_inventory()}
        gpu = self.engines.gpu_inventory().get('gpus', [])
        vram = max((g['memory_total_mib'] for g in gpu), default=None)
        results = self.engines.search_models(query=query, vram_mib=vram, installed=installed)
        self.table(('Modelo', 'Tarefas', 'Pesos GiB', 'Local'), [
            (x['tag'], ', '.join(x['tasks']), str(x['weights_gib']),
             'SIM' if x['installed'] else 'nao') for x in results
        ])
        self.say('Tamanho de pesos e estimativa; VRAM/contexto podem exigir mais.')

    def online_search(self):
        self.heading('Busca na internet: modelos no Hugging Face')
        query = self.prompt('Busca publica (nao use nomes internos/segredos): ')
        if not 2 <= len(query) <= 100:
            self.say('Busca cancelada: use de 2 a 100 caracteres.')
            return
        result = self.online.search_huggingface(query, 10)
        self.state.save('huggingface:' + query.casefold(), result)
        self.table(('Modelo', 'Licenca', 'Tarefa', 'Restrito'), [
            (x.get('id'), x.get('license', '?'), x.get('pipeline', '?'),
             str(x.get('gated', '?'))) for x in result['models']
        ])
        self.say('Somente metadados. ID Hugging Face NAO e um tag Ollama nem autoriza inferencia.')
        self.say('Confirme licenca e disponibilidade no registro Ollama antes de baixar.')

    def installed(self):
        self.heading('Modelos instalados no Ollama local')
        models = self.safe_inventory()
        self.table(('Modelo', 'Tamanho (GiB)'), [
            (m['name'], f"{m.get('size',0)/(1024**3):.2f}"
             if isinstance(m.get('size'), (int, float)) else '?') for m in models
        ])

    def recommend(self):
        options = [(str(i), text) for i, text in enumerate(CAPABILITIES, 1)]
        choice = self.choose('Qual e a finalidade do trabalho?', options + [('0', 'Voltar')])
        if not choice or choice == '0':
            return
        task = CAPABILITIES[int(choice)-1]
        installed = {m['name'] for m in self.safe_inventory()}
        cards = self.engines.search_models(task=task, installed=installed)
        self.table(('Modelo', 'Ja instalado', 'Peso GiB'), [
            (m['tag'], 'SIM' if m['installed'] else 'nao', str(m['weights_gib']))
            for m in cards
        ])
        self.say('Sugestoes por categoria, nao benchmark de qualidade ou modelo automaticamente escolhido.')
        local = [m['tag'] for m in cards if m['installed']]
        if local:
            self.say('Modelos desta categoria ja disponiveis:')
            choice = self.pick(local)
            if choice:
                self.select(choice)

    def select(self, model):
        if model not in {m['name'] for m in self.safe_inventory()}:
            self.say('Modelo nao instalado; selecao recusada.')
            return
        if not self.engines.valid_local_tag(model):
            self.say('Tag de modelo nao local/permitido; selecao recusada.')
            return
        self.selected = model
        self.state.save('console:selected_model', {'model': model,
            'at': datetime.now(timezone.utc).isoformat(),
            'execution': 'local_only'})
        self.say('Modelo selecionado: ' + short(model))
        self.say('Esta escolha NAO habilita modelos cloud ou cobra APIs.')

    def choose_installed(self):
        self.heading('Selecionar modelo para prompts')
        candidate = self.pick(m['name'] for m in self.safe_inventory())
        if candidate:
            self.select(candidate)

    def download(self):
        self.heading('Baixar modelo local - consentimento explicito')
        if not self.local_endpoint():
            self.say('BLOQUEADO: Ollama nao e um endpoint local HTTP de loopback.')
            return
        tag = self.pick(m['tag'] for m in self.engines.MODELS)
        if not tag:
            return
        store = self.prompt('Diretorio existente no MESMO filesystem dos modelos Ollama [/var/lib]: ',
                            default='/var/lib')
        if not store.startswith('/'):
            self.say('Caminho deve ser absoluto; operacao cancelada.')
            return
        args = SimpleNamespace(cmd='models', model_command='preflight', model=tag, storage_path=store)
        preflight = self.manager(args, self.ollama, self.state)
        if preflight.get('status') != 'ready_for_review':
            self.say('DOWNLOAD BLOQUEADO; status de preflight: ' + short(preflight.get('status')))
            return
        manifest = preflight['manifest']
        disk = preflight['disk']
        self.say('Modelo: ' + tag)
        self.say('Registro oficial: ' + short(manifest['url'], 140))
        self.say(f"Tamanho estimado: {manifest['total_bytes']/(1024**3):.2f} GiB")
        self.say(f"Espaco livre medido: {disk['free_bytes']/(1024**3):.2f} GiB")
        self.say('Licenca NAO foi validada pelo programa. Confira: '
                 + 'https://ollama.com/library/' + tag.split(':')[0])
        self.say('Nada sera baixado sem as DUAS confirmacoes:')
        if self.prompt('Apos revisar licenca, digite LI A LICENCA: ') != 'LI A LICENCA':
            self.say('Cancelado; nenhum download.')
            return
        if self.prompt(f'Para baixar, digite BAIXAR {tag}: ') != 'BAIXAR ' + tag:
            self.say('Cancelado; nenhum download.')
            return
        args = SimpleNamespace(cmd='models', model_command='install', model=tag,
                confirm_download=True, license_reviewed=True, trust_local_endpoint=True)
        installed = self.manager(args, self.ollama, self.state)
        self.say('Resultado do download: ' + short(installed.get('status')))
        if installed.get('status') == 'success':
            self.say('Instalado: ' + tag + ' | use "Selecionar" para prompts.')

    def delete(self):
        self.heading('Excluir modelo local (operacao destrutiva)')
        if not self.local_endpoint():
            self.say('BLOQUEADO: Ollama nao confirmado como local.')
            return
        tag = self.pick(m['name'] for m in self.safe_inventory())
        if not tag:
            return
        if self.prompt(f'EXCLUSAO DEFINITIVA: digite APAGAR {tag}: ') != 'APAGAR ' + tag:
            self.say('Cancelado; nenhum modelo excluido.')
            return
        args = SimpleNamespace(cmd='models', model_command='delete', model=tag,
                               confirm_delete=True, trust_local_endpoint=True)
        result = self.manager(args, self.ollama, self.state)
        self.say('Exclusao: ' + short(result.get('status')))
        if result.get('status') == 'success' and tag == self.selected:
            self.selected = None
            self.state.save('console:selected_model', {'model': None,
                'execution':'local_only'})

    def suggest_for_prompt(self, prompt):
        """Conservative transparent categorization, not an ML quality benchmark."""
        low = prompt.casefold()
        categories = (
            ('coding', ('python', 'rust', 'sql', 'postgres', 'codigo',
                        'código', 'função', 'funcao', 'programar',
                        'bug', 'refator', 'script', 'compilar')),
            ('reasoning', ('matemática', 'matematica', 'raciocínio',
                           'raciocinio', 'demonstre', 'lógica', 'logica')),
        )
        task = next((kind for kind, terms in categories
                     if any(term in low for term in terms)), 'general')
        available = {m['name'] for m in self.safe_inventory()}
        candidates = self.engines.search_models(task=task, installed=available)
        local = [m['tag'] for m in candidates if m['installed']
                 and self.engines.valid_local_tag(m['tag'])]
        return (sorted(local)[0] if local else None, task)

    def prompt_local(self):
        self.heading('Enviar prompt a um modelo LOCAL')
        if not self.local_endpoint():
            self.say('BLOQUEADO: somente Ollama em HTTP loopback; sem fallback cloud.')
            return
        prompt = self.prompt('Prompt curto (max. 2048 caracteres, sem segredos): ')
        if not prompt or len(prompt) > MAX_PROMPT:
            self.say('Prompt vazio ou acima do limite; nao enviado.')
            return
        selected = self.selected
        routing_task = 'manual'
        if not selected:
            selected, routing_task = self.suggest_for_prompt(prompt)
            if not selected:
                self.say('Nenhum modelo local compativel na lista curada. Selecione no item 8.')
                return
            self.say(f'SUGESTAO AUTOMATICA: {selected} | categoria {routing_task}')
            self.say('A escolha e heuristica por palavras, nao um benchmark de qualidade.')
        if (not self.engines.valid_local_tag(selected)
                or selected not in {m['name'] for m in self.safe_inventory()}):
            self.say('Modelo selecionado nao e um tag local instalado/permitido. Nenhuma inferencia.')
            return
        if self.prompt(f'Confirma inferencia LOCAL em {selected}? [SIM]: ') != 'SIM':
            self.say('Cancelado; nada enviado.')
            return
        self.say('Executando somente no Ollama local...')
        response = self.ollama.generate(selected, prompt, num_predict=256)
        self.say('\n--- Resposta do modelo ---')
        self.say(short(response, 5000))
        self.say('--- Fim da resposta ---')
        # Retain only bounded metadata, never raw prompt or response.
        self.state.save('console:last_prompt', {
            'model': selected, 'at': datetime.now(timezone.utc).isoformat(),
            'prompt_sha256': hashlib.sha256(prompt.encode()).hexdigest(),
            'response_chars': len(response), 'mode': 'local_only',
            'route': routing_task,
        })
        self.say('Historico: metadados e hash do prompt; conteudo nao persistido.')

    def auto_research(self):
        self.heading('AI Scout | descreva o objetivo, nao o nome da IA')
        goal=self.prompt('O que voce precisa fazer? (3..500 caracteres): ')
        if not 3<=len(goal)<=500:
            self.say('Objetivo invalido. Nenhuma consulta realizada.')
            return
        self.say('Termos genericos serao enviados a catalogos publicos; objetivo completo fica local.')
        model=None
        if self.prompt('Usar uma IA LOCAL para interpretar o pedido? Digite SIM: ') == 'SIM':
            candidates=[m['name'] for m in self.safe_inventory()
                        if self.engines.valid_local_tag(m['name'])]
            model=self.pick(candidates,'Escolha a IA pesquisadora local (0 cancela): ')
            if not model:
                self.say('IA local nao escolhida; classificacao deterministica sera utilizada.')
        args=SimpleNamespace(cmd='models',model_command='research',goal=goal,
                             limit=6,scout_model=model,source=None,
                             leads_file=None,offline=False,
                             trust_local_endpoint=bool(model),
                             approve_local=[model] if model else [])
        result=self.manager(args,self.ollama,self.state)
        self.say(f"Categoria: {result.get('task')} | termo de busca: {result.get('generic_query')}")
        self.say(f"Planejamento: {result.get('planning_method')}")
        offers=result.get('offers',[])
        self.table(('Fonte','Modelo/oferta','Local','Pontuacao'), [
            (x.get('source','?'),x.get('id','?'),
             'SIM' if x.get('local_installed') else 'nao',
             str(x.get('score','?'))) for x in offers
        ])
        self.say('Recomendacao local provisoria: '
                 + str(result.get('top_local_candidate') or 'nenhuma comprovada'))
        if result.get('source_errors'):
            self.say('Fontes indisponiveis/sem formato validado: '
                     + ', '.join(result['source_errors']))
        self.say('NENHUM download, exclusao, comando remoto ou inferencia cloud foi executado.')
        self.say('Licencas e uso de VRAM so serao confirmados em preflight e testes.')

    def cloud(self):
        self.heading('Cloud: inventario e roadmap, sem inferencia')
        self.table(('Provedor', 'Estado'), CLOUD_PLAN)
        self.say('ATENCAO: API gratis NAO comprova licenca open source nem garantia de custo futuro.')
        self.say('Acesso pago exigira politica de credenciais, quotas e consentimento.')
        self.say('Nenhuma chave, URL arbitraria ou prompt cloud e aceito neste console.')
        if self.prompt('Buscar metadados de modelos :free da OpenRouter? Digite CONSULTAR: ') != 'CONSULTAR':
            self.say('Consulta cloud cancelada.')
            return
        result = self.cloud_source.fetch_free_models(limit=20)
        self.state.save('console:openrouter_free_snapshot', result)
        self.table(('Modelo cloud :free', 'Contexto', 'Licenca'), [
            (m['id'], m.get('context_length') or '?', 'NAO VERIFICADA')
            for m in result['models']
        ])
        self.say('Snapshot somente leitura; planos cloud e uso de API seguem bloqueados.')
        choice = self.pick(m['id'] for m in result['models'])
        if choice:
            self.state.save('console:planned_cloud_model', {
                'provider':'openrouter',
                'model': choice,
                'execution':'disabled',
                'license':'unverified',
                'at':datetime.now(timezone.utc).isoformat(),
            })
            self.say('Modelo registrado como preferencia FUTURA. Nenhuma chamada de inferencia.')

    def run(self):
        """Explicit menu only; no model actions until the user chooses them."""
        self.heading('DEVHUB | CENTRAL DE MODELOS | 0.2.0-lab')
        self.say('LOCAL PRIMEIRO • ASSINATURA DEPOIS • POR USO SO COM APROVACAO')
        self.say('Operacoes administrativas exigem confirmacao. Nuvem esta desativada.')
        try:
            while True:
                choice = self.choose('Menu principal', MENU_OPTIONS)
                if choice == '0':
                    break
                try:
                    if choice == '1':
                        self.overview()
                    elif choice == '2':
                        self.local_catalog()
                    elif choice == '3':
                        self.online_search()
                    elif choice == '4':
                        self.installed()
                    elif choice == '5':
                        self.recommend()
                    elif choice == '6':
                        self.download()
                    elif choice == '7':
                        self.delete()
                    elif choice == '8':
                        self.choose_installed()
                    elif choice == '9':
                        self.prompt_local()
                    elif choice == '10':
                        self.cloud()
                    elif choice == '11':
                        self.auto_research()
                except (OSError, ValueError, KeyError, TypeError,
                        self.online.CatalogError, self.registry.RegistryError,
                        self.cloud_source.CloudCatalogError, ai_scout.ScoutError,
                        self.blocked_error) as exc:
                    self.say('Operacao nao concluida: ' + type(exc).__name__
                             + '. Nenhum fallback cloud sera usado.')
        except (EOFError, KeyboardInterrupt):
            self.say('\nConsole encerrado pelo operador.')
        return {'status':'finished', 'mode':'local_first_console',
                'cloud_execution_enabled':False, 'additional_cloud_budget_usd':0}
