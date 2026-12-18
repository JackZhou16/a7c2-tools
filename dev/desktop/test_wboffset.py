"""WB fine-adjust offset: byte ownership, lens gating and packer equivalence; no USB.

The packer instructions the tests execute are exactly the pinned CONTEXT and
ORIGINAL bytes, so a synthetic image holding only those bytes is enough.
"""
import itertools
import os
from pathlib import Path
import struct

import pytest

from looktool import wboffset


def synthetic():
    cp = bytearray(0xA00000)
    for at, raw in wboffset.CONTEXT:
        cp[at:at + len(raw)] = raw
    cp[wboffset.WINDOW:wboffset.WINDOW + len(wboffset.ORIGINAL)] = wboffset.ORIGINAL
    cp[-16:] = bytes(range(16))
    return bytes(cp)


@pytest.mark.parametrize('third_party', [True, False])
def test_install_change_and_restore_touch_only_the_window(third_party):
    stock = synthetic()
    assert wboffset.active(stock) is None
    changed = wboffset.plan(stock, dict(ab=-3, gm=2, third_party=third_party))
    assert wboffset.active(changed) == dict(ab=-3, gm=2, third_party=third_party)
    window = range(wboffset.WINDOW, wboffset.WINDOW + len(wboffset.ORIGINAL))
    assert all(a == b or i in window for i, (a, b) in enumerate(zip(stock, changed)))
    assert len(changed) == len(stock)
    again = wboffset.plan(changed, dict(ab=5, gm=-1, third_party=not third_party))
    assert wboffset.active(again) == dict(ab=5, gm=-1, third_party=not third_party)
    assert wboffset.plan(again, None) == stock
    assert wboffset.plan(changed, dict(ab=0, gm=0)) == stock


def test_third_party_is_the_default():
    assert wboffset.normalize(dict(ab=-2)) == dict(ab=-2, gm=0, third_party=True)
    assert wboffset.normalize(dict(ab=0, gm=0, third_party=False)) is None


@pytest.mark.parametrize('value', [dict(ab=wboffset.LIMIT + 1), dict(gm=-wboffset.LIMIT - 1),
                                   dict(ab=1.5), dict(ab=True), dict(tint=1), [1, 2],
                                   dict(ab=-1, third_party=1), dict(ab=-1, third_party='yes')])
def test_invalid_values_are_refused(value):
    with pytest.raises(ValueError):
        wboffset.normalize(value)


