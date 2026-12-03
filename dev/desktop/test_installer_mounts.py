"""Exercise the bundled installer on synthetic mount-table reads."""
from hashlib import sha256
import json
import struct

import pytest

from desktopapp.paths import ROOT

unicorn = pytest.importorskip('unicorn')
elftools = pytest.importorskip('elftools.elf.elffile')
from unicorn import arm64_const as regs


ASSETS = ROOT / 'src/fl23/assets'
MOUNT = b'/dev/nflasha15 /usr ext2 ro,nosuid,nodev,noatime 0 0\n'
OTHER = b'none /misc tmpfs ro,nosuid 0 0\n'
BASE = 0x10000000
STACK = 0x20000000
RETURN = 0x30000000
REQUEST = '/tmp/jiritsu/a7c2.install.request'
RESULT = '/tmp/jiritsu/a7c2.install.result'


def test_bundled_installers_match_their_manifests():
    other = ROOT / 'src/camera_runtime/assets'
    installer = (ASSETS / 'installer.so').read_bytes()
    assert installer == (other / 'installer.so').read_bytes()
    for folder in (ASSETS, other):
        manifest = json.loads((folder / 'manifest.json').read_text())
        assert manifest['files']['installer.so'] == sha256(installer).hexdigest()


def run_preflight(mounts, read_limit, interruptions):
    cpu = unicorn.Uc(unicorn.UC_ARCH_ARM64, unicorn.UC_MODE_ARM)
    cpu.mem_map(BASE, 0x100000)
    cpu.mem_map(STACK, 0x10000)
    cpu.mem_map(RETURN, 0x1000)
    with (ASSETS / 'installer.so').open('rb') as stream:
        elf = elftools.ELFFile(stream)
        for segment in elf.iter_segments():
            if segment['p_type'] == 'PT_LOAD' and segment['p_filesz']:
                cpu.mem_write(BASE + segment['p_vaddr'], segment.data())
        for relocation in elf.get_section_by_name('.rela.dyn').iter_relocations():
            assert relocation['r_info_type'] == 1027
            cpu.mem_write(BASE + relocation['r_offset'], struct.pack('<Q', BASE + relocation['r_addend']))
        init = next(tag.entry.d_val for tag in elf.get_section_by_name('.dynamic').iter_tags()
                    if tag.entry.d_tag == 'DT_INIT')
    cpu.reg_write(regs.UC_ARM64_REG_SP, STACK + 0x10000)
    cpu.reg_write(regs.UC_ARM64_REG_X30, RETURN)
    cpu.reg_write(regs.UC_ARM64_REG_CPACR_EL1, 0x300000)
    handles = {}
    report = bytearray()
    inspected = []

    def call(uc, _number, _data):
        op = uc.reg_read(regs.UC_ARM64_REG_X8)
        args = [uc.reg_read(reg) for reg in (regs.UC_ARM64_REG_X0, regs.UC_ARM64_REG_X1,
                                          regs.UC_ARM64_REG_X2, regs.UC_ARM64_REG_X3)]
        result = 0
        if op == 56:
            raw = bytes(uc.mem_read(args[1], 128))
            path = raw.split(b'\0', 1)[0].decode()
            if path == '/usr/lib/appFw.so':
                inspected.append(path)
                result = -2
            else:
                assert path in {REQUEST, RESULT, '/proc/mounts'}
                result = 10 + len(handles)
                handles[result] = [path, 0, interruptions]
        elif op == 67:
            assert handles[args[0]][0] == REQUEST
            uc.mem_write(args[1], struct.pack('<8sII', b'A7INS001', 0, 0))
            result = 16
        elif op == 63:
            handle = handles[args[0]]
            assert handle[0] == '/proc/mounts'
            if handle[2]:
                handle[2] -= 1
                result = -4
            else:
                offset = handle[1]
                block = mounts[offset:offset + min(args[2], read_limit)]
                if block:
                    uc.mem_write(args[1], block)
                result = len(block)
                handle[1] += result
        elif op == 64:
            assert handles[args[0]][0] == RESULT
            report.extend(uc.mem_read(args[1], args[2]))
            result = args[2]
        elif op == 57:
            del handles[args[0]]
        else:
            assert op in {35, 82, 172, 175}, op
        uc.reg_write(regs.UC_ARM64_REG_X0, result & ((1 << 64) - 1))

    cpu.hook_add(unicorn.UC_HOOK_INTR, call)
    cpu.emu_start(BASE + init, RETURN, count=500_000)
    assert cpu.reg_read(regs.UC_ARM64_REG_PC) == RETURN
    assert len(report) == 240 and report[:8] == b'A7IRP001' and not handles
    status = struct.unpack_from('<q', report, 24)[0]
    readonly = struct.unpack_from('<q', report, 48)[0]
    return status, readonly, len(inspected)


@pytest.mark.parametrize(('mounts', 'chunk', 'interruptions', 'expected'), [
    (MOUNT, 8192, 0, (-2, 0, 1)),
    (OTHER * 150 + MOUNT, 4096, 0, (-2, 0, 1)),
    (MOUNT, 13, 0, (-2, 0, 1)),
    (MOUNT, 8192, 1, (-2, 0, 1)),
    (MOUNT, 8192, 4, (-4, -4, 0)),
    (MOUNT + OTHER * 150 + MOUNT, 4096, 0, (-22, -22, 0)),
    (MOUNT.rstrip(b'\n'), 8192, 0, (-75, -75, 0)),
    (MOUNT + OTHER * 300, 4096, 0, (-75, -75, 0)),
    (MOUNT.replace(b' ro,', b' rw,'), 8192, 0, (-30, -30, 0)),
], ids=['normal', 'late-usr', 'split-record', 'interrupted', 'repeated-eintr',
        'later-duplicate', 'truncated-row', 'oversize', 'wrong-mode'])
def test_installer_checks_complete_mount_table(mounts, chunk, interruptions, expected):
    assert run_preflight(mounts, chunk, interruptions) == expected
