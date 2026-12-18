# White-balance offset for third-party lenses: implementation and verification

Camera and firmware: ILCE-7CM2 (A7C II), retail firmware 2.01. Module: `src/looks/looktool/wboffset.py`.

This document records what the feature is for, how to use it, the firmware change, the verification evidence and what remains unverified. Addresses are virtual addresses in the CP (`cpapp-b.bin`, Thumb-2, load base `0x108000`) or the AP (`appFw.so`, AArch64). **Offline checks and emulation are not an installation or a physical test**; physical results are recorded in the changelog.

---

## 1. Purpose

Some third-party E-mount lenses render warmer (towards A) than Sony lenses. Reverse engineering found no per-lens white-balance colour correction in the firmware, only optical corrections: shading, chromatic aberration, distortion and colour shading. The cast therefore comes from the lens's own transmission, and the firmware does not compensate for it.

The feature adds a fixed A-B / G-M offset on top of the native fine adjustment of every white-balance mode, including AWB. **By default it applies only while a third-party E-mount lens is mounted**, so the camera behaves as before with Sony lenses.

## 2. Usage

| Entry point | Setting |
|---|---|
| Desktop firmware page | Enable the white-balance offset and set A-B and G-M; "only with third-party lenses" is on by default |
| CLI `dev/firmware/build.py` | `--wb-offset-ab N`, `--wb-offset-gm N`; add `--wb-offset-all-lenses` to apply it with every lens |

- Units: native fine-adjust steps, one cell of the camera's fine-adjust grid.
- Signs follow the camera display: positive `ab` is A (amber), negative is B (blue); positive `gm` is G, negative is M. **Correct a yellow cast with a negative `ab`.** Start with −1 to −3 and refine with a grey card.
- Range: ±15 per axis. The offset adds to each mode's own fine adjustment, whose native range is ±7. **Totals beyond ±7 have not been measured**, so keep the sum within ±7 for now.
- With both values 0 the feature changes no bytes.

## 3. Implementation

### 3.1 Fine-adjust path through the firmware

```
AP menu setting (per-mode A-B / G-M in milli-steps)
  └─ AP encoder 0x352a83c and two other message builders (0x3542c74 runtime, 0x3536c0c boot sync)
       light balance = AB / 1000, colour compensation = −GM / 1000, remainder as the decimal part
IPC 0x4006 PID_SET_WB_MODE → CP handler 0x354901 → settings struct 0x165a720
       +0x934 mode, +0x938/+0x939 integer fine adjust, +0x93a/+0x93c decimal parts
IPC 0x4007 PID_SET_WB_SHIFT → CP handler 0x354a05 → +0x93e/+0x93f
CP packer 0x24d5c0 (called from 0x23cef0 ← 0x74c29a, a double-buffered periodic control packet)
       light balance = +0x938 + +0x93e + +0x255; colour compensation = +0x939 + +0x93f + +0x256
       stored as bytes at packet +0x25/+0x26
CP consumer 0x250da4
       parameter 0x2026 = steps × 1000 + decimal (0x251188 is its only writer) → message 0x90040193 to the imaging engine
       integer steps also go out as parameters 0x2014 and 0xb022
```

Signs: AP label function `0x183b740` shows positive AB as `A%d` and positive GM as `G%d`. The encoder sends light balance = AB and colour compensation = −GM. The feature therefore adds `ab` to light balance and `−gm` to colour compensation.

Other readers of `+0x938` only copy the value and do not feed imaging: the frame-information serializer `0x240fd0`, the settings snapshot `0x4714ac`, the debug print at `0x35ce80` and the IPC checker at `0x35d582`. **The recorded fine-adjust metadata will therefore probably exclude the offset**, while the white-balance gains include it.

### 3.2 Patch window

The rewrite covers CP `0x24d9d8`–`0x24da32` (90 bytes, file offset `0x1459d8`). This code reads the override flag at `+0x25c` and then sums the terms conditionally. Sony's version uses several IT blocks and repeated `cmp r4,#0`. The patch rewrites the same bytes as two explicit branches with identical results, and the space saved holds the lens test.

| Offset | Patched instructions (lens test enabled) | Notes |
|---|---|---|
| +0 | `ldr.w r4,[r11,#0x25c]` | Override flag (unchanged) |
| +4 | `cbnz r4, override` | |
| +6 | `ldrh.w r10,[r11,#0x93a]` / `ldrh.w r9,[r11,#0x93c]` | Decimal parts |
| +14 | `ldrb.w r6,#0x938` + `#0x93e` + `#0x255` (`add`) | Light-balance sum |
| +30 | `ldrb.w r4,#0x939` + `#0x93f` + `#0x256` (`add`) | Colour-compensation sum |
| +46 | `movw r3,#0xad1d` / `movt r3,#0x1b1` / `ldrb r3,[r3]` | Lens classification byte `0x1b1ad1d` |
| +56 | `cbz r3, done` | Sony lens: skip the offset |
| +58 | `adds/subs r6,#abs(ab)`, `adds/subs r4,#abs(gm)` (colour compensation takes the sign of −gm) | Offset |
| +62 | `movs r3,#0` / `b 0x24da32` | Same outputs as Sony's normal path |
| +66 | 4 × `nop` | Unreachable padding |
| +74 | `movs r6,#0`, `mov r10,r0`, `mov r9,r0`, `ldrb.w r3,#0x257`, `ldrb.w r0,#0x258`, `movs r4,#0` | Override branch with Sony's override outputs; falls through to `0x24da32` |

