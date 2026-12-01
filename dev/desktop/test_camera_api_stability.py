"""Regression tests for on-camera API stability, mount teardown, fixedbank curves and USB API errors."""
import os
import shutil
import struct
import subprocess

import pytest

from desktopapp import usbapi
from desktopapp.paths import ROOT
from looktool import fixedbank, photoformat
from test_photoformat import curve


def valid_fixed_image():
    rec = bytearray(fixedbank.FIXED_RECORD + 4)
    c = curve()
    for col in range(14):
        rec[912 + col * 576:912 + (col + 1) * 576] = c
    entries = [(bytes(fixedbank.GRID_BYTES), bytes(rec), 0) for _ in range(6)]
    return fixedbank.build(bytes(1400), bytes(fixedbank.BASIS_BYTES), entries, 0x3f)


def test_fixedbank_parse_accepts_valid_curves_and_rejects_corrupt_curve():
    image = valid_fixed_image()
    parsed = fixedbank.parse(image)
    assert parsed['count'] == 6

    # Zero out the endpoint of slot 2's 3rd Gamma curve -> must be rejected.
    corrupted = bytearray(image)
    at = fixedbank.SLOTS_OFFSET + 1 * fixedbank.SLOT_STRIDE + fixedbank.RECORD_OFFSET + 912 + 2 * 576
    struct.pack_into('<I', corrupted, at + 512, 0)
    struct.pack_into('<I', corrupted, at + 0x220, 0)
    with pytest.raises(ValueError, match='monotone|positive endpoint'):
        fixedbank.parse(bytes(corrupted))

    # Non-monotone curve ordinate -> must be rejected.
    non_mono = bytearray(image)
    y5, y6 = struct.unpack_from('<2I', non_mono, at + 20)
    struct.pack_into('<2I', non_mono, at + 20, y6 + 1, y5)
    with pytest.raises(ValueError, match='monotone'):
        fixedbank.parse(bytes(non_mono))


def test_validate_gamma_record_checks_endpoint_and_bounds():
    c = bytearray(curve())
    assert len(photoformat.validate_gamma_record(bytes(c))) == 129
    bad_meta = bytearray(c)
    struct.pack_into('<I', bad_meta, 0x220, 1)
    with pytest.raises(ValueError, match='endpoint metadata'):
        photoformat.validate_gamma_record(bytes(bad_meta))
    out_of_range = bytearray(c)
    struct.pack_into('<I', out_of_range, 512, 0x40000)
    struct.pack_into('<I', out_of_range, 0x220, 0x40000)
    with pytest.raises(ValueError, match='0\\.\\.0x3ffff'):
        photoformat.validate_gamma_record(bytes(out_of_range))


class _FakeLink:
    def __init__(self, files):
        self.files = dict(files)
        self.deleted = []

    def read(self, path, missing=False):
        name = path.rsplit('/', 1)[-1]
        if name in self.files:
            return self.files[name]
        if missing:
            return None
        raise FileNotFoundError(path)

    def select(self, path):
        self._selected = path

    def jiritsu(self, code, data):
        if code == 18:
            name = self._selected.rsplit('/', 1)[-1]
            self.deleted.append(name)
            self.files.pop(name, None)


def _connection(tmp_path, files):
    conn = usbapi.Connection(tmp_path)
    conn.camera = type('Camera', (), {'link': _FakeLink(files)})()
    return conn


@pytest.mark.parametrize('code,files,pattern', [
    (-19, {}, 'code=-19'),
    (127 << 8, {'a7c2.api.stdout': b''}, 'exit=127'),
    (256, {'a7c2.api.stdout': b'', 'a7c2.api.stderr': b'exec error'}, 'exec error'),
    (0, {'a7c2.api.stdout': b'not-json', 'a7c2.api.stderr': b'truncated'}, 'truncated'),
])
def test_usbapi_collect_reports_diagnostics_and_preserves_state_on_failure(tmp_path, code, files, pattern):
    conn = _connection(tmp_path, files)
    with pytest.raises(RuntimeError, match=pattern):
        conn._collect(struct.pack('<q', code))
    # Never delete camera state when an invocation outcome is incomplete/failed.
    assert conn.camera.link.deleted == []


