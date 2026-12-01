"""DevHub 0.1: local-first, explicit trust, no automatic cloud billing."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import engine_manager as em
import online_catalog as oc
import ollama_registry as rg
import local_worker as lw
import worker_registry as wr
import task_manager as tm
import sandbox_probe as sp
import devhub_console as hc
import ai_scout as scout
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit
from urllib import request, error, parse

VERSION = '0.2.1-lab'
CLI = {'codex': 'codex', 'claude': 'claude', 'antigravity': 'agy', 'kiro': 'kiro-cli', 'opencode': 'opencode'}
CLOUD = ('deepseek', 'openrouter', 'openai-api', 'anthropic-api', 'gemini-api')

class Blocked(Exception):
    pass

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Blocked('HTTP redirect refused')

class HTTP:
    def __init__(self, base):
        u = parse.urlsplit(base)
        if (u.scheme not in ('http', 'https') or not u.hostname or u.username or u.password
                or u.query or u.fragment or u.path not in ('', '/') or u.port == 0):
            raise Blocked('Invalid endpoint; credentials, paths and query strings in URL forbidden')
        self.base = base.rstrip('/')
        self.client = request.build_opener(request.ProxyHandler({}), NoRedirect())

    def call(self, path, payload=None, timeout=15, method=None):
        if not path.startswith('/') or '://' in path:
            raise Blocked('Invalid API path')
        data = None if payload is None else json.dumps(payload).encode()
        req = request.Request(self.base + path, data=data, method=method,
                              headers={'Content-Type': 'application/json'})
        with self.client.open(req, timeout=timeout) as res:
            raw = res.read(16 * 1024 * 1024 + 1)
        if len(raw) > 16 * 1024 * 1024:
            raise Blocked('Response too large')
        return json.loads(raw) if raw else {}

class Ollama:
    def __init__(self, base):
        self.http = HTTP(base)

    def version(self):
        return self.http.call('/api/version').get('version', 'unknown')

    def inventory(self):
        return [m for m in self.http.call('/api/tags')['models'] if isinstance(m.get('name'), str)]

    def running(self):
        return self.http.call('/api/ps').get('models', [])

    def inspect(self, name):
        return self.http.call('/api/show', {'model': name})

    def generate(self, model, prompt, num_predict=1024):
        return self.http.call('/api/generate', {'model': model, 'prompt': prompt, 'stream': False,
                                               'options': {'num_predict': num_predict}}, timeout=180)['response']

    def generate_report(self, model, prompt, *, keep_alive='5m', max_tokens=64):
        if keep_alive not in lw.KEEP_ALIVE or max_tokens not in lw.MAX_TOKENS:
            raise Blocked('Benchmark limits invalid')
        return self.http.call('/api/generate', {'model': model, 'prompt': prompt, 'stream': False,
                                               'keep_alive': keep_alive,
                                               'options': {'num_predict': max_tokens, 'num_ctx': 4096}},
                              timeout=180)

    def pull(self, model):
        if not em.valid_local_tag(model):
            raise Blocked('Invalid or cloud-tagged local model')
        return self.http.call('/api/pull', {'model': model, 'stream': False}, timeout=900)

    def delete(self, model):
        if not em.valid_local_tag(model):
            raise Blocked('Invalid or cloud-tagged local model')
        return self.http.call('/api/delete', {'model': model}, method='DELETE', timeout=45)

def local_candidate(name):
    # Conservative: only operator-approved tags, never automatically trust discovery.
    return bool(name) and '/' not in name and 'cloud' not in name.lower()

def plan(models, approved, provider='auto', complexity='simple'):
    eligible = sorted({m['name'] for m in models if local_candidate(m['name']) and m['name'] in approved})
    if provider in CLI or provider in CLOUD or provider == 'litellm':
        return {'status': 'blocked', 'provider': provider, 'reason': 'Cloud execution not homologated; no additional spending authorized'}
    if complexity == 'advanced' and provider == 'auto':
        return {'status': 'review', 'provider': None, 'reason': 'Advanced task requires human choice; no benchmark yet'}
    if not eligible:
        return {'status': 'blocked', 'provider': None, 'reason': 'No installed and explicitly approved local model'}
    return {'status': 'ready', 'provider': 'ollama', 'model': eligible[0], 'reason': 'Approved local model; no external inference billing expected'}

class State:
    def __init__(self, root):
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.db = sqlite3.connect(root / 'state.sqlite3')
        self.db.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, at TEXT DEFAULT CURRENT_TIMESTAMP, action TEXT, status TEXT)')
        self.db.execute('CREATE TABLE IF NOT EXISTS registry (source TEXT PRIMARY KEY, snapshot TEXT NOT NULL)')
        self.db.commit()

    def event(self, action, status):
        with self.db:
            self.db.execute('INSERT INTO events(action,status) VALUES (?,?)', (action, status))

    def save(self, source, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO registry VALUES (?,?)', (source, json.dumps(value)))

    def catalog(self):
        return {k: json.loads(v) for k,v in self.db.execute('SELECT source,snapshot FROM registry')}

    def snapshot(self, source):
        row = self.db.execute('SELECT snapshot FROM registry WHERE source=?', (source,)).fetchone()
        return json.loads(row[0]) if row else None

    def costs(self):
        return {'additional_cloud_budget_usd': 0, 'cloud_execution_enabled': False, 'events': dict(self.db.execute('SELECT action || ":" || status, COUNT(*) FROM events GROUP BY action,status')), 'local_energy_cost': 'unknown'}

def discover(ollama, gateway=None):
    result = {'cli': {k: {'installed': bool(shutil.which(v)), 'authenticated': 'unknown', 'execution': 'blocked'} for k,v in CLI.items()}, 'cloud': {k: 'disabled' for k in CLOUD}, 'ollama': {'status': 'unavailable', 'models': []}, 'litellm': {'status': 'not configured'}}
    try:
        result['ollama'] = {'status': 'reachable', 'version': ollama.version(), 'models': ollama.inventory()}
    except (OSError, ValueError, KeyError, TypeError, Blocked):
        pass
    if gateway:
        try:
            result['litellm'] = {'status': 'reachable', 'models': HTTP(gateway).call('/v1/models')['data'], 'execution': 'blocked'}
        except (OSError, ValueError, KeyError, TypeError, Blocked):
            result['litellm'] = {'status': 'unavailable', 'execution': 'blocked'}
    return result

def configure_engine_parsers(sub):
    engines = sub.add_parser('engines', help='Discover inference runtimes and installation instructions')
    eng = engines.add_subparsers(dest='engine_command', required=True)
    for name in ('list', 'status'):
        eng.add_parser(name)
    install = eng.add_parser('install'); install.add_argument('engine', choices=[e['id'] for e in em.ENGINES])
    releases = eng.add_parser('releases'); releases.add_argument('--engine', choices=list(oc.ENGINE_REPOS), default='ollama')

    models = sub.add_parser('models', help='Search and manage Ollama models')
    mod = models.add_subparsers(dest='model_command', required=True)
    srch = mod.add_parser('search'); srch.add_argument('query', nargs='?', default=''); srch.add_argument('--task', choices=['general','reasoning','coding','vision'])
    rec = mod.add_parser('recommend'); rec.add_argument('--task', choices=['general','reasoning','coding','vision'], default='coding')
    online = mod.add_parser('online'); online.add_argument('query'); online.add_argument('--limit', type=int, default=10)
    research = mod.add_parser('research', help='Describe a task; discover compatible models across official catalogs without downloads')
    research.add_argument('goal')
    research.add_argument('--limit', type=int, default=6)
    research.add_argument('--scout-model', help='Explicit installed local LLM for objective classification')
    research.add_argument('--trust-local-endpoint', action='store_true')
    research.add_argument('--source', choices=list(scout.SOURCE_IDS), action='append')
    research.add_argument('--leads-file', help='Optional untrusted ChatGPT-style JSON source hints; adapter IDs only')
    research.add_argument('--offline', action='store_true', help='Only installed and curated local models')
    fit = mod.add_parser('fit'); fit.add_argument('model'); fit.add_argument('--models-dir')
    preflight = mod.add_parser('preflight', help='Check official Ollama manifest and storage before an approved download')
    preflight.add_argument('model'); preflight.add_argument('--storage-path', required=True)
    acquire = mod.add_parser('install', help='Download an approved model after saved manifest preflight')
    acquire.add_argument('model'); acquire.add_argument('--confirm-download', action='store_true')
    acquire.add_argument('--license-reviewed', action='store_true')
    acquire.add_argument('--trust-local-endpoint', action='store_true')
    for name in ('installed', 'running'):
        mod.add_parser(name)
    show = mod.add_parser('inspect'); show.add_argument('model')
    pull = mod.add_parser('pull'); pull.add_argument('model'); pull.add_argument('--confirm-download', action='store_true'); pull.add_argument('--trust-local-endpoint', action='store_true'); pull.add_argument('--models-dir')
    delete = mod.add_parser('delete'); delete.add_argument('model'); delete.add_argument('--confirm-delete', action='store_true'); delete.add_argument('--trust-local-endpoint', action='store_true')
    test = mod.add_parser('test'); test.add_argument('model'); test.add_argument('--trust-local-endpoint', action='store_true')
    bench = mod.add_parser('benchmark'); bench.add_argument('model')
    bench.add_argument('--trust-local-endpoint', action='store_true')
    bench.add_argument('--keep-alive', choices=list(lw.KEEP_ALIVE), default='5m')
    bench.add_argument('--max-tokens', type=int, choices=list(lw.MAX_TOKENS), default=64)
    sub.add_parser('gpu', help='Inspect GPUs without privileged changes')
    workers = sub.add_parser('workers', help='Inspect workers (local only in 0.1.4)')
    wsub = workers.add_subparsers(dest='worker_command', required=True)
    wsub.add_parser('local')
    snapshot = wsub.add_parser('snapshot', help='Export metadata JSON for manual transfer')
    snapshot.add_argument('--id', required=True)
    local = wsub.add_parser('enroll-local', help='Explicitly record local host metadata')
    local.add_argument('--id', required=True)
    local.add_argument('--confirm-enroll', action='store_true')
    local.add_argument('--replace', action='store_true')
    imported = wsub.add_parser('import-file', help='Read a manually transferred worker snapshot')
    imported.add_argument('path')
    imported.add_argument('--confirm-import', action='store_true')
    imported.add_argument('--replace', action='store_true')
    wsub.add_parser('list')
    show = wsub.add_parser('show'); show.add_argument('worker_id')
    forget = wsub.add_parser('forget'); forget.add_argument('worker_id')
    forget.add_argument('--confirm-forget', action='store_true')
    sub.add_parser('wizard', help='Interactive read-first walkthrough for local engines/models')
    sub.add_parser('console', help='Readable interactive hub: discover, plan, choose, download, delete and local prompts')
    tasks = sub.add_parser('tasks', help='Local task lifecycle: no generated code execution')
    tsub = tasks.add_subparsers(dest='task_command', required=True)
    create = tsub.add_parser('create', help='Register a fixed acceptance profile')
    create.add_argument('--id', required=True)
    create.add_argument('--model', required=True)
    create.add_argument('--profile', default=tm.PROFILE, choices=[tm.PROFILE])
    tsub.add_parser('list')
    show_task = tsub.add_parser('show'); show_task.add_argument('task_id')
    run_task = tsub.add_parser('run'); run_task.add_argument('task_id')
    run_task.add_argument('--trust-local-endpoint', action='store_true')
    eval_task = tsub.add_parser('evaluate'); eval_task.add_argument('task_id')
    eval_task.add_argument('--response-file', required=True)
    verify_task = tsub.add_parser('verify', help='Opt-in bubblewrap-only functional tests')
    verify_task.add_argument('task_id')
    verify_task.add_argument('--confirm-untrusted-execution', action='store_true')
    sandbox_check = tsub.add_parser('sandbox-check', help='Trusted, harmless isolation smoke test')
    sandbox_check.add_argument('--confirm-isolation-probe', action='store_true')


def manage(a, ollama, state):
    if a.cmd == 'tasks':
        if a.task_command == 'create':
            return tm.create(state, a.id, model=a.model, profile=a.profile)
        if a.task_command == 'list':
            return tm.list_tasks(state)
        if a.task_command == 'show':
            return tm.show(state, a.task_id)
        if a.task_command == 'evaluate':
            return tm.evaluate_file(state, a.task_id, a.response_file)
        if a.task_command == 'verify':
            return tm.verify(state, a.task_id,
                             confirm_untrusted_execution=a.confirm_untrusted_execution)
        if a.task_command == 'sandbox-check':
            return sp.check(confirmed=a.confirm_isolation_probe)
        if a.task_command == 'run':
            return tm.run(state, ollama, a.task_id,
                          approved=a.approve_local, trust_local_endpoint=a.trust_local_endpoint)
        raise Blocked('Unknown tasks operation')
    if a.cmd == 'gpu':
        return em.gpu_inventory()
    if a.cmd == 'workers':
        if a.worker_command == 'local':
            return lw.local_worker(ollama, em.gpu_inventory)
        if a.worker_command == 'snapshot':
            return wr.local_manifest(a.id, lw.local_worker(ollama, em.gpu_inventory))
        if a.worker_command == 'enroll-local':
            if not a.confirm_enroll:
                raise Blocked('Explicit --confirm-enroll required; no worker has been registered')
            manifest = wr.local_manifest(a.id, lw.local_worker(ollama, em.gpu_inventory))
            return wr.enroll(state, manifest, replace=a.replace)
        if a.worker_command == 'import-file':
            if not a.confirm_import:
                raise Blocked('Explicit --confirm-import required; no worker has been registered')
            return wr.enroll(state, wr.read_manifest(a.path), replace=a.replace)
        if a.worker_command == 'list':
            return {'workers': wr.list_workers(state),
                    'warning':'Records are unverified snapshots, not live heartbeats or authorization'}
        if a.worker_command == 'show':
            return wr.show(state, a.worker_id)
        if a.worker_command == 'forget':
            if not a.confirm_forget:
                raise Blocked('Explicit --confirm-forget required; only local metadata is affected')
            return wr.forget(state, a.worker_id)
        raise Blocked('Unsupported worker operation')
    if a.cmd == 'wizard':
        return wizard(ollama, state)
    if a.cmd == 'engines':
        if a.engine_command == 'releases':
            result = oc.official_engine_release(a.engine)
            if a.engine == 'ollama':
                try: result['installed_version'] = ollama.version()
                except (OSError, ValueError, KeyError, TypeError): result['installed_version'] = 'unknown'
            state.save('official-release:' + a.engine, result)
            return result
        if a.engine_command in ('list', 'status'):
            return {'engines': em.engines_catalog(ollama if a.engine_command == 'status' else None)}
        if a.engine != 'ollama':
            return {'status': 'planned', 'engine': a.engine, 'reason': 'Install adapter not yet homologated; no changes made'}
        return {'status': 'manual-approval-required', 'engine': 'ollama',
                'instructions': ['Review docs/proxmox-rocky9-ollama.md',
                                 'bash scripts/bootstrap-ollama-lxc.sh --check',
                                 'sudo bash scripts/bootstrap-ollama-lxc.sh --install'],
                'note': 'Commands are guidance only; nothing executed'}
    if a.model_command == 'research':
        sources=scout.validate_leads(a.leads_file) if a.leads_file else tuple(a.source or scout.SOURCE_IDS)
        return scout.research(a.goal, ollama=ollama, state=state,
                              limit=a.limit, scout_model=a.scout_model,
                              approved=a.approve_local, trusted=a.trust_local_endpoint,
                              sources=sources, offline=a.offline)
    if a.model_command == 'preflight':
        if not rg.valid_tag(a.model):
            raise Blocked('Invalid default-library Ollama model tag')
        result = rg.preflight(a.model, a.storage_path)
        result['ollama_endpoint'] = ollama.http.base
        state.save('pull-plan:' + a.model, result)
        return result
    if a.model_command == 'install':
        if not (a.confirm_download and a.license_reviewed and a.trust_local_endpoint):
            raise Blocked('Explicit --confirm-download --license-reviewed --trust-local-endpoint are required')
        if not rg.valid_tag(a.model):
            raise Blocked('Invalid default-library Ollama model tag')
        endpoint = urlsplit(ollama.http.base)
        if endpoint.hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise Blocked('Automated model installation is restricted to local Ollama; remote workers require authenticated transport')
        approval = state.snapshot('pull-plan:' + a.model)
        if not isinstance(approval, dict) or approval.get('status') != 'ready_for_review':
            raise Blocked('Run models preflight first and resolve storage warnings')
        if approval.get('ollama_endpoint') != ollama.http.base or approval.get('model') != a.model:
            raise Blocked('Endpoint/model differs from approved preflight')
        timestamp = datetime.fromisoformat(approval['created_at'])
        age = datetime.now(timezone.utc) - timestamp
        if not timedelta(0) <= age <= timedelta(hours=1):
            raise Blocked('Preflight expired; prepare a new plan')
        current = rg.fetch_manifest(a.model)
        if not rg.same_manifest(approval.get('manifest'), current):
            raise Blocked('Registry manifest changed since preflight; run preflight again')
        disk = rg.storage_probe(approval['disk']['path'], current['total_bytes'])
        if not disk['enough_by_estimate']:
            raise Blocked('Insufficient space in selected storage filesystem')
        outcome = ollama.pull(a.model)
        if outcome.get('status') != 'success':
            raise Blocked('Ollama did not confirm download')
        if a.model not in [m.get('name') for m in ollama.inventory()]:
            raise Blocked('Download responded success but model is not listed by local Ollama')
        return {'status': 'success', 'installed_model': a.model, 'preflight_sha256': current['manifest_sha256'],
                'notice': 'Ollama registry tag may be mutable after preflight. Validate model license, size and GPU offload before use.'}
    if a.model_command == 'online':
        result = oc.search_huggingface(a.query, a.limit)
        state.save('huggingface:' + a.query.casefold().strip(), result)
        return result
    if a.model_command == 'fit':
        if not em.valid_local_tag(a.model):
            raise Blocked('Only known, curated Ollama tags can be evaluated')
        match = next((m for m in em.MODELS if m['tag'] == a.model), None)
        if match is None: raise Blocked('Model not in curated compatibility catalog')
        gpu = em.gpu_inventory()
        eligible = []
        for g in gpu['gpus']:
            available = round(g['memory_free_mib'] / 1024, 2)
            reserve = 1.0
            eligible.append({'gpu': g['name'], 'available_gib': available,
                             'minimum_reserve_gib': reserve,
                             'fit_by_weights_only': match['weights_gib'] + reserve <= available})
        return {'model': a.model, 'weights_gib_estimate': match['weights_gib'],
                'gpu': eligible, 'disk': em.estimated_download_check(a.model, a.models_dir),
                'status': 'estimate_only',
                'warning': 'No runtime/context/KV-cache benchmark. Some weights may run on CPU; estimate is not a fit guarantee.'}
    if a.model_command in ('search', 'recommend'):
        try:
            installed = [m['name'] for m in ollama.inventory()]
        except (OSError, ValueError, KeyError, TypeError, Blocked):
            installed = []
        gpus = em.gpu_inventory()['gpus']
        max_vram = max((g['memory_total_mib'] for g in gpus), default=None)
        if a.model_command == 'search':
            matches = em.search_models(a.query, a.task, max_vram, installed)
        else:
            matches = em.search_models(task=a.task, vram_mib=max_vram, installed=installed)
        return {'catalog': 'built-in curated snapshot; not live internet search', 'gpu_vram_mib': max_vram,
                'models': matches, 'note': 'Weights size alone does not guarantee GPU fit; verify license/quantization/disk/context'}
    if a.model_command == 'installed':
        return {'models': ollama.inventory()}
    if a.model_command == 'running':
        return {'models': ollama.running()}
    if not em.valid_local_tag(a.model):
        raise Blocked('Use a valid explicit local model tag (no cloud or namespace)')
    if a.model_command == 'inspect':
        obj = ollama.inspect(a.model)
        return {'model': a.model, 'details': obj.get('details'), 'parameters': obj.get('parameters'), 'modified_at': obj.get('modified_at')}
    if not a.trust_local_endpoint:
        raise Blocked('Confirm the Ollama endpoint is a local, non-cloud runtime using --trust-local-endpoint')
    if a.model_command == 'pull':
        if not a.confirm_download:
            raise Blocked('Explicit --confirm-download required')
        if a.model not in [m['tag'] for m in em.MODELS]:
            raise Blocked('In 0.1.1, model must be in curated local catalog; see devhub models search')
        space = em.estimated_download_check(a.model, a.models_dir)
        if space['space'] == 'insufficient_estimate':
            raise Blocked('Disk space below conservative weights estimate')
        out = ollama.pull(a.model)
        if out.get('status') != 'success':
            raise Blocked('Download not confirmed by Ollama')
        return {'status':'success', 'model':a.model, 'space_estimate':space}
    if a.model_command == 'delete':
        if not a.confirm_delete:
            raise Blocked('Explicit --confirm-delete required')
        if a.model not in [m['name'] for m in ollama.inventory()]:
            raise Blocked('Model must exist on selected Ollama endpoint before deletion')
        ollama.delete(a.model)
        return {'status':'success','deleted':a.model}
    if a.model_command == 'benchmark':
        if not a.trust_local_endpoint:
            raise Blocked('Explicit --trust-local-endpoint required for benchmark')
        endpoint = urlsplit(ollama.http.base)
        if endpoint.hostname not in ('127.0.0.1', 'localhost', '::1'):
            raise Blocked('Benchmarks require a locally verified Ollama endpoint in this version')
        result = lw.benchmark(ollama, a.model, em.gpu_inventory,
                              keep_alive=a.keep_alive, max_tokens=a.max_tokens)
        state.save('benchmark:' + a.model, result)
        return result
    if a.model_command == 'test':
        if a.model not in [m['name'] for m in ollama.inventory()]:
            raise Blocked('Model must be installed before test')
        response = ollama.generate(a.model, 'Responda somente OK.', num_predict=32)
        running = ollama.running()
        model_stat = next((m for m in running if m.get('name') == a.model), {})
        return {'status':'ok', 'model':a.model, 'response_preview':response[:300],
                'runner_size_vram_bytes': model_stat.get('size_vram'),
                'gpu_probe':em.gpu_inventory(),
                'note':'An API reply proves inference only. Verify real GPU offload with ollama ps / nvidia-smi.'}
    raise Blocked('Unknown model command')


def wizard(ollama, state):
    """Read-mostly interactive assistant; no implicit downloading or paid inference."""
    if not sys.stdin.isatty():
        raise Blocked('wizard requires an interactive terminal')
    print('DevHub 0.1.4 | Assistente de motores locais')
    print('Operacoes pagas e instalacao automatica sem confirmacao permanecem desativadas.')
    while True:
        print()
        print('[1] GPU e worker local [2] Modelos instalados [3] Encontrar modelos')
        print('[4] Preparar download (nao instala) [5] Testar modelo local [0] Sair')
        try:
            choice = input('Escolha: ').strip()
        except (EOFError, KeyboardInterrupt):
            return {'status': 'cancelled'}
        if choice == '0':
            return {'status': 'finished'}
        if choice == '1':
            print(json.dumps(lw.local_worker(ollama, em.gpu_inventory), indent=2, ensure_ascii=False))
        elif choice == '2':
            try:
                print(json.dumps(ollama.inventory(), indent=2, ensure_ascii=False))
            except (OSError, ValueError, KeyError, TypeError):
                print('Ollama indisponivel neste momento.')
        elif choice == '3':
            q = input('Procure modelos do catalogo local (nome ou tarefa): ').strip()
            print(json.dumps(em.search_models(q), indent=2, ensure_ascii=False))
            print('Busca oficial online separada: devhub models online "consulta"')
        elif choice == '4':
            tag = input('Modelo local exato (ex. qwen2.5-coder:3b): ').strip()
            storage = input('Diretorio para verificar espaco livre (ex. /var/lib): ').strip()
            if not rg.valid_tag(tag):
                print('Modelo invalido; operacao cancelada.')
                continue
            try:
                result = rg.preflight(tag, storage)
                result['ollama_endpoint'] = ollama.http.base
                state.save('pull-plan:' + tag, result)
                print(json.dumps(result, ensure_ascii=False, indent=2))
                print('Para instalar após revisar a licença:')
                print('devhub models install ' + tag +
                      ' --confirm-download --license-reviewed --trust-local-endpoint')
                print('Nenhum download foi iniciado.')
            except (OSError, ValueError, rg.RegistryError) as ex:
                print('Falha no preflight: ' + (str(ex) if isinstance(ex, rg.RegistryError) else type(ex).__name__))
        elif choice == '5':
            model = input('Tag do modelo instalado: ').strip()
            if not lw.MODEL.fullmatch(model) or 'cloud' in model.lower():
                print('Modelo invalido.')
                continue
            if input('Confirma Ollama LOCAL e teste na GPU? Digite SIM: ').strip() != 'SIM':
                print('Cancelado.')
                continue
            if urlsplit(ollama.http.base).hostname not in ('localhost','127.0.0.1','::1'):
                print('Teste remoto bloqueado.')
                continue
            try:
                result = lw.benchmark(ollama, model, em.gpu_inventory, keep_alive='5m')
                state.save('benchmark:' + model, result)
                print(json.dumps(result, ensure_ascii=False, indent=2))
            except (OSError, ValueError, KeyError, TypeError, lw.WorkerError) as ex:
                print('Falha no teste: ' + (str(ex) if isinstance(ex, lw.WorkerError) else type(ex).__name__))
        else:
            print('Opcao desconhecida.')

def main(argv=None):
    p = argparse.ArgumentParser(prog='devhub')
    p.add_argument('--version', action='version', version=VERSION)
    p.add_argument('--state', default=os.getenv('DEVHUB_STATE', str(Path.home()/'.local/state/devhub')))
    p.add_argument('--ollama', default=os.getenv('DEVHUB_OLLAMA', 'http://127.0.0.1:11434'))
    p.add_argument('--litellm', default=os.getenv('DEVHUB_LITELLM'))
    p.add_argument('--approve-local', action='append', default=[], help='Locally verified model tag; repeat as needed')
    s = p.add_subparsers(dest='cmd', required=True)
    for cmd in ('doctor','discover','catalog','costs'):
        s.add_parser(cmd)
    pull = s.add_parser('pull'); pull.add_argument('model'); pull.add_argument('--confirm-download', action='store_true'); pull.add_argument('--trust-local-endpoint', action='store_true')
    for cmd in ('plan','run'):
        t = s.add_parser(cmd); t.add_argument('prompt'); t.add_argument('--provider', choices=['auto','ollama','litellm',*CLI,*CLOUD], default='auto'); t.add_argument('--complexity', choices=['simple','advanced'], default='simple'); t.add_argument('--trust-local-endpoint', action='store_true')
    configure_engine_parsers(s)
    a = p.parse_args(argv)
    os.umask(0o077)
    state = State(Path(a.state))
    action = a.cmd + ('.' + (getattr(a, 'engine_command', None) or getattr(a, 'model_command', None) or getattr(a, 'task_command', None)) if a.cmd in ('engines','models','tasks') else '')
    try:
        ollama = Ollama(a.ollama)
        if a.cmd in ('doctor','discover'):
            out = discover(ollama, a.litellm)
            if a.cmd == 'doctor': out['gpu'] = em.gpu_inventory()
            if a.cmd == 'discover': state.save('discovery', out)
        elif a.cmd == 'catalog': out = state.catalog()
        elif a.cmd == 'console':
            if not sys.stdin.isatty():
                raise Blocked('console requires an interactive terminal (TTY)')
            out = hc.Hub(ollama, state, em, oc, rg, manage, blocked_error=Blocked).run()
        elif a.cmd == 'costs': out = state.costs()
        elif a.cmd in ('engines', 'models', 'gpu', 'workers', 'wizard', 'tasks'):
            out = manage(a, ollama, state)
        elif a.cmd == 'pull':
            if not a.confirm_download or not a.trust_local_endpoint:
                raise Blocked('Both --confirm-download and --trust-local-endpoint are required')
            out = ollama.pull(a.model)
            if out.get('status') != 'success': raise Blocked('Download not confirmed')
        else:
            try: models = ollama.inventory()
            except (OSError, ValueError, KeyError, TypeError, Blocked): models = []
            out = plan(models, a.approve_local, a.provider, a.complexity)
            if a.cmd == 'run':
                if out['status'] != 'ready': raise Blocked(out['reason'])
                if not a.trust_local_endpoint: raise Blocked('Confirm endpoint only performs local inference with --trust-local-endpoint')
                out['response'] = ollama.generate(out['model'], a.prompt)
        # The output is structured JSON; audit status must always be a short string.
        # Never pass nested worker details or arbitrary objects to SQLite.
        result_status = out.get('status', 'ok')
        audit_status = result_status if isinstance(result_status, str) else 'ok'
        state.event(action, audit_status)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        # The containment probe is a hard safety gate: a failed check must
        # produce a nonzero process exit, not just a warning in JSON.
        if a.cmd == 'tasks' and getattr(a, 'task_command', None) == 'sandbox-check':
            return 0 if audit_status == 'passed' else 2
        return 0 if audit_status not in ('blocked','review') else 2
    except (OSError, ValueError, KeyError, TypeError, Blocked, oc.CatalogError, rg.RegistryError, lw.WorkerError, wr.WorkerRegistryError, tm.TaskError, sp.sandbox.SandboxError, scout.ScoutError) as exc:
        state.event(action, 'blocked' if isinstance(exc, Blocked) else 'error')
        print(json.dumps({'status':'error','reason': str(exc) if isinstance(exc, (Blocked, oc.CatalogError, rg.RegistryError, lw.WorkerError, wr.WorkerRegistryError, tm.TaskError, sp.sandbox.SandboxError, scout.ScoutError)) else type(exc).__name__}), file=sys.stderr)
        return 2
    finally:
        state.db.close()

if __name__ == '__main__':
    sys.exit(main())
