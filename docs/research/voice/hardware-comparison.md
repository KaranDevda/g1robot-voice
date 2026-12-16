# Voice hardware comparison (Phase 1, 16 Dec 2026)
Prices: INR, Indian-store search snippets, **not live carts** (GST/stock vary). Source links: `research/web-findings.md` sections 1-3. Re-check before buying.

## Microphones
| Mic | Interface | Works on | AEC/beam | INR | Verdict |
|---|---|---|---|---|---|
| INMP441 | I2S MEMS | ESP32-S3 (native), Pi (overlay) | none | 130-420 | **ESP32-S3 pick**: cheapest, good SNR |
| SPH0645 / ICS-43434 | I2S MEMS | ESP32 / Pi | none | not found in India | Skip (import, no advantage) |
| MAX9814 | analog + AGC | Pico/Arduino ADC | none | not found | Reject: ESP32 ADC too noisy for STT |
| ReSpeaker 2-Mic HAT | I2S codec | Pi 4 | none | 1,100-1,800 | Backup for Pi; driver pain on new Pi OS |
| **ReSpeaker XVF3800 4-mic USB** | USB/I2S, XMOS DSP | Pi 4, ESP32-S3 | **HW AEC, beamform, NS** | 6,250-7,150 | **Pi 4 pick** for the robot (hears its own speaker) |
| ReSpeaker Mic Array v3.0 | USB | Pi 4 | DSP | ~9,000 | Older and dearer than XVF3800 |
| Plain USB mic | USB | Pi 4 | none | few hundred (unconfirmed) | **Start here**: zero driver work |
| ESP32-S3-BOX-3 | onboard | ESP32-S3 | ESP-SR AEC | ~5,000 | Reference/test unit only |

## Speaker / amplifier
| Item | Interface | INR | Verdict |
|---|---|---|---|
| MAX98357A + 3 W 4 ohm speaker | I2S digital | 130-213 + speaker | **ESP32-S3 pick** (also works on Pi I2S) |
| USB speaker / USB sound card | USB | unconfirmed | **Pi 4 start pick**, plug and play |
| PAM8403 | analog | 19-65 | Reject for ESP32 (needs analog source, hiss) |
| Pi 3.5 mm jack | analog | free | Demo only, noisy |
| DAC+ / HiFiBerry HAT | I2S | 1,600-7,400 | Overkill for voice |

## Recommended kits
| Kit | Parts | Approx INR |
|---|---|---|
| A. Minimum | Pi 4 + USB mic + USB speaker | ~1,000-2,000 (audio only) |
| B. ESP32 head | ESP32-S3 N16R8 + INMP441 + MAX98357A + 3 W speaker | ~1,500-2,200 |
| C. Recommended robot | Pi 4 + XVF3800 + speaker (+ kit B as a prototype ear) | ~8,000-9,500 audio only |

Rules: keep mic and speaker physically apart; N16R8 octal PSRAM uses GPIO 35-37, so do not use them for I2S.
