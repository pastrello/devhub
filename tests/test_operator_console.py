"""Console integration tests: never download or call cloud, fake all external IO."""
import io
import re
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import devhub
import devhub_console as hub
import cloud_catalog

class MemoryState:
    def __init__(self):
        self.data = {}
    def snapshot(self, key):
        return self.data.get(key)
    def save(self, key, value):
        self.data[key] = value

class FakeOllama:
    def __init__(self, base='http://127.0.0.1:11434'):
        self.http = type('HTTP', (), {'base': base})()
        self.download_calls = []
        self.delete_calls = []
        self.inference_calls = []
        self.models = [
            {'name':'qwen3:4b','size':2600000000},
            {'name':'qwen2.5-coder:3b','size':2100000000},
        ]
    def inventory(self):
        return list(self.models)
    def version(self):
        return '0.40.17'
    def generate(self, model, prompt, num_predict):
        self.inference_calls.append((model,prompt,num_predict))
        return 'resposta local'
    def pull(self,model):
        self.download_calls.append(model)
        return {'status':'success'}
    def delete(self,model):
        self.delete_calls.append(model)
        self.models = [m for m in self.models if m['name'] != model]
        return {'status':'success'}

class FakeEngines:
    MODELS = [
        {'tag':'qwen3:4b', 'tasks':['general'], 'weights_gib':2.5},
        {'tag':'qwen2.5-coder:3b', 'tasks':['coding'], 'weights_gib':1.9},
    ]
    def valid_local_tag(self, tag):
        return bool(re.fullmatch(r'[a-z0-9_.-]+:[a-z0-9_.-]+',tag))
    def gpu_inventory(self):
        return {'status':'ok','gpus':[{'name':'RTX 3060 Ti',
                      'memory_free_mib':6500,'memory_total_mib':8192}]}
    def search_models(self, query='', task=None, vram_mib=None, installed=()):
        return [dict(x, installed=x['tag'] in installed)
                for x in self.MODELS if (not query or query in x['tag'])
                and (not task or task in x['tasks'])]

class FakeOnline:
    class CatalogError(Exception):
        pass
    def __init__(self):
        self.calls = []
    def search_huggingface(self, query, limit):
        self.calls.append((query,limit))
        return {'source':'huggingface','models':[
            {'id':'open/test','license':'apache-2.0',
             'pipeline':'text-generation','gated':False}]}

class FakeRegistry:
    class RegistryError(Exception):
        pass

