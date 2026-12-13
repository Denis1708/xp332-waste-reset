# Notice and attribution

This folder contains a thin orchestration layer (`xp332_reset.py`, `reset-xp332.cmd`,
`find_epson.py`, `README.md`) on top of code and protocol knowledge created by others.

## Upstream projects

- **Ircama/epson_print_conf** — Epson printer configuration tool and waste-ink resetter.
  Licensed under **EUPL-1.2**. Original source of the EEPROM read/write key database and the
  description of Epson "remote mode" service commands.
  <https://github.com/Ircama/epson_print_conf>

- **atufi/reinkpy** — free waste-ink counter resetter. Source of the `XP-330…XP-335` reset
  maps used by the model database.
  <https://codeberg.org/atufi/reinkpy>

- **MAkcanca/epson-waste-reset** — single-file, dependency-free Python implementation
  (`reset_epson.py`, `models.py`) used as the protocol engine here.
  <https://github.com/MAkcanca/epson-waste-reset>

## Documents referenced

- MnogoChernil, "Как снять и промыть памперс для Epson XP-313…XP-33…" —
  physical pad removal/washing:
  <https://mnogochernil.ru/newsroom/clear-pampers-xp-313-103-303-413-xp-207-203-400-406-xp-306-33-403/>

## Trade marks

Epson and Expression Home are trademarks of Seiko Epson Corporation. This project is not
affiliated with, endorsed by, or supported by Epson.

## No warranty

The software writes to the printer's EEPROM. It is provided "as is", without warranty of any
kind. Resetting the pad counter without servicing the physical waste pad can lead to ink
leakage and hardware damage. You are responsible for your own device and warranty.
