#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Сброс счётчика отработки Epson (XP-330/332/335 и родня) по Wi-Fi через SNMP.

Что делает:
  1. находит принтер в локальной сети (сканирование /24 по SNMP);
  2. сверяет модель с семейством, у которого одинаковый профиль EEPROM;
  3. читает счётчики отработки (read-only);
  4. сохраняет бэкап EEPROM в папку backups/;
  5. после подтверждения пишет начальные значения (сброс);
  6. перечитывает и показывает "до -> после".

Запуск:  reset-xp332.cmd                  (двойной клик)
         python xp332_reset.py --ip 192.168.1.50
         python xp332_reset.py --model XP-335
         python xp332_reset.py --list-supported
         python xp332_reset.py --yes        (без вопроса; бэкап всё равно пишется)

Без явного `RESET` в принтер ничего не пишется.
"""
from __future__ import annotations

import argparse
import ipaddress
import os
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor

if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import MODELS                          # noqa: E402
from reset_epson import (                          # noqa: E402
    EpsonEeprom,
    SnmpTransport,
    read_counters,
    dump_backup,
    do_reset,
    resolve_model,
)

DEFAULT_MODEL = "XP-332"
HERE = os.path.dirname(os.path.abspath(__file__))
BACKUP_DIR = os.path.join(HERE, "backups")


def say(msg: str = "") -> None:
    print(msg, flush=True)


def profile_signature(profile):
    """Ключи + карта сброса, по которым определяем совместимость."""
    return (tuple(profile["read_key"]), profile["write_key"],
            tuple(sorted(profile["reset"].items())))


BASE = profile_signature(MODELS[DEFAULT_MODEL])


def supported_models():
    """Модели с точно таким же профилем EEPROM, как у XP-332."""
    return sorted(m for m, p in MODELS.items() if profile_signature(p) == BASE)


def resolve_reported(name):
    """Разбирает имя вида 'EPSON XP-332 335 Series', не путая его с XP-33."""
    from reset_epson import _norm

    target = _norm(name or "")
    matches = []
    if target:
        matches = [k for k in MODELS if _norm(k) and _norm(k) in target]
        matches.sort(key=lambda k: (-len(_norm(k)), k))
    base_matches = [k for k in matches if profile_signature(MODELS[k]) == BASE]
    if base_matches:
        return base_matches[0]
    if matches:
        return matches[0]
    return resolve_model(name)


def local_prefix() -> str:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return ".".join(s.getsockname()[0].split(".")[:3])
    finally:
        s.close()


def probe(host: str):
    try:
        t = SnmpTransport(host, timeout=0.6)
        return host, t.get_model_name()
    except Exception:
        return None


def scan(prefix: str):
    net = ipaddress.ip_network(prefix + ".0/24", strict=False)
    hosts = [str(h) for h in net.hosts()]
    found = []
    say("Ищу принтер в сети %s (SNMP, ~20 секунд)..." % net)
    with ThreadPoolExecutor(max_workers=64) as ex:
        for res in ex.map(probe, hosts):
            if res:
                found.append(res)
                say("  найден: %-15s %s" % res)
    return found


def pick(found):
    # приоритет — семейство XP-33x / XP-23x
    for host, name in found:
        if "XP-33" in name.upper() or "XP-23" in name.upper():
            return host, name
    return found[0]


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Сброс счётчика отработки Epson по Wi-Fi (SNMP remote mode)."
    )
    ap.add_argument("--ip", help="IP принтера (иначе — автопоиск)")
    ap.add_argument("--model", default=None,
                    help="модель из supported-семейства (по умолчанию — как у принтера)")
    ap.add_argument("--yes", action="store_true", help="не спрашивать подтверждение")
    ap.add_argument("--list-supported", action="store_true",
                    help="показать модели с тем же профилем EEPROM и выйти")
    args = ap.parse_args()

    if args.list_supported:
        names = supported_models()
        say("Модели с профилем XP-332 (%d):" % len(names))
        for i in range(0, len(names), 4):
            say("  " + ", ".join(names[i:i + 4]))
        say()
        say("Всего в базе: %d моделей (models.py)." % len(MODELS))
        return 0

    say("=" * 64)
    say("  Epson — сброс счётчика отработки (по Wi-Fi, SNMP remote mode)")
    say("=" * 64)
    say()

    host = args.ip
    reported = None
    if not host:
        found = scan(local_prefix())
        if not found:
            say()
            say("Принтер не отвечает. Проверь:")
            say("  * ноутбук в ТОЙ ЖЕ сети, что принтер (не гостевой SSID, не телефон);")
            say("  * в Epson Web Config включён SNMP (Network -> SNMP);")
            say("  * на роутере нет изоляции клиентов (AP isolation).")
            say()
            say("Если знаешь IP — запусти:  python xp332_reset.py --ip 192.168.1.50")
            return 2
        host, reported = pick(found)
        if len(found) > 1:
            say("  выбрал: %s (%s)" % (host, reported))

    say()
    say("Принтер: %s" % host)
    if not reported:
        try:
            reported = SnmpTransport(host, timeout=3.0).get_model_name()
        except Exception as exc:
            say("Не удалось прочитать имя модели по SNMP: %s" % exc)
            say("Проверь IP и что SNMP не выключен в Web Config.")
            return 2
    say("Модель по данным принтера: %s" % reported)

    # модель: явный --model важнее того, что сообщает принтер
    candidate = args.model or reported
    key = resolve_reported(candidate)
    if not key:
        say()
        say("Модели %r нет в базе. Поддерживаемые: %s"
            % (candidate, ", ".join(supported_models())))
        return 2

    profile = MODELS[key]
    if profile_signature(profile) != BASE and not args.model:
        say()
        say("! У модели %s другой профиль EEPROM, чем у XP-332." % key)
        say("  Автоматически сбрасывать не буду. Если уверен — запусти с --model %s." % key)
        return 2

    say("Профиль: %s (read key %s, write key %s)"
        % (key, profile["read_key"], profile["write_key"].decode("latin-1")))
    if profile_signature(profile) == BASE:
        say("Совместимость: профиль идентичен XP-332.")
    say()

    transport = SnmpTransport(host, timeout=5.0)
    eeprom = EpsonEeprom(transport, profile)

    say("[1/4] Читаю счётчики (ничего не пишется)...")
    before = read_counters(eeprom, profile)
    for name, value, _unit in before:
        say("  %-8s %8d (raw)" % (name, value))
    say()

    os.makedirs(BACKUP_DIR, exist_ok=True)
    backup_path = os.path.join(
        BACKUP_DIR, "backup-%s-%s.txt" % (key, time.strftime("%Y%m%d-%H%M%S"))
    )
    say("[2/4] Сохраняю бэкап EEPROM -> %s" % os.path.relpath(backup_path, HERE))
    values = dump_backup(eeprom, profile, backup_path)
    say("  адреса: " + ", ".join("%d=%d" % (a, values[a]) for a in sorted(values)))
    say()

    say("[3/4] Сброс.")
    say("  ВНИМАНИЕ: счётчик — это только цифры. Если памперс не промыт/не заменён,")
    say("  чернила скоро потекут на стол. Сначала железо, потом счётчик.")
    say()

    if not args.yes:
        try:
            answer = input("Пишем начальные значения в EEPROM? Введи RESET для продолжения: ")
        except EOFError:
            answer = ""
        if answer.strip().upper() != "RESET":
            say("Отменено. В принтер ничего не записано.")
            return 1

    do_reset(eeprom, profile)
    say("  записано, перечитываю...")
    after = read_counters(eeprom, profile)
    say()
    say("[4/4] Результат:")
    before_map = {n: v for n, v, _ in before}
    for name, value, _unit in after:
        say("  %-8s %8d  (было %d)" % (name, value, before_map.get(name, -1)))
    say()
    say("Готово. Выключи принтер на 10 секунд и включи — значения перечитаются на старте.")
    say("Бэкап: %s" % os.path.relpath(backup_path, HERE))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except socket.timeout:
        print("\nТаймаут: принтер не ответил. Проверь IP/сеть/SNMP.", file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        print("\nПрервано.")
        sys.exit(130)
    except Exception as exc:  # noqa: BLE001
        print("\nОшибка: %s" % exc, file=sys.stderr)
        sys.exit(2)