def test_unknown_or_moved_code_is_not_overwritten():
    stock = bytearray(synthetic())
    stock[wboffset.WINDOW + 3] ^= 1
    with pytest.raises(ValueError, match='conflict'):
        wboffset.plan(bytes(stock), dict(ab=-1))
    for at, raw in wboffset.CONTEXT:
        moved = bytearray(synthetic())
        moved[at + len(raw) // 2] ^= 1
        with pytest.raises(ValueError, match='differs'):
            wboffset.active(bytes(moved))


def test_every_value_round_trips():
    stock = synthetic()
    for third_party in (True, False):
        for ab, gm in itertools.product(range(-wboffset.LIMIT, wboffset.LIMIT + 1),
                                        (-wboffset.LIMIT, -1, 0, 1, wboffset.LIMIT)):
            value = wboffset.normalize(dict(ab=ab, gm=gm, third_party=third_party))
            assert wboffset.active(wboffset.plan(stock, value)) == value


def test_offset_equals_raising_fine_adjust_when_the_lens_qualifies():
    """Patched (ab, gm) == original with fine adjust +ab / -gm, only where it applies."""
    unicorn = pytest.importorskip('unicorn')
    from unicorn.arm_const import (UC_ARM_REG_PC, UC_ARM_REG_R8, UC_ARM_REG_R11,
                                   UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R3,
                                   UC_ARM_REG_R5, UC_ARM_REG_R9, UC_ARM_REG_R10,
                                   UC_ARM_REG_R12, UC_ARM_REG_LR, UC_ARM_REG_R2,
                                   UC_ARM_REG_R4, UC_ARM_REG_R6)
    base, settings, packet = wboffset.BASE, 0x30000000, 0x30100000
    flag_page = wboffset.LENS_FLAG_VA & ~0xFFF
    start, stop = 0x24D9A0, 0x24DA3C
    cpu = unicorn.Uc(unicorn.UC_ARCH_ARM, unicorn.UC_MODE_THUMB)
    cpu.mem_map(base, 0x200000)
    cpu.mem_map(settings, 0x200000)
    cpu.mem_map(flag_page, 0x1000)
    stock = synthetic()

    def run(program, fields, override, skip, lens):
        cpu.mem_write(base, program[:0x200000])
        cpu.ctl_remove_cache(start, stop)
        memory = bytearray(0x1000)
        for at, value in fields.items():
            memory[at] = value & 0xFF
        struct.pack_into('<I', memory, 0x25C, override)
        cpu.mem_write(settings, bytes(memory))
        cpu.mem_write(wboffset.LENS_FLAG_VA, bytes([lens]))
        out = bytearray(0x40)
        out[0x1A] = skip
        cpu.mem_write(packet, bytes(out))
        for register in (UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3, UC_ARM_REG_R4,
                         UC_ARM_REG_R5, UC_ARM_REG_R6, UC_ARM_REG_R9, UC_ARM_REG_R10,
                         UC_ARM_REG_R12, UC_ARM_REG_LR):
            cpu.reg_write(register, 0x5A5A5A5A)
        cpu.reg_write(UC_ARM_REG_R8, packet)
        cpu.reg_write(UC_ARM_REG_R11, settings)
        cpu.emu_start(start | 1, stop, count=200)
        assert cpu.reg_read(UC_ARM_REG_PC) == stop
        registers = [cpu.reg_read(r) for r in (UC_ARM_REG_R0, UC_ARM_REG_R3,
                                                 UC_ARM_REG_R9, UC_ARM_REG_R10)]
        low = [cpu.reg_read(r) & 0xFF for r in (UC_ARM_REG_R4, UC_ARM_REG_R6)]
        return bytes(cpu.mem_read(packet, 0x40)), registers, low

    seen = 0
    for ab, gm, third_party in ((-3, 0, True), (0, 2, True), (-15, 15, False), (7, -7, False)):
        patched = wboffset.plan(stock, dict(ab=ab, gm=gm, third_party=third_party))
        for adjust_lb, adjust_cc, shift_lb, shift_cc, extra_lb, extra_cc, override, skip, lens in \
                itertools.product((0, -7, 7), (0, 3), (0, -2), (0, 1), (0, 1), (0, -1),
                                  (0, 1, 0x100), (0, 1), (0, 1)):
            fields = {0x938: adjust_lb, 0x939: adjust_cc, 0x93E: shift_lb, 0x93F: shift_cc,
                      0x255: extra_lb, 0x256: extra_cc, 0x257: 0x11, 0x258: 0x22,
                      0x93A: 0x34, 0x93B: 0x12, 0x93C: 0x78, 0x93D: 0x56, 0x942: 9}
            applies = not override and not skip and (lens or not third_party)
            reference = dict(fields)
            if applies:
                reference[0x938] = adjust_lb + ab
                reference[0x939] = adjust_cc - gm
            result = run(patched, fields, override, skip, lens)
            assert result == run(stock, reference, override, skip, lens)
            if applies:
                lb, cc = struct.unpack_from('bb', result[0], 0x25)
                assert lb == (adjust_lb + shift_lb + extra_lb + ab + 128) % 256 - 128
                assert cc == (adjust_cc + shift_cc + extra_cc - gm + 128) % 256 - 128
                seen += 1
    assert seen


def test_real_firmware_window_matches():
    root = os.environ.get('A7C2_FIRMWARE_ROOT')
    if not root:
        pytest.skip('Set A7C2_FIRMWARE_ROOT to private official inputs')
    cp = (Path(root) / 'a7c2-2.01/components/cpapp-b.bin').read_bytes()
    assert wboffset.active(cp) is None
    for third_party in (True, False):
        changed = wboffset.plan(cp, dict(ab=-2, gm=0, third_party=third_party))
        assert wboffset.active(changed) == dict(ab=-2, gm=0, third_party=third_party)
        assert wboffset.plan(changed, None) == cp


def test_factory_layout_restores_the_window():
    import hashlib
    import json
    layout = json.loads((Path(wboffset.__file__).resolve().parents[1] / 'assets/factory-layout-2.01.json')
                        .read_text(encoding='utf-8'))
    rows = layout['programs']['cpapp-b.bin']['regions']
    row = next(r for r in rows if r['offset'] <= wboffset.WINDOW < r['offset'] + r['bytes'])
    assert row['offset'] + row['bytes'] >= wboffset.WINDOW + len(wboffset.ORIGINAL)
    if row['offset'] == wboffset.WINDOW and row['bytes'] == len(wboffset.ORIGINAL):
        assert row['sha256'] == hashlib.sha256(wboffset.ORIGINAL).hexdigest()


def test_firmware_options_accept_and_refuse_offsets():
    from desktopapp import firmwarefeatures
    assert firmwarefeatures.options({})['wb_offset'] is None
    assert firmwarefeatures.options(dict(wb_offset=dict(ab=-2, gm=0)))['wb_offset'] == \
        dict(ab=-2, gm=0, third_party=True)
    assert firmwarefeatures.options(dict(wb_offset=dict(ab=-2, gm=0, third_party=False)))['wb_offset'] == \
        dict(ab=-2, gm=0, third_party=False)
    assert firmwarefeatures.options(dict(wb_offset=dict(ab=0, gm=0)))['wb_offset'] is None
    with pytest.raises(ValueError):
        firmwarefeatures.options(dict(wb_offset=dict(ab=wboffset.LIMIT + 1)))


def test_no_byte_conflict_with_other_cp_features():
    root = os.environ.get('A7C2_FIRMWARE_ROOT')
    if not root:
        pytest.skip('Set A7C2_FIRMWARE_ROOT to private official inputs')
    from desktopapp.firmwarefeatures import Composition
    from looktool import whitebalance
    cp = (Path(root) / 'a7c2-2.01/components/cpapp-b.bin').read_bytes()
    composition = Composition({'cpapp-b.bin': cp})
    composition.apply('whitebalance', {'cpapp-b.bin': whitebalance.plan(cp, True)})
    current = composition.current['cpapp-b.bin']
    value = dict(ab=-2, gm=1, third_party=True)
    composition.apply('wb-offset', {'cpapp-b.bin': wboffset.plan(current, value)})
    assert wboffset.active(composition.current['cpapp-b.bin']) == value
    assert whitebalance.active(composition.current['cpapp-b.bin'])
