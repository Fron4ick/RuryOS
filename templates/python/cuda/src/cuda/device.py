"""Проверка доступности CUDA через PyTorch."""
import torch


def main():
    print("cuda_available:", torch.cuda.is_available())
    if torch.cuda.is_available():
        print("device:", torch.cuda.get_device_name(0))


if __name__ == "__main__":
    main()
