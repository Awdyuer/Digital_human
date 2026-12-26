import json
import sys
from pathlib import Path
from contextlib import redirect_stdout

if sys.platform == 'win32':
    sys.path.append(str(Path(__file__).resolve().parents[2]/'.offline/kokoro-env/Lib/site-packages'))

with redirect_stdout(sys.stderr):
    from speech import voice, synth
    import prosody

for line in sys.stdin.buffer:
    try:
        settings, path = json.loads(line)
        with redirect_stdout(sys.stderr):
            if settings.get('delivery','original')=='original':
                segments=synth(settings, Path(path))
            else:
                segments=prosody.render(settings,Path(path),voice())
        error = {'segments':segments}
    except Exception as exc:
        error = str(exc)
    print(json.dumps(error), flush=True)
