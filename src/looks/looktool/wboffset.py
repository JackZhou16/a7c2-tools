"""Optional C2 2.01 white-balance fine-adjust offset, optionally third-party only.

CP 0x24d5c0 packs the shooting-sequence white balance for every mode. Between
0x24d9d8 and 0x24da32 it reads the override flag (0x165a720+0x25c), sums the
selected mode's integer fine adjust (+0x938 light balance, +0x939 colour
compensation), the WB shift (+0x93e/+0x93f) and one further term
(+0x255/+0x256), and leaves the bytes stored at packet +0x25/+0x26. 0x2511a2
turns them into milli-steps (step*1000 + decimal) for engine parameter 0x2026,
the only writer of that parameter, and passes the integer steps as
0x2014/0xb022.

The 90-byte rewrite turns Sony's IT-block sequence into two explicit branches
with the same results: normal (override zero) and override. The normal branch
adds one constant per axis. With ``third_party`` set it first reads the lens
classification byte 0x1b1ad1d that 0xa98fe8 computes from the LIF LensModelID
(1 for the third-party E-mount range 0xC000..0xFFFE without *FFF, 0 for Sony
lenses; getter 0xa9902a) and adds the constants only when it is 1. The
override path ignores fine adjust, and so this offset as well.

Registers live at 0x24da32 are those the native skip path (0x24d9c6 ->
0x24da32) also defines: r0, r3, r4, r6, r9 and r10. r0 is zero from 0x24d9a0
and no instruction up to the window writes it. Nothing after 0x24da32 reads the
flags before ``cmp.w lr,#0xff``. The only branch into the window targets its
first byte.

Units are native fine-adjust steps in the camera's display convention: ``ab``
positive is A (amber), negative B (blue); ``gm`` positive is G, negative M. AP
0x183b740 labels positive AB as ``A%d`` and positive GM as ``G%d``; the AP
encoder 0x352a83c sends light balance = AB and colour compensation = -GM.
"""

import struct

BASE = 0x108000
WINDOW_VA = 0x24D9D8
WINDOW = WINDOW_VA - BASE
RESUME_VA = 0x24DA32
LIMIT = 15
NATIVE_LIMIT = 7
LENS_FLAG_VA = 0x1B1AD1D

ORIGINAL = bytes.fromhex(
    'dbf85c42'    # ldr.w r4,[r11,#0x25c]
    'bbf83aa9'    # ldrh.w r10,[r11,#0x93a]
    '002c'        # cmp r4,#0
    '18bf8246'    # it ne; movne r10,r0
    'bbf83c99'    # ldrh.w r9,[r11,#0x93c]
    '18bf8146'    # it ne; movne r9,r0
    '9bf83e39'    # ldrb.w r3,[r11,#0x93e]
    '9bf83869'    # ldrb.w r6,[r11,#0x938]
    '9bf855e2'    # ldrb.w lr,[r11,#0x255]
    '002c'        # cmp r4,#0
    '9bf85652'    # ldrb.w r5,[r11,#0x256]
    '9bf85812'    # ldrb.w r1,[r11,#0x258]
    '06eb030c'    # add.w r12,r6,r3
    '4ff00006'    # mov.w r6,#0
    '9bf85732'    # ldrb.w r3,[r11,#0x257]
    '08bf'        # it eq
    '0ceb0e06'    # addeq.w r6,r12,lr
    '9bf83fc9'    # ldrb.w r12,[r11,#0x93f]
    '9bf83929'    # ldrb.w r2,[r11,#0x939]
    '002c'        # cmp r4,#0
    '6244'        # add r2,r12
    '08bf5019'    # it eq; addeq r0,r2,r5
    '08bf2346'    # it eq; moveq r3,r4
    '08bf2146'    # it eq; moveq r1,r4
    '0446'        # mov r4,r0
    '0846')       # mov r0,r1

