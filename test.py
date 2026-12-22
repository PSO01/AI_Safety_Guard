import torch
import time

print("CUDA:", torch.cuda.is_available())
print("GPU:", torch.cuda.get_device_name(0))

x = torch.randn(3000, 3000, device="cuda")

torch.cuda.synchronize()
start = time.perf_counter()

for _ in range(100):
    y = x @ x

torch.cuda.synchronize()

print("GPU 연산 시간:", time.perf_counter() - start)
