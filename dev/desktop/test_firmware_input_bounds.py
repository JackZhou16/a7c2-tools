import io
import os
import zlib

import pytest

from desktopapp import firmwarelocal, official


def sample_fdat():
    fdat, _, _, _ = firmwarelocal.tools()
    stream = io.BytesIO()
    fdat.writeFdat(fdat.FdatFile(
        firmwarelocal.MODEL, 0x20, '2.01', False,
        io.BytesIO(b'firmware'), io.BytesIO(b'filesystem'),
    ), stream)
    return stream.getvalue()


def test_valid_fdat_keeps_both_sections_readable():
    fdat, _, _, _ = firmwarelocal.tools()
    contents = fdat.readFdat(io.BytesIO(sample_fdat()))
    assert contents.firmware.read() == b'firmware'
    assert contents.fs.read() == b'filesystem'


@pytest.mark.parametrize('whence, offset', [
    (os.SEEK_SET, 11), (os.SEEK_CUR, 11), (os.SEEK_END, 1),
])
def test_section_seek_past_end_reads_eof(whence, offset):
    fdat, _, _, _ = firmwarelocal.tools()
    section = fdat.readFdat(io.BytesIO(sample_fdat())).fs
    section.seek(offset, whence)
    assert section.read(1) == b''
    section.seek(-4, os.SEEK_END)
    assert section.read() == b'stem'


def test_section_seek_before_start_stays_in_section():
    fdat, _, _, _ = firmwarelocal.tools()
    section = fdat.readFdat(io.BytesIO(sample_fdat())).firmware
    section.seek(-1, os.SEEK_CUR)
    assert section.read() == b'firmware'


@pytest.mark.parametrize('consumer', ['build', 'restore'])
def test_truncated_fdat_rejected_at_input(tmp_path, consumer):
    source = tmp_path / 'source.fdat'
    source.write_bytes(sample_fdat()[:-1])
    with pytest.raises(ValueError, match='FDAT'):
        if consumer == 'build':
            firmwarelocal.decode(source, tmp_path / 'decoded.bin')
        else:
            with official.firmware(source):
                pytest.fail('Incomplete recovery source accepted')


def test_short_fdat_header_has_clear_error():
    fdat, _, _, _ = firmwarelocal.tools()
    with pytest.raises(ValueError, match='FDAT'):
        fdat.readFdat(io.BytesIO(fdat.fdatHeaderMagic))


def test_out_of_bounds_second_filesystem_is_rejected():
    fdat, _, _, _ = firmwarelocal.tools()
    data = sample_fdat()
    header = fdat.FdatHeader.unpack(data)
    entry = fdat.FdatFileSystemHeader
    table = bytearray(header.fileSystemHeaders)
    table[entry.size:2 * entry.size] = entry.pack(modeType=b'P', offset=len(data), size=1)
    header = header._replace(fileSystemHeaders=bytes(table))
    checksum = zlib.crc32(fdat.FdatHeader.pack(**header._asdict())[12:])
    data = (fdat.FdatHeader.pack(**header._replace(checksum=checksum)._asdict())
            + data[fdat.FdatHeader.size:])
    with pytest.raises(ValueError, match='FDAT section'):
        fdat.readFdat(io.BytesIO(data))
