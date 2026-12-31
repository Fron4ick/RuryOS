# Драйверы и аппаратная интеграция · M04

Каталог содержит проверяемые профили требований §5. Команды `packages`,
`report` и `check` не изменяют систему; `check` сверяет только пакеты с
локальной базой pacman, а аппаратные пункты остаются ручными до проверки на
GIGABYTE GAMING A16 GA63H.

~~~sh
python3 -m installer.hardware.hardware graphics packages
python3 -m installer.hardware.hardware laptop report
python3 -m installer.hardware.hardware firmware check
~~~

- `graphics.toml` — §5.1: AMDGPU/Mesa/RADV/Vulkan, NVIDIA Open, PRIME,
  32-битные библиотеки, CUDA/OptiX/NVENC/NVDEC/VA-API, CHWD.
- `laptop.toml` — §5.2: яркость, 165 Гц, Fn, звук, тачпад, RGB, дисплеи,
  USB4, Ethernet, Wi-Fi/Bluetooth, камера, сон, заряд и охлаждение.
- `firmware.toml` — §5.3: linux-firmware, AMD microcode, fwupd и ручное
  обновление BIOS.

Запись в Embedded Controller и сторонние модули ядра без проверки
совместимости, отката и аудита не выполняются. Недоступные функции не
имитируются.