class InteractiveHubTests(unittest.TestCase):
    def setUp(self):
        self.ollama=FakeOllama()
        self.state=MemoryState()
        self.engines=FakeEngines()
        self.online=FakeOnline()
        self.registry=FakeRegistry()
        self.printed=[]
        self.manager_calls=[]
        self.cloud_source = type('FakeCloud', (), {
            'CloudCatalogError': cloud_catalog.CloudCatalogError,
            'fetch_free_models': lambda _, limit=20: {
                'source':'openrouter_free_catalog',
                'models':[{'id':'open/model:free','context_length':32000,
                           'open_source_license':'unverified'}],
                'count':1,'inference_enabled':False,
            }
        })()
    def manager(self, args, ollama, state):
        self.manager_calls.append(args)
        if args.model_command=='preflight':
            return {'status':'ready_for_review', 'model':args.model,
                    'manifest':{'url':'https://registry.ollama.ai/v2/library/qwen3/manifests/4b',
                                'total_bytes':3000000000},
                    'disk':{'free_bytes':60000000000}}
        if args.model_command=='install':
            return {'status':'success','installed_model':args.model}
        if args.model_command=='delete':
            return {'status':'success','deleted':args.model}
        raise AssertionError('Unexpected manager command')
    def make(self, answers=()):
        choices=iter(answers)
        return hub.Hub(self.ollama,self.state,self.engines,self.online,
                       self.registry,self.manager,
                       input_fn=lambda _:next(choices), output=self.printed.append,
                       cloud_source=self.cloud_source)
    def text(self):
        return '\n'.join(self.printed)

    def test_render_table_is_legible_and_sanitizes_controls(self):
        result=hub.render_table(('Nome','Detalhe'), [('a\x1b[31m','b\nc')],width=70)
        self.assertIn('Nome', result)
        self.assertNotIn('\x1b', result)
        self.assertNotIn('\n'+'c', result)

    def test_launch_exit_does_not_call_network_or_change_models(self):
        result=self.make(['0']).run()
        self.assertEqual(result['status'],'finished')
        self.assertFalse(self.manager_calls)
        self.assertEqual(self.online.calls,[])
        self.assertEqual(self.ollama.inference_calls,[])
        self.assertIn('CENTRAL DE MODELOS', self.text())

    def test_unknown_menu_choice_does_nothing(self):
        result=self.make(['999','0']).run()
        self.assertEqual(result['status'],'finished')
        self.assertIn('Opcao nao reconhecida',self.text())
        self.assertFalse(self.manager_calls)

    def test_online_search_is_metadata_only(self):
        operator=self.make(['qwen coder'])
        operator.online_search()
        self.assertEqual(self.online.calls,[('qwen coder',10)])
        self.assertIn('huggingface:qwen coder',self.state.data)
        self.assertFalse(self.manager_calls)
        self.assertFalse(self.ollama.inference_calls)
        self.assertIn('NAO e um tag Ollama',self.text())

    def test_online_search_short_query_is_not_sent(self):
        self.make(['x']).online_search()
        self.assertEqual(self.online.calls,[])

    def test_catalog_and_recommendation_are_read_only(self):
        self.make(['coder']).local_catalog()
        self.assertIn('qwen2.5-coder:3b',self.text())
        self.assertFalse(self.manager_calls)
        self.printed.clear()
        self.make(['1','1']).recommend()
        self.assertEqual(self.state.data['console:selected_model']['model'],
                         'qwen2.5-coder:3b')

    def test_explicit_model_selection_persists_between_sessions(self):
        self.make(['1']).choose_installed()
        self.assertEqual(self.state.data['console:selected_model']['model'],'qwen3:4b')
        self.assertEqual(self.make().selected,'qwen3:4b')

    def test_remote_endpoint_blocks_download_deletion_and_prompt(self):
        self.ollama=FakeOllama('https://example.com:443')
        operator=self.make()
        operator.download()
        operator.delete()
        operator.selected='qwen3:4b'
        operator.prompt_local()
        self.assertFalse(self.manager_calls)
        self.assertFalse(self.ollama.inference_calls)
        self.assertIn('BLOQUEADO',self.text())

    def test_real_manage_preflight_integration_does_not_pull(self):
        # Unlike the isolated mock manager, this calls devhub.manage and
        # exercises its CLI dispatch plus SQLite preflight state.
        with tempfile.TemporaryDirectory() as root:
            state = devhub.State(Path(root))
            manifest = {
                'model':'qwen3:4b',
                'url':'https://registry.ollama.ai/v2/library/qwen3/manifests/4b',
                'total_bytes':3000000000,
                'manifest_sha256':'a'*64,
            }
            preflight = {
                'status':'ready_for_review',
                'model':'qwen3:4b',
                'manifest':manifest,
                'disk':{'path':'/var/lib','free_bytes':50000000000,
                        'enough_by_estimate':True},
                'created_at': datetime.now(timezone.utc).isoformat(),
            }
            operator = hub.Hub(self.ollama,state,self.engines,self.online,
                               self.registry,devhub.manage,
                               input_fn=lambda message, it=iter(['1','','NAO']): next(it),
                               output=self.printed.append)
            with patch('devhub.rg.preflight',return_value=preflight):
                operator.download()
            saved = state.snapshot('pull-plan:qwen3:4b')
            self.assertEqual(saved['model'],'qwen3:4b')
            self.assertEqual(saved['ollama_endpoint'],'http://127.0.0.1:11434')
            self.assertEqual(self.ollama.download_calls, [])
            state.db.close()

    def test_real_manage_install_rechecks_approved_manifest(self):
        # No real network: confirms the console's adapter keeps all
        # original preflight, manifest recheck and explicit approval gates.
        with tempfile.TemporaryDirectory() as root:
            state = devhub.State(Path(root))
            manifest = {
                'model':'qwen3:4b',
                'url':'https://registry.ollama.ai/v2/library/qwen3/manifests/4b',
                'total_bytes':3000000000,
                'manifest_sha256':'b'*64,
            }
            planned = {
                'status':'ready_for_review', 'model':'qwen3:4b',
                'manifest':manifest,
                'disk':{'path':'/var/lib','free_bytes':50000000000,
                        'enough_by_estimate':True},
                'created_at': datetime.now(timezone.utc).isoformat(),
            }
            choices=iter(['1','','LI A LICENCA','BAIXAR qwen3:4b'])
            operator=hub.Hub(self.ollama,state,self.engines,self.online,
                             self.registry,devhub.manage,
                             input_fn=lambda _:next(choices),
                             output=self.printed.append)
            with patch('devhub.rg.preflight',return_value=planned), \
                 patch('devhub.rg.fetch_manifest',return_value=manifest) as fetch, \
                 patch('devhub.rg.storage_probe',return_value={
                     'path':'/var/lib','enough_by_estimate':True}) as disk:
                operator.download()
            self.assertEqual(self.ollama.download_calls,['qwen3:4b'])
            fetch.assert_called_once_with('qwen3:4b')
            disk.assert_called_once()
            self.assertIn('Resultado do download: success',
                          '\n'.join(self.printed))
            state.db.close()

    def test_download_cancellation_before_preflight(self):
        self.make(['0']).download()
        self.assertEqual(self.manager_calls,[])

    def test_download_requires_both_exact_confirmations(self):
        self.make(['1','','LI A LICENCA','NAO']).download()
        self.assertEqual([c.model_command for c in self.manager_calls],['preflight'])
        self.assertIn('Cancelado',self.text())

    def test_download_requires_license_ack(self):
        self.make(['1','','NAO']).download()
        self.assertEqual([c.model_command for c in self.manager_calls],['preflight'])

    def test_download_calls_existing_security_gates_after_approval(self):
        self.make(['1','','LI A LICENCA','BAIXAR qwen3:4b']).download()
        self.assertEqual([c.model_command for c in self.manager_calls],
                         ['preflight','install'])
        approved=self.manager_calls[-1]
        self.assertTrue(approved.confirm_download)
        self.assertTrue(approved.license_reviewed)
        self.assertTrue(approved.trust_local_endpoint)

    def test_preflight_blocked_never_downloads(self):
        def denied(args, ollama, state):
            self.manager_calls.append(args)
            return {'status':'blocked_insufficient_space'}
        operator=self.make(['1','/var/lib'])
        operator.manager=denied
        operator.download()
        self.assertEqual(len(self.manager_calls),1)
        self.assertIn('DOWNLOAD BLOQUEADO',self.text())

    def test_delete_requires_exact_tag_confirmation(self):
        self.make(['1','apagar qwen3:4b']).delete()
        self.assertEqual(self.manager_calls,[])

    def test_real_manage_delete_requires_tag_and_calls_ollama_only_after_confirmation(self):
        with tempfile.TemporaryDirectory() as root:
            state = devhub.State(Path(root))
            no = hub.Hub(self.ollama,state,self.engines,self.online,
                         self.registry,devhub.manage,
                         input_fn=lambda message,it=iter(['1','NO']):next(it),
                         output=self.printed.append)
            no.delete()
            self.assertEqual(self.ollama.delete_calls, [])
            yes = hub.Hub(self.ollama,state,self.engines,self.online,
                          self.registry,devhub.manage,
                          input_fn=lambda message,it=iter(['1','APAGAR qwen3:4b']):next(it),
                          output=self.printed.append)
            yes.delete()
            self.assertEqual(self.ollama.delete_calls, ['qwen3:4b'])
            state.db.close()

    def test_delete_confirmed_uses_existing_gate_and_clears_selection(self):
        self.make(['1']).choose_installed()
        self.make(['1','APAGAR qwen3:4b']).delete()
        self.assertEqual([c.model_command for c in self.manager_calls],['delete'])
        self.assertTrue(self.manager_calls[-1].confirm_delete)
        self.assertEqual(self.state.data['console:selected_model']['model'],None)

    def test_prompt_requires_confirmation_even_with_auto_route(self):
        self.make(['Um resumo geral','NAO']).prompt_local()
        self.assertEqual(self.ollama.inference_calls,[])
        self.assertIn('SUGESTAO AUTOMATICA',self.text())
        self.printed.clear()
        self.make(['1']).choose_installed()
        self.make(['teste','NAO']).prompt_local()
        self.assertEqual(self.ollama.inference_calls,[])
        self.assertIn('Cancelado',self.text())

    def test_auto_route_coding_to_installed_local_model(self):
        self.make(['Escreva codigo python simples','SIM']).prompt_local()
        self.assertEqual(self.ollama.inference_calls,
                         [('qwen2.5-coder:3b','Escreva codigo python simples',256)])
        self.assertEqual(self.state.data['console:last_prompt']['route'], 'coding')
        self.assertNotIn('console:selected_model',self.state.data)
        self.assertIn('categoria coding',self.text())

    def test_auto_route_never_uses_uninstalled_or_cloud_model(self):
        self.ollama.models = [{'name':'unknown:cloud','size':1}]
        self.make(['Escreva python','SIM']).prompt_local()
        self.assertEqual(self.ollama.inference_calls,[])
        self.assertIn('Selecione no item 8',self.text())

    def test_prompt_local_with_confirmation_logs_only_digest(self):
        self.make(['1']).choose_installed()
        self.printed.clear()
        self.make(['Explique indices PostgreSQL','SIM']).prompt_local()
        self.assertEqual(self.ollama.inference_calls,
                         [('qwen3:4b','Explique indices PostgreSQL',256)])
        saved=self.state.data['console:last_prompt']
        self.assertNotIn('prompt',saved)
        self.assertNotIn('Explique indices PostgreSQL',str(saved))
        self.assertEqual(saved['mode'],'local_only')
        self.assertIn('resposta local',self.text())

    def test_stale_model_selection_cannot_execute(self):
        self.state.save('console:selected_model',{'model':'model:absent'})
        operator=self.make(['prompt de teste'])
        operator.prompt_local()
        self.assertEqual(self.ollama.inference_calls,[])

    def test_cloud_menu_discloses_no_execution(self):
        self.make(['NAO']).cloud()
        self.assertIn('sem inferencia',self.text())
        self.assertFalse(self.manager_calls)
        self.assertEqual(self.ollama.inference_calls,[])

    def test_cloud_query_approval_only_saves_disabled_model_plan(self):
        self.make(['CONSULTAR','1']).cloud()
        self.assertEqual(self.state.data['console:planned_cloud_model']['model'],
                         'open/model:free')
        self.assertEqual(self.state.data['console:planned_cloud_model']['execution'],
                         'disabled')
        self.assertFalse(self.manager_calls)
        self.assertEqual(self.ollama.inference_calls, [])
        self.assertIn('Nenhuma chamada de inferencia',self.text())

    def test_cloud_query_cancellation_does_not_write_plan(self):
        self.make(['NAO']).cloud()
        self.assertNotIn('console:planned_cloud_model',self.state.data)
        self.assertNotIn('console:openrouter_free_snapshot',self.state.data)

    def test_blocked_manager_operation_returns_to_menu(self):
        from types import SimpleNamespace
        class Denied(Exception):
            pass
        def refusal(args,ollama,state):
            raise Denied('Manifest changed; review again')
        choices=iter(['6','1','','0'])
        operator=hub.Hub(self.ollama,self.state,self.engines,self.online,
                         self.registry,refusal,
                         input_fn=lambda _:next(choices),
                         output=self.printed.append,
                         cloud_source=self.cloud_source,blocked_error=Denied)
        result=operator.run()
        self.assertEqual(result['status'],'finished')
        self.assertIn('Denied',self.text())
        self.assertEqual(self.ollama.download_calls,[])

    def test_cli_blocks_non_interactive_console(self):
        with tempfile.TemporaryDirectory() as root, \
             patch('sys.stdin.isatty',return_value=False), \
             patch('sys.stderr',new_callable=io.StringIO) as errors:
            code=devhub.main(['--state',root,'console'])
        self.assertEqual(code,2)
        self.assertIn('interactive terminal',errors.getvalue())

    def test_cli_can_enter_console_on_tty(self):
        with tempfile.TemporaryDirectory() as root, \
             patch('sys.stdin.isatty',return_value=True), \
             patch('devhub_console.Hub.run',return_value={'status':'finished'}) as run, \
             patch('sys.stdout',new_callable=io.StringIO):
            code=devhub.main(['--state',root,'console'])
        self.assertEqual(code,0)
        run.assert_called_once()

if __name__=='__main__':
    unittest.main()
