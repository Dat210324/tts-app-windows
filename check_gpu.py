import torch
print("PyTorch:", torch.__version__)
print("CUDA khả dụng:", torch.cuda.is_available())
if torch.cuda.is_available():
    p = torch.cuda.get_device_properties(0)
    print(f"GPU: {p.name} | VRAM: {p.total_memory/1024**3:.1f} GB | Compute: {p.major}.{p.minor}")
    x = torch.randn(1024, 1024, device="cuda")
    print("Thử tính toán trên GPU:", "OK" if (x @ x).isfinite().all() else "LỖI")
