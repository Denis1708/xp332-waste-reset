# Epson waste-ink counter reset over Wi-Fi (XP-330/332/335 family)

Reset the waste-ink pad counter of an **Epson Expression Home XP-332** (and the 14 sibling
models that share its EEPROM layout) **over Wi-Fi** — no USB cable, no service mode, no paid
reset keys.

The tool talks to the printer the same way Epson's own service software does: EEPROM
read/write through the printer's *remote mode* control messages, carried as manufacturer
SNMPv1 OIDs (UDP 161). The only difference is the transport — the vendor utility insists on
USB, while the printer happily answers over the network.

**Status: confirmed on hardware.** XP-332 at `192.168.0.106`, 2026-12-14: counters
`4081 / 2626` → `0 / 0`, printer status page shows `0.00%`, printing works. See
[Verification status](#verification-status).

> ⚠️ Resetting the counter does **not** empty the physical waste pad. Wash or replace the pad
> first, otherwise ink will eventually leak onto the desk (see [Before you start](#before-you-start-service-the-pad)).

---

## TL;DR

```
reset-xp332.cmd                    # Windows: scan → read → backup → type RESET → reset
python xp332_reset.py --ip 192.168.1.50
python xp332_reset.py --list-supported
```

Power-cycle the printer for 10 seconds afterwards. Nothing is written until you literally type
`RESET`.

---

## Contents

- [Conclusions](#conclusions-what-this-project-established)
- [What the counter is](#what-the-counter-is)
- [Why Wi-Fi works](#why-wi-fi-works)
- [Supported models](#supported-models)
- [Before you start: service the pad](#before-you-start-service-the-pad)
- [Requirements](#requirements)
- [Usage](#usage)
- [Safety design](#safety-design)
- [Protocol reference](#protocol-reference)
- [Troubleshooting](#troubleshooting)
- [Verification status](#verification-status)
- [Open questions](#open-questions)
- [Alternatives](#alternatives)
- [FAQ](#faq)
- [Credits and licence](#credits-and-licence)

---

## Conclusions (what this project established)

1. **"USB only" is a software limitation, not a hardware one.**
   Paid utilities (WIC Reset, vendor resetters) require USB. The XP-332 itself answers
   remote-mode EEPROM requests over SNMP, so a network-only reset works while the printer
   stays on Wi-Fi.

2. **Epson's own Adjustment Program does exactly the same thing.**
   `AdjProg.exe` for the XP-235/332/335/432/435 family contains an `[INK_PAD_COUNTER]`
   section: *Check* → *Initialization*, with the warning "You have to replace waste ink pad
   if you initialize the protection counter". Its transport is `apdadrv.dll` (EPUSB) — that
   is why it cannot see a Wi-Fi printer. The operation itself is just an EEPROM write.

3. **The reset values are model constants, not a per-device secret.**
   For this family the initialization writes: `24–29 = 0`, `30 = 0`, `34 = 0`,
   `46 = 47 = 94`, `49 = 0`. Read key `133,5`, write key `Polyxena` (the write key is
   Caesar-shifted in the payload and validated by the printer).

4. **There are no sensors in the waste pad.**
   The printer trusts only the counter, so washing the felt changes nothing until the counter
   is reset — and resetting without washing only postpones the leak.

5. **No service mode or button combos are needed.**
   The printer accepts the commands while idle; power-cycling afterwards makes it re-read the
   EEPROM.

6. **Verification status.**
   Protocol encoder and model database are covered by an offline `--self-test` (PASS,
   1,271 models); SNMP scan and error paths were exercised on a live network. Live
   read/reset on hardware is the remaining step — see [Open questions](#open-questions).

---

## What the counter is

Every Epson inkjet with a fixed waste-ink pad keeps a *protection counter* in EEPROM. Each
cleaning cycle pushes ink into the pad and adds to the counter. When the modelled capacity is
exhausted, the firmware refuses to print and shows something like *"A printer's ink pad is at
the end of its service life"* / *«Срок службы впитывающей чернила подкладки истекает»*.

The counter is a number in EEPROM, not a measurement: the pad has no sensor, and printing
after the reset does not "know" how full the felt really is. That is why the two operations
are separate:

| Operation | What it does | Risk |
| --- | --- | --- |
| Pad service (wash/replace/drain) | removes the ink | dirty work, ink stains |
| Counter reset | re-arms the firmware | ink overflow if the pad is full |

---

## Why Wi-Fi works

Epson service software sends *remote mode* control frames to the printer. On USB they are
written to the printer port; on the network the very same frames are wrapped into
manufacturer-specific SNMPv1 `GET` requests on UDP 161, and the printer's answer comes back
as a string inside the SNMP response.

Nothing about this is model-specific magic: the frame layout and the EEPROM keys are model
constants, published in open reverse-engineering databases (see [Credits](#credits-and-licence)).
The vendor utility simply never implements the network transport.

Requirements on the printer side: SNMP enabled (default) and no AP isolation on the router.

---

## Supported models

The profile used here (`read_key 133,5`, `write_key Polyxena`, reset map
`24–29/30/34 → 0`, `46/47 → 94`, `49 → 0`) is shared by **15 models** in the open database:

| Family | Models |
| --- | --- |
| Expression Home XP-23x | XP-230, XP-231, XP-235 |
| Expression Home XP-33x | XP-330, **XP-332**, XP-333, XP-334, XP-335 |
| Expression Home XP-43x | XP-430, XP-431, XP-432, XP-433, XP-434, XP-435 |
| Japan (PX) | PX-048A |

`python xp332_reset.py --list-supported` prints this list from `models.py`.

Epson's Adjustment Program for this generation declares the same hardware family
(`XP-235`, `XP-332/335`, `XP-432/435`), which matches the table above.

**Important distinctions:**

- **XP-33** (Expression Home XP-33, no second digit) is a *different* printer with a
  different EEPROM profile (`read_key 25,6`). It is **not** supported by this tool.
- The printer often reports a combined string such as `EPSON XP-332 335 Series`. The script
  resolves that to `XP-332` explicitly (a naive prefix match would wrongly land on `XP-33`).
- For models outside the table the script refuses to write unless you pass `--model`
  yourself — and even then, only models present in `models.py` are accepted.
- Same EEPROM map does **not** guarantee identical firmware behaviour; live testing is
  reported per model in issues.

---

## Before you start: service the pad

On the XP-330/332/335 chassis the pad is reachable from below (procedure per MnogoChernil,
see [Credits](#credits-and-licence)):

1. Turn the printer off and unplug it.
2. Remove the single screw at the rear of the case.
3. Pull the absorber container **down**, starting from the screw side (right). The left side
   releases only after the right one; there is a latch — press it, do not force it.
4. Take out the felt layers and rinse them under running water until nearly clean
   (10–30 minutes). Unwashed felt dries for days.
5. Dry for several hours (a day is better), reassemble, reinstall.

Alternatives:

- buy a replacement absorber filler;
- route the drain tube into an external bottle (no more washing, but a bottle on the desk);
- have the pad serviced by a workshop.

Do this **before** the reset. The counter reset is the last step, not the first.

---

## Requirements

- Windows with Python 3.8+ (tested on 3.13, standard library only — no `pip install`);
- printer and PC on the same L2 network (no guest SSID, no client isolation);
- SNMP enabled in Epson Web Config (Network → SNMP; on by default);
- the waste pad physically serviced.

Linux/macOS work too: `python3 xp332_reset.py --ip <addr>` (no Windows-specific code on the
network path).

## Usage

```
reset-xp332.cmd                                  # double-click launcher
python xp332_reset.py                            # scan, detect, guided reset
python xp332_reset.py --ip 192.168.1.50          # skip the scan
python xp332_reset.py --model XP-335             # force a model from the supported list
python xp332_reset.py --yes                      # no prompt (backup is still written)
python xp332_reset.py --list-supported           # show the 15 compatible models
```

The guided flow:

1. scans the local `/24` over SNMP and prints how the printer identifies itself;
2. checks that the reported model belongs to the compatible profile;
3. reads the counters (read-only);
4. dumps the affected EEPROM bytes to `backups/backup-<model>-<timestamp>.txt`;
5. asks you to type `RESET` — the only write in the whole flow;
6. re-reads and prints `before -> after`.

Example output:

```
Printer: 192.168.1.50
Model reported by printer: EPSON XP-332 335 Series
Profile: XP-332 (read key [133, 5], write key Polyxena)
Compatibility: identical to XP-332

[1/4] Reading counters (nothing is written)...
  waste0       1024 (raw)
  waste1        512 (raw)
  waste2          7 (raw)
  waste3          0 (raw)
[2/4] Backup saved: backups/backup-XP-332-20261214-101500.txt
[3/4] Reset. Type RESET to continue: RESET
[4/4] Result:
  waste0          0  (was 1024)
  ...
```

Then power the printer off for 10 seconds and on again.

### Files

| File | Purpose |
| --- | --- |
| `reset-xp332.cmd` | Windows launcher (double-click) |
| `xp332_reset.py` | guided scenario: scan → read → backup → confirm → reset → verify |
| `reset_epson.py` | low-level read/reset CLI (network and USB transports) |
| `models.py` | EEPROM profiles for 1,271 models, including this family |
| `find_epson.py` | bare SNMP scan, prints IP + model |
| `backups/` | pre-reset EEPROM dumps (git-ignored) |

---

## Safety design

- nothing is written until the literal `RESET` is typed;
- EEPROM bytes are backed up before the write;
- the printer validates the shifted write key, so a malformed command is refused rather than
  applied;
- the profile is pinned to the XP-33x/23x/43x family and the script stops if the printer
  reports anything else;
- the USB path (if ever needed) only uses the installed Epson driver via the print spooler.

## Protocol reference

| Item | Value |
| --- | --- |
| Transport | SNMPv1 `GET`, community `public`, UDP 161 |
| OID prefix | `1.3.6.1.4.1.1248.1.2.2.44.1.1.2.1` |
| Model name OID | `1.3.6.1.4.1.1248.1.1.3.1.3.8.0` |
| Read payload | `cmd ‖ len=7 ‖ 65,190,160 ‖ addr_lo ‖ addr_hi` |
| Read response | `EE:AAAAVV;` (address, value) |
| Write payload | `cmd ‖ len ‖ 66,189,33 ‖ addr_lo ‖ addr_hi ‖ value ‖ caesar(write_key)` |
| Write response | `:OK;` |
| Counter layout | `waste0=[24,25]`, `waste1=[26,27]`, `waste2=[30]`, `waste3=[34]` (little-endian) |
| Reset values | `24–29=0`, `30=0`, `34=0`, `46=47=94`, `49=0` |

---

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `printer not found` | PC on another network (hotspot, guest Wi-Fi) or AP isolation |
| scan finds nothing, IP known | use `--ip <addr>` |
| `could not query the printer` | SNMP disabled in Web Config; firewall blocks UDP 161 |
| model reported differs from the table | stop; the EEPROM profile may not fit |
| counters unchanged | power-cycle; check the write returned `:OK;` |
| print still blocked | wrong model profile, or firmware keeps a second counter — report an issue |

## Verification status

| Check | Status |
| --- | --- |
| Protocol encoder (`--self-test`) | PASS |
| Model database integrity (1,271 models) | PASS |
| Model name resolution (`XP-332 335 Series`) | PASS (explicit test) |
| SNMP scan / error paths | PASS on live network |
| **Live read/reset on XP-332** | **PASS (2026-12-14)** |
| Other 14 models | untested, same EEPROM map |

### Live run, 2026-12-14

```
Printer: 192.168.0.106
Model reported by printer: XP-332 335 Series
Profile: XP-332 (read key [133, 5], write key Polyxena)

[1/4] Reading counters...
  waste0       4081 (raw)
  waste1       2626 (raw)
  waste2          0 (raw)
  waste3          0 (raw)
[2/4] Backup: backups/backup-XP-332-20261214-000030.txt
  addresses: 24=241, 25=15, 26=66, 27=10, 28=165, 29=31,
             30=0, 34=0, 46=99, 47=94, 49=1
[3/4] Reset. Type RESET to continue: RESET
[4/4] Result:
  waste0          0  (was 4081)
  waste1          0  (was 2626)
  waste2          0  (was 0)
  waste3          0  (was 0)
```

The EEPROM dump independently confirms the counter layout: `24,25 = 241,15` little-endian is
`15·256+241 = 4081`, and `26,27 = 66,10` is `10·256+66 = 2626` — exactly the values reported
by the read step. After the reset the printer's own status page showed both counters at
`0.00%` ("counter is not full") and the device was ready to print, with no service-mode
dance, no USB cable and no reset key.

![Printer status page after the reset: model XP-332/333/335, both counters 0.00%, ready to print](docs/status.png)

## Open questions

- ~~Live confirmation on XP-332 firmware~~ — done, see above.
- Whether some units additionally require remote-mode 2 via ENPC (TCP 3289).
- Whether `XP-235`/`PX-048A` keep the same counter semantics despite the shared EEPROM map.
- Does any firmware write a second counter that must be cleared separately?

## Alternatives

If the network path is blocked, the same result can be reached over USB:

| Tool | Cost | Notes |
| --- | --- | --- |
| Epson Adjustment Program (`AdjProg`) | free/leaked | USB only, `[INK_PAD_COUNTER]` |
| `ez-reset` (CiRIP) | free | Windows, USB, open source |
| WIC Reset Utility | one-time key | name suggests USB |
| PrintHelp (resetters.com) | one-time key | reportedly supports network |

This project exists because all of the above either need a cable or a paid key.

## FAQ

**Is it safe?** It writes a handful of EEPROM bytes that the vendor's own service tool writes
during maintenance. The risk is the physical pad, not the write.

**Do I need to reset after every pad wash?** Yes — the counter is what blocks printing.

**Why not just replace the printer?** Because a $0 fix beats a new device, and the pad is
serviceable.

**Does it void the warranty?** Possibly; the printer keeps no obvious trace, but that is your
call.

**Will it work over Ethernet?** There is no Ethernet port on these models; Wi-Fi only.

## Credits and licence

- [Ircama/epson_print_conf](https://github.com/Ircama/epson_print_conf) — Epson service tool,
  EUPL-1.2;
- [atufi/reinkpy](https://codeberg.org/atufi/reinkpy) — free waste-ink resetter, source of
  the XP-33x reset maps;
- [MAkcanca/epson-waste-reset](https://github.com/MAkcanca/epson-waste-reset) — single-file
  Python implementation used as the protocol engine;
- [MnogoChernil](https://mnogochernil.ru/newsroom/clear-pampers-xp-313-103-303-413-xp-207-203-400-406-xp-306-33-403/) —
  physical pad removal and washing.

Distributed under the **EUPL-1.2** (see `LICENSE`), the licence of the upstream protocol work.
Not affiliated with Epson. No warranty; use at your own risk.

---

## По-русски, кратко

Счётчик отработки Epson XP-332 (и ещё 14 моделей с тем же профилем EEPROM: XP-230/231/235,
XP-330/333/334/335, XP-430…XP-435, PX-048A) сбрасывается **по Wi-Fi**, без USB и платных
ключей: принтер принимает чтение/запись EEPROM теми же командами «remote mode», что и
сервисная программа Epson, только по SNMP (UDP 161). Двойной клик по `reset-xp332.cmd` —
скрипт сам найдёт принтер, проверит модель, прочитает счётчики, сделает бэкап и запишет
начальные значения только после ввода `RESET`. Перед этим обязательно промыть/заменить
памперс: сброс не убирает чернила из войлока, иначе они потекут на стол.
