import numpy as np,cv2,subprocess
from pathlib import Path
from scipy.signal import correlate
base=Path(__file__).resolve().parents[1]
def pcm(file):
 return np.frombuffer(subprocess.check_output([str(base.parent/'.offline/bin/ffmpeg.exe'),'-v','error','-i',str(file),'-ar','16000','-ac','1','-f','f32le','-']),dtype='<f4')
for voice in ['10','01']:
 f=base/f'Voice{voice}.mp4'
 x=pcm(f); y=pcm(base.parent/f'Kokoro/WAV/{voice}.wav')
 z=correlate(x,y)
 c=cv2.VideoCapture(str(f))
 n=0
 while c.grab():n+=1
 score=z.max()/np.linalg.norm(x)/np.linalg.norm(y)
 print(voice,n,c.get(5),len(x)/16000,len(y)/16000,np.argmax(z)-len(y)+1,score)
 # Cross-platform synthesis is not phase identical. Check timing and
 # spectral energy in short windows, and report waveform correlation above.
 def spectrum(a):
  frames=np.lib.stride_tricks.sliding_window_view(a,640)[::320]
  bins=np.abs(np.fft.rfft(frames*np.hanning(640)))[:,:300]
  return np.log1p(bins.reshape(len(bins),30,10).sum(2))
 a,b=spectrum(x),spectrum(y)
 m=min(len(a),len(b))
 r=np.corrcoef(a[:m].ravel(),b[:m].ravel())[0,1]
 print('spectral correlation',r)
 assert abs(n/25-len(y)/16000)<.05 and abs(n/25-len(x)/16000)<.041 and r>.9
 c.release()
