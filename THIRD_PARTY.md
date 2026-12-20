# ORBIT neural voice credits

The optional Kokoro 82M English model uses the [Hexgrad weights](https://huggingface.co/hexgrad/Kokoro-82M) under [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0). ORBIT downloads the FP16 graph and voice vectors from [kokoro-onnx release model-files-v1.1](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) only when installed separately. The app archives exclude these model files.

English pronunciation uses [eSpeak NG](https://github.com/espeak-ng/espeak-ng) through [espeakng-loader 0.2.4](https://pypi.org/project/espeakng-loader/0.2.4/). See the eSpeak NG [GPL license and source](https://github.com/espeak-ng/espeak-ng/blob/master/COPYING). Inference uses [ONNX Runtime](https://github.com/microsoft/onnxruntime) on CPU.

## Wake phrase and speech detection

ORBIT uses the [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) 1.13.8 CPU keyword spotter and core. Its Apache 2.0 license ships in the Windows build under _internal/licenses/sherpa-onnx. The optional [GigaSpeech 3.3M English Zipformer](https://github.com/k2-fsa/sherpa-onnx/releases/tag/kws-models) is installed separately. ORBIT selects its int8 networks and supplies its own tokenized wake phrase. No training data is included. Speech detection uses the [Silero VAD](https://github.com/snakers4/silero-vad) graph bundled with faster-whisper.

## Token vocabulary

The token IDs in orbit/kokoro_vocab.py come from [kokoro-onnx 0.4.9](https://pypi.org/project/kokoro-onnx/0.4.9/).

MIT License

Copyright (c) 2025 github.com/thewh1teagle

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
