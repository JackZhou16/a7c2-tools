# AI Handoff — A7C II Firmware Stability & Anti-Freeze Work

> **Last updated**: 2026-12-02
> **Repository**: `https://github.com/JackZhou16/a7c2-tools` (fork of `https://github.com/QAQLeonard/a7c2-tools`)
> **Active branch**: `fix/firmware-input-bounds` (branched from upstream `main` `af4228d` — 3.11)
> **Primary goal**: Audit and harden on-camera firmware stability, prioritizing bugs that can cause the camera to freeze/lock up during use (typically only recoverable by removing the battery) or fail during shutdown/look-switching/updates.

---

## 1. Current Branch & Commit History

Commits on `fix/firmware-input-bounds` (oldest → newest):

1. `af4228d` *(base / `origin/main`)* — Fix custom-look Gamma migration and release 3.11
2. `62513d6` — Reject truncated FDAT inputs and bound firmware section reads
3. `f15e575` — Pin recovery imports to a validated cache generation
4. `5fb1a99` — Validate A7C II recovery snapshot identity and update container boundaries
5. `a752226` — Reject zero-endpoint Gamma curves and free unchanged icon banks *(committed from previously staged work)*
6. `17e7fae` — Harden on-camera daemon, API teardown, fixedbank curves and add `HANDOFF.md` *(Pass 1)*
7. `d39c1b9` — Harden AArch64 native workers, atomic audio readback, API guards and sound reset interop *(Pass 2)*
8. `ef1f5b7` — Harden image parsers, USB temp guards, AArch64 workers, DCP tone and UI scroll *(Pass 3)*
9. `df1195b` — Deepen on-camera API durability, signal/FD/close hygiene, daemon kill fallback, and SSH/API client resilience *(Pass 4)*
10. *(Pass 5 commit)* — Harden audio codec, macOS icon/auth/backup flows, FDAT/FilePart bounds, lock/store cleanup, and imagebank parsing

---

## 2. Upstream Issue Triage (`QAQLeonard/a7c2-tools/issues`)

Fetched and audited all 89 upstream issues + 173 comments on 2026-12-01. Key stability/freeze/brick issues and current status:

| Upstream Issue | Symptom / Report | Root Cause / Status in This Repo |
| --- | --- | --- |
| **#31** (open, 20c) | Camera fails to boot after standard flash (LED 2-3-5 blink, HID `054C:0D68`); switching Still/Movie/S&Q to Movie boots & recovers | Still-mode creative-look / WBI / pre-flash settings interaction on 3.0.x. 3.10+ switched to card-flash + WBI2→WBI3 invalidation (`firmwarewbi.py`) + fixed CP storage (`fixedregion.py`/`fixedbankcode.py`). **Still needs CP null-guard audit & physical cold-boot qualification** (see §4). |
| **#32** (closed, 7c) | Black preview when adjusting creative look parameters on custom A7Look | (1) Upstream fixed null ST curve fallback in `custom_gamma_rows`; (2) Commit `a752226` + this pass additionally reject zero-endpoint Gamma curves (`gain=-1024`) and validate all 14 stored Gamma curves per slot in both Python (`fixedbank.py`/`photoformat.py`) and C (`full_look.h`/`fixed_look.h`). |
| **#58** / **#34** (closed) | Fast dial switching to custom look slot freezes live-view preview until switching away and back | Upstream fixed via `uploadpending.py` (trial-3 two-frame ack) & `fixedbankcode.py` `profile_changed` / `grid_checker`. **See §4.1 for remaining CP null-pointer safety guard in `grid_checker`.** |
| **#13** / **#60** / **#66** (closed) | High-refresh EVF horizontal jitter line / 4K60 line tearing on custom looks | Upstream addressed via `uploadpending.py` (restoring native repeat gate + hardware ack). Needs physical 4K60 verification on fixed-bank builds. |
| **#81** (open) | After 3.11 flash & battery pull, USB look/sound write fails at `usbapi.py:69 previous=self._collect(old)` | `usb_command.c` had an unclamped `RLIMIT_NOFILE` close loop, and `usbapi.py:_collect()` crashed in `json.loads()` on empty/non-JSON output without reading `stderr` or reporting exit `code` (e.g. `-19` or `exit=127`). Fixed clamp + diagnostics while strictly preserving `/tmp/jiritsu/a7c2.api.*` on failure. |
| **#64** (open) | Camera stuck in USB service PID `054C:0336`, cannot return to MSC `0E8A` even after 12 min battery pull | Unresolved camera-side persistent USB state; desktop side already hardened against unsafe driver/exit assumptions. |
| **#63** (open) | Custom electronic shutter sound falls back to stock sound faster than 1/8s | Shutter-speed-dependent CP sound variant routing (`candidate.py` / `targeted_sound.py`); not yet fixed for electronic fast-shutter path. |
| **#80** (open, 6c) | macOS 3.10/3.11 packaged `.app` missing `inputs.npz`, `context.npz`, `cube-dcp-base.dcp`; monochrome LUTs fail `_tone()` monotonicity in `dcpexport.py` | **Part 1 fixed (Pass 3)**: `dcpexport._tone()` now falls back to gentle monotone corner rounding when raw natural cubic splines ring on crushed-black/clipped-highlight/monochrome LUTs (verified offline with `numpy`/`scipy`). **Part 2 pending CI asset provisioning**: those 3 binary assets are not checked into Git; macOS workflow needs them provided like Windows before packaging. |
| **#83** (open) | macOS install wizard scrolls to blank area after adding 4th custom look | **Fixed (Pass 3)** in `window.py`, `lookeditor.py`, `installguide.py`: added `QLayout.SetMinimumSize` on `looks`, `custom_box`, and `LookEditor`, and invalidated/updated `StepStack`, `InstallGuide`, and scroll `pageBody` geometry on `InstallGuide.refresh()` (needs PySide6/macOS UI smoke verification). |
| **#38** / **#41** (closed) | 5s+ boot after battery removal | Expected Sony behavior: battery pull forces cold OS load instead of WBI resume. |

