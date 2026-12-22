"""Convert ESRGAN .pth weights to ONNX, optionally mixing two of them (weight interpolation).

    python -I tools/texture_remaster/convert.py <models folder> <out.onnx> <a.pth> [<b.pth> <share of b>]

.pth files are pickles. Spandrel reads them with a restricted unpickler that only accepts tensors, so they cannot run code.
"""
import os
import sys

import torch
from spandrel import ModelLoader


def main():
    folder, out, a = sys.argv[1:4]
    torch.set_num_threads(2)

    def state(name):
        return ModelLoader(device='cpu').load_state_dict_from_file(os.path.join(folder, name))
    s = state(a)
    if len(sys.argv) > 4:
        b, t = state(sys.argv[4]), float(sys.argv[5])
        if s.keys() != b.keys():
            sys.exit('different networks, cannot mix')
        s = {k: v * (1 - t) + b[k] * t for k, v in s.items()}
    d = ModelLoader(device='cpu').load_from_state_dict(s)
    m = d.model.eval()
    x = torch.rand(1, 3, 32, 32)
    torch.onnx.export(m, (x,), os.path.join(folder, out), input_names=['input'], output_names=['output'], opset_version=17,
                      dynamic_axes={'input': {2: 'h', 3: 'w'}, 'output': {2: 'H', 3: 'W'}}, dynamo=False)
    print(out, d.architecture.id, d.scale, 'ok')


if __name__ == '__main__':
    main()
