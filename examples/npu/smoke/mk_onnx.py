#!/usr/bin/env python3
"""Generate a trivially small ONNX model: 1x3x32x32 -> 10 logits.

Deliberately boring: two 3x3 convolutions, a global average pool, and a
matmul. Nothing here exercises an interesting operator; the point is to have
a model whose every shape is static and whose operators are all on the TPU's
list, so that a failure means the toolchain is broken rather than the model.
"""
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

rng = np.random.default_rng(0)

W1 = (rng.standard_normal((8, 3, 3, 3)) * 0.1).astype(np.float32)
W2 = (rng.standard_normal((8, 8, 3, 3)) * 0.1).astype(np.float32)
W3 = (rng.standard_normal((8, 10)) * 0.1).astype(np.float32)
B1 = np.zeros(8, np.float32)
B2 = np.zeros(8, np.float32)
B3 = np.zeros(10, np.float32)

inits = [
    numpy_helper.from_array(a, n)
    for a, n in [(W1, "W1"), (B1, "B1"), (W2, "W2"), (B2, "B2"), (W3, "W3"), (B3, "B3")]
]

nodes = [
    helper.make_node("Conv", ["input", "W1", "B1"], ["c1"],
                     kernel_shape=[3, 3], pads=[1, 1, 1, 1]),
    helper.make_node("Relu", ["c1"], ["r1"]),
    helper.make_node("Conv", ["r1", "W2", "B2"], ["c2"],
                     kernel_shape=[3, 3], pads=[1, 1, 1, 1]),
    helper.make_node("Relu", ["c2"], ["r2"]),
    helper.make_node("GlobalAveragePool", ["r2"], ["g"]),
    helper.make_node("Flatten", ["g"], ["f"], axis=1),
    helper.make_node("MatMul", ["f", "W3"], ["mm"]),
    helper.make_node("Add", ["mm", "B3"], ["output"]),
]

graph = helper.make_graph(
    nodes,
    "tiny",
    [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 3, 32, 32])],
    [helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, 10])],
    inits,
)
model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)])
model.ir_version = 8
onnx.checker.check_model(model)

out = "tiny.onnx"
onnx.save(model, out)
n = sum(int(np.prod(i.dims)) for i in inits)
print(f"wrote {out}: {n} params")
