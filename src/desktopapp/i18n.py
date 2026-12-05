"""Opt-in interface translations for the desktop app.

Simplified Chinese (``zh-CN``) is the default and the fallback: a key with no
text for the active language shows its Chinese text, and widgets that have not
been migrated to keys keep their literal Chinese text.

What belongs here
    Only user-facing interface text: labels, buttons, titles, notes and
    dialog wording.

What never belongs here
    Log lines, worker/status messages, exception messages, transaction
    records and hardware identifiers (USB VID:PID, model names, AP/CP property
    codes, firmware file names, ports and credentials). They stay untranslated
    so diagnostic bundles and Chinese issue triage keep one vocabulary. Pass
    identifiers into a string as ``{placeholders}`` so translators cannot alter
    them.

Everything lives in this one Python module (no ``.ts``/``.qm`` compilation),
so reviewing a change is reading a diff and PyInstaller bundles it like any
other source file. The core needs no Qt; ``bind``/``retranslate`` import
shiboken lazily for the GUI.

Adding a language: add its code to ``LANGUAGES`` and a text for it to every
entry in ``STRINGS``; ``dev/desktop/test_i18n.py`` enforces completeness and
identical placeholders across languages.
"""
import locale
import os
import string

DEFAULT = 'zh-CN'
# Shown in the language picker in their own script; never translated.
LANGUAGES = {'zh-CN': '简体中文', 'en': 'English'}
ENVIRONMENT = 'A7C2_LANGUAGE'   # Manual override for testing and support.
SETTING = 'language'            # Key in desktop.json, written by the picker.

