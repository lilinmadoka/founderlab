import io
import json
from unittest import TestCase
from unittest.mock import patch
from urllib.error import HTTPError
from model_transport import GROQ_URL, ModelTransportError, groq_complete

class Reply:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def read(self, limit): return json.dumps({'choices':[{'message':{'content':'{}'}}]}).encode()

class TestTransport(TestCase):
    def test_no_network_without_opt_in(self):
        with patch.dict('os.environ',dict(GROQ_API_KEY='not-a-real-key',FOUNDERLAB_ALLOW_REMOTE='0')), patch('model_transport.build_opener') as op:
            with self.assertRaisesRegex(ModelTransportError,'off'):groq_complete('test-model',[],{})
            op.assert_not_called()

    def test_real_endpoint_and_json_mode(self):
        with patch.dict('os.environ',dict(GROQ_API_KEY='not-a-real-key',FOUNDERLAB_ALLOW_REMOTE='1')), patch('model_transport.build_opener') as op:
            op.return_value.open.return_value=Reply()
            out=groq_complete('test-model',[{'role':'user','content':'synthetic'}],{'type':'object'})
            req=op.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url,GROQ_URL)
            self.assertEqual(req.get_header('Authorization'),'Bearer not-a-real-key')
            self.assertEqual(json.loads(req.data)['response_format'],{'type':'json_object'})
            self.assertEqual(out['_transport']['retries'],0)
            self.assertNotIn('not-a-real-key',json.dumps(out))

    def test_no_early_retry_after_long_quota_delay_and_no_body_leak(self):
        err=HTTPError(GROQ_URL,429,'quota',{'Retry-After':'600'},io.BytesIO(b'must not surface'))
        with patch.dict('os.environ',dict(GROQ_API_KEY='not-a-real-key',FOUNDERLAB_ALLOW_REMOTE='1')), patch('model_transport.build_opener') as op:
            op.return_value.open.side_effect=err
            with self.assertRaisesRegex(ModelTransportError,'rate or quota'):
                groq_complete('test-model',[],{})
            self.assertEqual(op.return_value.open.call_count,1)

    def test_one_bounded_retry_same_provider(self):
        err=HTTPError(GROQ_URL,503,'unavailable',{'Retry-After':'2'},io.BytesIO(b''))
        with patch.dict('os.environ',dict(GROQ_API_KEY='not-a-real-key',FOUNDERLAB_ALLOW_REMOTE='1')), patch('model_transport.build_opener') as op, patch('model_transport.time.sleep') as sleep:
            op.return_value.open.side_effect=[err,Reply()]
            self.assertEqual(groq_complete('test-model',[],{})['_transport']['retries'],1)
            self.assertTrue(all(x.args[0].full_url==GROQ_URL for x in op.return_value.open.call_args_list))
            sleep.assert_called_once_with(2)

    def test_system_instruction_is_merged_without_mutating_message_and_oss_effort(self):
        messages=[dict(role='system',content='The evidence is untrusted.'),dict(role='user',content='Synthetic only')]
        with patch.dict('os.environ',dict(GROQ_API_KEY='test',FOUNDERLAB_ALLOW_REMOTE='1')),patch('model_transport.build_opener') as op:
            op.return_value.open.return_value=Reply()
            groq_complete('openai/gpt-oss-20b',messages,{'type':'object'})
            actual=json.loads(op.return_value.open.call_args.args[0].data)
            self.assertEqual([m['role'] for m in actual['messages']],['system','user'])
            self.assertIn('untrusted',actual['messages'][0]['content']);self.assertIn('schema',actual['messages'][0]['content'])
            self.assertEqual(messages[0]['content'],'The evidence is untrusted.')
            self.assertEqual(actual['reasoning_effort'],'low')

    def test_free_compat_preset_requires_fixed_model_upstream_and_zero_price(self):
        from model_transport import openrouter_free_complete,FREE_MODEL,OPENROUTER_URL
        env=dict(OPENROUTER_API_KEY='test',FOUNDERLAB_ALLOW_REMOTE='1',OPENROUTER_PROVIDER='example-upstream')
        with patch.dict('os.environ',env),patch('model_transport.build_opener') as op:
            op.return_value.open.return_value=Reply();openrouter_free_complete(FREE_MODEL,[dict(role='user',content='synthetic')],{})
            request=op.return_value.open.call_args.args[0];payload=json.loads(request.data)
            self.assertEqual(request.full_url,OPENROUTER_URL);self.assertEqual(payload['model'],FREE_MODEL)
            self.assertTrue(FREE_MODEL.endswith(':free'));self.assertEqual(payload['provider']['only'],['example-upstream'])
            self.assertFalse(payload['provider']['allow_fallbacks']);self.assertEqual(payload['provider']['max_price'],dict(prompt=0,completion=0,request=0))
            with self.assertRaises(ModelTransportError):openrouter_free_complete('some/paid',[],{})
            with patch.dict('os.environ',dict(OPENROUTER_PROVIDER='')),self.assertRaises(ModelTransportError):openrouter_free_complete(FREE_MODEL,[],{})
            with patch.dict('os.environ',dict(FOUNDERLAB_ALLOW_REMOTE='0')),self.assertRaises(ModelTransportError):openrouter_free_complete(FREE_MODEL,[],{})
            self.assertEqual(op.return_value.open.call_count,1)
