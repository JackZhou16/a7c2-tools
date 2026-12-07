"""Issue #88: macOS AppleDouble `._` files on an SD card must not stop a build."""
import errno
import os
import sys

import pytest

from desktopapp import firmwarelocal


@pytest.fixture
def sd_card(monkeypatch):
    """Emulate macOS on FAT/exFAT: deleting `name` also deletes `._name`."""
    real=os.unlink
    def unlink(path,*,dir_fd=None):
        real(path,dir_fd=dir_fd)
        text=os.fsdecode(path);folder,base=os.path.split(text)
        if not base.startswith('._'):
            try:real(os.path.join(folder,'._'+base),dir_fd=dir_fd)
            except FileNotFoundError:pass
    monkeypatch.setattr(os,'unlink',unlink)
    def cross_device(source,target):raise OSError(errno.EXDEV,'Cross-device link')
    monkeypatch.setattr(os,'rename',cross_device)


def with_companions(folder,*names):
    folder.mkdir(parents=True,exist_ok=True)
    for name in names:
        (folder/name).write_bytes(b'data '+name.encode())
        (folder/('._'+name)).write_bytes(b'\0\5\26\7AppleDouble')


def companions_first(monkeypatch):
    """Make rmtree meet `name` before `._name`, the order that failed in #88."""
    real=os.scandir
    class Listing:
        def __init__(self,entries):self.entries=entries
        def __enter__(self):return self
        def __exit__(self,*exc):return False
        def __iter__(self):return iter(self.entries)
        def close(self):pass
    def scandir(path='.'):
        with real(path) as it:entries=sorted(it,key=lambda entry:entry.name.startswith('._'))
        return Listing(entries)
    monkeypatch.setattr(os,'scandir',scandir)


def test_rebuild_on_sd_card_removes_previous_outputs(tmp_path,sd_card,monkeypatch):
    companions_first(monkeypatch)
    selected=tmp_path/'Untitled'
    with_companions(selected/'baseline','settings-ram.bin','appFw.so')
    with_companions(selected/'edited-images','string_dutch_vertical.uxc')
    (selected/'BODYDATA.DAT').write_bytes(b'previous')
    firmwarelocal.prepare_output(selected)
    assert not (selected/'baseline').exists() and not (selected/'edited-images').exists()
    assert not (selected/'BODYDATA.DAT').exists()


def test_finish_output_moves_records_off_the_card(tmp_path,sd_card,monkeypatch):
    companions_first(monkeypatch)
    out=tmp_path/'Untitled';job=tmp_path/'job'
    with_companions(out/'baseline','settings-ram.bin','cpapp-b.bin')
    with_companions(out/'ssh','host-public.json')
    (out/'firmware-public.pem').write_text('pem')
    (out/'BODYDATA.DAT').write_bytes(b'card firmware')
    (out/'candidate.RESEARCH.DAT').write_bytes(b'intermediate')
    records=firmwarelocal.finish_output(out,dict(signed=True),job)
    assert sorted(p.name for p in (records/'baseline').iterdir())==['cpapp-b.bin','settings-ram.bin']
    assert (records/'baseline/settings-ram.bin').read_bytes()==b'data settings-ram.bin'
    assert (records/'ssh/host-public.json').is_file() and (records/'firmware-public.pem').read_text()=='pem'
    assert sorted(p.name for p in out.iterdir())==['BODYDATA.DAT']
    assert (out/'BODYDATA.DAT').read_bytes()==b'card firmware'


@pytest.mark.skipif(sys.version_info>=(3,13),reason='Python 3.13+ rmtree itself ignores entries that vanish')
def test_other_missing_files_still_fail(tmp_path,monkeypatch):
    folder=tmp_path/'baseline';folder.mkdir();(folder/'appFw.so').write_bytes(b'x')
    real=os.unlink
    def unlink(path,*,dir_fd=None):
        real(path,dir_fd=dir_fd);raise FileNotFoundError(errno.ENOENT,'gone',os.fsdecode(path))
    monkeypatch.setattr(os,'unlink',unlink)
    with pytest.raises(FileNotFoundError):firmwarelocal.remove_tree(folder)


def test_same_device_moves_still_rename(tmp_path):
    source=tmp_path/'a';with_companions(source,'x.bin')
    firmwarelocal.move_output(source,tmp_path/'b')
    assert sorted(p.name for p in (tmp_path/'b').iterdir())==['._x.bin','x.bin'] and not source.exists()
