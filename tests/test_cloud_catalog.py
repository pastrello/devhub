"""Safe OpenRouter metadata discovery tests, no live network or inference."""
import json
import unittest
from unittest.mock import patch
import cloud_catalog as catalog

class CloudCatalogTests(unittest.TestCase):
    def model(self, ident, prompt='0', completion='0', **pricing):
        return {'id':ident,'name':'Open model',
                'context_length':8192,
                'pricing':{'prompt':prompt,'completion':completion,**pricing}}
    def test_only_free_zero_price_models_are_listed(self):
        result=catalog.parse_free_models({'data':[
            self.model('vendor/open:free'),
            self.model('vendor/not-free',prompt='0'),
            self.model('vendor/paid:free',prompt='0.0001'),
            self.model('vendor/hidden-fee:free',request='0.01'),
            self.model('vendor/ok2:free',prompt='0e0',completion=0),
        ]})
        self.assertEqual([r['id'] for r in result['models']],
                         ['vendor/open:free','vendor/ok2:free'])
        self.assertFalse(result['inference_enabled'])
        self.assertEqual(result['models'][0]['open_source_license'],'unverified')

    def test_missing_or_invalid_prices_never_count_as_free(self):
        bad=[None, 'nan', 'infinity', 'unknown', '-1', '0.01']
        for value in bad:
            with self.subTest(value=value):
                result=catalog.parse_free_models({'data':[
                    self.model('vendor/model:free',prompt=value)]})
                self.assertEqual(result['count'],0)

    def test_rejects_unsafe_provider_ids(self):
        data={'data':[self.model('vendor/\x1b[31m:free'),
                      self.model('vendor/model:free'),
                      self.model('vendor/../evil:free')]}
        result=catalog.parse_free_models(data)
        self.assertEqual(result['models'][0]['id'],'vendor/model:free')
        self.assertNotIn('\x1b',json.dumps(result))

    def test_bounds_and_schema(self):
        with self.assertRaises(catalog.CloudCatalogError):
            catalog.parse_free_models([],limit=20)
        with self.assertRaises(catalog.CloudCatalogError):
            catalog.parse_free_models({'data':[]},limit=31)
        rows=[self.model(f'vendor/open-{n}:free') for n in range(60)]
        result=catalog.parse_free_models({'data':rows},limit=10)
        self.assertEqual(result['count'],10)

    def test_fixed_origin_and_no_authorization_header(self):
        class FakeReply:
            def __init__(self, value):
                self.value=value
            def __enter__(self):return self
            def __exit__(self, *args):pass
            def read(self,size):return self.value
        class FakeOpener:
            def __init__(self):self.calls=[]
            def open(self,req,timeout):
                self.calls.append((req,timeout))
                return FakeReply(json.dumps({'data':[
                    {'id':'vendor/model:free','pricing':{'prompt':'0','completion':'0'}}
                ]}).encode())
        fake=FakeOpener()
        result=catalog.fetch_free_models(3,opener=fake)
        self.assertEqual(result['count'],1)
        self.assertEqual(fake.calls[0][0].full_url,catalog.URL)
        self.assertNotIn('Authorization',fake.calls[0][0].headers)
        self.assertEqual(fake.calls[0][1],12)

    def test_network_error_fails_without_fallback(self):
        class Fail:
            def open(self,req,timeout):raise OSError('offline')
        with self.assertRaisesRegex(catalog.CloudCatalogError,'unavailable'):
            catalog.fetch_free_models(opener=Fail())

    def test_rejects_oversized_response(self):
        class FakeReply:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def read(self,size):return b'X'*size
        class Opener:
            def open(self,req,timeout):return FakeReply()
        with self.assertRaisesRegex(catalog.CloudCatalogError,'exceeds'):
            catalog.fetch_free_models(opener=Opener())

if __name__=='__main__':
    unittest.main()