The all-lenses variant replaces the four instructions at +46..+57 with six `nop`s; all other bytes are identical. `active()` decodes the values from the two immediates at +58, regenerates the whole window and compares it byte for byte, so any other change is refused as a conflict.

### 3.3 Lens classification

After a lens is mounted and the LIF handshake completes, CP `0xa98fe8` takes the 16-bit `LensModelID` from cmd 0x07 and stores the following result in RAM byte `0x1b1ad1d`. `0xa9902a` is its getter:

```
Z = ((LensModelID & 0x0FFF) != 0x0FFF) && ((LensModelID >> 14) > 2)
```

The third-party E-mount range `0xC000..0xFFFE` (excluding `*FFF`) gives 1. Sony E-mount `0x8000..0xBFFE` and A-mount IDs give 0. A context byte at `0x1211317`, always 0 in retail 2.01, would force Z = 1 if it were set. The patch only reads the byte; it changes neither the byte nor any other feature that depends on it.

### 3.4 Register, flag and entry audit

- **Live registers**: Sony's own skip path (`bne` at `0x24d9c6` not taken, then `0x24d9d6` → `0x24da32`) defines only r0, r3, r4, r6, r9 and r10. Both paths merge at `0x24da32`, so later code can depend only on those. The patch no longer writes r1, r2, r5, r12 or lr; after the merge point those registers are overwritten or no longer used.
- **r0 is zero**: `0x24d9a0` executes `movs r0,#0`, and nothing writes r0 before the window. The override branch clears the decimal parts with `mov r10,r0` and `mov r9,r0`, like Sony's `movne r10,r0`.
- **Flags**: nothing reads the flags between `0x24da32` and `cmp.w lr,#0xff`, so `adds`, `subs` and `movs` changing them has no effect.
- **Entry**: the only branch in the CP that targets the window is the `bne` at `0x24d9c6`, and it lands on the first byte.
- **Pinned context**: `CONTEXT` pins `0x24d9a0..0x24d9d8` (r0 clearing, skip path, branch target), the packet stores at `0x24da32`, and `0xa98fe8..0xa99036` (classifier and getter). Installation is refused if any of them differs.
- **No far branch**: the patch uses no code cave and does not depend on the A7_FIXED region.

### 3.5 Byte ownership, restoration and composition

- `plan()` keeps the file size and changes only bytes inside the window. `None` or 0/0 restores the original bytes exactly.
- `factory-layout-2.01.json` gains `{offset: 0x1459d8, bytes: 90}` with the SHA-256 of the original bytes, and `build_factory_reference.py` registers the same window.
- `firmwarefeatures.compose()` applies the feature after the AWB optimization. `Composition` refuses two features writing the same byte, and no existing restore region overlaps the window or its context.

## 4. Verification

### 4.1 Evidence matrix

| Claim | Evidence | Status |
|---|---|---|
| The offset reaches the fine-adjust value the imaging engine uses | Parameter `0x2026` has one writer, `0x251188`, fed by the patched packet bytes +0x25/+0x26 | Confirmed statically |
| The patch equals Sony's code with the offset added only where it applies | `wboffset_disasm_check.py`: 5 values × 3,000 random inputs covering the normal, override and skip paths, Z = 0/1 and ±15 limits | **Passed offline** |
| The check can fail | The same script's two negative controls (wrong offset; offset assumed with Sony lenses) are both detected | **Passed offline** |
| Install, change and restore touch only the window; every value round-trips | `test_wboffset.py` (synthetic image and retail 2.01 CP) | **Passed offline** |
| Invalid values and mismatched code are refused | `test_wboffset.py` | **Passed offline** |
| No byte conflict with the AWB optimization | `test_wboffset.py` (retail 2.01 CP) | **Passed offline** |
| Factory restore region | Test checks the region and digest; generation re-checked all 50 CP region digests | **Passed offline** |
| Unicorn instruction-level equivalence | `test_wboffset.py::test_offset_equals_raising_fine_adjust_when_the_lens_qualifies` | Needs `unicorn`; not run on the author's host |
| Live view changes too | The packer is driven by the periodic control packet and is the only fine-adjust source | Inferred statically; **needs a physical test** |
| JPEG and ARW as-shot white balance change | — | **Needs a physical test** |
| Z = 1 for third-party lenses, 0 for Sony lenses | Classification formula checked against retail 2.01 code | Confirmed statically; **per brand and with adapters needs testing** |
| Totals beyond ±7 | Engine-side conversion not traced | **Unknown** |