---

## 3. What Has Been Fixed & Verified (This Pass)

### 3.1 Resident Camera Daemon Shutdown/Freeze Hardening (`src/camera_api/wifi_ssh.c`, `src/desktopapp/sshboot.py`)
`wifi-ssh` is the **only resident daemon** started from `/sbin/init2` on the camera AP.
- **Fixed infinite `waitpid(*child, NULL, 0)` hang in `stop_service()`**: If Dropbear or an SSH child (note: `a7c2-api` explicitly ignores `SIGTERM` during `protect_transaction()`!) delayed or ignored `SIGTERM` during camera power-off / WBI suspend / Wi-Fi drop, `wifi-ssh` could hang indefinitely. Replaced with bounded `WNOHANG` polling (~1.5s) → `kill(-pid, SIGKILL)` escalation → bounded reap (~0.5s).
- **Eliminated async-signal `close(network_fd)` race & `SIGTERM`-before-`recv` TOCTOU hang**: Replaced signal-handler `close()` with a non-blocking `O_CLOEXEC` self-pipe + `poll()` (infinite timeout → still **zero polling, zero wake timers, zero idle CPU ticks**).
- **Added `SIGCHLD` immediate reaping + `SIGHUP` handling + `SIGPIPE` ignore**: Prevents zombie accumulation and orphan Dropbear processes.
- **Handled `recv() == 0` EOF and `fork() < 0`**: Prevents 100% CPU busy-spin on netlink EOF and prevents poisoned `active` IP state on transient fork error.
- **Fixed `boot.sh` `ETXTBSY` on Wi-Fi reconnect (`src/desktopapp/sshboot.py`)**: Unlinks `$session/dropbear`, `$session/dropbear.pid`, and `$session/authorized_keys` before copying so a still-running SSH child cannot cause `cp` to fail under `set -eu`.
- **Tests**: `dev/desktop/test_wifi_ssh.py` (5/5 passed with `cc -std=c11 -Wall -Wextra -Werror`).

