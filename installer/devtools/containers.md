# M09-T10 · Контейнеризация и виртуализация

Профиль [containers.toml](containers.toml) охватывает строки R12-10-002…R12-10-011.
R12-10-008 (KVM) — модуль ядра, включаемый пакетом qemu-full и группой kvm.
R12-10-012 выносит Docker Engine в отдельный профиль совместимости, а R12-10-013
требует сценарии запуска Windows VM, тестовых Linux-систем и изолированных сред.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/containers.py packages
python3 installer/devtools/containers.py check
python3 installer/devtools/containers.py smoke
~~~

Podman, Buildah, Skopeo и Distrobox дают rootless-контейнеризацию без демона.
Podman Compose совместим с Compose-файлами. QEMU, libvirt и virt-manager управляют
виртуальными машинами; OVMF обеспечивает UEFI. Docker Engine не устанавливается
вместе с Podman — дублирующие инфраструктурные службы не запускаются одновременно.
Сценарии запуска Windows VM и тестовых систем см. в installer/virtualbox/README.md.