STRINGS = {
    # Sidebar and window shell
    'sidebar.detail': {
        'zh-CN': '电脑端制作与编辑\nSSH / USB 更新 · {version}',
        'en': 'Desktop build and editing\nSSH / USB updates · {version}'},
    'sidebar.base': {'zh-CN': '原厂基础版本', 'en': 'Stock base'},
    'sidebar.language': {'zh-CN': '界面语言', 'en': 'Language'},
    'nav.install': {'zh-CN': '安装向导', 'en': 'Install guide'},
    'nav.drivers': {'zh-CN': '安装驱动', 'en': 'Drivers'},
    'nav.drivers_mac': {'zh-CN': 'USB 连接', 'en': 'USB connection'},
    'nav.trust': {'zh-CN': '首次授信', 'en': 'First Trust'},
    'nav.firmware': {'zh-CN': '生成固件', 'en': 'Generate firmware'},
    'nav.looks': {'zh-CN': '滤镜', 'en': 'Looks'},
    'nav.sound': {'zh-CN': '快门音效', 'en': 'Shutter sound'},
    'nav.recovery': {'zh-CN': '一键恢复', 'en': 'Recovery'},
    'nav.advanced': {'zh-CN': '高级设置', 'en': 'Advanced settings'},
    'footer.ready': {
        'zh-CN': '就绪。请按安装向导逐步操作；启动软件不会访问相机。',
        'en': 'Ready. Follow the install guide step by step; starting the app never accesses the camera.'},
    'footer.log': {'zh-CN': '日志', 'en': 'Log'},
    'footer.log_tip': {'zh-CN': '显示或隐藏完整运行日志', 'en': 'Show or hide the full run log'},
    'footer.open_job': {'zh-CN': '打开任务目录', 'en': 'Open job folder'},
    'footer.export': {'zh-CN': '导出诊断包', 'en': 'Export diagnostics'},
    'footer.stop': {'zh-CN': '停止离线任务', 'en': 'Stop offline job'},
    'footer.log_placeholder': {
        'zh-CN': '完整运行日志与原始报错会显示在这里。',
        'en': 'The full run log and original errors appear here.'},

    # Shared controls
    'common.browse': {'zh-CN': '选择…', 'en': 'Browse…'},
    'common.choose_folder': {'zh-CN': '选择目录', 'en': 'Choose folder'},
    'common.choose_file': {'zh-CN': '选择文件', 'en': 'Choose file'},
    'common.save_file': {'zh-CN': '保存文件', 'en': 'Save file'},
    'common.save_location': {'zh-CN': '保存位置', 'en': 'Save location'},
    'common.target_version': {'zh-CN': '目标版本', 'en': 'Target version'},
    'transport.label': {'zh-CN': '连接方式', 'en': 'Connection'},
    'transport.usb': {'zh-CN': 'USB · 线刷', 'en': 'USB · cable'},
    'transport.settings': {'zh-CN': '连接设置…', 'en': 'Connection settings…'},
    'preflash.settings': {
        'zh-CN': ('先生成对应固件并将 BODYDATA.DAT 放入 SD 卡，再通过 USB 写入所选功能配置。'
                  '配置读写结束后，拔掉 USB，保持电池在机内并保持开机，直接在相机菜单启动卡刷。'
                  '卡刷前不要关机或取电池；如果中途已关机、重启或取电池，请重新写入配置后再立即卡刷，'
                  '否则 FL2／FL3 等刷前设置可能被旧程序改回。'),
        'en': ('First generate the matching firmware and put BODYDATA.DAT on the SD card, then write the '
               'selected feature settings over USB. When settings I/O has finished, unplug USB, keep the '
               'battery in and the camera on, and start the card update from the camera menu right away. '
               'Do not switch off or remove the battery before updating; if the camera was switched off, '
               'restarted or lost its battery, write the settings again and update immediately, or the old '
               'program may revert pre-flash settings such as FL2/FL3.')},

    # Page headers (every page; bodies are migrated page by page)
    'page.install.title': {'zh-CN': '安装向导', 'en': 'Install guide'},
    'page.install.detail': {
        'zh-CN': '跟着下面的四步完成 {version} 安装。已有驱动或已授信的相机，可以直接下一步。',
        'en': 'Follow the four steps below to install {version}. If drivers or trust are already in place, go straight to the next step.'},
    'page.drivers.title': {'zh-CN': '安装驱动与 USB 连接', 'en': 'Drivers and USB connection'},
    'page.drivers.title_mac': {'zh-CN': 'USB 连接', 'en': 'USB connection'},
    'page.drivers.detail': {
        'zh-CN': '相机开机并选择“海量存储／Mass Storage”，使用可传数据的 USB 线。一次只连接一台相机。',
        'en': 'Turn the camera on, choose Mass Storage and use a USB cable that carries data. Connect only one camera at a time.'},
    'page.recovery.title': {'zh-CN': '一键恢复', 'en': 'Recovery'},
    'page.recovery.detail': {
        'zh-CN': '先将版本设为 2.00，再手动卡刷原厂内容恢复包。',
        'en': 'Set the version to 2.00 first, then update the stock-content recovery package from the card manually.'},
    'page.advanced.title': {'zh-CN': '高级设置', 'en': 'Advanced settings'},
    'page.advanced.detail': {
        'zh-CN': '连接设置、USB 版本修改与恢复授信。日常安装请使用“安装向导”。',
        'en': 'Connection settings, USB version changes and trust restoration. Use the install guide for everyday installs.'},
    'page.firmware.title': {'zh-CN': '本地修改官方固件', 'en': 'Modify official firmware locally'},
    'page.firmware.detail': {
        'zh-CN': '选择固件保存位置，可直接选 SD 卡根目录。生成后继续首次授信和刷前配置，再手动卡刷。',
        'en': 'Choose where to save the firmware; the SD card root works. Then continue with First Trust and pre-flash settings, and update from the card manually.'},
    'page.trust.title': {'zh-CN': '首次授信', 'en': 'First Trust'},
    'page.trust.detail': {
        'zh-CN': '先准备固件和 SD 卡，最后通过 USB 写入配置，随后直接手动卡刷。已授信的机身无需重复安装公钥，可以只写配置。',
        'en': 'Prepare the firmware and SD card first, write settings over USB last, then update from the card right away. An already trusted body only needs the settings.'},
    'page.looks.title': {'zh-CN': '滤镜', 'en': 'Looks'},
    'page.looks.detail': {
        'zh-CN': '选择槽位、名称和 A7Look 文件，批量应用；DCP／LUT 转换在电脑完成。',
        'en': 'Choose slots, names and A7Look files and apply them together; DCP/LUT conversion happens on the computer.'},
    'page.sound.title': {'zh-CN': '快门音效', 'en': 'Shutter sound'},
    'page.sound.detail': {
        'zh-CN': '在电脑导入、试听和调整音量，再通过 SSH 或 USB 应用到相机。',
        'en': 'Import, preview and adjust volume on the computer, then apply to the camera over SSH or USB.'},

    # Drivers / USB connection page
    'connection.box': {'zh-CN': 'USB 连接', 'en': 'USB connection'},
    'connection.identity_normal': {'zh-CN': '普通连接 · {usb_id}', 'en': 'Normal connection · {usb_id}'},
    'connection.identity_service': {'zh-CN': '服务连接 · {usb_id}', 'en': 'Service connection · {usb_id}'},
    'connection.identity_label': {'zh-CN': '驱动目标', 'en': 'Driver target'},
    'connection.identity_label_mac': {'zh-CN': '连接身份', 'en': 'USB identity'},
    'connection.mac_volume': {'zh-CN': 'macOS 相机存储卷', 'en': 'macOS camera volume'},
    'connection.scan': {'zh-CN': '检测相机与驱动', 'en': 'Detect camera and drivers'},
    'connection.scan_mac': {'zh-CN': '检测相机', 'en': 'Detect camera'},
    'connection.prepare_auto': {'zh-CN': '准备两阶段驱动并测试连接（自动）', 'en': 'Prepare drivers and test (automatic)'},
    'connection.zadig': {'zh-CN': '用 Zadig 手动安装驱动（自动失败时）', 'en': 'Install with Zadig (if automatic fails)'},
    'connection.prepare_usb': {'zh-CN': '准备 USB 服务连接', 'en': 'Prepare USB service connection'},
    'connection.install_selected': {'zh-CN': '单独安装所选身份的驱动（高级）', 'en': 'Install driver for the selected identity only (advanced)'},
    'connection.check_access_mac': {'zh-CN': '检查 USB 访问（macOS 无需 Zadig）', 'en': 'Check USB access (macOS needs no Zadig)'},
    'connection.unmount_mac': {'zh-CN': '推出选中的相机存储卷', 'en': 'Eject the selected camera volume'},
    'connection.test': {'zh-CN': '测试服务连接（不写固件）', 'en': 'Test service connection (no firmware write)'},
    'connection.stability': {'zh-CN': '检测 USB 连接稳定性（只读）', 'en': 'Check USB connection stability (read-only)'},
    'connection.uninstall': {'zh-CN': '卸载相机驱动，恢复 Windows 默认连接', 'en': 'Uninstall camera drivers and restore the Windows default'},
    'connection.hint': {
        'zh-CN': '连接中断后先查看完整日志。报错不会触发重新刷写或自动重装驱动。',
        'en': 'If the connection drops, check the full log first. Errors never trigger a re-flash or an automatic driver reinstall.'},

    # Recovery page
    'recovery.usb_choice': {'zh-CN': 'USB · 版本准备', 'en': 'USB · version prep'},
    'recovery.package_box': {'zh-CN': '2. 生成原厂内容恢复包 · 电脑离线完成', 'en': '2. Generate stock-content recovery package · offline'},
    'recovery.source': {'zh-CN': '官方 2.01 {file}', 'en': 'Official 2.01 {file}'},
    'recovery.build': {'zh-CN': '生成原厂内容恢复包', 'en': 'Generate stock-content recovery package'},
    'recovery.download': {'zh-CN': '打开索尼官方 2.01 固件下载页', 'en': "Open Sony's official 2.01 firmware download page"},
    'recovery.step3': {
        'zh-CN': ('3. 版本准备完成并按提示重开后，将生成的 {file} 放到 SD 卡根目录，'
                  '在相机菜单手动更新。完成后检查菜单、拍摄与回放。\n'
                  '恢复包保留官方 2.01 的机身程序、资源与包头版本，使用当前工具签名。'
                  '单独修改版本号不会恢复原厂授信。'),
        'en': ('3. After version prep and the prompted restart, put the generated {file} in the SD card root '
               'and update manually from the camera menu. Then check menus, shooting and playback.\n'
               'The recovery package keeps the official 2.01 body program, resources and header version, '
               'signed by this tool. Changing the version alone does not restore original trust.')},
    'recovery.ssh_box': {'zh-CN': '1. 将版本设为 2.00 · SSH', 'en': '1. Set version to 2.00 · SSH'},
    'recovery.current_version': {'zh-CN': '当前版本', 'en': 'Current version'},
    'recovery.ssh_set': {'zh-CN': '通过 SSH 将版本设为 2.00', 'en': 'Set version to 2.00 over SSH'},
    'recovery.ssh_settings': {'zh-CN': 'SSH 连接设置…', 'en': 'SSH connection settings…'},
    'recovery.ssh_verify': {'zh-CN': '重开后核对本次 SSH 版本准备（可选）', 'en': 'Verify this SSH version prep after restart (optional)'},
    'recovery.usb_note': {
        'zh-CN': '1. 连接相机 USB 海量存储，将更新器版本资料设为 2.00。这一步仅修改两字节版本资料，机身程序由后续卡刷恢复。',
        'en': '1. Connect the camera over USB Mass Storage and set the updater version data to 2.00. This changes only two bytes of version data; the card update restores the body program afterwards.'},
    'recovery.usb_set': {'zh-CN': '通过 USB 将版本设为 2.00', 'en': 'Set version to 2.00 over USB'},
    'recovery.state_awaiting': {
        'zh-CN': '上次版本资料 2.00 已读回，USB 读写已结束；机身程序尚未恢复。请继续手动卡刷。',
        'en': 'Version data 2.00 was read back and USB I/O has finished; the body program is not restored yet. Continue with the manual card update.'},
    'recovery.state_review': {
        'zh-CN': '上次版本准备停止，记录已保留；请先检查日志，不要重复未知写入。',
        'en': 'The last version prep stopped and its record was kept. Check the log first; do not repeat an unknown write.'},
    'recovery.state_default': {
        'zh-CN': '完成版本准备后，按提示断电重开，再手动卡刷恢复包。',
        'en': 'After version prep, power-cycle as prompted, then update the recovery package from the card manually.'},

    # Advanced settings page
    'advanced.version_box': {'zh-CN': '通过 USB 修改版本号', 'en': 'Change version over USB'},
    'advanced.version_button': {'zh-CN': '通过 USB 修改版本号', 'en': 'Change version over USB'},
    'advanced.version_note': {
        'zh-CN': '只修改版本资料，不更换程序或功能。格式如 2.00、2.01、3.10。恢复官方 2.01 前请设为 2.00。',
        'en': 'Changes version data only, not the program or features. Format: 2.00, 2.01, 3.10. Set 2.00 before restoring official 2.01.'},
    'settings.ssh_box': {'zh-CN': 'SSH · Wi-Fi 连接', 'en': 'SSH · Wi-Fi connection'},
    'settings.ssh_ip': {'zh-CN': '相机 Wi-Fi IPv4', 'en': 'Camera Wi-Fi IPv4'},
    'settings.login': {'zh-CN': '登录信息', 'en': 'Login'},
    'settings.login_value': {
        'zh-CN': '{user} / {password} · 端口 {port}（自动登录）',
        'en': '{user} / {password} · port {port} (automatic login)'},
    'settings.ssh_test': {'zh-CN': '测试 SSH 连接', 'en': 'Test SSH connection'},
    'settings.ssh_note': {
        'zh-CN': '相机固件需包含索尼云创内置接口。开启相机 Wi-Fi 后连接；关闭 Wi-Fi 后服务自动停止。',
        'en': "The camera firmware must include the built-in Sony Imaging Cloud interface. Connect after turning on the camera's Wi-Fi; the service stops when Wi-Fi is off."},
    'settings.usb_box': {'zh-CN': 'USB · 线刷连接', 'en': 'USB · cable connection'},
    'settings.usb_note': {'zh-CN': '相机开机，USB 连接模式选择“海量存储”。', 'en': 'Turn the camera on and set its USB connection to Mass Storage.'},
    'settings.usb_tools': {'zh-CN': 'USB 驱动安装与连接工具…', 'en': 'USB driver and connection tools…'},
    'settings.usb_tools_mac': {'zh-CN': 'USB 连接工具…', 'en': 'USB connection tools…'},

    # First Trust page
    'trust.note': {
        'zh-CN': '第一次使用时安装机身公钥，软件会自动保留原始备份。已授信的相机可以直接写入刷前配置。',
        'en': 'On first use, install the body public key; the app keeps the original backup automatically. An already trusted camera can go straight to pre-flash settings.'},
    'trust.install': {'zh-CN': '通过 USB 安装机身公钥', 'en': 'Install body public key over USB'},
    'trust.restore': {'zh-CN': '恢复授信（恢复原厂公钥）', 'en': 'Restore trust (original public key)'},
    'trust.restore_pick': {'zh-CN': '选择首次授信记录', 'en': 'Choose First Trust record'},
    'trust.restore_filter': {'zh-CN': '首次授信记录 ({pattern})', 'en': 'First Trust record ({pattern})'},
    'trust.config_box': {'zh-CN': '刷前写入配置', 'en': 'Pre-flash settings'},
    'trust.fl23': {'zh-CN': '启用 FL2／FL3', 'en': 'Enable FL2/FL3'},
    'trust.vertical': {'zh-CN': '启用竖屏显示（不增加机内开关菜单）', 'en': 'Enable Vertical Display (no in-camera switch is added)'},
    'trust.voice': {'zh-CN': '关闭语音指南及快捷触发', 'en': 'Turn off the voice guide and its shortcut'},
    'trust.config_note': {
        'zh-CN': '勾选项应与“生成固件”页一致；只写入并保存所选设置，不刷写程序。支持在官方 2.01 或现有 3.10／{version} 上刷前准备。{preflash}',
        'en': 'Match the choices on the Generate firmware page. Only the selected settings are written and saved; no program is flashed. Pre-flash prep works on official 2.01 or existing 3.10/{version}. {preflash}'},
    'trust.config_install': {'zh-CN': '通过 USB 写入所选功能配置', 'en': 'Write selected settings over USB'},
    'trust.state_unknown': {
        'zh-CN': '上次授信尚未确认完成，请查看日志，不要重复安装。',
        'en': 'The last trust install is not confirmed complete. Check the log; do not install again.'},
    'trust.state_restored': {
        'zh-CN': '上次操作是恢复原厂授信，安装本工具生成的固件前需要重新授信。',
        'en': "The last action restored original trust; install trust again before installing this tool's firmware."},
    'trust.state_restorable': {
        'zh-CN': '已保留授信记录；需要时可再次安装公钥。恢复授信会恢复原厂公钥。',
        'en': 'The trust record is kept; you can install the public key again when needed. Restoring trust brings back the original public key.'},
}

