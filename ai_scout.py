"""DevHub AI Scout 0.2.1-lab — evidence-oriented, read-only discovery.

A local LLM may propose *one of a finite set of search intents*. It cannot
choose URLs, execute arbitrary actions, install models, or enable cloud billing.
All external discovery requests use fixed official origins and bounded data.
"""
from __future__ import annotations
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib import parse, request

import cloud_catalog
import engine_manager as em
import online_catalog

TASKS = ('coding', 'general', 'reasoning', 'vision')
QUERIES = {
    'coding': 'coder',
    'general': 'instruct',
    'reasoning': 'reasoning',
    'vision': 'vision',
}
SOURCE_IDS = ('ollama', 'huggingface', 'modelscope', 'openrouter')
MS_BASE = 'https://modelscope.cn/openapi/v1/models'
MAX_MS_BYTES = 1024 * 1024
MODEL_ID = re.compile(r'^[A-Za-z0-9][A-Za-z0-9._/-]{0,159}$')
ALLOWED_QUERY = frozenset(QUERIES.values())
KEYWORDS = {
    'coding': ('rust','python','program','programa','codific','codigo','código','coder',
               'debug','compil','script','bug','sql','postgres','desenvolv'),
    'vision': ('visão','visao','imagem','image','ocr','multimodal','fotografia','foto','vision'),
    'reasoning': ('racioc','reason','matemat','matemát','lógica','logica','prova','teorema'),
}

class ScoutError(Exception):
    pass

class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ScoutError('Redirect from official catalog refused')

def interpret_goal(goal):
    if not isinstance(goal, str) or not 3 <= len(goal.strip()) <= 500:
        raise ScoutError('Objective must contain 3..500 characters')
    normalized=goal.casefold()
    # Only generic task labels become public search terms: never transmit goal.
    task=next((name for name in ('coding','vision','reasoning')
               if any(term in normalized for term in KEYWORDS[name])), 'general')
    return {'task':task, 'query':QUERIES[task], 'method':'deterministic',
            'reason':'Categoria por palavras-chave; busca publica com termo generico'}

def _strict_llm_json(raw):
    """Reject prose, fences, unapproved categories and any LLM-proposed URLs."""
    if not isinstance(raw,str) or len(raw)>2000:
        raise ScoutError('Local model returned invalid planning data')
    try:
        obj=json.loads(raw)
    except (ValueError,TypeError) as exc:
        raise ScoutError('Local scout did not return strict JSON') from exc
    if not isinstance(obj,dict) or set(obj)!= {'task','query'}:
        raise ScoutError('Local scout JSON keys not permitted')
    if obj.get('task') not in TASKS or obj.get('query') != QUERIES.get(obj['task']):
        raise ScoutError('Local scout suggested out-of-policy search')
    return obj

def plan_goal(goal, *, ollama=None, scout_model=None, approved=(), trusted=False):
    base=interpret_goal(goal)
    if not scout_model:
        return base
    if not trusted or scout_model not in approved:
        raise ScoutError('Explicit local endpoint and approved local scout model required')
    if not em.valid_local_tag(scout_model) or '/' in scout_model:
        raise ScoutError('Only explicit local model tag allowed as scout')
    from urllib.parse import urlsplit
    u=urlsplit(ollama.http.base) if ollama else None
    if not u or u.scheme!='http' or u.hostname not in ('127.0.0.1','localhost','::1'):
        raise ScoutError('Local scout inference requires Ollama on HTTP loopback')
    installed={m.get('name') for m in ollama.inventory() if isinstance(m,dict)}
    if scout_model not in installed:
        raise ScoutError('Local scout must already be installed')
    instruction=(
        'Classifique a tarefa e responda APENAS JSON com exatamente duas chaves: '
        '{"task":"coding|general|reasoning|vision","query":"coder|instruct|reasoning|vision"}. '
        'Os pares validos sao coding/coder, general/instruct, reasoning/reasoning, vision/vision. '
        'Nao escreva codigo, URL, explicacoes nem comandos.\nObjetivo:\n' + goal
    )
    raw=ollama.generate(scout_model,instruction,num_predict=100)
    try:
        obj=_strict_llm_json(raw)
    except ScoutError:
        base['method']='local_llm_rejected_fallback'
        base['reason']='Saida da IA nao passou pela validacao; categoria deterministica aplicada'
        return base
    return {'task':obj['task'], 'query':obj['query'], 'method':'local_llm_checked',
            'reason':'Categoria proposta por IA local e validada contra pares permitidos'}

