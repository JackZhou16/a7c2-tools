"""Independent equivalence check for the white-balance offset; offline, no USB.

This complements the Unicorn test in ``test_wboffset.py`` on hosts without
Unicorn. It wraps the user's official 2.01 ``cpapp-b.bin`` (never stored in the
repository) in a minimal ARM ELF, disassembles the original and patched packer
windows with LLVM objdump, and runs both listings in a small interpreter that
supports exactly the instructions found there. An unknown instruction stops the
check instead of being guessed.

For every trial the patched code with offset (ab, gm) must give the same packet
bytes and live registers as the original code whose fine adjust (+0x938/+0x939)
was raised by (ab, -gm), and only where the offset applies: override flag zero,
skip flag not 1 and, in the third-party variant, lens classification byte
0x1b1ad1d equal to 1. Two negative controls must fail, which shows that the
comparison detects a wrong offset and a wrong lens assumption.

Usage:
    python dev/desktop/wboffset_disasm_check.py path/to/cpapp-b.bin [--trials 3000]
"""
import argparse
import json
from pathlib import Path
import random
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src/looks'))
from looktool import wboffset  # noqa: E402

START, STOP = 0x24D9A0, 0x24DA3C
SETTINGS, PACKET = 0x30000000, 0x30100000
FIELDS = (0x938, 0x939, 0x93E, 0x93F, 0x255, 0x256, 0x257, 0x258,
          0x93A, 0x93B, 0x93C, 0x93D, 0x941, 0x942)
LIVE = ('r0', 'r3', 'r9', 'r10')       # full registers live after 0x24da32
LIVE_BYTES = ('r4', 'r6')              # stored with strb
CASES = (
    ('third-party', dict(ab=-3, gm=2, third_party=True)),
    ('third-party-limits', dict(ab=-15, gm=15, third_party=True)),
    ('third-party-gm-only', dict(ab=0, gm=-7, third_party=True)),
    ('all-lenses', dict(ab=5, gm=-1, third_party=False)),
    ('all-lenses-limits', dict(ab=15, gm=-15, third_party=False)),
)


def elf(image, base):
    """Minimal little-endian ARM ELF with one executable section at ``base``."""
    names = b'\0.text\0.shstrtab\0'
    data_at = 0x1000
    names_at = data_at + len(image)
    sections_at = (names_at + len(names) + 3) & ~3
    header = b'\x7fELF' + bytes([1, 1, 1, 0]) + bytes(8)
    header += struct.pack('<HHIIIIIHHHHHH', 2, 40, 1, base, 52, sections_at,
                          0x05000000, 52, 32, 1, 40, 3, 2)
    program = struct.pack('<8I', 1, data_at, base, base, len(image), len(image), 5, 0x1000)
    sections = bytes(40)
    sections += struct.pack('<10I', 1, 1, 6, base, data_at, len(image), 0, 0, 4, 0)
    sections += struct.pack('<10I', 7, 3, 0, 0, names_at, len(names), 0, 0, 1, 0)
    out = bytearray(header + program)
    out += bytes(data_at - len(out)) + image + names
    out += bytes(sections_at - len(out)) + sections
    return bytes(out)


def listing(objdump, path):
    text = subprocess.run([objdump, '--triple=thumbv7-none-eabi', '-d', '--no-show-raw-insn',
                           f'--start-address={START:#x}', f'--stop-address={STOP:#x}', str(path)],
                          capture_output=True, text=True, check=True).stdout
    program, order = {}, []
    for line in text.splitlines():
        match = re.match(r'\s+([0-9a-f]+):\s+(\S+)\s*([^@<]*)', line)
        if match:
            at = int(match.group(1), 16)
            program[at] = (match.group(2), match.group(3).strip())
            order.append(at)
    if not order or order[0] != START:
        raise SystemExit('objdump did not disassemble the packer window; LLVM objdump is required')
    following = {at: order[i + 1] if i + 1 < len(order) else STOP for i, at in enumerate(order)}
    return program, following


CONDITIONS = {'eq': lambda f: f['Z'], 'ne': lambda f: not f['Z']}


