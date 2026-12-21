# No-LLM baseline (Prompt 1)

Recorded: 2026-12-21 (local Windows machine, no `Trinity.exe`, no live LLM keys, no local RAG embedding model installed). No code changed for this baseline.

## 1) Full test suite (no e2e) + eval

### Pytest (full suite, excluding e2e)
- Command: `python -m pytest tests -q --ignore=tests/e2e -rs`
- Result: **1198 passed, 28 skipped** in 108.56s (0:01:48)

| Skipped test(s) | Count | Reason |
|---|---:|---|
| `tests/test_cad_native_bridge.py` (live native CAD parity/boolean cases) | 2 | `Trinity.exe not available` |
| `tests/test_llm_transport.py::test_openai_live_round_trip` | 1 | `needs OPENAI_API_KEY` |
| `tests/test_llm_transport.py::test_anthropic_live_round_trip` | 1 | `needs ANTHROPIC_API_KEY` |
| `tests/test_native_bridge_live.py` (live native bridge checks across pcb/firmware/vision/research/simulation/robotics) | 22 | `needs Trinity.exe via TRINITY_NATIVE_EXEC` |
| `tests/test_rag_pipeline.py` (semantic paraphrase cases) | 2 | `local embedding model not installed; semantic paraphrase needs the [rag] extra` |

### Eval set
- Command: `python -m tools.eval.run` (results reverted after run with `git checkout -- data/eval/results.json`)
- Result: **25 PASS / 0 FAIL / 13 SKIP of 38** (source: `data/eval/prompts.jsonl`)

| Eval id | Domain | Verdict | Reason |
|---|---|---|---|
| eval-001 | cad | SKIP | V1 enclosure has no lid parameter (length, width, height, wall_thickness only); prompt's removable-lid truth cannot be represented. |
| eval-004 | pcb | SKIP | PCB runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade board/export truth. |
| eval-005 | pcb | SKIP | PCB runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade board/export truth. |
| eval-006 | firmware | SKIP | Firmware runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade firmware/build truth. |
| eval-007 | firmware | SKIP | Firmware runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade firmware/build truth. |
| eval-026 | firmware | SKIP | Firmware runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade firmware/build truth. |
| eval-031 | cad | SKIP | CAD engine is available but this prompt's design verification requires a STEP/validated fixture not present in this build. |
| eval-032 | pcb | SKIP | PCB runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade board/export truth. |
| eval-033 | firmware | SKIP | Firmware runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade firmware/build truth. |
| eval-035 | mixed | SKIP | PCB runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade board/export truth. |
| eval-036 | cad | SKIP | CAD engine is available but this prompt's design verification requires a STEP/validated fixture not present in this build. |
| eval-037 | pcb | SKIP | PCB runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade board/export truth. |
| eval-038 | firmware | SKIP | Firmware runs as Python fallback on this machine (native binary absent; describe() status is none) — real Python fallback cannot satisfy this prompt's native-grade firmware/build truth. |

## 2) Native `Trinity.exe` operations and missing behavior

Source: `NATIVE_ENGINES.md` + `src/engines/native_bridge.py` + `src/engines/registry.py`.

Native state is probed by a real `--exec` ping (not file existence):
- `NATIVE_OK`: bridged native engine registered.
- `NATIVE_MISSING` (env unset / no file): Python fallback engine remains registered for these engines.
- `NATIVE_BROKEN` (exe exists but cannot boot): `NativeBrokenEngine` placeholder registered with no advertised operations; `/api/execute` fails loudly with `engine_execution_error` naming `NATIVE_BROKEN` and startup detail (no silent fallback).

| Engine | Native-bridged operations (Python op -> native op) | What app does when native is missing |
|---|---|---|
| cad | `generate` -> `generate`, `boolean` -> `boolean`, `describe` -> `describe` | Python `CADEngine` remains registered (generate/validate/export/preview/parse/drawings/families/nest). Native-only CAD bridge boolean/describe are unavailable via that Python fallback; CAD generation/export still works through Python path. |
| pcb | `validate` -> `validate_design`, `generate` -> `create_board`, `export` -> `export`, `add_net` -> `add_net`, `add_track` -> `add_track` | Python `PcbEngine` fallback registered (real local fallback; no native-grade Gerber/export parity promised beyond what Python engine supports). |
| firmware | `create` -> `create_project`, `select_mcu` -> `select_mcu`, `configure_pin` -> `configure_pin`, `configure_peripheral` -> `configure_peripheral`, `generate` -> `generate_firmware`, `validate` -> `validate_project`, `build` -> `build` | Python `FirmwareEngine` fallback registered (generates/validates skeleton; build reports toolchain reality, not a fake compile). |
| vision | `image_inspect` -> `load_image`, `image_resize` -> `resize_image`, `image_grayscale` -> `grayscale`, `image_edges` -> `edge_detect`, `image_stats` -> `image_statistics`, `image_contours` -> `extract_contours`, `image_match_features` -> `match_features` | Python `VisionEngine` fallback registered (image_inspect + document_parse only; OCR/contour/match native-only ops are not advertised by the Python fallback). |
| research | `search` -> `search` | Python `ResearchEngine` fallback registered (request documents / bundled repo docs search path). |
| simulation | `simulate` -> `simulate_linear_motion`, `simulate_spring_chain` -> `simulate_spring_chain` | Python `SimulationEngine` fallback registered (advertised simulate ops only). |
| robotics | `kinematics` -> `forward_kinematics`, `trajectory_plan` -> `plan_trajectory` | Python `RoboticsEngine` fallback registered (FK/trajectory ops only). |

