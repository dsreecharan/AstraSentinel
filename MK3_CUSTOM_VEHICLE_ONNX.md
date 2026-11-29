# Custom general vehicle ONNX
Place your own Ultralytics-compatible `yolo-v9-trained.onnx` in the root.
The model must carry explicit task=detect and class names metadata for
anonymous general vehicle classes (car, truck, bus, motorcycle, bicycle,
van, auto rickshaw). It rejects absent or unsupported class metadata
before processing live video. There is no registration recognition or
identifier tracking. Use a trusted export only.
Select the model in AI PERCEPTION. Selection defaults to CPU/FP32,
People + vehicles and 5 FPS. Auto also uses CPU for this model.
Static input size comes from the export; dynamic inputs use the UI size.
Other model choices are unchanged.
Requires ONNX Runtime (CPU provider); if neither runtime package is
already installed, use .venv\Scripts\python.exe -m pip install onnxruntime.
Do not install both CPU and GPU packages into the same environment.
The actual exported model was not supplied and has not been validated.
Run .venv\Scripts\python.exe -m unittest test_custom_vehicle_onnx -v
before launching the normal batch file.
