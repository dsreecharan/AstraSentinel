import torch
print('PyTorch:', torch.__version__)
print('CUDA build:', torch.version.cuda)
print('CUDA available:', torch.cuda.is_available())
if torch.cuda.is_available():
    for i in range(torch.cuda.device_count()):
        p = torch.cuda.get_device_properties(i)
        print(f'GPU {i}: {p.name}; VRAM {p.total_memory/1024**3:.2f} GiB; compute capability {p.major}.{p.minor}')
    x=torch.ones((32,32),device='cuda:0'); print('CUDA tensor test:', (x@x)[0,0].item())
else:
    print('CPU mode only. For NVIDIA, install matching CUDA-enabled PyTorch.')
