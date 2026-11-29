"""Local, anonymous general-vehicle ONNX exports with explicit class metadata."""
import ast

CUSTOM_MODEL = 'yolo-v9-trained.onnx'
VEHICLES = frozenset(('car','truck','bus','motorcycle','bicycle','van','auto rickshaw'))


def vehicle_names(names):
    if isinstance(names,str):
        names=ast.literal_eval(names)
    if isinstance(names,(list,tuple)):
        names=dict(enumerate(names))
    if not isinstance(names,dict) or not names:
        raise ValueError('Custom ONNX requires explicit general vehicle class names.')
    result={}
    for k,v in names.items():
        if type(k) is not int and not (isinstance(k,str) and k.isdigit()):
            raise ValueError('Invalid class index.')
        if not isinstance(v,str) or v not in VEHICLES:
            raise ValueError('Custom ONNX supports only anonymous general vehicle categories.')
        idx=int(k)
        if idx in result:
            raise ValueError('Duplicate class index.')
        result[idx]=v
    if set(result)!=set(range(len(result))) or len(set(result.values()))!=len(result):
        raise ValueError('Custom ONNX class indices must be contiguous with unique names.')
    return result


def input_size(shape, requested):
    if len(shape)!=4 or shape[1]!=3 or (isinstance(shape[0],int) and shape[0]!=1):
        raise ValueError('Expected batch-one NCHW RGB detection export.')
    size=tuple(v if isinstance(v,int) else requested for v in shape[2:])
    if any(type(v) is not int or v<=0 or v>4096 or v%32 for v in size):
        raise ValueError('Unsupported model input dimensions.')
    return size


def read_model_spec(path, requested):
    if not path.is_file():
        raise FileNotFoundError(f'Place {CUSTOM_MODEL} in the project root.')
    try:
        import onnxruntime as ort
    except ImportError as exc:
        raise RuntimeError('ONNX Runtime missing. Install onnxruntime in the existing .venv if neither runtime package is installed.') from exc
    session=ort.InferenceSession(str(path),providers=['CPUExecutionProvider'])
    try:
        metadata=session.get_modelmeta().custom_metadata_map
        if metadata.get('task')!='detect':
            raise ValueError('Only an Ultralytics-compatible detection ONNX export with task metadata is supported.')
        names=vehicle_names(metadata.get('names'))
        inputs=session.get_inputs()
        if len(inputs)!=1 or inputs[0].type!='tensor(float)':
            raise ValueError('Custom ONNX currently supports a single FP32 input.')
        return names,input_size(inputs[0].shape,requested)
    finally:
        del session
