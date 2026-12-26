# Поддержка накопителей · M07-T01…T03

Профиль [storage.toml](storage.toml) охватывает файловые утилиты §7.1 (R7-1-018) и
внешние устройства §7.2 (R7-2-005…R7-2-009). Остальные строки §7.1 — поддержка
конкретных файловых систем, обеспечиваемая ядром и этими утилитами; §7.2 —
аппаратные интерфейсы USB/UASP/SD/HDD, поддерживаемые ядром.

Из корня проекта выполнить

~~~sh
python3 installer/storage/storage.py packages
python3 installer/storage/storage.py check
python3 installer/storage/storage.py smoke
~~~

Файловые системы FAT, exFAT, NTFS, ext2/3/4, Btrfs, XFS, F2FS, UDF, ISO 9660,
LUKS, BitLocker и VeraCrypt поддерживаются соответствующими утилитами. NTFS-тома
Windows с активной гибернацией монтируются без записи (R7-1-019). APFS, HFS+ и
ReFS не записываются экспериментально (R7-1-020). ZFS — отдельный профиль §17.
Внешние устройства: MTP (gvfs-mtp), iPhone (libimobiledevice), SMB (gvfs-smb),
NFS (nfs-utils), SFTP/WebDAV/FTP (gvfs), образы ISO/IMG (cdrtools, mtools).