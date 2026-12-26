# M09-T07 · Java, Kotlin и Android

Профиль [java.toml](java.toml) охватывает строки R12-7-002…R12-7-010. R12-7-001
вводит список. android-tools даёт и adb, и fastboot (R12-7-007 и R12-7-008).
R12-7-011 требует аппаратное ускорение эмулятора через KVM, R12-7-012 — загрузку
платформ Android SDK по необходимости.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/java.py packages
python3 installer/devtools/java.py check
python3 installer/devtools/java.py smoke
~~~

OpenJDK LTS, Gradle, Maven и Kotlin ставятся из репозиториев. Android SDK и его
компоненты (platform-tools, build-tools, cmdline-tools) устанавливаются через
sdkmanager по мере необходимости, а не все версии сразу. Эмулятор использует KVM
через пакет qemu-full и группу kvm (см. containers.toml). Android Studio —
графическая IDE; тяжёлые образы эмуляторов загружаются только при необходимости.