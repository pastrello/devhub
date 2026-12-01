"""AI Scout tests: no real internet, cloud inference or installs."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import ai_scout as scout
import devhub
import devhub_console

class Memory:
    def __init__(self): self.data={}
    def save(self,key,value):self.data[key]=value
    def snapshot(self,key):return self.data.get(key)

class FakeOllama:
    def __init__(self):
        self.http=SimpleNamespace(base='http://127.0.0.1:11434')
        self.models=[{'name':'qwen2.5-coder:3b'},{'name':'qwen3:4b'}]
        self.generated=[]
        self.answer='{"task":"coding","query":"coder"}'
    def inventory(self):return list(self.models)
    def generate(self,model,prompt,num_predict):
        self.generated.append((model,prompt,num_predict))
        return self.answer
    def pull(self,model):raise AssertionError('No downloads during research')
    def delete(self,model):raise AssertionError('No deletion during research')

class Tests(unittest.TestCase):
    def setUp(self):
        self.ollama=FakeOllama()
        self.state=Memory()
        self.gpu={'gpus':[{'memory_total_mib':8192,'memory_free_mib':6200}]}
        self.calls=[]
    def hf(self,q,n):
        self.calls.append(('huggingface',q,n))
        return {'models':[{'id':'Qwen/Qwen2.5-Coder-3B','license':'apache-2.0'}]}
    def ms(self,q,limit):
        self.calls.append(('modelscope',q,limit))
        return [{'source':'modelscope','id':'Qwen/Qwen2.5-Coder-3B',
                 'license':'apache-2.0','license_status':'declared_unverified'}]
    def router(self,limit):
        self.calls.append(('openrouter',limit))
        return {'models':[{'id':'vendor/coder:free','name':'Coder Free'}]}
    def do(self,**kwargs):
        return scout.research('Preciso programar Rust Python PostgreSQL',ollama=self.ollama,
                state=self.state,gpu=self.gpu,hug=self.hf,ms=self.ms,
                openrouter=self.router,**kwargs)

    def test_normalizes_objective_to_generic_terms(self):
        x=scout.interpret_goal('Preciso programar Python para um projeto privado')
        self.assertEqual((x['task'],x['query']),('coding','coder'))
        self.assertNotIn('projeto privado',x['query'])
    def test_rejects_invalid_goal(self):
        for value in ('a','x'*501,42):
            with self.subTest(value=str(value)[:10]),self.assertRaises(scout.ScoutError):
                scout.interpret_goal(value)
    def test_local_scout_needs_approval(self):
        with self.assertRaises(scout.ScoutError):
            scout.plan_goal('Rust programming',ollama=self.ollama,
                scout_model='qwen3:4b',approved=[],trusted=False)
        self.assertEqual(self.ollama.generated,[])
    def test_local_scout_rejects_cloud_endpoint(self):
        self.ollama.http.base='https://api.example.com'
        with self.assertRaises(scout.ScoutError):
            scout.plan_goal('Rust programming',ollama=self.ollama,
                scout_model='qwen3:4b',approved=['qwen3:4b'],trusted=True)
        self.assertEqual(self.ollama.generated,[])
    def test_local_scout_valid_json(self):
        result=scout.plan_goal('Rust programming',ollama=self.ollama,
            scout_model='qwen3:4b',approved=['qwen3:4b'],trusted=True)
        self.assertEqual(result['method'],'local_llm_checked')
        self.assertEqual(result['query'],'coder')
        self.assertEqual(self.ollama.generated[0][2],100)
    def test_local_scout_rejects_llm_suggested_url_and_commands(self):
        for answer in ('{"task":"coding","query":"https://bad.example"}',
                       '{"task":"coding","query":"coder","cmd":"rm -rf /"}',
                       '{"task":"vision","query":"coder"}',
                       'not JSON'):
            with self.subTest(answer=answer):
                self.ollama.answer=answer
                result=scout.plan_goal('Rust programming',ollama=self.ollama,
                    scout_model='qwen3:4b',approved=['qwen3:4b'],trusted=True)
                self.assertEqual(result['method'],'local_llm_rejected_fallback')
                self.assertEqual(result['query'],'coder')
    def test_modelscope_fixed_endpoint_and_schema(self):
        class Reply:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,n):
                return json.dumps({'success':True,'data':{'models':[
                  {'model_id':'Qwen/Qwen2.5-Coder-3B','license':'apache-2.0'}]}}).encode()
        class Opener:
            def __init__(self):self.calls=[]
            def open(self,req,timeout):
                self.calls.append((req,timeout))
                return Reply()
        op=Opener()
        models=scout.modelscope_models('coder',limit=4,opener=op)
        self.assertEqual(models[0]['id'],'Qwen/Qwen2.5-Coder-3B')
        self.assertEqual(models[0]['license_status'],'declared_unverified')
        self.assertTrue(op.calls[0][0].full_url.startswith(scout.MS_BASE+'?'))
        self.assertNotIn('Authorization',op.calls[0][0].headers)
        self.assertEqual(op.calls[0][1],12)
    def test_modelscope_fail_closed_unsupported_schema(self):
        for bad in ({'success':True,'data':{}},{'success':False,'data':{}},
                    {'success':True,'data':[{'name':'x'}]}):
            class Reply:
                def __enter__(self):return self
                def __exit__(self,*args):pass
                def read(self,n):return json.dumps(bad).encode()
            class Opener:
                def open(self,req,timeout):return Reply()
            with self.assertRaises(scout.ScoutError):
                scout.modelscope_models('coder',opener=Opener())
    def test_modelscope_no_unapproved_queries(self):
        with self.assertRaises(scout.ScoutError):
            scout.modelscope_models('http://localhost:2375/')
    def test_validated_chatgpt_leads_cannot_set_arbitrary_urls(self):
        with tempfile.TemporaryDirectory() as path:
            p=Path(path)/'leads.json'
            p.write_text(json.dumps({'schema':'devhub.research-leads.v1',
                'sources':[{'id':'modelscope','url':'https://evil.local'},
                           {'id':'ollama'}]}))
            self.assertEqual(scout.validate_leads(p),('modelscope','ollama'))
            p.write_text(json.dumps({'schema':'devhub.research-leads.v1',
                                      'sources':[{'id':'unapproved'}]}))
            with self.assertRaises(scout.ScoutError):scout.validate_leads(p)
    def test_offline_research_does_not_fetch_or_infer(self):
        out=self.do(offline=True)
        self.assertEqual(self.calls,[])
        self.assertEqual(self.ollama.generated,[])
        self.assertTrue(out['offers'])
        self.assertTrue(all(x['source']=='ollama_curated' for x in out['offers']))
        self.assertFalse(out['download_performed'])
    def test_multisource_research_preserves_source_and_no_cloud_cost(self):
        out=self.do()
        self.assertEqual({x[0] for x in self.calls},
                         {'huggingface','modelscope','openrouter'})
        self.assertEqual(out['generic_query'],'coder')
        self.assertEqual(out['cloud_budget_usd'],0)
        self.assertFalse(out['cloud_inference_performed'])
        self.assertFalse(out['download_performed'])
        self.assertEqual(out['top_local_candidate'],'qwen2.5-coder:3b')
        self.assertEqual(out['offers'][0]['source'],'ollama_curated')
        self.assertIn('scout:last_research',self.state.data)
        self.assertNotIn('Preciso programar Rust Python',str(self.state.data))
    def test_unavailable_source_reported_not_fabricated(self):
        def unavailable(*a,**k):raise scout.ScoutError('offline')
        out=scout.research('Programar Rust',ollama=self.ollama,state=self.state,
            gpu=self.gpu,ms=unavailable,hug=lambda *_:{'models':[]},
            openrouter=lambda **_: {'models':[]})
        self.assertIn('modelscope',out['source_errors'])
        self.assertFalse(out['download_performed'])
    def test_source_selection_is_honored(self):
        out=self.do(sources=['ollama','modelscope'])
        self.assertEqual(self.calls,[('modelscope','coder',6)])
        self.assertEqual(out['sources_requested'],['ollama','modelscope'])
    def test_cli_offline_integration(self):
        with tempfile.TemporaryDirectory() as path, \
             patch('devhub.Ollama',return_value=self.ollama), \
             patch('sys.stdout',new_callable=io.StringIO) as output:
            code=devhub.main(['--state',path,'models','research',
                              'Preciso programar Rust','--offline'])
        self.assertEqual(code,0)
        result=json.loads(output.getvalue())
        self.assertFalse(result['download_performed'])
        self.assertEqual(result['task'],'coding')
    def test_cli_scout_without_approval_errors_before_inference(self):
        with tempfile.TemporaryDirectory() as path, \
             patch('devhub.Ollama',return_value=self.ollama), \
             patch('sys.stderr',new_callable=io.StringIO) as errors:
            code=devhub.main(['--state',path,'models','research',
                'Preciso programar Rust','--scout-model','qwen3:4b'])
        self.assertEqual(code,2)
        self.assertIn('Explicit local endpoint',errors.getvalue())
        self.assertEqual(self.ollama.generated,[])
    def test_console_scout_menu_routes_goal_without_local_llm_by_default(self):
        class FakeEngines:
            def valid_local_tag(self,model):return True
        log=[]
        answers=iter(['Preciso de IA para Rust e PostgreSQL','NAO'])
        def manager(args,ollama,state):
            log.append(args)
            return {'task':'coding','generic_query':'coder',
                    'planning_method':'deterministic',
                    'offers':[],'source_errors':{},
                    'top_local_candidate':None}
        hub=devhub_console.Hub(self.ollama,self.state,FakeEngines(),
                SimpleNamespace(CatalogError=ValueError),
                SimpleNamespace(RegistryError=ValueError),
                manager, input_fn=lambda _:next(answers),
                output=lambda s:log.append(str(s)))
        hub.auto_research()
        self.assertTrue(any(isinstance(x,SimpleNamespace) and x.cmd=='models'
                            and x.model_command=='research' for x in log))
        self.assertEqual(self.ollama.generated,[])
        self.assertIn('NENHUM download',str(log))

    def test_cli_approved_local_scout_stays_offline_with_no_cloud_inference(self):
        with tempfile.TemporaryDirectory() as path, \
             patch('devhub.Ollama',return_value=self.ollama), \
             patch('sys.stdout',new_callable=io.StringIO) as output:
            code=devhub.main(['--state',path,
                '--approve-local','qwen3:4b',
                'models','research','Preciso programar Rust',
                '--offline','--scout-model','qwen3:4b',
                '--trust-local-endpoint'])
        self.assertEqual(code,0)
        response=json.loads(output.getvalue())
        self.assertEqual(response['planning_method'],'local_llm_checked')
        self.assertTrue(self.ollama.generated)
        self.assertFalse(response['cloud_inference_performed'])

    def test_bad_huggingface_metadata_is_dropped(self):
        def bad_hf(q,n):
            return {'models':[{'id':'org/../evil','license':'apache-2.0'},
                             {'id':'Org/Valid-3B','license':'apache-2.0'}]}
        result=scout.research('Programar Python',ollama=self.ollama,
            state=self.state,gpu=self.gpu,sources=['huggingface'],
            hug=bad_hf)
        self.assertEqual([x['id'] for x in result['offers']],['Org/Valid-3B'])

    def test_console_offer_visible(self):
        menu=dict(devhub_console.MENU_OPTIONS)
        self.assertIn('AI Scout',menu['11'])

if __name__=='__main__':
    unittest.main()
