# SmartNRW Physical Prototype — Bill of Materials & Wiring Specification

**Status, stated plainly: this document describes hardware that has NOT
been assembled, wired, or tested. Nothing on this page has been built.**
It is a design produced from real, verified component datasheets and the
project's actual backend API contract (`apps/api/app/schemas/device.py`,
`apps/api/app/services/hardware_service.py`) — good enough to buy parts
against and build from — not a substitute for actually building it. See
`hardware/README.md` for exactly what "verified" means for each claim in
this folder.

## 1. Bill of Materials

| # | Component | Spec used for this design | Approx. price (India, common online retailers) |
|---|---|---|---|
| 1 | ESP32 DevKitC (or NodeMCU-32S) | 30/38-pin dev board, dual-core, Wi-Fi, 3.3V logic, 12-bit ADC | ₹350–₹600 |
| 2 | YF-S201 water flow sensor | Hall-effect, 1/2" (G1/2) threaded, 1–30 L/min range, pulse output, `frequency (Hz) / 7.5 = L/min` per widely-published datasheet figures, 5–24V supply, ~±3–10% accuracy (this sensor is explicitly not precision-grade — every source describes it this way) | ₹250–₹400 |
| 3 | G1/4 pressure transducer, 0–1.2 MPa, ratiometric 0.5–4.5V output, 5V supply | Common "HK3022"-class stainless sensor sold for water/air/oil; ±1% FS accuracy per datasheet listings | ₹700–₹1200 |
| 3b | (Optional) second YF-S201-class flow sensor, positioned at the "billed consumption" side of the loop — see Section 2.4 | Same part as #2; used to give the firmware a genuine third measurement (`CONSUMER_METER`) rather than relying on a manually-entered consumption baseline. The firmware's `ENABLE_CONSUMPTION_SENSOR` build flag controls whether this is compiled in — see the firmware header comment | ₹250–₹400 |
| 4 | Small submersible DC water pump (5V or 12V, low flow, e.g. ~1–3 L/min rated) | Must be rated LOW enough that it stays within the YF-S201's 1–30 L/min range — an oversized pump will peg the flow sensor at its ceiling and produce a useless flat reading | ₹150–₹300 |
| 5 | Two plastic containers/tanks (e.g. 5–10 L each) — "source" and "leak/collection" | Any food-safe plastic container; does not need to be purpose-built | Household / ₹100–₹300 |
| 6 | Silicone or PVC tubing, sized to match the pump outlet and sensor thread adapters | Must match pump outlet diameter and sensor G1/2 / G1/4 threads — confirm before ordering, thread mismatches are the single most common bench-prototype delay | ₹100–₹200 |
| 7 | A simple ball valve or pinch clamp on a T-junction/bypass line | Used to simulate a "leak" by diverting flow — see Section 3 | ₹100–₹250 |
| 8 | Breadboard + jumper wires (M-M, M-F) | Standard prototyping hardware | ₹150–₹250 |
| 9 | Resistors: 1× 10 kΩ, 1× 20 kΩ (or two 10 kΩ in series for the second), 1/4W, ±5% or better | For the pressure-sensor voltage divider — see Section 2.3, values calculated below, not copied from an unrelated project | ₹20 (pack) |
| 10 | 5V power supply (USB, ≥1A) for the ESP32 + sensors, separate from the ESP32's USB-programming connection if the pump draws meaningful current | A pump under load can brown out a laptop USB port; a dedicated 5V/1–2A supply for the pump specifically is the safer design | ₹200–₹400 |
| 11 | Multimeter | For verifying actual voltages against the calculations in Section 2.3 BEFORE connecting anything to the ESP32 — this step is not optional | Household / ₹300–₹600 |

**Total, at the low end of the ranges above: roughly ₹2,500–₹4,500.**
Regional prices vary; treat these as planning estimates, not quotes.

## 2. Wiring Specification

### 2.1 ESP32 pin assignments used by the firmware

| Signal | ESP32 pin | Why this pin |
|---|---|---|
| YF-S201 pulse output | GPIO27 | Interrupt-capable, not a strapping pin (avoid GPIO0/2/12/15, which affect boot mode), safe default for a digital pulse input |
| Pressure sensor analog output (after divider — see 2.3) | GPIO34 | ADC1 channel (ADC1 remains usable with Wi-Fi active; ADC2 pins do not, since Wi-Fi uses ADC2 internally — a real, frequently-hit ESP32 gotcha), input-only pin with no internal pull resistors to interfere with an analog reading |
| Status LED (optional, recommended for bench debugging) | GPIO2 (built-in LED on most DevKitC boards) | Blink pattern in firmware: slow blink = Wi-Fi connecting, solid = connected + last send OK, fast blink = last send failed/buffering |
| (Optional) consumption meter pulse output — only if `ENABLE_CONSUMPTION_SENSOR` is compiled in | GPIO26 | Interrupt-capable, not a strapping pin, adjacent to the flow sensor's GPIO27 for wiring convenience. Same pull-up/5V-tolerance caution as Section 2.2 applies identically to this second pulse sensor. |

### 2.2 YF-S201 flow sensor wiring

```
YF-S201 red wire   ──────────────► ESP32 5V (VIN) or external 5V supply
YF-S201 black wire ──────────────► GND (common with ESP32 GND)
YF-S201 yellow wire ─────┬───────► ESP32 GPIO27
                          │
                         10kΩ pull-up to 3.3V (many YF-S201 breakout
                         wiring guides omit this because the sensor's
                         internal transistor output is often already
                         open-collector with a weak pull built in on
                         some batches — but batches vary, and the ESP32's
                         internal pull-up alone (enabled in firmware via
                         INPUT_PULLUP) is normally sufficient. Add the
                         external 10kΩ only if bench testing with a
                         multimeter shows the idle (no-flow) signal
                         isn't reliably reading HIGH.)
```