Not bridged (native exists in binary/CLI but not advertised as API bridge): `cad/*` direct-CLI-only note is superseded by CAD bridge contract above for the 3 mapped ops; PCB extras (`add_component`/`place_component`), firmware `describe`, research index/list/clear/export/summarize, simulation project/export ops, robotics project/IK/URDF ops, and other undescribed ops remain unbridged. Unmapped ops are not advertised.

## 3) CAD part types and PCB reference designs

### CAD part types (from `src/engines/cad/parts.py`)

| Part type | Title | Parameters (name, unit, default, min, max, min_excl, int, allowed) | Rules |
|---|---|---|---|
| `enclosure` | Open-top enclosure | `length` mm default=100 min=0 max=1000 min_excl=true; `width` mm default=60 min=0 max=1000 min_excl=true; `height` mm default=40 min=0 max=1000 min_excl=true; `wall_thickness` mm default=2 min=1 max=50 | `2 * wall_thickness` must be less than the smaller of length and width; `wall_thickness` must be less than height. |
| `l_bracket` | L-bracket | `base_length` mm default=40 min=0 max=1000 min_excl=true; `height` mm default=40 min=0 max=1000 min_excl=true; `width` mm default=20 min=0 max=1000 min_excl=true; `thickness` mm default=3 min=1 max=50 | `thickness` must be less than `base_length`; `thickness` must be less than `height`. |
| `mounting_plate` | Mounting plate | `length` mm default=100 min=0 max=1000 min_excl=true; `width` mm default=60 min=0 max=1000 min_excl=true; `thickness` mm default=3 min=1 max=50; `boss_diameter` mm default=8 min=1 max=1000; `boss_height` mm default=2 min=1 max=50; `boss_inset` mm default=8 min=0 max=1000 min_excl=true | `boss_inset` must be >= `boss_diameter/2` so each boss stays within its plate edge; `boss_diameter/2 + boss_inset` must not exceed the smaller of length and width. |
| `quadcopter_frame` | Quadcopter frame | `overall_size` mm default=50.0 min=0 max=1000 min_excl=true; `motor_count` count default=4 min=4 max=none int allowed=[4]; `arm_width` mm default=5.0 min=1; `plate_thickness` mm default=1.5 min=1 max=50; `motor_mount_diameter` mm default=6.0 min=0 min_excl=true; `fc_mount_spacing` mm default=25.0 min=0 min_excl=true; `center_plate_size` mm default=26.0 min=0 min_excl=true | `overall_size` must be greater than `center_plate_size * 1.4142` (arms need positive length; default plate means about 36.8 mm+); `fc_mount_spacing` must be <= `center_plate_size`; `arm_width` and `motor_mount_diameter` must stay small relative to `overall_size` or dimension check fails; `motor_count` must be 4. |
| `standoff` | Standoff | `height` mm default=10 min=0 max=1000 min_excl=true; `diameter` mm default=6 min=1 max=1000; `foot_diameter` mm default=10 min=1 max=1000; `foot_height` mm default=1.5 min=1 max=1000 | `foot_height` must not exceed `height`. |

### PCB reference designs (from `data/reference/library/*/meta.json` + `record.json`)

| Design id | Notes | Tags | Board (mm) | Components | Nets |
|---|---|---|---:|---|---|
| `ref-display` | OLED Display Controller | display,oled,i2c,embedded | none | 0 | 0 |
| `ref-esp32-i2c` | ESP32 dev board with I2C peripheral | esp32,i2c,embedded,mcu | none | 2 (R1, U1) | 0 |
| `ref-motor-driver` | H-Bridge Motor Driver | motor,driver,h-bridge,dc-motor | none | 0 | 0 |
| `ref-power-management` | Power Management Shield | power,regulator,shield,esp32 | none | 0 | 0 |
| `ref-power-supply` | Buck converter power supply module | power,buck,converter,supply | none | 2 (C1, U1) | 0 |
| `ref-regulator` | ESP32 Regulator | regulator,power,esp32,3v3 | none | 0 | 0 |
| `ref-sensor-node` | BME280 Sensor Node | sensor,bme280,i2c,environment | none | 0 | 0 |
| `ref-stm32-spi` | STM32 development board with SPI flash | stm32,spi,flash,mcu | none | 2 (R1, U1) | 0 |
| `ref-uart` | UART-to-USB Bridge | uart,usb,serial,bridge | none | 0 | 0 |
| `ref-wifi-module` | Wi-Fi IoT Gateway | wifi,iot,gateway,esp32 | none | 0 | 0 |
| `verified-test` | Test verified design for M24 | verified,test,embedded | none | 0 | 0 |

Notes: reference records are library metadata/records; several have no board dimensions, no netlist, and/or no components in `record.json` (they are not complete manufacturable board templates as-is). The complete-board template gap is addressed by Prompt 4.
