import tempfile
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent/"server"))
import wave
from pathlib import Path
import numpy as np
from service import Settings, normalize_voice, rescale_segments

def make(path, seconds):
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,16000,0,'NONE',''))
        f.writeframes(np.zeros(int(seconds*16000),dtype='<i2').tobytes())

def test_target_normalizes_normal_length_voice():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'voice.wav'; make(p,14)
        assert normalize_voice(p, Settings(name='x',text='x').model_dump())==18
        with wave.open(str(p)) as f:
            assert abs(f.getnframes()/f.getframerate()-18)<.1

def test_short_voice_is_left_alone():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'voice.wav'; make(p,8)
        assert normalize_voice(p, Settings(name='x',text='x').model_dump())==8
        with wave.open(str(p)) as f:
            assert abs(f.getnframes()/f.getframerate()-8)<.1

def test_zero_target_preserves_duration():
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'voice.wav'; make(p,14)
        cfg=Settings(name='x',text='x',target_seconds=0).model_dump()
        assert normalize_voice(p,cfg)==None

def test_segments_follow_stretched_voice():
    segments=[[0.0,7.0,'前半'],[7.0,14.0,'后半']]
    moved=rescale_segments(segments,14.0,18.0)
    assert moved == [[0.0,9.0,'前半'],[9.0,18.0,'后半']]

def test_short_voice_segments_are_unchanged_by_no_stretch():
    segments=[[0.0,4.0,'短句']]
    assert rescale_segments(segments,8.0,8.0) == segments
