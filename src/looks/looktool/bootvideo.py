"""Optional suppression of the A7C II 2.01 PAL/NTSC startup dialogs."""

# The two stock selectors dispatch either format warning after the same
# guard. Keep the guard, the fallback dialogs and the invalid-format paths.
# The PAL branch shares the new continuation with the NTSC branch in each
# selector. Reconstruct x20 from the original frame before continuing: the
# warning path has already overwritten w20 with the guard result.
WINDOWS = (
    (0x2061880, bytes.fromhex('626d8052'), bytes.fromhex('02000014')),
    (0x2061888, bytes.fromhex('626e805237ffff17'), bytes.fromhex('b443039104000014')),
    (0x2061da8, bytes.fromhex('626d8052'), bytes.fromhex('04000014')),
    (0x2061db8, bytes.fromhex('626e8052fcffff17'), bytes.fromhex('b443039105000014')),
)

CONTEXT = (
    (0x2060df8, bytes.fromhex('b4430391d4f31294')),
    (0x20617d0, bytes.fromhex('140040b9e00313aa3d943694b4050034a0af40b9e00400341f040071e0040054')),
    (0x2061884, bytes.fromhex('39ffff17')),
    (0x2061890, bytes.fromhex('fc010034e203192a34ffff17e00315aa6cf6ff97')),
    (0x2061d28, bytes.fromhex('140040b9e00313aae792369474040034a0af40b9600300341f040071a0030054')),
    (0x2061dac, bytes.fromhex('ff060071c1bdff5430ffff17')),
    (0x2061dc0, bytes.fromhex('ff06007141d8ff54e29680522affff17e00315aa1ff5ff97161c005396d6ff35')),
)


def active(ap):
    for offset, expected in CONTEXT:
        if ap[offset:offset + len(expected)] != expected:
            raise ValueError(f'A7C II 2.01 video system startup context differs at {offset:#x}')
    states = set()
    for offset, original, patched in WINDOWS:
        actual = ap[offset:offset + len(original)]
        if actual not in (original, patched):
            raise ValueError(f'Video system startup dialog patch conflicts at {offset:#x}')
        states.add(actual == patched)
    if len(states) != 1:
        raise ValueError('Incomplete video system startup dialog patch')
    return states.pop()


def patch(ap, enabled=True):
    if active(ap) == enabled:
        return ap
    result = bytearray(ap)
    for offset, original, patched in WINDOWS:
        result[offset:offset + len(original)] = patched if enabled else original
    return bytes(result)