**Safety note, stated because it is genuinely a risk, not a formality:**
the YF-S201's signal wire swings toward its supply voltage. If the sensor
is powered from 5V, its HIGH pulse level can approach 5V — **ESP32 GPIOs
are rated for a maximum of 3.3V (3.6V absolute max) and are NOT
5V-tolerant**; feeding 5V into a GPIO risks damaging that pin. The safe
options, in order of preference: **(a)** power the YF-S201 from the
ESP32's 3.3V rail instead of 5V if the specific unit you buy is rated
down to 3.3V (check the datasheet for the exact part you purchase — not
all YF-S201-labeled sensors are identical), or **(b)** if 5V supply is
required, add a simple voltage divider on the signal line (e.g. 10kΩ from
signal to GPIO27, 15kΩ from GPIO27 to GND — scales a ~5V pulse down to
~3.0V) the same way Section 2.3 does for the pressure sensor. **Verify
the actual idle and pulsed voltage with a multimeter before connecting to
the ESP32**, regardless of which option is chosen — this document
specifies a design, not a guarantee about the exact unit you receive.

### 2.3 Pressure transducer wiring — voltage divider calculated, not copied

The chosen sensor outputs 0.5V (at 0 pressure) to 4.5V (at full-scale 1.2
MPa), powered from 5V. That 4.5V maximum exceeds the ESP32 ADC's safe
3.3V input range, so a voltage divider is mandatory, not optional.

**Divider design:** two resistors, R1 (top, sensor signal → ESP32 pin)
and R2 (bottom, ESP32 pin → GND). Output voltage:

```
V_esp32 = V_sensor × R2 / (R1 + R2)
```

Choosing **R1 = 10 kΩ, R2 = 20 kΩ**:

```
V_esp32(max) = 4.5V × 20kΩ / (10kΩ + 20kΩ) = 4.5V × 0.667 = 3.0V
V_esp32(min) = 0.5V × 0.667 = 0.333V
```

3.0V maximum leaves a real safety margin below the 3.3V limit (accounts
for supply tolerance and sensor accuracy spec) while still using most of
the ESP32 ADC's usable range for resolution. The firmware must reverse
this scaling in software — reading `V_esp32` back out and dividing by
0.667 to reconstruct `V_sensor`, then applying the sensor's own
0.5V–4.5V-to-0–1.2MPa linear formula. This exact reversal is implemented
in `firmware.ino` — see `read_pressure_bar()`.

```
Pressure sensor red (VCC)   ──► 5V (ESP32 VIN or external 5V supply)
Pressure sensor black (GND) ──► GND (common with ESP32 GND)
Pressure sensor yellow (SIG)──► R1 (10kΩ) ──► ESP32 GPIO34
                                              │
                                             R2 (20kΩ)
                                              │
                                             GND
```

**Before connecting the divider output to GPIO34, measure it directly
with a multimeter** while applying a known pressure (even just the
sensor sitting unpressurized at ambient, which should read close to
`V_esp32(min)` above) — confirming the calculated numbers against reality
is the actual verification step, not the arithmetic alone.

### 2.4 Physical water loop

```
        ┌─────────────────────┐
        │   Source Tank        │
        └──────────┬───────────┘
                   │
                 Pump
                   │
                   ▼
          ┌────────────────┐
          │  YF-S201 (flow) │  ← measures inlet flow
          └────────┬────────┘
                   │
          ┌────────▼────────┐
          │ Pressure sensor  │  ← measures line pressure
          └────────┬────────┘
                   │
              T-junction
              ┌────┴────┐
              │         │
           Main line   Bypass line + valve
              │         │  (closed = normal, opened = "leak")
              ▼         ▼
     ┌─────────────────┐  ┌────────────────────┐
     │ (Optional)       │  │  Collection Tank    │
     │ 2nd flow sensor  │  │  (bypass side —     │
     │ = "consumption"  │  │   represents water   │
     └────────┬─────────┘  │   lost, not billed)  │
              │             └────────────────────┘
              ▼
     ┌────────────────────┐
     │  Collection Tank    │
     │  (main/billed side) │
     └────────────────────┘
```

Normal demonstration: bypass valve closed, water returns fully to the
collection tank, flow/pressure readings stay in a stable range. Leak
demonstration: partially open the bypass valve — some water diverts away
from the "billed" path, inlet flow stays similar but less water reaches
the main-line collection tank, changing the NRW calculation's inputs in a
way that mimics a real leak's signature.

With the optional second flow sensor installed on the main (non-bypass)
line, that sensor's reading maps directly and honestly onto
`CONSUMER_METER` — the water that actually reached the "billed" side —
rather than requiring a manually-entered consumption baseline to
demonstrate the NRW formula's subtraction term physically. Without the
second sensor, a manually-entered or simulator-generated consumption
value remains a legitimate substitute for a bench demo, but the physical
loop is then only genuinely measuring 2 of the 3 quantities NRW needs.
This exact mapping is a bench analogy for the leak signature, not a claim
that it reproduces underground pipe loss physics.

## 3. What this document does NOT claim

- It does not claim these exact resistor values, pin assignments, or
  wiring have been tested on physical hardware — they have not (see
  `hardware/README.md`).
- It does not claim every YF-S201 or every G1/4 pressure transducer sold
  under those part numbers has identical electrical characteristics —
  component variance across sellers/batches is real, hence "verify with
  a multimeter before connecting" appearing twice above, deliberately.
- It does not claim this is production/outdoor/long-term-deployment
  wiring — no enclosure, no waterproofing, no strain relief, no ESD
  protection beyond the divider itself are specified here. This is a
  bench/lab demonstration design.
