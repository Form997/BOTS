import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from INTERFACE.sun_dashboard.voice import load_profile
from INTERFACE.sun_dashboard.prepare_voice import verify_model

class VoiceProfileTests(unittest.TestCase):
    def test_candidate_only_profile_and_no_file_path(self):
        current=load_profile()
        self.assertEqual(current['status'],'candidate')
        with TemporaryDirectory() as d:
            p=Path(d)/'profile.json'
            for override in ({'preset':'/tmp/voice.npy'},{'temperature':3},{'seed':True},{'status':'verified'},{'url':'https://example.com'}):
                p.write_text(json.dumps({**current,**override}))
                with self.assertRaises(ValueError):load_profile(p)
            with self.assertRaises(ValueError):verify_model(d)

if __name__=='__main__':
    unittest.main()