def test_usbapi_collect_cleans_up_on_valid_response(tmp_path):
    conn = _connection(tmp_path, {
        'a7c2.api.result': struct.pack('<q', 0),
        'a7c2.api.stdout': b'{"state":"idle"}',
    })
    assert conn._collect(struct.pack('<q', 0)) == {'state': 'idle'}
    assert 'a7c2.api.result' in conn.camera.link.deleted
    assert 'a7c2.api.stdout' in conn.camera.link.deleted


@pytest.fixture(scope='module')
def native_stability_harness(tmp_path_factory):
    cc = shutil.which('cc')
    if os.name != 'posix' or not cc:
        pytest.skip('A POSIX host C compiler is required')
    work = tmp_path_factory.mktemp('api-stability')
    source = work / 'stability.c'
    source.write_text(r'''
#define _GNU_SOURCE
#define API_FULL_NATIVE 1
#define API_FIXED_BANK 1
#define API_MENU_ICONS 2
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>

static const char *root = "", *error = "ok";
static const unsigned cp_file_size = 0x1140b80U;
static const unsigned name_count = 0;
static const char *name_files[] = {""};
#define FIXED_SOURCE 0x1103000U
#define FIXED_BYTES (0x2000U + 6U * 0x3100U)
#define FIXED_ROOT (0x01209B40U - 0x108000U)
#define FIXED_BASE 0x02A80000U
#define FIXED_CAPACITY 0x80000U
static const unsigned char fixed_native_basis[1792] = {0};

static int bad(const char *why) { error = why; return -1; }
static uint32_t get32(const unsigned char *p) { uint32_t v; memcpy(&v, p, 4); return v; }
static int get16(const unsigned char *p) { int16_t v; memcpy(&v, p, 2); return v; }
static void put32(unsigned char *p, uint32_t v) { memcpy(p, &v, 4); }
static void path(char *out, size_t size, const char *suffix) { snprintf(out, size, "%s%s", root, suffix); }
static int transfer(int fd, void *data, size_t size, off_t at, int writing) {
    ssize_t n = writing ? pwrite(fd, data, size, at) : pread(fd, data, size, at);
    return n == (ssize_t)size ? 0 : bad("transfer");
}
static int replace_bytes(int fd, off_t at, const void *data, size_t size) {
    return transfer(fd, (void *)data, size, at, 1);
}

#include "look_undo.h"
#include "full_look.h"
#include "fixed_look.h"
#include "look_icons.h"

static int check_space_unit(unsigned long frsize, unsigned long bsize, unsigned long bavail, unsigned bytes, unsigned blocks) {
    uint64_t unit = frsize ? (uint64_t)frsize : (uint64_t)bsize;
    if (!unit) return bad("mount-info");
    uint64_t needed = (uint64_t)blocks + ((uint64_t)bytes + unit - 1) / unit;
    return bavail < needed ? bad("no-space") : 0;
}

int main(int argc, char **argv) {
    if (argc < 2) return 2;
    if (!strcmp(argv[1], "space-zero-frsize")) {
        if (check_space_unit(0, 4096, 10, 4096, 1) != 0) return 3;
        if (check_space_unit(0, 0, 10, 4096, 1) != -1 || strcmp(error, "mount-info")) return 4;
        if (check_space_unit(4096, 4096, 1, 8192, 1) != -1 || strcmp(error, "no-space")) return 5;
        return 0;
    }
    if (!strcmp(argv[1], "idempotent-close")) {
        icon_banks[0].before = malloc(16);
        icon_banks[0].after = malloc(16);
        icons_close();
        icons_close();
        undo_rows[0] = (struct undo_row){-1, -1, 0, 0, malloc(8), 0};
        undo_count = 1;
        undo_close();
        undo_close();
        fixed_before = malloc(16);
        fixed_close();
        fixed_close();
        return 0;
    }
    if (!strcmp(argv[1], "fixed-validate-curve")) {
        if (argc != 3) return 2;
        int fd = open(argv[2], O_RDONLY);
        if (fd < 0) return 3;
        unsigned char *img = malloc(FIXED_BYTES);
        if (!img || fread(img, 1, FIXED_BYTES, stdin) != FIXED_BYTES) return 4;
        int r = fixed_validate(fd, img);
        free(img);
        close(fd);
        if (r) { fputs(error, stderr); return 1; }
        return 0;
    }
    return 2;
}
''', encoding='ascii')
    binary = work / 'stability'
    done = subprocess.run([cc, '-std=c11', '-Wall', '-Wextra', '-Wno-unused-function', '-Werror',
                           '-I', str(ROOT / 'src/camera_api'), str(source), '-o', str(binary)],
                          capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return binary


def test_space_zero_frsize_fallback_and_idempotent_close(native_stability_harness):
    for mode in ('space-zero-frsize', 'idempotent-close'):
        done = subprocess.run([str(native_stability_harness), mode], capture_output=True, timeout=5)
        assert done.returncode == 0, done.stderr


def test_fixed_validate_rejects_corrupted_curve_in_c(native_stability_harness, tmp_path):
    cp_file = tmp_path / 'cpapp-b.bin'
    cp_file.write_bytes(bytes(0x1140b80))
    image = valid_fixed_image()
    ok = subprocess.run([str(native_stability_harness), 'fixed-validate-curve', str(cp_file)],
                        input=image, capture_output=True, timeout=5)
    assert ok.returncode == 0, ok.stderr

    corrupted = bytearray(image)
    at = fixedbank.SLOTS_OFFSET + fixedbank.RECORD_OFFSET + 912
    struct.pack_into('<I', corrupted, at + 512, 0)
    struct.pack_into('<I', corrupted, at + 0x220, 0)
    bad = subprocess.run([str(native_stability_harness), 'fixed-validate-curve', str(cp_file)],
                         input=bytes(corrupted), capture_output=True, timeout=5)
    assert bad.returncode == 1
    assert bad.stderr == b'full-native-endpoint'


def test_command_closes_fixed_source_before_remount_and_usb_clamps_nofile():
    command_src = (ROOT / 'src/camera_api/command.c').read_text(encoding='utf-8')
    cleanup = command_src[command_src.index('cleanup:'):command_src.index('answer:')]
    assert cleanup.index('fixed_close();') < cleanup.index('restore_mounts()')

    usb_src = (ROOT / 'src/camera_api/usb_command.c').read_text(encoding='utf-8')
    assert 'if(limit[0]>65536)limit[0]=65536;' in usb_src


def test_command_c_compiles_with_all_features_enabled(tmp_path):
    cc = shutil.which('cc')
    if os.name != 'posix' or not cc:
        pytest.skip('A POSIX host C compiler is required')
    cfg = tmp_path / 'test_cfg.h'
    cfg.write_text(r'''
#ifdef __APPLE__
#define st_mtim st_mtimespec
#ifndef MS_REMOUNT
#define MS_REMOUNT 32
#endif
#ifndef MS_RDONLY
#define MS_RDONLY 1
#endif
#ifndef MS_NOSUID
#define MS_NOSUID 2
#endif
#ifndef MS_NODEV
#define MS_NODEV 4
#endif
#ifndef MS_NOEXEC
#define MS_NOEXEC 8
#endif
#ifndef MS_SYNCHRONOUS
#define MS_SYNCHRONOUS 16
#endif
#ifndef MS_MANDLOCK
#define MS_MANDLOCK 64
#endif
#ifndef MS_NOATIME
#define MS_NOATIME 1024
#endif
#ifndef MS_NODIRATIME
#define MS_NODIRATIME 2048
#endif
#ifndef MS_RELATIME
#define MS_RELATIME (1UL << 21)
#endif
#ifndef ST_NODEV
#define ST_NODEV 4
#endif
#ifndef ST_NOEXEC
#define ST_NOEXEC 8
#endif
#ifndef ST_SYNCHRONOUS
#define ST_SYNCHRONOUS 16
#endif
#ifndef ST_MANDLOCK
#define ST_MANDLOCK 64
#endif
#ifndef ST_NOATIME
#define ST_NOATIME 1024
#endif
#ifndef ST_NODIRATIME
#define ST_NODIRATIME 2048
#endif
#ifndef ST_RELATIME
#define ST_RELATIME (1UL << 21)
#endif
#define mount(s, t, fs, f, d) ((void)(s), (void)(t), (void)(fs), (void)(f), (void)(d), 0)
#endif
#define API_FULL_NATIVE 1
#define API_FIXED_BANK 1
#define API_MENU_ICONS 2
static const unsigned slot_mask = 63, photo_available = 1, sound_available = 1, custom_audio_available = 1;
static const unsigned cp_file_size = 0x1140b80U, ap_file_size = 0x6000000U;
static const struct api_guard look_cp_guards[] = {{0, 1, (const unsigned char[]){0}}};
static const struct api_guard look_ap_guards[] = {{0, 1, (const unsigned char[]){0}}};
static const struct api_guard sound_cp_guards[] = {{0, 1, (const unsigned char[]){0}}};
static const struct api_guard sound_ap_guards[] = {{0, 1, (const unsigned char[]){0}}};
static const struct api_guard custom_ap_guards[] = {{0, 1, (const unsigned char[]){0}}};
struct sound_ap_edit {unsigned offset, size; const unsigned char *before, *after, *previous;};
static const struct sound_ap_edit sound_lifecycle_edits[] = {{0, 1, (const unsigned char[]){0}, (const unsigned char[]){0}, 0}};
static const unsigned sound_variant_offset = 0;
static const unsigned char sound_variant_before[] = {0,0,0,0};
static const unsigned char sound_variant_after[] = {0,0,0,0};
static const unsigned char sound_front_before[] = {0,0};
static const unsigned char sound_mechanical_before[] = {0,0};
static const unsigned table_offset = 0, table_magic = 0, table_layout = 0;
static const unsigned photo_mask_offset = 0, photo_params_offset = 0;
static const unsigned label_ids[] = {0x0200ab2d, 0x0200ab2c, 0x0200ab2e, 0x0200ab2f, 0x0200ab30, 0x0200ab31};
static const char *name_files[] = {"string_english_horizontal.uxc"};
static const unsigned name_count = 1;
#define SOUND_GATE_SIZE 20
static const unsigned sound_table_offset = 0, sound_gate_offset = 0, sound_front_offset = 0, sound_mechanical_offset = 0;
static const unsigned char sound_tables[][5] = {{0},{0},{0},{0},{0}};
static const unsigned char sound_gates[][SOUND_GATE_SIZE] = {{0},{0},{0},{0},{0}};
static const unsigned sound_flags[] = {0, 1, 2, 3, 4};
static const unsigned sound_states = 5;
static const unsigned char sound_front[] = {0,0};
static const unsigned char sound_mechanical[] = {0,0};
#define FIXED_SOURCE 0x1103000U
#define FIXED_BYTES (0x2000U + 6U * 0x3100U)
#define FIXED_ROOT (0x01209B40U - 0x108000U)
#define FIXED_BASE 0x02A80000U
#define FIXED_CAPACITY 0x80000U
static const unsigned char fixed_native_basis[1792] = {0};
''', encoding='ascii')
    binary = tmp_path / 'a7c2-api-host'
    done = subprocess.run([
        cc, '-std=c11', '-Wall', '-Wextra', '-Wno-unused-const-variable', '-Wno-unused-function',
        '-I', str(tmp_path), '-I', str(ROOT / 'src/camera_api'),
        '-DCAMERA_CONFIG="test_cfg.h"',
        str(ROOT / 'src/camera_api/command.c'), '-o', str(binary)
    ], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr

