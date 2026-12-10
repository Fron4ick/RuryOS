# Перенос личного SSH- или OpenPGP-ключа

Утилита использует OpenSSL 3 с CMS AES-256-GCM и RSA-OAEP/SHA-256. Публичный сертификат создаётся на стороне получателя. Приватный ключ получателя остаётся на этом устройстве. Сертификат для шифрования передаётся отправителю после сверки отпечатка через доверенный канал. Контейнер обеспечивает конфиденциальность; происхождение файла от определённого отправителя отдельно не удостоверяется.

На стороне получателя в новом закрытом каталоге создайте пару с паролем, который OpenSSL запросит интерактивно:

```sh
openssl req -x509 -newkey rsa:3072 -days 30 -subj "/CN=RuryOS migration" -keyout recipient.key -out recipient.pem
openssl x509 -in recipient.pem -noout -fingerprint -sha256
```

На Windows из корня проекта укажите выбранный ключ. Пример для стандартного Ed25519-файла:

```powershell
python migration/windows/key_transfer.py seal "$env:USERPROFILE\.ssh\id_ed25519" --certificate recipient.pem --output ssh-key.cms
```

Для OpenPGP укажите существующий GnuPG home и полный fingerprint. GnuPG сам обрабатывает запрос пароля. Аппаратные токены с неизвлекаемым секретом требуют отдельного способа восстановления.

```powershell
$ring = Read-Host 'Каталог GnuPG'
$fingerprint = Read-Host 'Полный отпечаток ключа'
python migration/windows/key_transfer.py seal-gpg --home "$ring" --fingerprint "$fingerprint" --certificate recipient.pem --output gpg-key.cms
```

На получателе в личном каталоге восстановите SSH-ключ в новый файл и сверьте выведенный публичный ключ с исходным:

```sh
python3 migration/windows/key_transfer.py restore ssh-key.cms --certificate recipient.pem --identity recipient.key --output restored-ed25519
ssh-keygen -y -f restored-ed25519
```

В Linux восстановленный файл создаётся с правами владельца. В Windows перед записью содержимого утилита пытается назначить отдельный ACL владельца и проверяет его. Если политика среды сохраняет наследуемые права, операция останавливается. Файловые системы без поддержки ACL Windows (exFAT, FAT32) не позволяют назначить проверяемый ACL, поэтому восстановление приватного ключа на таком носителе останавливается: запечатывайте ключ в CMS на любом диске, а расшифровку выполняйте в каталоге NTFS или на Linux (tmpfs). Проверено: seal работает на exFAT, restore на exFAT останавливается с сообщением «Private Windows ACL could not be verified» и не записывает ключ. Для OpenPGP на Linux можно передать экспорт непосредственно GnuPG. Чтобы код ошибки OpenSSL останавливал импорт до использования данных, сначала примените проверяемое восстановление в приватный каталог, желательно на tmpfs:

```sh
umask 077
private_dir=$(mktemp -d)
python3 migration/windows/key_transfer.py restore gpg-key.cms --certificate recipient.pem --identity recipient.key --output "$private_dir/secret.pgp" && gpg --import "$private_dir/secret.pgp"
```

После сверки полного отпечатка и пробной подписи удалите расшифрованный временный файл. CMS, приватные ключи и дампы GnuPG храните вне Git. Утеря приватного ключа получателя делает контейнер непригодным для восстановления. [OpenSSL CMS](https://docs.openssl.org/3.5/man1/openssl-cms/) · [Документация GnuPG](https://www.gnupg.org/documentation/manuals/gnupg/)
