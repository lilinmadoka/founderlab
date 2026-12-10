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

    def test_single_system_message_and_multi_provider_ephemeral_key(self):
        from model_transport import PROVIDERS, remote_complete
        with patch.dict('os.environ',dict(FOUNDERLAB_ALLOW_REMOTE='0')), patch('model_transport.build_opener') as op:
            op.return_value.open.return_value=Reply()
            out=remote_complete('gemini','', [{'role':'system','content':'Rules.'},{'role':'user','content':'Data.'}], {'type':'object'}, api_key='ephemeral-secret', allow_browser_key=True)
            req=op.return_value.open.call_args.args[0]
            body=json.loads(req.data)
            self.assertEqual(req.full_url,PROVIDERS['gemini']['url'])
            self.assertEqual([m['role'] for m in body['messages']],['system','user'])
            self.assertIn('Rules.',body['messages'][0]['content'])
            self.assertIn('JSON Schema',body['messages'][0]['content'])
            self.assertEqual(body['model'],'gemini-3.5-flash-lite')
            self.assertNotIn('ephemeral-secret',json.dumps(out))
            with self.assertRaisesRegex(ModelTransportError,'off'):
                remote_complete('gemini','',[],{},api_key='ephemeral-secret',allow_browser_key=False)

    def test_json_mode_400_drops_response_format_once(self):
        from model_transport import remote_complete
        err=HTTPError(GROQ_URL,400,'bad request',{},io.BytesIO(b'unsupported response_format'))
        with patch.dict('os.environ',dict(MISTRAL_API_KEY='k',FOUNDERLAB_ALLOW_REMOTE='1')), patch('model_transport.build_opener') as op:
            op.return_value.open.side_effect=[err,Reply()]
            out=remote_complete('mistral','mistral-small-latest',[{'role':'user','content':'hi'}],{'type':'object'})
            self.assertEqual(out['_transport']['retries'],1)
            first_body=json.loads(op.return_value.open.call_args_list[0].args[0].data)
            second_body=json.loads(op.return_value.open.call_args_list[1].args[0].data)
            self.assertIn('response_format',first_body)
            self.assertNotIn('response_format',second_body)
