"""Export only the duration branch of the existing offline Kokoro model."""
from pathlib import Path
import onnx
from onnx import utils
from prepare_hd import OUT,STUDIO
source=STUDIO/'ServerV18/assets/tts/model.int8.onnx'
if not source.is_file():
    source=STUDIO/'WindowsV031/app/assets/tts/model.int8.onnx'
model=onnx.load(str(source))
names=[x.name for x in model.graph.input]
duration=model.graph.output[1]
assert duration.type.tensor_type.elem_type==7 and names==['tokens','style','speed']
pruned=utils.Extractor(model).extract_model(names,[duration.name])
pruned.metadata_props.extend(model.metadata_props)
onnx.checker.check_model(pruned)
onnx.save(pruned,str(OUT/'kokoro_timing.onnx'))