# Pins every register, flag and zero-value assumption the rewrite relies on:
# 0x24d9a0 zeroes r0; the skip path at 0x24d9c4 branches to 0x24da32; the bne
# enters at the window start; 0x24da32 stores the results. 0xa98fe8..0xa99036
# is Sony's producer and getter of the lens classification byte.
CONTEXT = (
    (0x24D9A0 - BASE, bytes.fromhex(
        '00209bf8421988f82310dbf83429002a18bf014688f82310dbf8f81c88f8'
        '241098f81a10012907d100234ff000094ff0000a002400262ce0')),
    (0x24DA32 - BASE, bytes.fromhex('414688f8256088f82640')),
    (0xA98FE8 - BASE, bytes.fromhex(
        '4af61d510022c0f2b1110a7041f20032c0f22112d27d012a10d08ab9820b'
        '6ff31f3040f6ff7c002360454ff0000018bf0120022a88bf0123184000e0'
        '0120087070474af61d50c0f2b11000787047')),
)

_NOP = b'\x00\xbf'


def _h(*halfwords):
    return struct.pack('<%dH' % len(halfwords), *halfwords)


def _load(kind, rt, rn, imm):
    """LDR.W / LDRB.W / LDRH.W Rt,[Rn,#imm12] (T3)."""
    opcode = dict(word=0xF8D0, byte=0xF890, half=0xF8B0)[kind]
    return _h(opcode | rn, rt << 12 | imm)


def _add(rdn, rm):
    """ADD Rdn,Rm (T2, no flags)."""
    return _h(0x4400 | (rdn >> 3) << 7 | rm << 3 | rdn & 7)


def _mov(rd, rm):
    """MOV Rd,Rm (T1, no flags)."""
    return _h(0x4600 | (rd >> 3) << 7 | rm << 3 | rd & 7)


def _imm16(opcode, rd, value):
    """MOVW / MOVT Rd,#imm16 (T3)."""
    return _h(opcode | (value >> 11 & 1) << 10 | value >> 12,
              (value >> 8 & 7) << 12 | rd << 8 | value & 0xFF)


def _cb(nonzero, rn, at, target):
    """CBZ / CBNZ Rn,target (forward only)."""
    offset = target - (at + 4)
    if not 0 <= offset <= 126 or offset & 1:
        raise ValueError('White-balance offset branch out of range')
    imm = offset >> 1
    return _h((0xB900 if nonzero else 0xB100) | (imm >> 5) << 9 | (imm & 31) << 3 | rn)


def _branch(at, target):
    """B target (T2)."""
    offset = target - (at + 4)
    if not -2048 <= offset <= 2046 or offset & 1:
        raise ValueError('White-balance offset branch out of range')
    return _h(0xE000 | (offset >> 1) & 0x7FF)


def _adds(rdn, value):
    """ADDS/SUBS Rdn,#imm8 (T2); the flags are dead at this point."""
    return _h((0x3000 if value >= 0 else 0x3800) | rdn << 8 | abs(value))


