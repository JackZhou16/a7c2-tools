"""Verify startup dialog dispatch and the original 2.01 recovery regions offline."""
import hashlib
import os
from pathlib import Path
import struct

import pytest

from desktopapp.firmwarefeatures import options
from desktopapp.official import layout
from looktool import bootvideo


def test_feature_is_optional_and_recovery_covers_each_edit():
    assert options({})['hide_video_system_prompt'] is False
    assert options({'hide_video_system_prompt': True})['hide_video_system_prompt'] is True
    rows = {row['offset']: row for row in layout()['programs']['appFw.so']['regions']}
    for offset, original, _ in bootvideo.WINDOWS:
        assert rows[offset]['bytes'] == len(original)
        assert rows[offset]['sha256'] == hashlib.sha256(original).hexdigest()


@pytest.fixture(scope='module')
def original_ap():
    root = os.environ.get('A7C2_FIRMWARE_ROOT')
    if not root:
        pytest.skip('Set A7C2_FIRMWARE_ROOT to private official inputs')
    return (Path(root) / 'a7c2-2.01/components/appFw.so').read_bytes()


def test_original_patch_is_reversible_and_rejects_mixed_or_foreign_bytes(original_ap):
    target = bootvideo.patch(original_ap)
    assert not bootvideo.active(original_ap) and bootvideo.active(target)
    assert bootvideo.patch(target) is target
    assert bootvideo.patch(target, False) == original_ap
    previous = 0
    for offset, original, replacement in bootvideo.WINDOWS:
        assert target[previous:offset] == original_ap[previous:offset]
        assert original_ap[offset:offset + len(original)] == original
        assert target[offset:offset + len(replacement)] == replacement
        previous = offset + len(replacement)
    assert target[previous:] == original_ap[previous:]

    offset, original, replacement = bootvideo.WINDOWS[0]
    mixed = bytearray(original_ap)
    mixed[offset:offset + len(original)] = replacement
    with pytest.raises(ValueError, match='Incomplete'):
        bootvideo.patch(mixed)
    mixed[offset] ^= 1
    with pytest.raises(ValueError, match='conflicts'):
        bootvideo.patch(mixed)
    mixed[offset:offset + len(original)] = original
    mixed[bootvideo.CONTEXT[0][0]] ^= 1
    with pytest.raises(ValueError, match='context differs'):
        bootvideo.patch(mixed)


@pytest.mark.parametrize('late', [False, True], ids=['early', 'late'])
def test_original_startup_selectors_keep_fallbacks_and_skip_only_video_dialogs(original_ap, late):
    uc = pytest.importorskip('unicorn')
    from unicorn import arm64_const as regs

    begin, resume, diagnostic = ((0x2061cf8, 0x2061dd0, 0x2061d48) if late else
                                  (0x206179c, 0x206189c, 0x20617f0))
    frame = 0x70000000
    variable = frame + 0x300
    leave = 0x7f000000
    calls = (0x2e06cc0, 0x1660700, 0x2e068cc)
    terminal = {resume, diagnostic, 0x2061568, 0x2061a74}

    def run(program, format_value, default, available, *, enabled=1, screen=3, alternate=0):
        cpu = uc.Uc(uc.UC_ARCH_ARM64, uc.UC_MODE_ARM)
        code = 0x2061000
        cpu.mem_map(code, 0x1000)
        cpu.mem_write(code, program[code:code + 0x1000])
        cpu.mem_map(frame, 0x1000)
        for offset, value in ((0x98, screen), (0xa4, 0), (0xa8, enabled),
                              (0xac, format_value), (0xb8, default), (0x300, available)):
            cpu.mem_write(frame + offset, struct.pack('<I', value))
        for page in {address & ~0xfff for address in calls}:
            cpu.mem_map(page, 0x1000)
        for register, value in ((regs.UC_ARM64_REG_X29, frame), (regs.UC_ARM64_REG_SP, frame + 0xe00),
                                (regs.UC_ARM64_REG_X20, frame + 0xd0), (regs.UC_ARM64_REG_X23, alternate),
                                (regs.UC_ARM64_REG_X28, 1), (regs.UC_ARM64_REG_X25, 0x36c)):
            cpu.reg_write(register, value)
        visited = []
        seen = []

        def step(cpu, address, _size, _data):
            if address in calls:
                seen.append(address)
                if address == 0x1660700:
                    cpu.reg_write(regs.UC_ARM64_REG_X0, variable)
                cpu.reg_write(regs.UC_ARM64_REG_PC, cpu.reg_read(regs.UC_ARM64_REG_X30))
            if address in terminal:
                visited.append(address)
                cpu.emu_stop()

        cpu.hook_add(uc.UC_HOOK_CODE, step)
        cpu.emu_start(begin, leave, count=64)
        assert len(visited) == 1
        return (visited[0], cpu.reg_read(regs.UC_ARM64_REG_X2),
                cpu.reg_read(regs.UC_ARM64_REG_X20), tuple(seen))

    patched = bootvideo.patch(original_ap)
    for format_value, dialog in ((0, 0x36b), (1, 0x373)):
        for alternate in (0, 1):
            stock = run(original_ap, format_value, 1 - format_value, 1, alternate=alternate)
            assert stock[:2] == (0x2061a74 if late and alternate else 0x2061568, dialog)
            skipped = run(patched, format_value, 1 - format_value, 1, alternate=alternate)
            assert skipped[0] == resume and skipped[2] == frame + 0xd0
            assert stock[3] == skipped[3] == calls
        ordinary = run(original_ap, format_value, format_value, 1)
        assert ordinary[0] == resume and run(patched, format_value, format_value, 1) == ordinary
        fallback = run(original_ap, format_value, 1 - format_value, 0, alternate=1)
        assert fallback[:2] == ((0x2061a74, 0x4b7) if late else (0x2061568, 0x36c))
        assert run(patched, format_value, 1 - format_value, 0, alternate=1) == fallback
    invalid = run(original_ap, 2, 0, 1)
    assert invalid[0] == diagnostic and run(patched, 2, 0, 1) == invalid
    assert run(patched, 0, 1, 1, enabled=0)[0] == resume
    if late:
        assert run(patched, 0, 1, 1, screen=2)[0] == resume
