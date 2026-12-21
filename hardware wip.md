female barrel plug

18 AWG red/black hook-up wire
- kringloop?
of hier: https://www.bol.com/nl/nl/p/mmobiel-18-awg-elektrische-draad-parallel-18-gauge-5m-16-4ft-vertinde-koperkabel-2-aderige-kabel-led-strips-audio-luidspreker-kabel-laagspanning-landschap-verlichting-lampen/9300000192549475/?cid=1794919059691-1691403599384
Optional: 3× 2 A slow-blow fuses (one per driver branch) + inline holders — ~€5–10.

Wiring diagram for motors (without multiplexer)

https://wiki.dfrobot.com/dri0058/docs/19862

are there risks/tradeoffs with replacing DRI0058 with DRV8313?

Plan timeline

- I want to order motors with built-in AS5600 (orientation sensing), only available from US
- Tried ordering from Mouser but they refuse to send the DRI0058 motor controllers.
  - Instead try to order from digikey?
  - Or order alternative from dutch supplier


# fuses
Suggested wiring (12 V, 3 drivers)
12 V PSU (+) ──[T5A traag]──┬──[T3.15A]── driver 1 VIN
                            ├──[T3.15A]── driver 2 VIN
                            └──[T3.15A]── driver 3 VIN
12 V PSU (−) ─────────────── common GND (drivers + ESP32)

You can fuse only the main line with T5A while prototyping; add per-driver T2A/T3.15A when the harness is fixed.

- must be slow blow