def _program(light_balance, colour_compensation, third_party):
    code = bytearray()

    def emit(raw):
        code.extend(raw)

    emit(_load('word', 4, 11, 0x25C))                   # ldr.w r4,[r11,#0x25c]
    override_at = len(code)
    emit(b'\0\0')                                       # cbnz r4,override
    emit(_load('half', 10, 11, 0x93A))                  # ldrh.w r10,[r11,#0x93a]
    emit(_load('half', 9, 11, 0x93C))                   # ldrh.w r9,[r11,#0x93c]
    emit(_load('byte', 6, 11, 0x938))                   # ldrb.w r6,[r11,#0x938]
    emit(_load('byte', 3, 11, 0x93E))                   # ldrb.w r3,[r11,#0x93e]
    emit(_add(6, 3))                                    # add r6,r3
    emit(_load('byte', 3, 11, 0x255))                   # ldrb.w r3,[r11,#0x255]
    emit(_add(6, 3))                                    # add r6,r3
    emit(_load('byte', 4, 11, 0x939))                   # ldrb.w r4,[r11,#0x939]
    emit(_load('byte', 3, 11, 0x93F))                   # ldrb.w r3,[r11,#0x93f]
    emit(_add(4, 3))                                    # add r4,r3
    emit(_load('byte', 3, 11, 0x256))                   # ldrb.w r3,[r11,#0x256]
    emit(_add(4, 3))                                    # add r4,r3
    lens_at = len(code)
    if third_party:
        emit(_imm16(0xF240, 3, LENS_FLAG_VA & 0xFFFF))  # movw r3,#0xad1d
        emit(_imm16(0xF2C0, 3, LENS_FLAG_VA >> 16))     # movt r3,#0x1b1
        emit(_h(0x781B))                                # ldrb r3,[r3]
        emit(b'\0\0')                                   # cbz r3,done
    else:
        emit(_NOP * 6)
    emit(_adds(6, light_balance))                       # adds/subs r6,#lb
    emit(_adds(4, colour_compensation))                 # adds/subs r4,#cc
    done = len(code)
    if third_party:
        at = lens_at + 10
        code[at:at + 2] = _cb(False, 3, WINDOW_VA + at, WINDOW_VA + done)
    emit(_h(0x2300))                                    # movs r3,#0
    emit(_branch(WINDOW_VA + len(code), RESUME_VA))     # b 0x24da32
    override_tail = b''.join((
        _h(0x2600),                                     # movs r6,#0
        _mov(10, 0),                                    # mov r10,r0 (zero)
        _mov(9, 0),                                     # mov r9,r0 (zero)
        _load('byte', 3, 11, 0x257),                    # ldrb.w r3,[r11,#0x257]
        _load('byte', 0, 11, 0x258),                    # ldrb.w r0,[r11,#0x258]
        _h(0x2400),                                     # movs r4,#0, falls into 0x24da32
    ))
    override = len(ORIGINAL) - len(override_tail)
    if override < len(code):
        raise ValueError('White-balance offset program exceeds its window')
    code.extend(_NOP * ((override - len(code)) // 2))  # unreachable padding
    code[override_at:override_at + 2] = _cb(True, 4, WINDOW_VA + override_at, WINDOW_VA + override)
    code.extend(override_tail)
    return bytes(code)


def normalize(value):
    """Return {'ab': int, 'gm': int, 'third_party': bool} or None for no offset."""
    if value in (None, False):
        return None
    if not isinstance(value, dict) or set(value) - {'ab', 'gm', 'third_party'}:
        raise ValueError('白平衡全局偏移只接受 ab / gm / third_party 三项')
    result = {}
    for key in ('ab', 'gm'):
        raw = value.get(key, 0)
        if isinstance(raw, bool) or not isinstance(raw, int):
            raise ValueError('白平衡全局偏移必须是整数级')
        if abs(raw) > LIMIT:
            raise ValueError(f'白平衡全局偏移超出 ±{LIMIT} 级')
        result[key] = raw
    third_party = value.get('third_party', True)
    if not isinstance(third_party, bool):
        raise ValueError('third_party 必须是 true 或 false')
    result['third_party'] = third_party
    return result if result['ab'] or result['gm'] else None


def _check_context(cp):
    for at, expected in CONTEXT:
        if cp[at:at + len(expected)] != expected:
            raise ValueError('A7C II 2.01 white-balance packer differs at ' + hex(at + BASE))


def active(cp):
    """Return the installed offset as {'ab','gm','third_party'}, or None."""
    _check_context(cp)
    current = bytes(cp[WINDOW:WINDOW + len(ORIGINAL)])
    if current == ORIGINAL:
        return None
    for third_party in (True, False):
        probe = _program(0, 0, third_party)
        at = probe.index(_adds(6, 0) + _adds(4, 0))
        values = struct.unpack_from('<2H', current, at)
        signs = [{0x30: 1, 0x38: -1}.get(word >> 11 << 3) for word in values]
        if None in signs:
            continue
        lb, cc = (sign * (word & 0xFF) for sign, word in zip(signs, values))
        if abs(lb) <= LIMIT and abs(cc) <= LIMIT and (lb or cc) and \
                current == _program(lb, cc, third_party):
            return {'ab': lb, 'gm': -cc, 'third_party': third_party}
    raise ValueError('White-balance offset instructions conflict at ' + hex(WINDOW_VA))


def plan(cp, value):
    """Install, change or remove the offset; file size and other bytes stay."""
    value = normalize(value)
    active(cp)
    code = ORIGINAL if value is None else _program(value['ab'], -value['gm'], value['third_party'])
    if len(code) != len(ORIGINAL):
        raise ValueError('White-balance offset program changed size')
    result = bytearray(cp)
    result[WINDOW:WINDOW + len(ORIGINAL)] = code
    return bytes(result)
