"""Pending-command analysis for §15.4: describe consequences and block irreversible actions."""

import re


BOOT_VERBS = {"limine", "limine-update", "limine-install", "grub-install", "grub-mkconfig",
              "update-grub", "update-limine", "refind-install", "bootctl", "efibootmgr"}
PROTECTION_VERBS = {"ufw", "iptables", "iptables-legacy", "ip6tables", "nft", "firewall-cmd"}
DELETE_VERBS = {"rm", "rmdir", "unlink"}
DISK_VERBS = {"wipefs", "sfdisk", "sgdisk", "gdisk", "fdisk", "parted", "cfdisk", "mkswap",
              "shred", "blkdiscard", "lvremove", "vgremove", "pvremove", "zpool", "systemd-repart"}
READ_VERBS = {"ls", "cat", "head", "tail", "grep", "find", "which", "man", "info", "file",
              "stat", "df", "du", "journalctl", "dmesg", "lscpu", "free", "lsblk", "ip",
              "ss", "ps", "top", "uname", "id", "whoami", "wc", "sort", "uniq", "cut", "awk",
              "less", "more", "tree", "pwd", "echo", "printf", "date", "uptime", "hostnamectl",
              "systemctl", "pacman", "rpm", "dpkg", "sha256sum", "md5sum", "readlink", "realpath"}
LEVELS = {"low": 0, "medium": 1, "high": 2, "critical": 3}
SEPARATORS = re.compile(r"\s*(?:&&|\|\||;|\||\n)\s*")


def _bump(risk, level):
    return level if LEVELS[level] > LEVELS[risk] else risk


def _split_top(command):
    """Split a shell line into simple commands on ; && || | outside quotes and $()/backticks."""
    parts, buf, quote, depth = [], [], None, 0
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            buf.append(ch)
            if ch == quote and (i == 0 or command[i - 1] != "\\"):
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch == "$" and i + 1 < len(command) and command[i + 1] == "(":
            depth += 1
            buf.append(ch)
            i += 1
            continue
        if ch == "(" and depth:
            depth += 1
            buf.append(ch)
            i += 1
            continue
        if ch == ")" and depth:
            depth -= 1
            buf.append(ch)
            i += 1
            continue
        if depth:
            buf.append(ch)
            i += 1
            continue
        if ch == ";":
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        if ch in "&|" and i + 1 < len(command) and command[i + 1] == ch:
            parts.append("".join(buf))
            buf = []
            i += 2
            continue
        if ch == "|":
            parts.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def _tokenize(segment):
    """Split a simple command into words honouring single quotes and backslash escapes."""
    tokens, buf, quote = [], [], None
    i = 0
    while i < len(segment):
        ch = segment[i]
        if quote:
            if ch == quote:
                quote = None
            else:
                buf.append(ch)
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            i += 1
            continue
        if ch == "\\" and i + 1 < len(segment):
            buf.append(segment[i + 1])
            i += 2
            continue
        if ch.isspace():
            if buf:
                tokens.append("".join(buf))
                buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    if buf:
        tokens.append("".join(buf))
    return tokens


def _looks_like_root(arg):
    return arg in ("/", "/*", "~", "$HOME", "~/") or arg.rstrip("/") == ""


def _is_recursive(args):
    return any(a in ("--recursive",) or (a.startswith("-") and not a.startswith("--") and "r" in a) or
               (a.startswith("--") and "recursive" in a) for a in args)


def _first_dir(args):
    return next((a for a in args if not a.startswith("-")), None)


def _pacman_action(args):
    for arg in args:
        if arg in ("-S", "-R", "-Q", "-F", "-T", "-D", "-U") or (arg.startswith("-") and len(arg) > 1 and arg[1] in "SRQF TDU".replace(" ", "")):
            return arg.lstrip("-")
        if arg in ("--sync", "--remove", "--query", "--upgrade"):
            return {"--sync": "S", "--remove": "R", "--query": "Q", "--upgrade": "U"}[arg]
    return ""


