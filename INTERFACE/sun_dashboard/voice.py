"""Optional offline speech adapter for a documented synthetic Southern preset."""
from pathlib import Path
from tempfile import TemporaryDirectory
from .prepare_voice import verify_model
import wave
import json
import re

PROFILE = Path(__file__).with_name('sun-voice-profile.json')
def load_profile(profile=PROFILE):
    path=Path(profile)
    if not path.is_file() or path.stat().st_size>4096:
        raise ValueError('Voice profile missing or too large')
    obj=json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(obj,dict) or set(obj)!={'format','preset','temperature','seed','status'} or obj['format']!='sun-voice-profile/0.1' or obj['status']!='candidate':
        raise ValueError('Unsupported voice profile')
    if not isinstance(obj['preset'],str) or re.fullmatch('[a-z0-9-]{1,50}',obj['preset']) is None:
        raise ValueError('Voice preset must be a synthetic preset id')
    if type(obj['temperature']) not in (int,float) or not 0.3<=obj['temperature']<=1.2:
        raise ValueError('Temperature outside profile range')
    if type(obj['seed']) is not int or not 0<=obj['seed']<=100000:
        raise ValueError('Seed outside profile range')
    return obj

MAX_WAV = 2 * 1024 * 1024


class LocalVoice:
    """Only a local model directory and a fixed synthetic preset; no remote API."""
    label='Tiếng Việt giọng Nam · ứng viên, chưa kiểm chứng Tây Nam Bộ'

    def __init__(self, model_dir, profile=PROFILE):
        path=Path(model_dir).expanduser().resolve()
        if not path.is_dir():
            raise ValueError('Local ONNX model directory missing')
        verify_model(path)
        self.profile=load_profile(profile)
        voice_id=self.profile["preset"]
        # Import optional dependency only after operator explicitly enables it.
        from donglaotts.onnx import OnnxTTS
        from donglaotts.voices import voices
        preset=next((v for v in voices() if v['id']==voice_id),None)
        if not preset or (preset['lang'],preset['gender'],preset['region'])!=('vi','male','nam'):
            raise RuntimeError('Expected documented synthetic Southern preset missing')
        self.engine=OnnxTTS(str(path),threads=4,lm_threads=4)
        self.voice=OnnxTTS.load_voice("preset:"+voice_id)

    def render(self,text):
        if not isinstance(text,str) or not 1<=len(text)<=240:
            raise ValueError('Reply outside speech budget')
        wav,_=self.engine.synthesize(text,self.voice,temp=self.profile["temperature"],seed=self.profile["seed"],max_sec=30)
        with TemporaryDirectory(prefix='sun-voice-') as d:
            f=Path(d)/'reply.wav'
            self.engine.save(str(f),wav)
            if not 1<=f.stat().st_size<=MAX_WAV:
                raise RuntimeError('WAV outside byte budget')
            with wave.open(str(f),'rb') as audio:
                if not 0<audio.getnframes()/audio.getframerate()<=30.1:
                    raise RuntimeError('Speech duration outside budget')
            return f.read_bytes()