def _read_json(req, *, opener=None, limit=MAX_MS_BYTES):
    client=opener or request.build_opener(request.ProxyHandler({}),NoRedirect())
    try:
        with client.open(req,timeout=12) as response:
            payload=response.read(limit+1)
    except (OSError, ValueError, ScoutError) as exc:
        raise ScoutError('Official catalog unavailable') from exc
    if len(payload)>limit:
        raise ScoutError('Official catalog response too large')
    try:
        return json.loads(payload)
    except (ValueError,UnicodeDecodeError) as exc:
        raise ScoutError('Invalid official catalog JSON') from exc

def modelscope_models(query, *, limit=6, opener=None):
    if query not in ALLOWED_QUERY or type(limit) is not int or not 1<=limit<=10:
        raise ScoutError('ModelScope search out of bounds')
    url=MS_BASE+'?'+parse.urlencode({'search':query,'page_number':1,'page_size':limit})
    req=request.Request(url,headers={'Accept':'application/json',
                                    'User-Agent':'DevHub/0.2.1-lab (read-only)'})
    data=_read_json(req,opener=opener)
    if not isinstance(data,dict) or data.get('success') is not True:
        raise ScoutError('Unexpected ModelScope response')
    envelope=data.get('data')
    if not isinstance(envelope,dict):
        raise ScoutError('ModelScope response missing data object')
    # ModelScope OpenAPI uses a nested response, but its field aliases may evolve.
    records=next((envelope[key] for key in ('models','Models','model_list','items')
                 if isinstance(envelope.get(key),list)),None)
    if records is None:
        raise ScoutError('ModelScope model list shape unsupported; do not invent hits')
    parsed=[]
    for item in records[:limit]:
        if not isinstance(item,dict):
            continue
        ident=next((item[k] for k in ('id','model_id','modelId','name')
                    if isinstance(item.get(k),str) and '/' in item[k]),None)
        if not ident or not MODEL_ID.fullmatch(ident) or '..' in ident or '//' in ident:
            continue
        license_value=next((item[k] for k in ('license','License')
                            if isinstance(item.get(k),str)),None)
        parsed.append({'source':'modelscope','id':ident,
                       'url':'https://modelscope.cn/models/'+ident,
                       'license':license_value or 'unknown',
                       'license_status':'declared_unverified' if license_value else 'unknown',
                       'installable_by_devhub':False, 'hosted_inference_enabled':False})
    return parsed

def validate_leads(path):
    """ChatGPT/other AI hints are inert data; no URL fetch from this file."""
    path=Path(path)
    if not path.is_file() or path.is_symlink() or path.stat().st_size>32768:
        raise ScoutError('Leads file must be a regular JSON file <=32KiB')
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError,UnicodeError) as exc:
        raise ScoutError('Invalid leads JSON') from exc
    if not isinstance(data,dict) or data.get('schema')!='devhub.research-leads.v1':
        raise ScoutError('Unsupported leads format')
    sources=data.get('sources')
    if not isinstance(sources,list) or not 1<=len(sources)<=len(SOURCE_IDS):
        raise ScoutError('Source hints must be a short list')
    ids=[]
    for item in sources:
        # Only registered adapter IDs, not URLs proposed by a model, are trusted.
        if not isinstance(item,dict) or item.get('id') not in SOURCE_IDS:
            raise ScoutError('Unregistered source in leads; approval required')
        if item['id'] not in ids:
            ids.append(item['id'])
    if len(ids)!=len(sources):
        raise ScoutError('Duplicated sources in leads')
    return tuple(ids)

def _local_offers(task, installed, gpu, *, limit):
    inventory={m['name'] for m in installed if isinstance(m,dict)
               and isinstance(m.get('name'),str)}
    approx_mem=max((g.get('memory_free_mib',0) for g in gpu.get('gpus',[])
                   if type(g.get('memory_free_mib')) is int),default=0)
    cards=em.search_models(task=task,installed=inventory)
    result=[]
    for card in cards:
        tag=card['tag']
        available=card['installed']
        weights=card.get('weights_gib')
        # A coarse filter is NOT a guarantee, nor a safe basis for auto-pull.
        if available:
            fit='installed_not_benchmarked'
        elif isinstance(weights,(int,float)) and approx_mem>0:
            fit='estimated_weights_fit' if weights*1024+1024 <= approx_mem else 'vram_uncertain'
        else:
            fit='unknown'
        result.append({'source':'ollama_curated','id':tag,'url':card['url'],
                       'local_installed':available,'installable_by_devhub':'preflight_required',
                       'fit':fit,'weights_gib_estimate':weights,
                       'license':'unknown','license_status':'unverified',
                       'score':100 if available else 65,
                       'reason':('Instalado; benchmark ainda necessario' if available
                                 else 'Catalogo curado; exige manifesto e licenca')})
    return sorted(result,key=lambda m:(-m['score'],m['id']))[:limit]

