"""Build a 256px CPU patch model from Carve/LaMa-ONNX (Apache-2.0).
curl -fL https://huggingface.co/Carve/LaMa-ONNX/resolve/main/lama_fp32.onnx -o build/lama_fp32.onnx
Run from FeatherPocket with onnx, numpy, onnxruntime installed.
"""
import hashlib, onnx, numpy as np, onnxruntime as ort
from onnx import numpy_helper as nh, helper
from pathlib import Path
source = Path("build/lama_fp32.onnx")
assert hashlib.sha256(source.read_bytes()).hexdigest()=="1faef5301d78db7dda502fe59966957ec4b79dd64e16f03ed96913c7a4eb68d6"
m=onnx.load(source)
for v in [*m.graph.input,*m.graph.output]:
    for i in (0,2,3):
        v.type.tensor_type.shape.dim[i].dim_value=1 if i==0 else 256
opt=ort.SessionOptions()
opt.intra_op_num_threads=3
opt.graph_optimization_level=ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
opt.optimized_model_filepath="build/lama-static.onnx"
ort.InferenceSession(m.SerializeToString(), opt, providers=["CPUExecutionProvider"])
del m
m=onnx.load(opt.optimized_model_filepath)
g=m.graph
nodes=[]
weights={n.input[1]:int(n.op_type=="ConvTranspose") for n in g.node if n.op_type in ("Conv","ConvTranspose")}
for t in list(g.initializer):
    if t.name not in weights: continue
    name=t.name+"_half"
    g.initializer.append(nh.from_array(nh.to_array(t).astype(np.float16),name))
    nodes.append(helper.make_node("Cast",[name],[t.name],to=onnx.TensorProto.FLOAT))
    g.initializer.remove(t)
nodes.extend(g.node)
del g.node[:]
g.node.extend(nodes)
onnx.checker.check_model(m)
path="assets/lama256.onnx"
onnx.save(m,path)
print(len(weights),Path(path).stat().st_size)
sess=ort.InferenceSession(path,providers=["CPUExecutionProvider"])
im=np.full((1,3,256,256),.36,dtype=np.float32)
mask=np.zeros((1,1,256,256),np.float32)
mask[:,:,96:160,96:160]=1
out=sess.run(None,dict(image=im,mask=mask))[0]
print(out.shape,out.min(),out.max(),out[0,:,128,128])
assert np.max(np.abs(out[0,:,128,128]-91.8))<6
assert np.isfinite(out).all() and np.allclose(out[0,:,0,0],91.8)