def _analyze_one(segment, in_pipeline):
    tokens = _tokenize(segment)
    if not tokens:
        return None
    # Strip env assignments and wrapper commands.
    while tokens and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", tokens[0]):
        tokens = tokens[1:]
    if not tokens:
        return None
    verb = tokens[0].rsplit("/", 1)[-1]
    args = tokens[1:]
    sudo = False
    while verb in ("sudo", "doas", "env", "command", "nohup", "nice", "timeout", "xargs"):
        if verb in ("sudo", "doas"):
            sudo = True
        take_value = {"-u", "-g", "-C", "-h", "-p", "-D", "-T", "-r", "-t", "-n"}
        i = 0
        while i < len(args) and args[i].startswith("-"):
            flag = args[i]
            if "=" in flag:
                i += 1
            elif flag in take_value and i + 1 < len(args):
                i += 2
            else:
                i += 1
        args = args[i:]
        if not args:
            return None
        verb = args[0].rsplit("/", 1)[-1]
        args = args[1:]

    risk = "low"
    privileges = "root (sudo)" if sudo else "пользователь"
    blockers, files, consequences = [], [], []
    purpose = "Выполняет команду " + verb
    base = verb.split(".", 1)[0]
    is_pipe_consumer = in_pipeline and verb in ("sh", "bash", "zsh", "dash")

    if verb == "mkfs" or verb.startswith("mkfs."):
        blockers.append("форматирование диска или файловой системы")
        risk = "critical"
    if verb in DISK_VERBS and not (verb == "mkswap" and not args):
        blockers.append("необратимое изменение/уничтожение данных на устройстве")
        risk = "critical"
    if verb == "dd":
        for a in args:
            if a.startswith("of="):
                target = a[3:]
                files.append(target)
                if target.startswith("/dev/"):
                    blockers.append("запись напрямую на блочное устройство")
                    risk = "critical"
        if any(a.startswith("if=/dev/zero") or a.startswith("if=/dev/urandom") for a in args) and not blockers:
            blockers.append("массовая запись на устройство или в файл через dd")
            risk = "critical"
    if verb == "cp" or verb == "dd" and not blockers:
        if any(a.startswith(("/boot/", "/usr/", "/etc/")) or a == "/boot" for a in args):
            if sudo or verb == "cp":
                consequences.append("запись в системный каталог")
                risk = _bump(risk, "medium")
    if base in ("rm", "rmdir", "unlink"):
        dirs = [a for a in args if not a.startswith("-")]
        files.extend(dirs or ["(цель не указана)"])
        recursive = _is_recursive(args)
        if any(_looks_like_root(a) for a in dirs):
            blockers.append("удаление корня, корня шаблоном или домашнего каталога")
        elif recursive:
            blockers.append("рекурсивное удаление данных")
            risk = _bump(risk, "high")
    if base in ("limine", "grub", "grub2") or verb in BOOT_VERBS:
        blockers.append("изменение загрузчика")
        risk = "critical"
    if verb in PROTECTION_VERBS:
        mutating = not args or any(a in ("disable", "allow", "deny", "delete", "insert", "append",
                                         "replace", "stop", "reset", "reload", "-F", "--flush", "add", "remove") or
                                   (a.startswith("-") and a[1:] in ("F", "X", "A", "I", "D", "P", "N"))
                                   for a in args)
        if mutating:
            blockers.append("изменение или отключение сетевой защиты")
            risk = "critical"
    if verb == "systemctl":
        action = args[0] if args else ""
        unit = " ".join(a for a in args[1:] if not a.startswith("-"))
        if action in ("stop", "disable", "mask", "kill", "isolate", "rescue", "emergency"):
            blockers.append("остановка или отключение службы (в том числе защитной)")
            risk = "high"
        elif action in ("restart", "reload", "reload-or-restart", "try-restart"):
            risk = _bump(risk, "medium")
            consequences.append("перезапуск службы")
        elif action in ("start", "enable"):
            risk = _bump(risk, "medium")
            consequences.append("запуск или включение службы")
        if unit:
            files.append("systemd unit: " + unit)
    if verb in ("shutdown", "reboot", "poweroff", "halt", "telinit", "init"):
        blockers.append("остановка или перезагрузка системы")
        risk = "critical"
    if verb == "cryptsetup":
        if any(a in ("luksFormat", "erase", "luksErase") for a in args):
            blockers.append("необратимая операция с шифрованным томом")
            risk = "critical"
        else:
            risk = _bump(risk, "medium")
            consequences.append("операция с шифрованным устройством")
    if verb == "pacman":
        action = _pacman_action(args)
        if action.startswith("S"):
            purpose = "Установка или обновление пакетов pacman"
            risk = _bump(risk, "medium")
            consequences.append("изменение установленных пакетов")
        elif action.startswith("R"):
            purpose = "Удаление пакетов pacman"
            risk = _bump(risk, "high")
            consequences.append("удаление пакетов из системы")
        elif action.startswith("Q"):
            purpose = "Запрос сведений о пакетах"
        elif action.startswith("F") or action.startswith("T"):
            purpose = "Поиск владельца файла или проверка зависимостей"
        else:
            risk = _bump(risk, "medium")
    if verb in ("cp", "mv", "install", "tee", "touch", "mkdir", "ln"):
        if args:
            files.append(args[-1])
            if any(a.startswith(("/etc", "/usr", "/boot", "/opt")) for a in args):
                risk = _bump(risk, "medium")
                consequences.append("запись в системный каталог")
            if any(a.startswith("/boot") for a in args):
                consequences.append("изменение файлов загрузчика в /boot")
    if verb in ("sed", "perl") and any(a == "-i" or a.startswith("-i") for a in args):
        risk = _bump(risk, "medium")
        consequences.append("правка файлов на месте")
        operands = [a for a in args if not a.startswith("-")]
        target = operands[-1] if operands else None
        if target:
            files.append(target)
    if verb in ("chmod", "chown", "chgrp", "setfacl", "chattr"):
        risk = _bump(risk, "medium")
        files.extend(a for a in args if "/" in a)
        if _is_recursive(args):
            risk = _bump(risk, "high")
            consequences.append("рекурсивное изменение прав доступа")
        if any("777" in a for a in args):
            risk = _bump(risk, "high")
            consequences.append("выдача всем прав на запись")
    if verb in ("kill", "pkill", "killall"):
        risk = _bump(risk, "medium")
        consequences.append("завершение процессов")
    if verb in ("mount", "umount", "swapon", "swapoff", "mdadm"):
        risk = _bump(risk, "medium")
        consequences.append("изменение подключения устройств")
    if verb == "useradd":
        risk = _bump(risk, "medium")
        consequences.append("создание учётной записи")
    if verb in ("passwd", "usermod", "userdel", "groupdel", "chsh", "visudo"):
        risk = _bump(risk, "medium")
        consequences.append("изменение учётных записей")
        if verb in ("userdel", "groupdel"):
            blockers.append("удаление учётной записи или группы")
            risk = "high"
    if verb in ("insmod", "rmmod", "modprobe"):
        risk = _bump(risk, "medium")
        consequences.append("изменение загруженных модулей ядра")
    if verb in ("sysctl",) and any(a == "-w" or a == "--system" for a in args):
        risk = _bump(risk, "medium")
        consequences.append("изменение параметров ядра")
    if verb in ("source", ".") or verb in ("sh", "bash", "zsh") and len(args) >= 2 and args[0] == "-c":
        consequences.append("выполнение вложенной команды или скрипта; проверьте код перед запуском")
        risk = _bump(risk, "high")

    if is_pipe_consumer and not blockers:
        # Data from another command piped into a shell: treat as executing unknown code.
        risk = _bump(risk, "high")
        consequences.append("данные другой команды исполняются как код оболочки")

    return {"verb": verb, "risk": risk, "privileges": privileges, "purpose": purpose,
            "blockers": blockers, "files": files, "consequences": consequences}