### 4.2 Reproduction

You need your own official 2.01 `cpapp-b.bin`, which stays outside the repository.

```bash
# Unit and retail-firmware tests (A7C2_FIRMWARE_ROOT must contain a7c2-2.01/components/cpapp-b.bin)
A7C2_FIRMWARE_ROOT=<private folder> python -m pytest dev/desktop/test_wboffset.py

# Independent equivalence check without Unicorn (needs LLVM objdump; macOS's objdump works)
python dev/desktop/wboffset_disasm_check.py <private folder>/a7c2-2.01/components/cpapp-b.bin
```

The script wraps the CP in a minimal ARM ELF, disassembles the original and patched windows (`0x24d9a0..0x24da3c`) with objdump, and runs both listings in a small interpreter that supports only the instructions found there. An unknown instruction stops the check rather than being guessed. For every input, the patched code's packet bytes and live registers must equal those of Sony's code with `+0x938/+0x939` raised by the offset only where it applies.

### 4.3 Results (2026-12-18)

- `test_wboffset.py` and `test_firmware_features.py`: 32 passed, 1 skipped (Unicorn).
- `wboffset_disasm_check.py`: all 5 values equivalent. Per 3,000 inputs, 606 should receive the offset with the lens test and 1,224 in the all-lenses variant. Both negative controls were detected.

## 5. Physical test plan

Run this only after the offline checks pass, and record each item separately.

| Item | Method |
|---|---|
| Live view | Third-party lens, offset 0 versus B3, grey card in viewfinder and monitor |
| JPEG | Grey-patch RGB in JPEGs of the same scene |
| ARW | Lightroom "As Shot" temperature/tint and the ARW WB coefficients |
| Lens test | Same scene with a Sony lens: no offset expected |
| Metadata | Recorded fine-adjust field (expected to exclude the offset) |
| Limits | Offset plus mode fine adjustment totalling ±7 and ±10 |
| Modes | AWB, Daylight, Kelvin, custom WB (the `+0x25c` override path is expected to be unaffected) |
| Adapters | Lenses on mount adapters (depends on the model ID the adapter reports) |

## 6. Known limitations

- The offset is fixed at build time; there is no in-camera menu.
- The test distinguishes third-party from Sony only, not individual lenses. If third-party lenses differ, one value must serve as a compromise.
- Recorded fine-adjust metadata excludes the offset.
- The `+0x25c` override path, where Sony ignores fine adjustment, is unaffected.

## 7. Future work (research findings)

### 7.1 In-camera menu

The CP receives only the **current** mode's A-B / G-M, so a menu-adjustable value that survives power-off has to come from the AP.

- **Proxy mode (recommended)**: store the global offset in the native fine-adjust grid of Underwater Auto. The AP keeps every mode's fine adjustment as globals in milli-steps (`0x7e82ff0 + 0x60·k`, returned by getters `0x287afe8 + 0x78·k`; G-M via `0x287b6ec + 0x78·k`). For Underwater Auto (k = 10), A-B is at `0x7e833b0` and G-M at `0x7e83950`. Each of the three message builders (`0x3542d44`, `0x3536c0c`, `0x352a874`) needs a 7-instruction helper that adds those values to the outgoing A-B / G-M, about 84 bytes in total. Only about 60 bytes of AP dead code remain free, so new space must be audited first. The meaning of the two addresses also needs a read-only check on a camera.
- **Reuse the Screen Reader menu**: reuse the screen-colour menu path (AP helper → IPC `0x0164` → A7_FIXED state). It is mutually exclusive with the screen-colour menu and needs a far branch on the CP.
- **WB shift channel**: the CP already adds `+0x93e/+0x93f` to every mode, but the AP sends 0x4007 only during boot sync. It supports whole steps only and needs a restart after each change, so it is not recommended.

### 7.2 Auto white balance

- Priority function `0x257628` uses `[r3+0x23]` (1 or 2) to select biases `+0x930..+0x933` from the tuning table `0x17929b0` (RAM, from body calibration) and adds them to bases such as `+0x903/+0x904/+0x906`, which keeps warmth at low colour temperatures. The existing AWB optimization (`whitebalance.py`) turns those two loads into immediates (white priority 97, ambience −1).
- Why third-party lenses look yellow under AWB: AWB reads the lens's yellow transmission as a warmer light, and Standard and Ambience priority deliberately keep warmth. Use the AWB optimization together with this offset.
- Editing the tuning table (grey zone, Planckian locus, target point) needs multi-illuminant grey-card ARW data, and calibration differs per body, so it is not recommended yet.
