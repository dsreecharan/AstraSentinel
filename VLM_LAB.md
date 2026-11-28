# Local vision-language evaluation

This independent smoke test measures Florence-2 on two fictional text signs and two illustrated scenes. It is not a dedicated plate locator, a registration recognition system, or a field accuracy evaluation. The live perception pipeline and MK-II remain unchanged. No input paths or streams are supported.

Use the official Transformers-converted Florence-2 Base checkpoint (MIT model card), revision 00921df, native Transformers classes, safetensors, and no remote custom code. See https://huggingface.co/florence-community/Florence-2-base and https://huggingface.co/docs/transformers/main/model_doc/florence2.

## Isolated Windows environment

Run from the repository, with the live console closed. This installs another CUDA PyTorch copy; allow several GB of free disk space. Existing .venv is untouched.

```cmd
.venv\Scripts\python.exe -m venv .venv-vlm
.venv-vlm\Scripts\python.exe -m pip install torch==2.11.0 torchvision==0.26.0 --index-url https://download.pytorch.org/whl/cu128
.venv-vlm\Scripts\python.exe -m pip install -r requirements-vlm.txt
.venv-vlm\Scripts\python.exe -m pip check
.venv-vlm\Scripts\python.exe -c "import torch; from transformers import Florence2ForConditionalGeneration; print(torch.__version__,torch.cuda.is_available())"
.venv-vlm\Scripts\python.exe florence_lab.py
```

First launch fetches model files from Hugging Face. Later runs may use --offline. Use --cpu for explicit CPU mode. GPU baseline uses BF16 where supported, FP32 otherwise. Do not install into .venv if this experiment fails.

Regression tests (fixture generation only; no model download):
```cmd
.venv\Scripts\python.exe -m unittest discover -v
```

The smoke test reports per-example latency and PyTorch peak allocated/reserved memory, not entire device VRAM. OCR exact matches are normalized for whitespace and case. Caption results require manual review. No live FPS or accuracy guarantees. A separate specialized detector comparison remains unresolved; no third-party weights are included or approved. Do not compare fictional sign OCR results to plate localization recall as though they measured the same task.