def execute(program, following, registers, memory):
    regs, flags, it_block, pc = dict(registers), dict(N=0, Z=0, C=0), [], START
    for _ in range(500):
        if pc == STOP:
            return regs
        op, args = program[pc]
        operands = [x.strip() for x in re.split(r',(?![^\[]*\])', args)] if args else []
        condition = it_block.pop(0) if it_block else None
        name = op.replace('.w', '')
        if condition:
            if not name.endswith(condition):
                raise SystemExit(f'unexpected IT member {op} at {pc:#x}')
            name = name[:-2]
        target = following[pc]

        def value(token):
            return int(token[1:], 0) & 0xFFFFFFFF if token.startswith('#') else regs[token]

        def address(token):
            match = re.match(r'\[(\w+)(?:,\s*#(-?0x[0-9a-f]+|-?\d+))?\]$', token)
            if not match:
                raise SystemExit(f'unsupported address {token} at {pc:#x}')
            return (regs[match.group(1)] + int(match.group(2) or '0', 0)) & 0xFFFFFFFF

        def set_nz(result):
            flags['N'], flags['Z'] = result >> 31 & 1, int(result == 0)

        if condition and not CONDITIONS[condition](flags):
            pass
        elif name in ('it', 'itt', 'ittt', 'itttt'):
            it_block = [operands[0]] * (len(name) - 1)
        elif name == 'nop':
            pass
        elif name in ('mov', 'movs', 'movw'):
            regs[operands[0]] = value(operands[1])
            if name == 'movs':
                set_nz(regs[operands[0]])
        elif name == 'movt':
            regs[operands[0]] = regs[operands[0]] & 0xFFFF | value(operands[1]) << 16
        elif name in ('ldr', 'ldrb', 'ldrh'):
            size = dict(ldr=4, ldrb=1, ldrh=2)[name]
            at = address(operands[1])
            regs[operands[0]] = int.from_bytes(bytes(memory.get(at + i, 0) for i in range(size)), 'little')
        elif name in ('str', 'strb', 'strh'):
            size = dict(str=4, strb=1, strh=2)[name]
            at = address(operands[1])
            for i in range(size):
                memory[at + i] = regs[operands[0]] >> 8 * i & 0xFF
        elif name == 'cmp':
            left, right = regs[operands[0]], value(operands[1])
            set_nz((left - right) & 0xFFFFFFFF)
            flags['C'] = int(left >= right)
        elif name in ('add', 'adds', 'sub', 'subs'):
            left, right = (regs[operands[0]], value(operands[1])) if len(operands) == 2 else \
                (regs[operands[1]], value(operands[2]))
            result = (left + right if name.startswith('add') else left - right) & 0xFFFFFFFF
            regs[operands[0]] = result
            if name.endswith('s'):
                set_nz(result)
        elif name in ('cbz', 'cbnz'):
            if (regs[operands[0]] == 0) == (name == 'cbz'):
                target = int(operands[1].split()[0], 16)
        elif name == 'b':
            target = int(operands[0].split()[0], 16)
        elif name in ('beq', 'bne'):
            if CONDITIONS[name[1:]](flags):
                target = int(operands[0].split()[0], 16)
        else:
            raise SystemExit(f'unsupported instruction {op} {args} at {pc:#x}')
        pc = target
    raise SystemExit('packer window did not reach its exit')


def compare(original, patched, value, trials, seed=1, assume_third_party=None):
    """Return (trials, applied). ``assume_third_party`` overrides the reference model."""
    rng = random.Random(seed)
    third_party = value['third_party'] if assume_third_party is None else assume_third_party
    applied = 0
    for trial in range(trials):
        fields = {k: rng.randrange(256) for k in FIELDS}
        override = rng.choice((0, 0, 0, 1, 0x100, 0xFFFFFFFF))
        skip = rng.choice((0, 0, 0, 1, 2))
        lens = rng.choice((0, 1))
        mode = rng.randrange(256)

        def memory(values):
            result = {SETTINGS + k: v & 0xFF for k, v in values.items()}
            result.update({SETTINGS + 0x25C + i: override >> 8 * i & 0xFF for i in range(4)})
            result[SETTINGS + 0x934] = mode
            result[PACKET + 0x1A] = skip
            result[wboffset.LENS_FLAG_VA] = lens
            return result

        registers = {r: 0x5A5A5A5A for r in ('r0', 'r1', 'r2', 'r3', 'r4', 'r5', 'r6',
                                              'r9', 'r10', 'r12', 'lr')}
        registers.update(r8=PACKET, r11=SETTINGS)
        reference = dict(fields)
        applies = override == 0 and skip != 1 and (lens == 1 or not third_party)
        if applies:
            reference[0x938] = fields[0x938] + value['ab']
            reference[0x939] = fields[0x939] - value['gm']
            applied += 1
        patched_memory, original_memory = memory(fields), memory(reference)
        got = execute(*patched, registers, patched_memory)
        want = execute(*original, registers, original_memory)
        packet = [patched_memory.get(PACKET + i, 0) for i in range(0x40)]
        expected = [original_memory.get(PACKET + i, 0) for i in range(0x40)]
        if packet != expected or any(got[r] != want[r] for r in LIVE) or \
                any(got[r] & 0xFF != want[r] & 0xFF for r in LIVE_BYTES):
            raise AssertionError(dict(trial=trial, fields=fields, override=override, skip=skip, lens=lens))
    return trials, applied


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('cp', type=Path, help='Official ILCE-7CM2 2.01 cpapp-b.bin')
    parser.add_argument('--trials', type=int, default=3000)
    parser.add_argument('--objdump', default=shutil.which('llvm-objdump') or shutil.which('objdump'))
    args = parser.parse_args()
    if not args.objdump:
        raise SystemExit('LLVM objdump not found')
    cp = args.cp.read_bytes()
    if wboffset.active(cp) is not None:
        raise SystemExit('Input already carries a white-balance offset; use the official component')
    results = []
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)

        def load(image, name):
            path = work / name
            path.write_bytes(elf(image, wboffset.BASE))
            return listing(args.objdump, path)

        original = load(cp, 'original.elf')
        for name, value in CASES:
            image = wboffset.plan(cp, value)
            if wboffset.active(image) != value or wboffset.plan(image, None) != cp:
                raise AssertionError(name + ' does not round-trip')
            patched = load(image, name + '.elf')
            trials, applied = compare(original, patched, value, args.trials)
            results.append(dict(case=name, value=value, trials=trials, offset_applied=applied))
        controls = []
        value = CASES[0][1]
        patched = load(wboffset.plan(cp, value), 'control.elf')
        for label, kwargs in (('wrong offset', dict(value=dict(value, ab=0, gm=0))),
                              ('offset assumed with Sony lenses', dict(value=value, assume_third_party=False))):
            try:
                compare(original, patched, trials=args.trials, **kwargs)
            except AssertionError:
                controls.append(dict(control=label, detected=True))
            else:
                raise SystemExit('Negative control was not detected: ' + label)
    print(json.dumps(dict(result='equivalent', cases=results, negative_controls=controls),
                     indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
