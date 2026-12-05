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

    # Install guide
    'guide.progress': {'zh-CN': '第 {step} 步 / 共 {total} 步', 'en': 'Step {step} of {total}'},
    'guide.back': {'zh-CN': '上一步', 'en': 'Back'},
    'guide.next': {'zh-CN': '下一步', 'en': 'Next'},
    'guide.restart': {'zh-CN': '返回第一步', 'en': 'Back to step 1'},
    'guide.check_options': {'zh-CN': '请检查生成选项', 'en': 'Check the build options'},
    'guide.trust_title': {'zh-CN': '首次授信', 'en': 'First Trust'},
    'guide.trust_detail': {
        'zh-CN': '第一次安装时，通过 USB 安装机身公钥；已有授信可直接下一步。软件会自动保留原始备份。',
        'en': 'On first install, install the body public key over USB; if trust is already in place, go to the next step. The app keeps the original backup automatically.'},
    'guide.trust_status': {'zh-CN': '已授信可跳过；需要时可再次安装公钥。', 'en': 'Skip this if already trusted; you can install the public key again when needed.'},
    'guide.config_title': {'zh-CN': '写入配置，然后手动卡刷', 'en': 'Write settings, then update from the card'},
    'guide.config_detail': {
        'zh-CN': '确认 SD 卡已装入相机，卡根目录已有本次生成的 BODYDATA.DAT。',
        'en': "Make sure the SD card is in the camera with this build's BODYDATA.DAT in its root."},
    'guide.config_install': {'zh-CN': '通过 USB 写入本次功能配置', 'en': 'Write these settings over USB'},
    'guide.card_instructions': {
        'zh-CN': '写完配置 → 拔 USB → 保持开机 → 在相机菜单执行固件更新。\n卡刷前不要关机或取电池；如果中途重启，请重新写配置。',
        'en': 'Write settings → unplug USB → keep the camera on → run the firmware update from the camera menu.\nDo not switch off or remove the battery before updating; if the camera restarts, write the settings again.'},
    'guide.config_pending': {'zh-CN': '尚未写入配置。', 'en': 'Settings not written yet.'},
    'guide.config_summary': {'zh-CN': '本次配置：{items}。', 'en': 'Settings this time: {items}.'},
    'guide.item_fl23': {'zh-CN': 'FL2／FL3', 'en': 'FL2/FL3'},
    'guide.item_vertical': {'zh-CN': '竖屏显示', 'en': 'Vertical Display'},
    'guide.item_voice': {'zh-CN': '关闭语音指南', 'en': 'voice guide off'},
    'guide.item_separator': {'zh-CN': '、', 'en': ', '},
    'guide.build_stale': {'zh-CN': '文件或选项已改变，实际安装前请重新生成固件。', 'en': 'Files or options changed; generate the firmware again before installing.'},
    'guide.config_stale': {'zh-CN': '生成内容已改变，实际卡刷前请重新生成并写配置。', 'en': 'The build changed; generate again and rewrite the settings before the card update.'},
    'guide.step_failed': {'zh-CN': '此步骤未完成，请查看下方日志。', 'en': 'This step did not finish; check the log below.'},
    'guide.driver_done': {
        'zh-CN': '连接检查完成。按弹窗重开相机并接回 USB 后，再继续。',
        'en': 'Connection check finished. Restart the camera as the pop-up says and reconnect USB before continuing.'},
    'guide.build_done': {'zh-CN': '固件已保存至：{path}。继续首次授信或写入配置。', 'en': 'Firmware saved to: {path}. Continue with First Trust or writing settings.'},
    'guide.trust_done': {'zh-CN': '公钥已写入并读回。继续写配置，随后直接卡刷。', 'en': 'Public key written and read back. Write the settings next, then update from the card right away.'},
    'guide.config_done': {
        'zh-CN': '配置已保存。拔 USB，保持开机，直接在相机菜单卡刷；重启后须重写配置。',
        'en': 'Settings saved. Unplug USB, keep the camera on and update from the camera menu right away; after a restart, write the settings again.'},

    # Generate firmware page
    'firmware.source_box': {'zh-CN': '来源与输出', 'en': 'Source and output'},
    'firmware.source': {'zh-CN': '官方 A7C II 2.01 {file}', 'en': 'Official A7C II 2.01 {file}'},
    'firmware.output': {'zh-CN': '保存位置（可选 SD 卡）', 'en': 'Save location (SD card is fine)'},
    'firmware.header_version': {'zh-CN': '更新头版本', 'en': 'Update header version'},
    'firmware.features': {'zh-CN': '固件功能', 'en': 'Firmware features'},
    'firmware.fl23': {'zh-CN': '加入 FL2／FL3', 'en': 'Include FL2/FL3'},
    'firmware.wb': {'zh-CN': '加入自动白平衡优化', 'en': 'Include auto white balance tuning'},
    'firmware.sound': {'zh-CN': '加入快门音效与自定义声音支持', 'en': 'Include shutter sounds and custom sound support'},
    'firmware.looks': {'zh-CN': '应用自定义外观', 'en': 'Apply custom looks'},
    'firmware.vertical': {'zh-CN': '加入竖屏显示资源', 'en': 'Include Vertical Display resources'},
    'firmware.voice': {'zh-CN': '删除无障碍语音音频并禁用语音指南（必选，保留索引）', 'en': 'Remove accessibility voice audio and disable the voice guide (required; index kept)'},
    'firmware.ssh': {'zh-CN': '加入索尼云创内置接口', 'en': 'Include the built-in Sony Imaging Cloud interface'},
    'firmware.ssh_tip': {'zh-CN': '需要先应用自定义外观。', 'en': 'Requires "Apply custom looks".'},
    'firmware.presets': {'zh-CN': '使用默认六款', 'en': 'Use the default six'},
    'firmware.custom_looks': {'zh-CN': '自选外观', 'en': 'Choose looks'},
    'firmware.preset_summary': {'zh-CN': '默认包含以下六款，依次应用到槽位 1–6：', 'en': 'These six defaults go to slots 1–6 in order:'},
    'firmware.custom_note': {
        'zh-CN': '外观文件中附带的菜单图标会一同加入固件；未选择的槽位使用原生 ST。',
        'en': 'Menu icons inside the look files are added to the firmware too; unselected slots use native ST.'},
    'firmware.default_sound': {'zh-CN': '使用默认声音', 'en': 'Default sound'},
    'firmware.custom_sound': {'zh-CN': '自定义声音', 'en': 'Custom sound'},
    'firmware.default_sound_note': {'zh-CN': '使用内置默认快门声音。', 'en': 'Uses the built-in default shutter sound.'},
    'firmware.sound_file': {'zh-CN': '声音文件', 'en': 'Sound file'},
    'firmware.start': {'zh-CN': '起点', 'en': 'Start'},
    'firmware.length': {'zh-CN': '长度', 'en': 'Length'},
    'firmware.clip': {'zh-CN': '片段（秒）', 'en': 'Clip (seconds)'},
    'firmware.electronic': {'zh-CN': '电子快门', 'en': 'Electronic shutter'},
    'firmware.mechanical': {'zh-CN': '机械快门', 'en': 'Mechanical shutter'},
    'firmware.targets': {'zh-CN': '应用范围', 'en': 'Apply to'},
    'firmware.sound_note': {'zh-CN': '生成时自动转换所选片段，随固件一起写入。', 'en': 'The selected clip is converted during generation and written with the firmware.'},
    'firmware.config_notice': {
        'zh-CN': '{preflash}已授信的机身只需写配置；卡刷包沿用原厂设置迁移，不在更新末尾执行额外配置脚本。竖屏显示通过刷前配置启用，不增加机内开关菜单。',
        'en': '{preflash} An already trusted body only needs the settings. The card package carries over stock settings and runs no extra settings script at the end of the update. Vertical Display is enabled through pre-flash settings; no in-camera switch is added.'},
    'firmware.build': {'zh-CN': '生成本地固件候选（不访问相机）', 'en': 'Generate local firmware candidate (no camera access)'},

    # Dialogs before and after jobs
    'dialog.need_source_title': {'zh-CN': '请选择本地固件', 'en': 'Choose local firmware'},
    'dialog.need_source': {
        'zh-CN': '请先选择电脑上的官方 A7C II 2.01 {file}，再生成固件。',
        'en': 'First choose the official A7C II 2.01 {file} on this computer, then generate the firmware.'},
    'dialog.build_title': {'zh-CN': '卡刷前先写入配置', 'en': 'Write settings before the card update'},
    'dialog.build': {
        'zh-CN': '生成只处理电脑文件。{preflash}已授信的机身不必重新安装公钥；更新末尾不再运行额外配置脚本。',
        'en': 'Generating only touches files on this computer. {preflash} An already trusted body does not need the public key again; no extra settings script runs at the end of the update.'},
    'dialog.check_prepare_source': {'zh-CN': '请检查离线准备来源', 'en': 'Check the offline preparation source'},
    'dialog.check_install_record': {'zh-CN': '请检查安装记录', 'en': 'Check the install record'},
    'dialog.no_update_title': {'zh-CN': '尚无待核对的更新', 'en': 'No update to verify'},
    'dialog.no_update': {'zh-CN': '请先完成本次 SSH 更新，再断电重开并核对。', 'en': 'Finish this SSH update first, then power-cycle the camera and verify.'},
    'dialog.uninstall_title': {'zh-CN': '卸载相机驱动', 'en': 'Uninstall camera drivers'},
    'dialog.uninstall': {
        'zh-CN': ('将备份并卸载 Sony {normal}／{service} 的第三方驱动，让 Windows 重新识别相机。\n'
                  '完成后可能需要拔插 USB，重新选择海量存储模式。此操作不修改相机固件。\n现在卸载？'),
        'en': ('This backs up and uninstalls the third-party drivers for Sony {normal}/{service} so Windows recognizes the camera again.\n'
               'Afterwards you may need to replug USB and choose Mass Storage again. Camera firmware is not changed.\nUninstall now?')},
    'dialog.settings_saved': {'zh-CN': '刷前配置已保存', 'en': 'Pre-flash settings saved'},
    'dialog.service_exit_title': {'zh-CN': '驱动步骤停止：尚未确认退出服务模式', 'en': 'Driver step stopped: service-mode exit not confirmed'},
    'dialog.keep_log': {'zh-CN': '请保留日志。', 'en': 'Keep the log.'},
    'dialog.stability_ok_title': {'zh-CN': 'USB 只读检测通过', 'en': 'USB read-only check passed'},
    'dialog.stability_ok': {'zh-CN': '只读传输检测完成，没有写入相机。', 'en': 'Read-only transfer check finished; nothing was written to the camera.'},
    'dialog.stability_failed_title': {'zh-CN': 'USB 连接检测未完成', 'en': 'USB connection check incomplete'},
    'dialog.stability_failed': {'zh-CN': '请查看日志并换线后重测。', 'en': 'Check the log, change the cable and test again.'},

    # Confirmation before every camera write
    'confirm.title': {'zh-CN': '开始相机写入', 'en': 'Start camera write'},
    'confirm.body': {
        'zh-CN': ('{scope}目标：{target}\n请确认机身为 {model}、{firmware}，电量充足（建议至少 50%）。\n'
                  '操作和读回期间保持供电、{connection} 连接，不要关机或断开连接。\n确认供电充足并开始？'),
        'en': ('{scope}Target: {target}\nConfirm the body is an {model} on {firmware}, with enough battery (at least 50% recommended).\n'
               'Keep power and the {connection} connection during the operation and readback; do not switch off or disconnect.\n'
               'Is power sufficient? Start now?')},
    'confirm.scope_settings': {
        'zh-CN': '仅写入并保存所选刷前配置；之后保持开机，直接手动卡刷。\n',
        'en': 'Only the selected pre-flash settings are written and saved; then keep the camera on and update from the card right away.\n'},
    'confirm.scope_trust_install': {'zh-CN': '保存机身原始备份并安装公钥。\n', 'en': 'Saves the original body backup and installs the public key.\n'},
    'confirm.scope_trust_restore': {
        'zh-CN': '从本机首次授信备份恢复原厂公钥，撤销本工具授信。\n',
        'en': "Restores the original public key from this body's First Trust backup, revoking this tool's trust.\n"},
    'confirm.scope_version_restore': {
        'zh-CN': '仅将更新器版本设为 2.00，随后手动卡刷恢复包。\n',
        'en': 'Only sets the updater version to 2.00; then update the recovery package from the card manually.\n'},
    'confirm.scope_set_version': {'zh-CN': '只修改版本资料。\n', 'en': 'Changes version data only.\n'},
    'confirm.scope_default': {
        'zh-CN': '按所选范围保存外观或快门声音，完成后按提示重开。\n',
        'en': 'Saves looks or shutter sounds for the selected scope; restart as prompted when done.\n'},
    'confirm.join': {'zh-CN': '；', 'en': '; '},
    'confirm.slot_restore': {'zh-CN': '自订 {slot} → 恢复 ST 默认', 'en': 'Custom {slot} → restore ST default'},
    'confirm.slot_write': {'zh-CN': '自订 {slot} → 写入 {name}', 'en': 'Custom {slot} → write {name}'},
    'confirm.target_slots': {'zh-CN': '所选 {count} 个滤镜槽位', 'en': '{count} selected look slot(s)'},
    'confirm.target_ssh_version': {'zh-CN': '版本号 {source} → 2.00（仅修改版本资料）', 'en': 'Version {source} → 2.00 (version data only)'},
    'confirm.sound_electronic': {'zh-CN': '电子快门音效', 'en': 'Electronic shutter sound'},
    'confirm.sound_mechanical': {'zh-CN': '机械快门音效', 'en': 'Mechanical shutter sound'},
    'confirm.sound_both': {'zh-CN': '电子与机械快门音效', 'en': 'Electronic and mechanical shutter sounds'},
    'confirm.this_update': {'zh-CN': '本次更新', 'en': 'This update'},
    'confirm.target_usb_restore': {'zh-CN': '更新器版本资料 → 2.00；之后手动卡刷', 'en': 'Updater version data → 2.00; then a manual card update'},
    'confirm.target_usb_version': {'zh-CN': '更新器版本资料 → {version}', 'en': 'Updater version data → {version}'},
    'confirm.firmware_settings': {'zh-CN': '官方 2.01 或现有 3.10／{version} 固件', 'en': 'official 2.01 or existing 3.10/{version} firmware'},
    'confirm.firmware_research': {'zh-CN': '基于官方 2.01 的研究固件', 'en': 'research firmware based on official 2.01'},
    'confirm.firmware_201': {'zh-CN': '固件 2.01', 'en': 'firmware 2.01'},

    # Cold-reload dialog after writes (the log keeps reloadguide's Chinese text)
    'reload.title': {'zh-CN': '读写已结束，请断电重开', 'en': 'I/O finished: power-cycle the camera'},
    'reload.title_trust': {'zh-CN': '授信已写入，请继续刷前配置', 'en': 'Trust written: continue with pre-flash settings'},
    'reload.steps': {
        'zh-CN': ('仅在软件明确显示“读写已结束”后操作。\n\n'
                  '1. 拔掉相机 USB 数据线，并断开其他外部供电。\n'
                  '2. 等待相机存取灯停止闪烁，不要在灯闪烁时取电池。\n'
                  '3. 将相机电源拨到 OFF，等屏幕和存取灯完全熄灭。\n'
                  '4. 取下电池，让相机同时没有电池、USB 和其他供电，至少等待 1 分钟。\n'
                  '5. 装回电池并开机。'),
        'en': ('Do this only after the app clearly says I/O has finished.\n\n'
               "1. Unplug the camera's USB data cable and disconnect any other external power.\n"
               '2. Wait until the access lamp stops blinking; never remove the battery while it blinks.\n'
               '3. Switch the camera OFF and wait until the screen and access lamp are fully dark.\n'
               '4. Remove the battery so the camera has no battery, USB or other power, and wait at least 1 minute.\n'
               '5. Put the battery back and switch on.')},
    'reload.card_recovery': {
        'zh-CN': ('版本资料已设为 2.00，USB 读写已结束。\n\n'
                  '接下来使用 2.01 原厂内容恢复包 {file}：文件放在 SD 卡根目录，断开 USB 后，在相机菜单手动卡刷 2.01。'),
        'en': ('Version data is set to 2.00 and USB I/O has finished.\n\n'
               'Next, use the 2.01 stock-content recovery package {file}: put it in the SD card root, disconnect USB, '
               'then update to 2.01 manually from the camera menu.')},
    'reload.factory_version': {
        'zh-CN': '版本资料已设为 2.00，USB 读写已结束。\n\n{steps}\n\n随后将 {file} 放入 SD 卡根目录，手动卡刷 2.01 原厂内容恢复包。',
        'en': ('Version data is set to 2.00 and USB I/O has finished.\n\n{steps}\n\n'
               'Then put {file} in the SD card root and update the 2.01 stock-content recovery package from the card manually.')},
    'reload.trust_install': {
        'zh-CN': '公钥写入与读回已结束，原始备份已保留。\n\n{preflash}',
        'en': 'The public key was written and read back; the original backup is kept.\n\n{preflash}'},
    'reload.trust_restore': {'zh-CN': '更新器原厂授信写入已结束。\n\n{steps}', 'en': "Writing the updater's original trust has finished.\n\n{steps}"},
    'reload.sound': {
        'zh-CN': '{steps}\n\n取电池重启后，新保存的声音才会重新加载。临时试听音效会消失，恢复试听前的声音。',
        'en': '{steps}\n\nThe newly saved sound loads only after restarting with the battery removed. A temporary audition sound disappears and the previous sound returns.'},
    'reload.default': {
        'zh-CN': '{steps}\n\n重开后即可在相机上查看外观、拍照和回放，无需在软件中记录完成。',
        'en': '{steps}\n\nAfter restarting, check looks, shooting and playback on the camera; there is nothing to mark complete in the app.'},

    # Driver-step dialog (the log keeps connectionguide's Chinese text)
    'driver.uninstalled_title': {'zh-CN': '驱动卸载步骤已结束', 'en': 'Driver uninstall finished'},
    'driver.uninstalled': {'zh-CN': '请按日志完成重新连接。', 'en': 'Follow the log to reconnect.'},
    'driver.done_title': {'zh-CN': '驱动准备结束，请将相机断电重开', 'en': 'Drivers ready: power-cycle the camera'},
    'driver.step_0e8a': {'zh-CN': '第一阶段 {pid} 驱动已安装。', 'en': 'Stage-one {pid} driver installed. '},
    'driver.step_selected': {'zh-CN': '所选身份的驱动已安装。', 'en': 'Driver for the selected identity installed. '},
    'driver.step_both': {'zh-CN': '两阶段驱动与服务连接已经检查完成。', 'en': 'Two-stage drivers and the service connection are checked. '},
    'driver.done': {
        'zh-CN': ('{step}本步骤没有写入相机固件。\n\n'
                  '1. 确认当前任务已结束，拔掉 USB 和外部供电。\n'
                  '2. 将相机关机，等屏幕和存取灯完全熄灭。\n'
                  '3. 取下电池至少 1 分钟，再装回开机。\n'
                  '4. 选择海量存储模式，接回 USB。\n\n'
                  '只装完 {first} 时，接下来点“准备两阶段驱动并测试连接”；{second} 出现后软件自动安装，'
                  '不要同时操作 Zadig 或在设备管理器抢点安装。完成两阶段检查后再进入后续功能。'),
        'en': ('{step}This step did not write camera firmware.\n\n'
               '1. Make sure the current job has finished; unplug USB and external power.\n'
               '2. Switch the camera off and wait until the screen and access lamp are fully dark.\n'
               '3. Remove the battery for at least 1 minute, then put it back and switch on.\n'
               '4. Choose Mass Storage and reconnect USB.\n\n'
               'If only {first} is installed, click "Prepare drivers and test (automatic)" next; when {second} appears '
               "the app installs it automatically. Don't use Zadig or Device Manager at the same time. "
               'Finish the two-stage check before using other features.')},

    # Startup risk notice. English follows the maintainer's own docs/en/notices.md wording.
    'disclaimer.window_title': {'zh-CN': '使用前请阅读 · A7C II Tools', 'en': 'Read before use · A7C II Tools'},
    'disclaimer.title': {'zh-CN': '使用前，请先了解风险', 'en': 'Before you start, understand the risks'},
    'disclaimer.subtitle': {'zh-CN': '非官方相机研究工具 · 每次启动均需本人确认', 'en': 'Unofficial camera research tool · you must confirm at every launch'},
    'disclaimer.accessible': {'zh-CN': '使用前必读 · 风险与免责声明', 'en': 'Read before use · risks and disclaimer'},
    'disclaimer.summary': {
        'zh-CN': (
            '<p><b>本工具属于非官方独立研究，仅供学习与技术交流，与索尼无隶属、授权或背书关系。</b></p>'
            '<h3 style="font-size:21px;color:#a51524;">重要：可能变砖，且不保证救回</h3>'
            '<p><b>修改相机可能导致无法开机、反复重启、拍摄或回放时崩溃、功能异常或数据丢失，'
            '也可能影响官方更新、保修或维修，甚至需要付费维修或更换主板。</b></p>'
            '<p><b>写入成功、完整读回及离线测试通过，都不代表启动安全或所有模式稳定。'
            '名称、图标等显示资源修改同样存在风险；当前开发版新增功能尚未全部完成实机验收。</b></p>'
            '<p><b>一键恢复不是完整系统重装，不保证能救回相机；备份、相机初始化或官方升级也不保证能够恢复。'
            '出现错误、断连或结果不明时，请停止写入、保留诊断，不要反复点击安装或恢复。</b></p>'
            '<h3 style="font-size:21px;color:#a51524;">禁止一切商用牟利行为</h3>'
            '<p style="font-size:18px;color:#c62828;font-weight:700;"><b>禁止一切商用牟利行为。本人明确反对收费代刷、远程收费安装、倒卖或打包售卖工具、付费解锁、'
            '制作或售卖激活码／加密狗，以及捆绑硬件牟利等行为。本项目免费提供，作者不提供有偿代刷，'
            '也未授权任何人以作者名义开展上述收费业务。</b></p>'
            '<h3 style="font-size:19px;color:#a51524;">严禁冒充官方或作者授权</h3>'
            '<p><b>作者从未授权任何人以作者或索尼官方名义开展收费服务、宣传或承诺保修。'
            '严禁冒充索尼官方、作者本人或授权服务商；第三方收费不代表作者参与、认可、背书或担保。</b></p>'
            '<p><b>仅操作本人合法持有或已获机主明确授权的设备；请妥善备份重要数据。'
            '如无法承担设备损坏与维修风险，请退出。</b></p>'
            '<p><b>本发行版的项目原创代码采用标准 PolyForm Noncommercial License 1.0.0。第三方及旧版许可分别保留；'
            '本声明不排除法律禁止免除的责任。</b></p>'),
        'en': (
            '<p><b>This is unofficial, independent research for learning and technical discussion only. '
            'It is not affiliated with, authorized or endorsed by Sony.</b></p>'
            '<h3 style="font-size:21px;color:#a51524;">Important: the camera may be bricked, and recovery is not guaranteed</h3>'
            '<p><b>Modifications can cause boot failure, repeated restarts, crashes during capture or playback, '
            'malfunctions or data loss. They may affect official updates, warranty or repairs, and may require '
            'paid repair or mainboard replacement.</b></p>'
            '<p><b>Successful writes, complete readback and passing offline tests do not establish boot safety or '
            'stability in every mode. Name, icon and other display-resource changes also carry risks. New '
            'development-version features have not all completed physical camera acceptance.</b></p>'
            '<p><b>One-click recovery is not a complete system reinstallation and may not recover the camera. '
            'Backups, camera initialization and official updates do not guarantee recovery either. On an error, '
            'disconnect or unknown result, stop writing, preserve diagnostics and do not repeatedly start '
            'installation or recovery.</b></p>'
            '<h3 style="font-size:21px;color:#a51524;">No commercial use or profit-making</h3>'
            '<p style="font-size:18px;color:#c62828;font-weight:700;"><b>All commercial use and profit-making are '
            'prohibited. The author explicitly opposes paid flashing, paid remote installation, resale or paid '
            'bundles of the tool, paid unlocking, selling activation keys/dongles, and hardware bundles for profit. '
            'This project is provided free of charge. The author offers no paid flashing service and has not '
            "authorized anyone to offer these paid services in the author's name.</b></p>"
            '<h3 style="font-size:19px;color:#a51524;">Do not impersonate Sony or claim author authorization</h3>'
            '<p><b>The author has never authorized anyone to offer paid services, advertise or promise warranty '
            "coverage in the author's or Sony's official name. Do not impersonate Sony, the author or an authorized "
            'service provider. Third-party fees imply no author involvement, approval, endorsement or guarantee.</b></p>'
            '<p><b>Only operate a device you lawfully own or for which the lawful owner has given explicit permission. '
            'Back up important data. If you cannot accept the risk of device damage and repair, exit.</b></p>'
            '<p><b>Original project code in this distribution uses the standard PolyForm Noncommercial License 1.0.0. '
            'Third-party and legacy licenses are retained separately. This statement does not exclude liability '
            'that cannot lawfully be excluded.</b></p>')},
    'disclaimer.agree': {'zh-CN': '我已阅读并接受', 'en': 'I have read and accept the'},
    'disclaimer.terms_link': {'zh-CN': '<a href="terms">《风险告知与使用声明》</a>', 'en': '<a href="terms">Risk notice and use statement</a>'},
    'disclaimer.decline': {'zh-CN': '不同意，退出', 'en': 'Decline and exit'},
    'disclaimer.accept': {'zh-CN': '接受并进入', 'en': 'Accept and continue'},
    'disclaimer.terms_title': {'zh-CN': '风险告知与使用声明 · 全文', 'en': 'Risk notice and use statement · full text'},
    'disclaimer.terms_close': {'zh-CN': '关闭全文，返回确认', 'en': 'Close and return to confirmation'},
    # Section heading in docs/<language>/notices.md that the full-text dialog starts from.
    'disclaimer.terms_heading': {'zh-CN': '## 风险告知与使用声明', 'en': '## Risk notice and use statement'},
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
    if isinstance(setter, str):
        # A widget shows one text per setter: rebinding (or setting a literal)
        # replaces the earlier binding instead of fighting it on retranslate.
        _bindings[:] = [b for b in _bindings if not (b[0] is widget and b[1] == setter)]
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