def research(goal, *, ollama, state, limit=6, scout_model=None,
             approved=(),trusted=False, sources=SOURCE_IDS,
             offline=False, gpu=None, hug=None, openrouter=None, ms=None):
    if type(limit) is not int or not 1<=limit<=10:
        raise ScoutError('Limit must be 1..10')
    if any(s not in SOURCE_IDS for s in sources) or not sources:
        raise ScoutError('Unapproved discovery source')
    plan=plan_goal(goal,ollama=ollama,scout_model=scout_model,
                   approved=approved,trusted=trusted)
    task,query=plan['task'],plan['query']
    fetched_at=datetime.now(timezone.utc).isoformat()
    failures={}
    # Ollama inventory is read-only, and fail closed on unavailable endpoint.
    try:
        installed=ollama.inventory()
    except (OSError,ValueError,KeyError,TypeError):
        installed=[]
        failures['ollama_inventory']='unavailable'
    cards=_local_offers(task,installed,gpu or em.gpu_inventory(),limit=limit) if 'ollama' in sources else []
    hf_source=hug or online_catalog.search_huggingface
    router_source=openrouter or cloud_catalog.fetch_free_models
    ms_source=ms or modelscope_models
    remote=[]
    if not offline:
        if 'huggingface' in sources:
            try:
                response=hf_source(query,limit)
                for m in response.get('models',[])[:limit]:
                    if not isinstance(m,dict):
                        continue
                    ident=m.get('id')
                    if (not isinstance(ident,str) or not MODEL_ID.fullmatch(ident)
                            or '..' in ident or '//' in ident):
                        continue
                    remote.append({'source':'huggingface','id':ident,
                                   'url':'https://huggingface.co/'+ident,
                                   'license':m.get('license') or 'unknown',
                                   'license_status':'declared_unverified',
                                   'installable_by_devhub':False,
                                   'fit':'unknown','score':20,
                                   'reason':'Metadados; compatibilidade e licenca nao verificadas'})
            except (OSError,ValueError,KeyError,TypeError,AttributeError,ScoutError,online_catalog.CatalogError):
                failures['huggingface']='unavailable_or_unexpected_schema'
        if 'modelscope' in sources:
            try:
                for m in ms_source(query,limit=limit):
                    remote.append(dict(m,fit='unknown',score=20,
                                       reason='Metadados; nao instala diretamente no Ollama'))
            except (OSError,ValueError,KeyError,TypeError,AttributeError,ScoutError):
                failures['modelscope']='unavailable_or_unexpected_schema'
        if 'openrouter' in sources:
            try:
                response=router_source(limit=min(limit*3,30))
                hits=[m for m in response.get('models',[])
                      if isinstance(m,dict) and query in
                      (str(m.get('id',''))+' '+str(m.get('name',''))).casefold()]
                for m in hits[:limit]:
                    ident=m.get('id')
                    if not isinstance(ident,str) or not cloud_catalog.MODEL_ID.fullmatch(ident):
                        continue
                    remote.append({'source':'openrouter_free','id':ident,
                                   'url':'https://openrouter.ai/models',
                                   'license':'unknown','license_status':'unverified',
                                   'free_metadata_only':True,
                                   'hosted_inference_enabled':False,
                                   'fit':'cloud_unverified','score':15,
                                   'reason':'Preco informado zero no snapshot; API cloud desativada'})
            except (OSError,ValueError,KeyError,TypeError,AttributeError,ScoutError,cloud_catalog.CloudCatalogError):
                failures['openrouter']='unavailable_or_unexpected_schema'
    # Provider+model is the identity: same weights on distinct platforms are
    # different offerings. Never merge prices, licenses or runtime constraints.
    unique={}
    for entry in cards+remote:
        key=(entry['source'],entry['id'])
        unique.setdefault(key,entry)
    offers=sorted(unique.values(),key=lambda m:(-m['score'],m['source'],m['id']))[:limit*4]
    summary={
        'status':'review_required', 'scope':'discovery_only',
        'goal_sha256':hashlib.sha256(goal.encode()).hexdigest(),
        'task':task,'generic_query':query,'planning_method':plan['method'],
        'planning_reason':plan['reason'], 'fetched_at':fetched_at,
        'sources_requested':list(sources),'offline':offline,
        'offers':offers,'source_errors':failures,
        'top_local_candidate':next((x['id'] for x in offers
                                    if x['source']=='ollama_curated'),None),
        'download_performed':False,'cloud_inference_performed':False,
        'cloud_budget_usd':0,
        'warning':('Catalog matches are NOT verified open source licenses or guaranteed GPU fit. '
                   'Cloud free metadata does NOT authorize inference or spending. '
                   'No model has been installed, deleted or executed.'),
    }
    if state is not None:
        state.save('scout:last_research',summary)
    return summary
