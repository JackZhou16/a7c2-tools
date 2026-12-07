"""Issue #99: pre-flash settings must be able to save vertical display OFF."""
import struct
from types import SimpleNamespace

import pytest

from desktopapp import usbsettings
from looktool import verticalpersist

VERTICAL=verticalpersist.SETTING


def test_unchecked_vertical_saves_the_native_off_value():
    assert usbsettings.targets(dict(vertical=True))[VERTICAL]==b'\0'
    assert usbsettings.targets(dict(vertical=False))[VERTICAL]==b'\1'
    # Callers that do not mention vertical display leave it untouched.
    assert VERTICAL not in usbsettings.targets(dict(voice_cleanup=True))
    with pytest.raises(ValueError):usbsettings.targets({})


def synthetic_ap():
    ap=bytearray(verticalpersist.DESCRIPTOR+64)
    struct.pack_into('<8I',ap,verticalpersist.DESCRIPTOR,3,VERTICAL,0x10000,0,0,0,0x7e4,0)
    return bytes(ap)


def records(value):
    row=SimpleNamespace(attr=0x40,data=value)
    return ({VERTICAL:row},)


@pytest.mark.parametrize('enabled,current,expected',[(False,b'\0',b'\1'),(True,b'\1',b'\0'),(False,b'\1',b'\1')])
def test_plan_validates_the_descriptor_for_both_directions(monkeypatch,enabled,current,expected):
    from looktool import device_layout,devicesettings
    monkeypatch.setattr(device_layout,'structural_ap',lambda ap:None)
    seen=[]
    monkeypatch.setattr(devicesettings,'require_save_preserves_unsaved',lambda ram,saved,fields:seen.append(dict(fields)))
    fields=usbsettings.plan(dict(vertical=enabled),synthetic_ap(),records(current),records(current))
    assert fields=={VERTICAL:expected} and seen==[fields]


def test_plan_still_rejects_an_unexpected_descriptor(monkeypatch):
    from looktool import device_layout
    monkeypatch.setattr(device_layout,'structural_ap',lambda ap:None)
    with pytest.raises(ValueError,match='descriptor'):
        usbsettings.plan(dict(vertical=False),bytes(verticalpersist.DESCRIPTOR+64),records(b'\0'),records(b'\0'))


def test_apply_writes_off_only_when_the_camera_is_on(monkeypatch):
    from looktool import device_layout,devicesettings
    monkeypatch.setattr(device_layout,'structural_ap',lambda ap:None)
    monkeypatch.setattr(devicesettings,'require_save_preserves_unsaved',lambda *a:None)
    monkeypatch.setattr(devicesettings,'compare',lambda *a:None)
    class Camera:
        core=None
        def __init__(self,value):self.value=value;self.writes=[];self.saved=0
        def property_write(self,key,value,allowed):self.writes.append((key,value));self.value=value
        def property_read(self,key):return self.value
        def save_settings(self):self.saved+=1
        def snapshot(self,memory):return self.value
        def records(self,raw):return records(raw)[0],
    class Owner:
        def __init__(self):self.state=dict(journal=[],setting_writes=[])
        def save(self,phase=None):pass
        def record(self,event,**values):self.state['journal'].append(event)
        def raw(self,name,data):pass
    for current,writes in ((b'\0',[(VERTICAL,b'\1')]),(b'\1',[])):
        camera=Camera(current);owner=Owner()
        before=usbsettings.capture(camera,owner,'before')
        usbsettings.apply(camera,owner,dict(vertical=False),synthetic_ap(),before)
        assert camera.writes==writes and camera.saved==len(writes)
        assert owner.state['after']=={'ram':{hex(VERTICAL):'01'},'saved':{hex(VERTICAL):'01'}}


def test_gui_sends_an_explicit_off_and_explains_recovery():
    pytest.importorskip('PySide6')
    from PySide6 import QtWidgets as W
    from desktopapp import window
    app=W.QApplication.instance()or W.QApplication([])
    view=window.Window(demo=True)
    try:
        view.timer.stop()
        assert view.feature_settings_args()['vertical'] is True
        view.config_vertical.setChecked(False)
        assert not view.local_vertical.isChecked()
        assert view.feature_settings_args()['vertical'] is False
        assert usbsettings.targets(view.feature_settings_args())[VERTICAL]==b'\1'
        texts=[label.text() for label in view.findChildren(W.QLabel)]
        assert any('之前开启的竖屏显示会保留' in text for text in texts)
    finally:view.close()
