import unittest
from risk_cues import find_risk_cues

class RiskCueTest(unittest.TestCase):
    def test_budget_signal_has_exact_offsets_and_source(self):
        note='Context. The department has not allocated budget for training this year.'
        span=note[9:]
        cue=find_risk_cues([dict(ref='P2',source_id='evidence-7',start=9,text=span)])[0]
        self.assertEqual(cue['category'],'budget_or_procurement')
        self.assertEqual(note[cue['span_start']:cue['span_end']],cue['quote'])
        self.assertEqual(cue['source_id'],'evidence-7')

    def test_no_conclusion_from_neutral_interest(self):
        self.assertEqual(find_risk_cues([dict(ref='P1',source_id='A',start=0,text='I would try out the product next month.')]),[])

    def test_distinct_sources_first(self):
        passages=[dict(ref='P1',source_id='A',start=0,text='There is no budget.'),
                  dict(ref='P2',source_id='A',start=20,text='The budget is frozen.'),
                  dict(ref='P3',source_id='B',start=0,text='No purchase order exists.')]
        self.assertEqual([c['source_id'] for c in find_risk_cues(passages,2)],['A','B'])
