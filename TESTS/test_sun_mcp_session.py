"""Verify MCP session boundary with the existing DCL reference VMs."""
import unittest
from DCL.life import LifeError
from INTERFACE.sun_mcp.session import SunSession, MAX_STEPS


class SunMcpSessionTests(unittest.TestCase):
    def session(self, interactive=False):
        state=SunSession(interactive)
        self.addCleanup(state.close)
        return state

    def test_readonly_cannot_mutate(self):
        s=self.session()
        old=s.status()
        self.assertEqual(old['task']['phase'],'completed')
        self.assertEqual(len(s.memory()['records']),2)
        with self.assertRaises(LifeError): s.advance(old['trace_sha256'],{'greeting':1})
        with self.assertRaises(LifeError): s.stop(old['trace_sha256'])
        self.assertEqual(s.status(),old)

    def test_two_way_typed_signal_and_same_identity(self):
        s=self.session(True)
        original=s.status()
        reply=s.advance(original['trace_sha256'],{'warmth':90,'greeting':1,'food_near':1,'water_near':1})
        self.assertEqual(reply['status']['life']['states']['familiar'],3)
        self.assertIn('acknowledge_greeting', reply['life_events'])
        self.assertEqual(reply['status']['entity_id'],original['entity_id'])
        self.assertEqual(reply['projection']['tick'],1)
        self.assertEqual(s.memory()['records'][0]['receipt']['value'],90)
        self.assertEqual(s.memory()['records'][0]['observed_state'],'observed')
        with self.assertRaises(LifeError): s.advance(original['trace_sha256'],{'greeting':1})
        self.assertEqual(s.status()['life']['tick'],1)
        next_state=s.advance(reply['status']['trace_sha256'],{})
        self.assertIsNone(next_state['projection']['warmth'])
        self.assertEqual(next_state['status']['life']['states']['familiar'],3)

    def test_invalid_signals_preserve_trace(self):
        s=self.session(True);old=s.status()
        for data in ({'warmth':True},{'warmth':101},{'food_near':2},{'greeting':'1'},{'location':1}):
            with self.subTest(data=data),self.assertRaises(LifeError):
                s.advance(old['trace_sha256'],data)
            self.assertEqual(s.status(),old)

    def test_stop_latches_and_projection_has_no_private_authority(self):
        s=self.session(True)
        initial=s.status()['trace_sha256']
        answer=s.stop(initial)
        p=answer['projection']
        self.assertEqual(set(p),{'format','source','entity','tick','stopped','resting','reserve','hydration','warmth','task_phase','trace_sha256'})
        self.assertTrue(p['stopped'])
        self.assertEqual(p['tick'],0)
        self.assertEqual(p['task_phase'],'stopped')
        self.assertNotEqual(p['trace_sha256'],initial)
        with self.assertRaises(LifeError): s.advance(p['trace_sha256'],{'warmth':20})
        with self.assertRaises(LifeError): s.stop(p['trace_sha256'])
        self.assertEqual(s.projection(),p)

    def test_limit_is_enforced_before_more_frames(self):
        from unittest.mock import patch
        s=self.session(True)
        with patch('INTERFACE.sun_mcp.session.MAX_STEPS',2):
            for _ in range(2):
                s.advance(s.status()['trace_sha256'],{'warmth':50,'food_near':1,'water_near':1})
            old=s.status()
            with self.assertRaises(LifeError): s.advance(old['trace_sha256'],{})
            self.assertEqual(s.status(),old)
            self.assertTrue(s.stop(old['trace_sha256'])['projection']['stopped'])

if __name__=='__main__':
    unittest.main()
