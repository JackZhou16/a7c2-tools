"""Run the /log dispatch in a disposable shell; never touch camera storage."""
from pathlib import Path
import os,shutil
import subprocess
import time
import pytest
from desktopapp import startup,sshboot

ORIGINAL=b'''#!/bin/sh
if true; then
    echo DRIVERS
    /usr/bin/bootin.elf &
fi
echo CONTINUED
'''

def test_hook_is_before_boot_and_external_script_cannot_change_parent():
    value=startup.patch_log_hook(ORIGINAL)
    assert value.index(b'echo DRIVERS')<value.index(b'sh /log/a7c2-start.sh >/dev/null 2>&1 &')<value.index(b'/usr/bin/bootin.elf &')
    assert value.count(b'/usr/bin/bootin.elf &')==1
    assert b'. /log/'not in value and b'set -e'not in value
    assert startup.patch_log_hook(value)==value
    legacy=ORIGINAL.replace(startup.VENDOR_BOOT,startup.LEGACY_LOG_HOOK+startup.VENDOR_BOOT)
    assert startup.patch_log_hook(legacy)==value
    combined=sshboot.patch_startup(ORIGINAL)
    assert combined.index(b'sh /log/')<combined.index(b'bootin.elf &')<combined.index(b'wifi-ssh')

@pytest.mark.parametrize('body',[None,'exit 9\n','exit 0\n','exit 0\nexit 3\n','this is not shell syntax (\n','sleep 3\n'])
def test_missing_failed_or_exiting_log_script_does_not_stop_vendor_boot(tmp_path,body):
    target=tmp_path/'start.sh';main=tmp_path/'main.sh'
    windows=__import__('os').name=='nt'
    shell=shutil.which('sh')
    if windows and not shell:
        git=shutil.which('git')
        candidate=(Path(git).resolve().parents[1]if git else Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Git')/'bin/sh.exe'
        if candidate.is_file():shell=str(candidate)
    if not shell:pytest.skip('A POSIX shell is required to execute the camera startup fixture')
    linux=lambda p:p.as_posix()
    if body is not None:target.write_text('echo HOOK_RAN\n'+body,encoding='utf-8',newline='\n')
    code=startup.patch_log_hook(ORIGINAL).decode().replace('/log/a7c2-start.sh',linux(target)).replace('/bin/busybox sh','/bin/sh').replace('/usr/bin/bootin.elf &','echo VENDOR_BOOT').replace('cat /proc/udm/upm_bootmode','printf NORM')
    main.write_text(code,encoding='utf-8',newline='\n')
    command=[shell,linux(main)]
    started=time.monotonic()
    done=subprocess.run(command,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=2)
    assert done.returncode==0 and 'VENDOR_BOOT'in done.stdout and 'CONTINUED'in done.stdout,done.stderr
    assert time.monotonic()-started<2
    assert 'HOOK_RAN'not in done.stdout