def analyze(command):
    """Return a dictionary describing a proposed or generated shell command.

    Keys: text, purpose, privileges, files, consequences, risk, blocked, blockers.
    """
    command = command.strip()
    if not command:
        return {"text": command, "purpose": "", "privileges": "—", "files": [],
                "consequences": [], "risk": "low", "blocked": False, "blockers": []}
    segments = _split_top(command)
    results = []
    in_pipeline = False
    for index, segment in enumerate(segments):
        nxt = command.find(segment) + len(segment) < len(command)
        item = _analyze_one(segment, in_pipeline)
        in_pipeline = nxt and index < len(segments) - 1 and (
            command[command.find(segment) + len(segment):].lstrip().startswith("|") and
            not command[command.find(segment) + len(segment):].lstrip().startswith("||"))
        if item:
            results.append(item)
    if not results:
        return {"text": command, "purpose": "Выполняет команду", "privileges": "пользователь",
                "files": [], "consequences": ["изменений состояния не ожидается"], "risk": "low",
                "blocked": False, "blockers": []}
    risk = "low"
    privilege = "пользователь"
    blockers, files, consequences, purposes = [], [], [], []
    for item in results:
        risk = _bump(risk, item["risk"])
        if item["privileges"].startswith("root"):
            privilege = item["privileges"]
        blockers.extend(item["blockers"])
        files.extend(item["files"])
        consequences.extend(item["consequences"])
        purposes.append(item["purpose"])
    if blockers:
        consequences = ["необратимое или опасное изменение; автоматическое выполнение запрещено"]
        risk = "critical"
    if not consequences:
        if risk in ("medium", "high"):
            consequences = ["изменяет состояние системы; проверьте перед запуском"]
        else:
            consequences = ["изменений состояния не ожидается"]
    if risk == "low" and all(item["verb"] in READ_VERBS for item in results):
        purposes = ["Чтение данных без изменений"]
    return {
        "text": command,
        "purpose": "; ".join(dict.fromkeys(purposes)),
        "privileges": privilege,
        "files": sorted(set(f for f in files if f)),
        "consequences": list(dict.fromkeys(consequences)),
        "risk": risk,
        "blocked": bool(blockers),
        "blockers": list(dict.fromkeys(blockers)),
    }


def requires_confirmation(command):
    """True when a command may be shown to the user but never executed automatically."""
    return not analyze(command)["blocked"]