_current = DEFAULT
_listeners = []
_bindings = []


def normalize(code):
    """Map a language/locale code to a supported language, or None."""
    code = (code or '').strip().replace('_', '-').lower()
    if not code:
        return None
    if code.startswith('en'):
        return 'en'
    if code.startswith('zh'):
        return 'zh-CN'
    return None


def detect(saved=None):
    """Choose the start-up language.

    Order: the ``A7C2_LANGUAGE`` environment override, the language the user
    picked in the app, then the system locale. A locale starting with ``en``
    selects English; anything else (including an unknown locale) stays on the
    Simplified Chinese default.
    """
    for choice in (os.environ.get(ENVIRONMENT), saved):
        language = normalize(choice)
        if language:
            return language
    try:
        system = locale.getlocale()[0] or ''
    except (TypeError, ValueError):
        system = ''
    return 'en' if system.lower().startswith('en') else DEFAULT


def current():
    return _current


def t(key, **values):
    """Text for ``key`` in the active language, falling back to zh-CN."""
    entry = STRINGS.get(key)
    if entry is None:
        return key  # Visible but harmless; the tests reject unknown keys.
    text = entry.get(_current) or entry[DEFAULT]
    return text.format(**values) if values else text


def variants(key, **values):
    """The text of ``key`` in every language (to recognize stale widget text)."""
    entry = STRINGS[key]
    return {(entry.get(code) or entry[DEFAULT]).format(**values) for code in LANGUAGES}