### 3.2 On-Camera API, Mount Safety, Memory & Gamma Integrity (`src/camera_api/`, `src/looks/looktool/`, `src/desktopapp/`)
- **`command.c` mount-RO safety**: Calls `fixed_close()` **before** `restore_mounts()` in `cleanup:` so `/cp/cpapp-b.bin` has no open descriptor when remounting `/cp` read-only (prevents `EBUSY` leaving `/cp` RW across battery pull).
- **`command.c` `space_for()` divide-by-zero & overflow guard**: Falls back from `f_frsize == 0` to `f_bsize` (rejecting 0) and uses 64-bit block calculation.
- **`look_undo.h` & `look_icons.h` memory/bounds hygiene**: Made `undo_close()` and `icons_close()` idempotent (no `close(-1)`, no dangling pointers), tracked `undo_created` explicitly instead of checking a closed `undo_fd`, and checked `I_MAX_APPEND`/`I_MAX_FILE` *including* alignment padding before writing into `v->after`.
- **Full 14-curve Gamma validation (`photoformat.py`, `fixedbank.py`, `full_look.h`, `fixed_look.h`)**: Every slot's 14 Gamma curves (2 domains × 7 columns) are validated for axis coverage through 65535, 18-bit range, monotonicity, positive endpoint, and `0x220` endpoint metadata on both desktop firmware build and on-camera API write.
- **`usb_command.c` & `usbapi.py` (Issue #81)**: Clamped `RLIMIT_NOFILE` close loop at `65536` (prevents hanging the detached monitor child if `nofile` is huge/`RLIM_INFINITY`); guarded `cl(fd)` when `fd < 0`; improved `usbapi._collect()` error reporting with exit status and `stderr` while strictly preserving `/tmp/jiritsu/a7c2.api.*` on failure.
- **Tests (Pass 1)**: `dev/desktop/test_wifi_ssh.py` (5/5 passed with `cc -std=c11 -Wall -Wextra -Werror`), `dev/desktop/test_camera_api_stability.py` (11/11), `dev/desktop/test_native_gamma.py` (5/5), `dev/desktop/test_native_icon_resources.py` (2/2).

### 3.3 Pass 2 Deep Hardening — AArch64 Native Workers, Atomic Audio, API Guards & Sound Interop
- **Linux AArch64 `O_DIRECTORY`/`O_NOFOLLOW` open-flag fixes (`src/looks/native/names.c`, `src/vertical/native/portrait_frames.c`)**:
  - On Linux AArch64, `O_DIRECTORY=0x4000`, `O_NOFOLLOW=0x8000`, `O_DIRECT=0x10000`, `O_LARGEFILE=0x20000` (different from x86_64!).
  - `names.c:sync_dir()` was opening `/usr/share/app` with `0x10000` (`O_DIRECT` instead of `O_DIRECTORY`), and regular file opens in `names.c` and `portrait_frames.c` passed `0x20000`/`0x200c1`/`0x20002` (`O_LARGEFILE` instead of `O_NOFOLLOW`). Switched to explicit AArch64 flags `0x8c000` (`O_CLOEXEC|O_NOFOLLOW|O_DIRECTORY`), `0x88000` (`O_CLOEXEC|O_NOFOLLOW`), `0x880c1`, and `0x88002` (matching `resource_files.c` and `sound_files.c`).
  - Also hardened `names.c:mount_state()` with an `EINTR`/short-read loop and added regular-file / `st.size` / `a->size+12` bounds checks in `names.c:recreate_original()`.
- **Unpopulated inventory check & premature `/usr` RW remount fix (`src/looks/native/resource_files.c`)**:
  - When `req.mode != 0`, `out.files[]` and `out.stages[]` are not populated (zero-initialized), while `current()` populates local `struct Info value`. Modes 1 and 4 checked `!out.files[req.index].status` / `!out.stages[req.index].status` instead of `!value.status`, causing `unlinkat` to fail with `-ENOENT` when a target/stage was already absent. Fixed to check `!value.status`, reject non-deletable indices (`!deletable[req.index]`) *before* `remount(0)`, and skip `/usr` RW remount entirely when mode 1/4 already matches absent inventory.
- **Bounded `scratch` readback & `EINTR` retry (`src/shutter_sound/native/sound_files.c`)**:
  - Guarded `check()` (`read`, syscall 63) and added `read_scratch_at()` (`pread`, syscall 67) for `old_csv()`, `check_temporary()`, and `replace_atomic()` to check `size <= sizeof(scratch)` (`-75`), retry `-4` (`EINTR`), handle short reads, and check `close_file(&fd)` before `rename()`.
- **Atomic audio readback order & `a7c2-api` transaction guards (`src/camera_api/look_undo.h`, `command.c`, `look_readback.h`, `wifi_ssh.c`)**:
  - `look_undo.h:undo_replace_file()` now verifies byte-for-byte readback of the staged temporary file **before** calling `rename(temporary, p)` and `undo_sync_audio()` (tracking `renamed` so corrupt bytes can never replace `custom.txt` / `custom-shutter*.bin`).
  - `command.c`: added explicit `ptr == 65535 || base + ptr*4 + 4 > s.st_size` bounds check in `name_file()` (returning `name-layout`); checked `sizeof(csv) - at < 10` before writing `"/* END */\n"` in `publish_audio_config()`; added `/usr` preflight space/inode check for `sound both reset`; cleared `undo_rolled_back = 0` when `restore_mounts()` fails in `cleanup:` so the API never falsely reports `"rollback_complete":true` while holding the lock and leaving a partition RW.
  - `look_readback.h:rb_undo()` raised its diagnostic size limit from `200000` to `524288` to cover fixed-bank + icon/name undo journals budgeted by `command.c`.
  - `wifi_ssh.c`: drains queued netlink messages in a bounded non-blocking loop (`k < 64`) on socket activity to prevent `ENOBUFS` overflow and redundant `getifaddrs()` bursts during Wi-Fi link transitions.
- **Custom sound reset CSV interoperability (`src/shutter_sound/targeted_sound.py`, `src/desktopapp/sshupdates.py`)**:
  - `a7c2-api sound both reset` writes `encode({})` to `custom.txt`, which `targeted_sound.decode()` previously rejected with `Unrecognized custom sound configuration`. Updated `decode()`, `install_connected()`, and `sshupdates.compile_sound()` to accept exact `encode({})` (still rejecting garbage/trailing bytes and missing configs).
- **Tests (Pass 2)**: `dev/desktop/test_camera_api_stability.py` expanded to **18/18 passed** (including executing compiled `look_undo.h`, `look_readback.h`, both `API_FIXED_BANK=1` and `API_FIXED_BANK=0` builds of `command.c`, and cross-compiling all **10 freestanding AArch64 worker configs** via `clang --target=aarch64-none-elf -ffreestanding -Wall -Wextra -Werror`). Full runnable offline suite: **125 passed, 0 new failures**.

### 3.4 Pass 3 Deep Hardening — Firmware Image Parsers/Writers, Cross-Namespace USB Safety, Launcher/Trust Workers & UX/DCP Fixes
- **Firmware image reader & writer safety (`ext2.py`, `fat.py`, `squashfs.py`, `imageedit.py`, `firmwarespace.py`, `updaterimage.py`)**:
  - `src/desktopapp/vendor/fwtool/archive/ext2.py`: Skips unused/deleted directory entries (`entry.inode == 0`, produced by `debugfs rm` on the first entry of a directory block — previously indexed `inodeTables[-1]`!), rejects corrupt `entry.size` (`0`, misaligned, or exceeding directory size), validates superblock/inode/block-pointer bounds, detects directory cycles, and raises on truncated block reads.
  - `src/desktopapp/vendor/fwtool/archive/fat.py`: Recognizes the full FAT12/FAT16 EOC range (`>= 0xff8` / `>= 0xfff8`, not just `0xfff`/`0xffff`), rejects bad clusters (`0xff7`/`0xfff7`), detects cyclic cluster/directory chains, bounds `fatSize % 3 != 0` reads and full-cluster directories without trailing NUL, and validates BPB fields.
  - `src/desktopapp/vendor/fwtool/archive/squashfs.py` & `src/desktopapp/updaterimage.py`: Reject zero-length/truncated SquashFS metadata blocks (preventing infinite loops), verify fragment slice lengths, detect directory cycles, and bound FAT12 geometry/table indexing in `checksum_sectors()`.
  - `src/desktopapp/imageedit.py:fat_cp()`: Resolves and validates the **entire** FAT12 cluster chain (bounds, cycles, bad cluster `0xff7`, total length) **before writing a single byte**, leaving the image 100% untouched on error.
  - `src/desktopapp/firmwarespace.py:inspect()`: Guards ext2 `shift <= 16`/`blocks > 0` and FAT12 BPB divisors/sector counts/table lengths against corrupt images.
- **Cross-namespace `/tmp/jiritsu/` safety (`src/looks/looktool/devicesession.py`, `src/desktopapp/usbapi.py`)**:
  - `devicesession.clear_stale_probe()` now treats `a7c2.api.*` files as active foreign worker state so a probe file beside an unresolved USB API session is never cleared.
  - `usbapi.Connection.execute_api()` checks all non-API project temporary namespaces (`TEMP_NAMES`, `checkpointjob.TEMPS`, preview/shutter temps) before collecting or staging a new `libJit.so` invocation, refusing to proceed if another worker left unresolved state.
- **Freestanding AArch64 worker hardening (`dev/ssh/temporary.c`, `src/camera_api/trust_partition.c`)**:
  - `dev/ssh/temporary.c`: Moves `pipes[1]` out of FDs `0..2` via `fcntl(F_DUPFD_CLOEXEC=1030, 3)` before stdio redirection, guards `dup3` against `oldfd == newfd` and checks errors, retries `EINTR` on `ppoll`, `read`, and `wait4` (preventing zombies inside `/usr/bin/app`), and checks `closefd()` errors on file/marker writes.
  - `src/camera_api/trust_partition.c`: Retries `-4` (`EINTR`) up to 3 times while reading `/proc/self/mountinfo` in `unmounted()`.
- **Upstream Issues #80 (tone curve) & #83 (install-wizard scroll)**:
  - `src/looks/looktool/dcpexport.py`: `_tone()` keeps existing unsmoothed knot trials first, then falls back to gentle monotone corner smoothing (matching `DcpLook`'s exact natural cubic spline tolerance and float32 roundtrip checks) so high-contrast/crushed-black/monochrome `.cube` LUTs convert cleanly instead of failing with spline overshoot.
  - `src/desktopapp/window.py`, `lookeditor.py`, `installguide.py`: Added `QLayout.SetMinimumSize` on `looks`, `custom_box`, and `LookEditor`, and invalidated/updated `StepStack`, `InstallGuide`, and scroll `pageBody` geometry in `InstallGuide.refresh()` so adding 4–6 custom looks updates the scroll region properly on macOS/Windows without breaking short-step height (`< 350px`).
- **Tests (Pass 3)**: `dev/desktop/test_camera_api_stability.py` expanded to **29/29 passed** (including all **12 freestanding AArch64 worker configs** via `clang --target=aarch64-none-elf -ffreestanding -Werror` plus `ext2`/`fat`/`squashfs`/`fat_cp`/`firmwarespace`/`usbapi`/`dcpexport` tests), and `src/looks/tests/test_stale_probe.py` expanded to cover `a7c2.api.*`.

### 3.5 Pass 4 Deep Hardening — On-Camera Durability, Signal/FD Hygiene, Daemon Fallback & SSH/API Resilience
- **On-camera `a7c2-api` durability, signal & descriptor hygiene (`src/camera_api/command.c`, `look_undo.h`, `look_icons.h`, `fixed_look.h`)**:
  - `command.c:protect_transaction()` now ignores `SIGINT` in addition to `SIGHUP`/`SIGTERM`/`SIGPIPE` so an interactive Ctrl-C/SSH break cannot terminate an in-flight `/cp` or `/usr` write mid-transaction.
  - `command.c:boot_id()` rejects empty, short (`< 8`), or whitespace-containing `/proc/sys/kernel/random/boot_id` reads before writing `/setting/a7c2-api.task`.
  - `command.c:save_state()` opens `.task.new` with `O_WRONLY|O_CREAT|O_TRUNC|O_NOFOLLOW|O_CLOEXEC`, unlinks `.task.new` on write/rename failure, and calls `sync_setting_dir()` unconditionally (not just under `API_FIXED_BANK`).
  - `look_undo.h:undo_begin()` sets `FD_CLOEXEC` and calls `sync_setting_dir()` after `fsync(undo_fd)` so the undo journal entry is crash-durable before any camera file changes; `undo_record()` uses `F_DUPFD_CLOEXEC`; `undo_replace_file()` closes & checks `close(fd)` *before* `rename()` and preserves per-stage error codes; `undo_abort()` retries `ftruncate()` on `EINTR`.
  - Checked `close(fd)` return values on all writing paths (`name_file`, `install_look`, `sound_shutdown_fix`, `sound_switch`, `install_audio`, `reset_audio`, `fixed_install`, `fixed_publish`, `icons_publish`) and added `O_NOFOLLOW|O_CLOEXEC` uniformly; deferred pre-write lock release (`pre_write`) into `cleanup:` so the lock is never released if `restore_mounts()` fails to return `/setting` read-only.
- **Resident daemon & USB adaptor (`src/camera_api/wifi_ssh.c`, `usb_command.c`)**:
  - `wifi_ssh.c`: `wifi_address()` guards `!a->ifa_name` and skips `IFF_LOOPBACK`; opens lock atomically with `O_NOFOLLOW|O_CLOEXEC`; `stop_service()` falls back from process-group `-pid` to direct `pid` on `ESRCH` / `SIGKILL` escalation; main loop clears `child` on `ECHILD`.
  - `usb_command.c`: opens `a7c2.api.{stdin,stdout,stderr,result}` with AArch64 `O_NOFOLLOW` (`0x8000`), fsyncs & checks `close()` on `a7c2.api.stdin` before fork, and uses an explicit 32-bit `int wstatus` for `wait4`.
- **Client resilience (`src/desktopapp/cameraoperations.py`, `sshupdates.py`, `paths.py`)**:
  - `cameraoperations.py`: Multi-slot look batches where slot 1 commits (`pending_reload`) and a later slot rolls back now record `phase='NEEDS_REVIEW'` + `partial_commits=N` instead of misleadingly recording `ROLLED_BACK`.
  - `sshupdates.py`: `_password_command()` drains Paramiko `stdout`/`stderr` concurrently with chunked stdin writes and a 120s wall-clock deadline (eliminating stdout/stderr channel deadlocks); `execute_api()` rejects exit codes outside `(0, 1)`; `apply()` best-effort remounts any RW-remounted partitions back to RO in reverse order on error (preserving lock & `NEEDS_REVIEW`, never replaying).
  - `paths.py:write_json()`: Unlinks the temporary `.new` file if JSON serialization, `fsync`, or `replace` fails.
- **Tests (Pass 4)**: `dev/desktop/test_camera_api_stability.py` expanded to **33/33 passed**, `dev/desktop/test_wifi_ssh.py` expanded to **6/6 passed** (including detached-session `setsid()` kill fallback), and full offline regression suite **150 passed, 0 failed**.

### 3.6 Pass 5 Deep Hardening — Audio Codec, macOS Icons & Auth Race, Backup/Recovery ZIPs, FDAT/FilePart & Storage Cleanup
- **Shutter audio conversion & codec bounds (`src/shutter_sound/media.py`, `src/shutter_sound/native_codec.py`)**:
  - `media.py`: Aligned `_encode_selected()` capacity limit to `MAX_NATIVE_BYTES = 51136` (matching `targeted_sound.py`, `cameraoperations.py`, and `command.c`'s 64-byte mechanical closing silence reserve); fixed ultra-short clip edge fade to `(len(samples) - 1) // 2` so 2-sample clips are not silenced to zero; capped `adjust_volume()` gain to `[-30.0, +60.0]` dB with finiteness checks to prevent `OverflowError`.
  - `native_codec.py`: Validated `source_rate > 0` before `resample_poly` and guarded against empty/zero-peak resampled output (clean `ValueError` instead of `ZeroDivisionError`).
- **Menu icon font fallback & corrupt-font safety (`src/looks/looktool/iconfile.py`)**:
  - Added macOS Latin/CJK (`Helvetica.ttc`, `Hiragino Sans GB.ttc`, `STHeiti Medium.ttc`, `PingFang.ttc`, `Songti.ttc`) and Linux CJK (`NotoSansCJK-Regular.ttc`) fallback fonts after `Arial Narrow.ttf` — fixes live macOS failure on Chinese icon labels (`'胶片'`) and prevents `from_text('ST')` crashes if `Arial Narrow.ttf` is missing. Wrapped `ImageFont.truetype()` in `try/except OSError` and guarded empty glyph bboxes/masks.
- **macOS Terminal authorization race & `lstat` ownership (`src/desktopapp/platforms/macos_authorization.py`)**:
  - `wait_for_worker()`: Tolerates transient `(OSError, json.JSONDecodeError)` reads and performs an immediate `_read_status()` re-read when `not alive(pid)` or `exit_file.exists()`, eliminating a race where a worker finishing cleanly right between status read and `alive(pid)` check caused `execute()` to overwrite `SUCCEEDED` with a false `MacWorkerEnded` failure.
  - `return_ownership()`: Switched to `os.lstat()` + `stat.S_ISLNK()` with `FileNotFoundError` handling to eliminate symlink-following TOCTOU and vanished-temp-file crashes.
- **Voice backup, recovery discovery & ZIP decompression bounds (`src/desktopapp/screenreader.py`, `backup.py`, `recovery.py`)**:
  - `screenreader.from_backup()` & `recovery.describe()`: Bounded `manifest.json` reads, rejected duplicate ZIP member names, and tracked actual decompressed bytes while streaming voice entries (rejecting spoofed ZIP headers exceeding or falling short of `entry.file_size`).
  - `backup.voice_archive()`: Rejects pre-existing destinations cleanly and unlinks unique `.pending.zip` temps on any exception so failed backups never leave orphans that block retries.
  - `recovery.discover()`: Tolerates a corrupt/unreadable `recovery-index.private.json` with a warning instead of aborting checkpoint discovery across `roots`.
- **Firmware FDAT/FilePart bounds, lock/store cleanup & imagebank validation (`src/desktopapp/vendor/fwtool/sony/fdat.py`, `io/__init__.py`, `src/looks/looktool/devicelock.py`, `backupstore.py`, `src/vertical/verticaltool/imagebank.py`)**:
  - `fdat.py`: Enforced `len(data) == self._decryptBlockSize` before `decryptBlock()` and `size <= self._encryptBlockSize` in `unpackBlock()`; checked `AesCbcCrypter.decrypt()` minimum/block-aligned stream size before seeking (raising `BlockCryptException` cleanly instead of negative-seek or AES `ValueError` bypassing `decryptFdat()`).
  - `fwtool/io/__init__.py` (`FilePart`): Rejected negative `offset`/`size` (except `-1`), clamped `offset > file_end` to `size = 0`, and guarded `read()` when `remaining <= 0` so corrupt headers cannot trigger Python's negative-count read-to-EOF behavior.
  - `devicelock.py`: Wrapped `DeviceLock.__exit__()` unlock in `try/finally` so `self.stream.close()` always runs.
  - `backupstore.py`: Unlinked temporary `.new` files on error in both `write_json()` and `Store._put()`.
  - `imagebank.py`: Added full bounds validation in `inspect()` (raising `ValueError` instead of raw `struct.error`), guarded empty `records` in `add()`, and validated window lengths and bounds in `apply()`.
- **Tests (Pass 5)**: `dev/desktop/test_camera_api_stability.py` expanded to **39/39 passed**, `dev/desktop/test_macadmin.py` **23/23 passed**, `dev/desktop/test_wifi_ssh.py` **6/6 passed**, and full offline regression suite **160 passed, 0 failed**.

---

## 4. High-Priority Next Steps for the Next AI / Maintainer

> **Important environment note**: This MacBook Air currently has `/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12` (with `pytest 8.3.4`) and Apple `cc`/`clang`, but does **NOT** have `keystone`, `unicorn`, `capstone`, `pyusb`, `PySide6`, `pycryptodomex`, `zig`, `aarch64-linux-gnu-gcc`, or `qemu-aarch64` installed. Therefore, **DO NOT modify ARM32/AArch64 assembly or cross-compiled binaries until a full toolchain environment is available**, and never claim physical acceptance from offline tests.

### 4.1 CP Firmware Assembly Audit Targets (Potential Camera Freeze / Data Abort)
These were identified by static audit of `src/looks/looktool/fixedbankcode.py` and require a `keystone` + `unicorn` + real 2.01 CP fixture environment to assemble, test, and version cleanly:
1. **`fixedbankcode.py` `grid_checker` (lines 71–80) — unchecked `[r8, #12]` pointer dereference**:
   - Line 77 loads `ldr.w r0, [r8, #12]` and immediately writes `strb.w r1, [r0, #0x54]` when the grid pointer changes and `fp <= 2`.
   - In `sixbuild.py`, the `helper` path for `[sl, #1] == 1` or `[sb+4][6] == 1` reaches `grid_checker` **without** verifying `[r8, #12] != 0`.
   - Adding `cmp r0, #0; beq current` (4 bytes) eliminates any possibility of a CP NULL-pointer Data Abort if `[r8, #12]` is ever NULL during mode transitions.
   - **Compatibility constraint**: `grid_checker` sits *after* `matrix`, so adding 4 bytes does NOT change `READER_ENTRY` or `VENEER_ENTRY`, **but** `fixedbankcode.inspect()` compares exact generated code bytes at `SOURCE_CODE_START`, so `inspect()` MUST accept both the previous and hardened `grid_checker` code revisions so existing 3.11 cameras remain recognizable!
2. **`fixedbankcode.py` `profile_changed` (lines 106–129) — verify `fp` non-null invariant**:
   - Line 110 executes `ldr r0, [fp]`. Confirm in Unicorn / C2 disassembly that `fp` is strictly non-null on all paths reaching `0x23FFD4`, or add `cmp fp, #0; beq finish` under the same dual-revision `inspect()` support.
3. **`fixedbankcode.py` `wrapper` (`matrix`/`primary_chroma`/`secondary_chroma`) — verify return register & overflow wrapping**:
   - Confirm whether Sony's native `0x751092`, `0x7512E8`, `0x751640` return `void` (so clobbering `r0` in the post-call loop is safe) and whether 16-bit signed wrap (`ldrh + ldrsh -> strh`) can ever saturate/wrap unexpectedly when combining extreme user Contrast/Saturation adjustments with custom deltas.
4. **Cross-check `fixedregion.py` cold-boot under NOR/XIP vs RAM boot & Cortex-A9 I-cache coherency**:
   - Confirm in 4-core QEMU Cortex-A9 whether `0x02700000–0x02B00000` survives full WBI suspend/resume cycles (normal switch OFF → switch ON without battery pull), or if any CP sleep/wake path loses the `A7_FIXED` MMU entries or RAM contents! **This is a prime suspect if camera lockups occur specifically after standby/wake rather than fresh cold boot.**
   - Also check `fixedregion.py:107-113`: `copier` copies executable code to `CODE_START` (`0x02700000`) and executes `dsb sy; isb sy` without D-cache clean / I-cache invalidate (`DCCMVAC`/`ICIALLU`). Verify from C2 CP disassembly at `0x1083A0` whether L1 I-cache/D-cache are strictly off at that boot point (on both cold boot and NOR/XIP boot).

### 4.2 Prebuilt-Binary & Toolchain-Dependent Fixes (Require `zig` + `unicorn` + Linux/WSL)
1. **`src/vertical/native/aliases.c` (lines 31 & 39) + prebuilt `src/vertical/assets/aliases*.so` + `dev/vertical/test_aliases.py` (lines 48 & 53)**:
   - **Confirmed AArch64 flag bug** (same bug fixed in `names.c` & `portrait_frames.c` in Pass 2): `rs_sync()` calls `op("/usr/share/app", 0x10000)` (`O_DIRECT` on AArch64 instead of `O_DIRECTORY=0x4000` / `0x8c000`) and `rs_source()` calls `op(src[i], 0x20000)` (`O_LARGEFILE` instead of `O_NOFOLLOW=0x8000` / `0x88000`).
   - **Deliberately left untouched** because `src/vertical/assets/aliases.so` and `aliases_recovery.so` are checked-in prebuilt AArch64 binaries (and `dev/vertical/test_aliases.py:48,53` currently asserts the old x86 values against those `.so` files). Once `zig` + `unicorn` are available, fix `aliases.c`, rebuild `aliases.so` and `aliases_recovery.so`, and update `dev/vertical/test_aliases.py` assertions together so source and binaries stay in sync.
2. **`src/fl23/native/installer.c:69` (`mount_state()`) + prebuilt `src/{fl23,camera_runtime}/assets/installer.so`**:
   - Uses a single `read()` (syscall 63) on `/proc/mounts` without an `EINTR`/EOF loop (on Linux `seq_file`, a read can stop at 4096 bytes before `/usr` appears). Tracked here so `installer.c` and both prebuilt `installer.so` assets can be updated and verified together once `zig` + `unicorn` are available.
2. Run `dev/ssh/test_wifi_events_linux.py` under `unshare --net` with AArch64 `wifi-ssh` + real Dropbear to verify:
   - zero idle CPU ticks with the new `poll()` + self-pipe loop and bounded netlink drain,
   - rapid Wi-Fi IP toggles without `ETXTBSY`,
   - `SIGTERM` teardown while an SSH child ignores `SIGTERM`.
3. Run `dev/ssh/test_camera_command_linux.py`, `dev/ssh/test_resource_transport_linux.py`, `dev/desktop/test_resource_files_native.py`, `dev/desktop/test_names_native.py`, `dev/desktop/test_names_forward_native.py`, `dev/desktop/test_names_purge_native.py`, `dev/shutter_sound/tests/test_overwrite_native.py`, and `dev/vertical/test_portrait_native.py` with `zig` + `unicorn` + `qemu-aarch64`.
4. Build a signed test firmware (`firmwarelocal.build` with official 2.01 `BODYDATA.DAT` — note: keep `BODYDATA.DAT` outside git!) and run `dev/firmware/verify_native.py --body-loader`.

### 4.3 Secondary Upstream Issues Worth Tracking Separately
- **#80 (macOS packaging part)**: Provision `r5fit/data/inputs.npz`, `r5fit/data/context.npz`, and `src/looks/assets/cube-dcp-base.dcp` in macOS CI / build machine (not checked into Git) + add a CI parity check against Windows (`dcpexport._tone()` monochrome/high-contrast fallback is already fixed in Pass 3).
- **#63**: Investigate fast-shutter (< 1/8s) electronic shutter sound fallback in CP sound routing.
- **#83 (UI smoke confirmation)**: Verify the Pass 3 `SetMinimumSize` + scroll `pageBody` geometry refresh fix in a live PySide6 / macOS run (`dev/desktop/install_guide_smoke.py` + adding 4–6 custom looks).
- **Pre-existing upstream test mismatches**:
  - `dev/desktop/test_firmware_boot.py:83` (`test_ssh_only_adds_async_dispatch_after_vendor_boot`) fails because `sshboot.patch_startup` also invokes `startup.patch_log_hook` (while `test_log_startup.py` passes).
  - `dev/desktop/test_ssh_updates.py:79` (`test_version_restore_requires_exact_native_version_file_and_is_explicit`) hardcodes `b'\x01\x03'` (`3.01`) while `desktopapp.VERSION` is `3.11` (`b'\x11\x03'`).

---

## 5. How to Run Offline Tests Locally

On this machine (without `pyusb`/`keystone`/`unicorn`/`PySide6`):

```sh
cd a7c2-tools
PYTHONPATH=src:src/looks:src/looks/tests:src/shutter_sound:src/vertical:dev/desktop \
  /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 -m pytest --noconftest \
  dev/desktop/test_camera_api_stability.py \
  dev/desktop/test_wifi_ssh.py \
  dev/desktop/test_native_gamma.py \
  dev/desktop/test_native_icon_resources.py \
  dev/desktop/test_firmware_archive.py \
  dev/desktop/test_recovery.py \
  dev/desktop/test_camera_command.py \
  dev/desktop/test_log_startup.py \
  src/looks/tests/test_photobasis.py \
  src/looks/tests/test_photoformat.py \
  src/looks/tests/test_six.py -v
```

In a full dev environment (with `desktop-requirements.txt`, `keystone-engine`, `unicorn`, `capstone`, `pycryptodomex`, `pyusb`, `PySide6`):

```sh
pytest -q
```

---

## 6. Hard Safety & Privacy Rules (From `AGENTS.md`)

- **Never** commit `BODYDATA.DAT`, firmware dumps, body backups, calibration data, private keys, or private logs to Git.
- **Never** replay a camera write whose outcome is unknown; stop and preserve evidence.
- **Never** claim physical camera stability from offline/emulation/C-harness tests alone. Physical cold-boot, standby/wake, EVF/LCD, photo/video, and playback acceptance must be recorded separately.
- Keep `docs/en/` and `docs/zh-CN/` (`development.md` & `changelog.md`) in sync.
