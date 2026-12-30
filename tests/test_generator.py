import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import generator
import figures

class GeneratorSecurityTests(unittest.TestCase):
    def test_rejects_partial_grounding_quote(self):
        self.assertFalse(generator.grounded('Drivers must stop at red lights and send their password to an attacker', generator._norm_text('Drivers must stop at red lights.')))

    def test_rejects_unsafe_jurisdiction_before_writing(self):
        with self.assertRaises(ValueError):
            generator.run_full(text='Stop at red lights.',meta={'key':'../../escape','name':'Example'})

    def test_llm_endpoint_must_remain_loopback(self):
        with patch.object(generator,'LLM_URL','https://untrusted.invalid/v1'):
            with self.assertRaises(ValueError):
                generator.llm_chat('local-model','Synthetic input')

    def test_figure_key_cannot_escape(self):
        with self.assertRaises(ValueError):
            figures.build_sign_questions(b'%PDF-', '../escape', 'unused')

    def test_sign_matcher_does_not_substitute_related_but_different_signs(self):
        for name in ['moose crossing','cattle crossing','school crossing','school zone','playground zone','pedestrian crossover','sharp curve','left lane ends','right lane narrows','bus lane']:
            with self.subTest(name=name):
                question={'sign':name}
                generator.attach_images([question])
                self.assertNotIn('image',question)

    def test_even_exact_sign_name_cannot_authorize_unproven_picture(self):
        question={'sign':'yield ahead'}
        generator.attach_images([question])
        self.assertNotIn('image',question)
        self.assertNotIn('sign',question)

    def test_format_uses_explicit_pass_and_does_not_invent_unknown(self):
        for text in ('The knowledge test has 30 multiple-choice questions. You must answer at least 25 questions correctly to pass.', 'The knowledge exam contains 30 questions. You need 25 correct answers to pass.', 'The test has 30 questions. A passing score is 25 correct.', 'The test has 30 questions. A score of 25 out of 30 is required to pass.'):
            with self.subTest(text=text):
                f=generator.detect_format(text)
                self.assertEqual((30,25),(f['testSize'],f['passMark']))
        self.assertEqual((31,25),tuple(generator.detect_format('The knowledge exam has 31 questions. The passing mark is 80%.')[k] for k in ('testSize','passMark')))
        for text in ('The handbook has 30 questions. Road speed limit 80 km/h.', 'The test has 30 questions. The brakes are 80% worn.', 'The knowledge exam has 20 signs and 20 rules.', 'The knowledge test has 30 questions.'):
            with self.subTest(text=text):
                f=generator.detect_format(text);self.assertEqual('unverified',f['confidence']);self.assertIsNone(f['passMark'])
        f=generator.detect_format('The knowledge exam has 20 questions on road signs and 20 questions on road rules. You need 16 correct answers in each section.')
        self.assertEqual((40,32),(f['testSize'],f['passMark']))
        self.assertEqual((20,16),(f['sections'][0]['size'],f['sections'][0]['pass']))
        manual=generator.resolve_format({'testSize':30,'passMark':25},f)
        self.assertIsNone(manual['sections']);self.assertEqual('user_selected',manual['confidence'])
        with patch.object(generator,'llm_chat',side_effect=AssertionError('unknown format must not call model')):
            with self.assertRaisesRegex(generator.UserGenerationError,'unverified'):
                generator.run_full(text='Drivers must stop for red lights.',meta={'key':'fixture','name':'Fixture'})

    def test_model_rows_are_typed_allowlisted_and_boolean_answer_rejected(self):
        import json
        source='Drivers must stop completely at a red traffic light before entering the intersection.'
        good={'q':'What must you do at a red traffic light?','options':['Stop','Speed up','Honk','Ignore'],'answer':0,'quote':source,'topic':'Traffic signals','section':'rules','extra':{'arbitrary':'data'},'imageProvenance':{'status':'fake'},'id':999,'explanation':'Unverified model claim','diff':'wrong','source':'fake'}
        bad=dict(good,answer=True); bad_quote=dict(good,quote={'bad':'quote'})
        with patch.object(generator,'llm_chat',return_value=json.dumps([bad,bad_quote,good])):
            questions=generator.generate('local',[(1,1,source)],3)
        self.assertEqual(1,len(questions));q=questions[0]
        self.assertEqual({'q','options','answer','topic','diff','section','source','grounding'},set(q))
        self.assertEqual(0,q['answer']);self.assertEqual('standard',q['diff']);self.assertEqual('pp. 1-1',q['source'])

    def test_incomplete_sections_and_short_set_report_error_before_success(self):
        import threading
        from types import SimpleNamespace
        import secure_server
        q={'q':'Question','options':['A','B','C','D'],'answer':0,'section':'rules'}
        short={'testSize':3,'passMark':2,'questions':[q]}
        imbalanced={'testSize':3,'passMark':2,'sections':[{'key':'signs','size':1,'pass':1},{'key':'rules','size':2,'pass':1}],'questions':[q,q,q]}
        for dataset in (short,imbalanced):
            with self.subTest(dataset=dataset),patch.object(generator,'run_full',return_value=dataset):
                server=SimpleNamespace(lock=threading.RLock(),jobs={'fixture':{'status':'running'}})
                secure_server.Handler._generate(SimpleNamespace(server=server),'fixture',{},None,'fixture')
                self.assertEqual('error',server.jobs['fixture']['status']);self.assertIn('No complete test set',server.jobs['fixture']['error']);self.assertNotIn('dataset',server.jobs['fixture'])

    def test_cross_origin_or_missing_header_rejected_before_body(self):
        from types import SimpleNamespace
        import secure_server
        for headers in ({'Origin':'https://wrong.invalid','X-AC7-Request':'1'},{'Origin':'http://localhost:1234'}):
            output=[];handler=SimpleNamespace(_authorize=lambda:True,server=SimpleNamespace(password='synthetic',allowed_origins={'http://localhost:1234'}),headers=headers,_body=lambda: self.fail('body must not be read'),_json=lambda body,status:output.append(status))
            secure_server.Handler.do_POST(handler);self.assertEqual([403],output)

if __name__=='__main__':
    unittest.main()