def placeholders(text):
    """Sorted replacement fields of a format string, with conversion and spec."""
    return sorted((field, conversion or '', spec or '')
                  for _, field, spec, conversion in string.Formatter().parse(text) if field is not None)


def subscribe(callback):
    """Call ``callback()`` after every language change."""
    _listeners.append(callback)
    return callback


def unsubscribe(callback):
    if callback in _listeners:
        _listeners.remove(callback)


def set_language(code):
    """Activate a language; returns True when it changed.

    Bound widgets are updated first, then subscribers run so they can refresh
    state-dependent text.
    """
    global _current
    language = normalize(code) or DEFAULT
    if language == _current:
        return False
    _current = language
    retranslate()
    for callback in list(_listeners):
        callback()
    return True


def _is_key(text):
    return isinstance(text, str) and text in STRINGS


def bind(widget, text, setter='setText', **values):
    """Show ``text`` on ``widget`` and keep it in the active language.

    ``text`` is a key of ``STRINGS``, a zero-argument callable returning the
    text, or a plain literal (set once, not tracked; this keeps unmigrated
    Chinese call sites working). ``setter`` is a method name such as
    ``'setTitle'`` or a callable ``setter(widget, text)``.
    """
    if _is_key(text):
        produce = lambda: t(text, **values)
    elif callable(text):
        produce = text
    else:
        _apply(widget, setter, text)
        return widget
    _apply(widget, setter, produce())
    _bindings.append((widget, setter, produce))
    return widget


def _apply(widget, setter, text):
    if callable(setter):
        setter(widget, text)
    else:
        getattr(widget, setter)(text)


def _alive(widget):
    try:
        import shiboken6
    except ImportError:
        return True
    try:
        return shiboken6.isValid(widget)
    except TypeError:
        return True


def retranslate():
    """Re-apply every live binding; forget widgets Qt has already deleted."""
    live = []
    for widget, setter, produce in _bindings:
        if _alive(widget):
            _apply(widget, setter, produce())
            live.append((widget, setter, produce))
    _bindings[:] = live


def reset():
    """Forget bindings and subscribers and return to the default (tests)."""
    global _current
    _bindings.clear()
    _listeners.clear()
    _current = DEFAULT
