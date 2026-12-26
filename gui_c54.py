"""Zero-dependency bilingual Win32 GUI installer & diagnostics launcher for AutoRoad.

Runs directly under the officially signed embedded Python 3.14 runtime (`runtime\\pythonw.exe`)
using only Python's standard library and native Win32 controls (user32/gdi32/comctl32).
Safe to import and unit-test on non-Windows platforms.
"""
from dataclasses import dataclass
from pathlib import Path
import ctypes
import os
import queue
import subprocess
import sys
import threading
import traceback
import webbrowser

import i18n_c54 as i18n
import logger_c24
import setup_c21
from catalog_c20 import LIMIT as ROAD_LIMIT
from profiles_c20 import LEVELS

DISPLAY_VERSION = i18n.DISPLAY_VERSION
ISSUES_URL = i18n.ISSUES_URL
REPO_URL = i18n.REPO_URL

LANG_CHOICES = ('en', 'zh')
LANG_LABELS = ('English', '简体中文')
ZH_LCIDS = frozenset({0x0804, 0x0404, 0x0C04, 0x1004, 0x1404})

GUI_ACTIONS = (
    setup_c21.INSTALL,
    setup_c21.RECORD,
    setup_c21.EXPORT,
    setup_c21.RESTORE,
)

PLAY_SINGLE, PLAY_COOP = 0, 1
DIFF_NORMAL, DIFF_EASY, DIFF_MANUAL = 0, 1, 2

STRINGS = {
    'en': {
        'window_title': f'AutoRoad {DISPLAY_VERSION} · Setup & Diagnostics',
        'lang_label': 'Language:',
        'beta_banner': (
            'Beta release · Single-player tested; Co-op tested with 2 players only · '
            'Back up saves first · Issues: github.com/FMlag/RoadCraft-AutoRoad/issues'
        ),
        'action_label': 'Action',
        'action_install': 'Install or Upgrade  —  Keep stock backup; restore anytime',
        'action_record': 'Record Game Log  —  Click Run, then launch RoadCraft from Steam',
        'action_export': 'Export Diagnostics  —  Save a .zip report to Desktop (no saves/IDs)',
        'action_restore': 'Restore Stock  —  Back up saves and restore original game files',
        'map_label': 'Campaign Map',
        'all_maps': f'All {len(LEVELS)} Maps (Recommended)',
        'play_mode_label': 'Game Mode',
        'play_single': 'Single-player',
        'play_coop': 'Co-op Experimental (2P tested)',
        'diff_label': 'Crew & Difficulty (changeable in-game)',
        'diff_normal': 'Auto Crew · Normal',
        'diff_easy': 'Auto Crew · Easy (Auto-carry & Sand)',
        'diff_manual': 'Manual Dispatch · Normal',
        'diff_coop_note': 'Host controls difficulty in-game (Maps 02–14)',
        'free_check': 'Advanced: Free Construction (Single-player only; terrain edits cannot be undone by restore)',
        'shortcut_check': 'Create Desktop Log Shortcut (optional)',
        'edit_names_btn': 'Edit Road Names...',
        'footer_hint': (
            f'Road names: up to {ROAD_LIMIT} lines (re-install after editing). '
            'Stop all AutoRoad trucks, save, and exit before first install or restore. '
            'In Co-op, all players must match map, version, and road names.'
        ),
        'log_label': 'Live Output',
        'run_btn': 'Run',
        'running_btn': 'Running...',
        'issues_btn': 'Open GitHub Issues',
        'close_btn': 'Close',
        'status_detecting': 'Detecting RoadCraft installation...',
        'status_ready': 'Ready.',
        'status_running': 'Running task... Do not launch RoadCraft until finished.',
        'status_record_wait': 'Recording game log... Launch RoadCraft from Steam; diagnostics will export after exit.',
        'status_done': 'Completed successfully.',
        'status_failed': 'Task did not complete. Check the log below.',
        'err_title': 'Invalid Selection',
        'err_coop_free': 'Co-op mode does not support Free Construction. Uncheck Free Construction or switch to Single-player.',
        'err_coop_map01': 'Co-op mode requires All Maps (covers 02–14) or a single map from 02 to 14. Map 01 is single-player only.',
        'confirm_free_title': 'Confirm Free Construction',
        'confirm_free_body': (
            'Free Construction is a single-player advanced option that disables terrain protection across all maps.\n\n'
            'Terrain changes saved in your campaign CANNOT be reverted by restoring stock files.\n\n'
            'Back up your saves first. Continue with Free Construction?'
        ),
        'confirm_map_change_title': 'Confirm Configuration Change',
        'confirm_map_change_body': (
            'This will change your current installation:\n\n'
            '{current}\n\n'
            'New selection: {target}\n\n'
            'Unfinished AutoRoad roads on other maps will not appear when switching to a single map. Continue?'
        ),
        'confirm_close_busy_title': 'Operation in Progress',
        'confirm_close_busy_body': 'An install or restore operation is running. Wait for it to finish so game files stay consistent.',
        'confirm_stop_record_title': 'Stop Recording?',
        'confirm_stop_record_body': 'Game log recording is still active. Stop recording and close this window?',
        'result_ok_title': 'AutoRoad · Completed',
        'result_fail_title': 'AutoRoad · Action Failed',
        'result_fail_footer': f'\n\nYou can export a diagnostics .zip and report issues at:\n{ISSUES_URL}',
        'cmd_start': '>>> Running: {cmd}',
        'cmd_exit': '>>> Exit code: {code}',
    },
    'zh': {
        'window_title': f'AutoRoad {DISPLAY_VERSION} · 安装与诊断工具',
        'lang_label': '语言：',
        'beta_banner': (
            '公开测试版 · 单人已测试；联机仅实测 2 人正常 · '
            '操作前请先备份存档 · 问题反馈：github.com/FMlag/RoadCraft-AutoRoad/issues'
        ),
        'action_label': '操作',
        'action_install': '安装或升级  —  自动保留原版备份，可随时还原',
        'action_record': '记录游戏日志  —  先点执行，再从 Steam 启动游戏，退游自动导出诊断包',
        'action_export': '导出诊断包  —  打包到桌面用于反馈问题（不含存档和账号）',
        'action_restore': '还原原版  —  先备份当前存档，再恢复原版游戏文件',
        'map_label': '战役地图',
        'all_maps': f'全部 {len(LEVELS)} 张地图（推荐）',
        'play_mode_label': '游戏模式',
        'play_single': '单人模式',
        'play_coop': '联机增强（实验 · 仅实测 2 人）',
        'diff_label': '车队与难度（游戏内可随时修改）',
        'diff_normal': '自动车队 · 普通',
        'diff_easy': '自动车队 · 简单（自动传送和补沙）',
        'diff_manual': '手动派工 · 普通',
        'diff_coop_note': '联机模式由房主在游戏内控制难度（覆盖 02–14 图）',
        'free_check': '高级：自由施工（仅限单人；影响全部地图，还原原版不会复原已改地形）',
        'shortcut_check': '创建桌面录日志快捷方式（可选）',
        'edit_names_btn': '编辑道路名称…',
        'footer_hint': (
            f'道路名称每行一条，最多 {ROAD_LIMIT} 行（保存后重新安装生效）。'
            '首次安装或还原原版前请先让模组车辆停工、保存并退出游戏；联机时所有人的地图、版本和道路名称必须一致。'
        ),
        'log_label': '实时日志',
        'run_btn': '执行',
        'running_btn': '正在执行…',
        'issues_btn': '前往 GitHub 反馈',
        'close_btn': '关闭',
        'status_detecting': '正在检测 RoadCraft 安装状态…',
        'status_ready': '就绪。',
        'status_running': '正在执行操作，请勿启动游戏…',
        'status_record_wait': '正在记录游戏日志… 请从 Steam 启动 RoadCraft，退出游戏后会自动导出诊断包。',
        'status_done': '执行完成。',
        'status_failed': '操作未完成，请查看下方日志。',
        'err_title': '选项冲突',
        'err_coop_free': '联机模式不支持自由施工。请取消勾选“自由施工”或切换为单人模式。',
        'err_coop_map01': '联机模式请选择“全部地图”（覆盖 02–14 图）或 02 至 14 单张地图，01 图仅支持单人。',
        'confirm_free_title': '确认启用自由施工',
        'confirm_free_body': (
            '“自由施工”是单人高级选项，会放开所有地图的地形保护区。\n\n'
            '存档中已经修改的地形无法通过“还原原版”撤销。\n\n'
            '建议先备份存档。确认启用自由施工吗？'
        ),
        'confirm_map_change_title': '确认更换地图配置',
        'confirm_map_change_body': (
            '这会更换当前安装配置：\n\n'
            '{current}\n\n'
            '更换为：{target}\n\n'
            '切换到单张地图后，其他地图上未完工的模组道路将不再显示。确认更换？'
        ),
        'confirm_close_busy_title': '操作正在进行中',
        'confirm_close_busy_body': '当前正在安装或还原游戏文件，请等待完成再关闭窗口，以免文件不一致。',
        'confirm_stop_record_title': '停止记录日志？',
        'confirm_stop_record_body': '当前正在记录游戏日志。确认停止记录并关闭窗口吗？',
        'result_ok_title': 'AutoRoad · 执行完成',
        'result_fail_title': 'AutoRoad · 操作未完成',
        'result_fail_footer': f'\n\n可选择“导出诊断包”并附带 .zip 到 GitHub 反馈：\n{ISSUES_URL}',
        'cmd_start': '>>> 正在运行：{cmd}',
        'cmd_exit': '>>> 退出码：{code}',
    },
}


@dataclass
class GuiState:
    lang: str = 'en'
    action: int = setup_c21.INSTALL
    map_index: int = 0
    play_mode: int = PLAY_SINGLE
    difficulty: int = DIFF_NORMAL
    free_build: bool = False
    shortcut: bool = False


def get_strings(lang=None):
    return STRINGS[i18n.normalize(lang) if lang is not None else i18n.current()]


def _query_windows_ui_lang():
    if os.name != 'nt':
        return None
    try:
        fn = ctypes.windll.kernel32.GetUserDefaultUILanguage
        fn.restype = ctypes.c_uint16
        return int(fn())
    except Exception:
        return None


def detect_system_lang(lcid=None):
    """Detect default GUI language. 0x0804 / 0x0404 (and Chinese locales) -> 'zh', else 'en'."""
    if lcid is not None:
        return 'zh' if int(lcid) in ZH_LCIDS else 'en'
    env = os.environ.get('AUTOROAD_LANG')
    if env:
        return i18n.normalize(env)
    win_lcid = _query_windows_ui_lang()
    if win_lcid is not None:
        return 'zh' if win_lcid in ZH_LCIDS else 'en'
    return 'en'


def map_choices(lang='en'):
    s = get_strings(lang)
    items = [s['all_maps']]
    for code, level in LEVELS.items():
        title = level[10:].replace('_', ' ').title()
        items.append(f'{code}  {title}')
    return items


def action_choices(lang='en'):
    s = get_strings(lang)
    return [
        s['action_install'],
        s['action_record'],
        s['action_export'],
        s['action_restore'],
    ]


def play_mode_choices(lang='en'):
    s = get_strings(lang)
    return [s['play_single'], s['play_coop']]


def difficulty_choices(lang='en'):
    s = get_strings(lang)
    return [s['diff_normal'], s['diff_easy'], s['diff_manual']]


def resolve_setup_mode(play_mode, difficulty):
    """Map GUI (play_mode, difficulty) to setup_c21.MODES index (0=manual,1=relay,2=test,3=coop)."""
    if play_mode == PLAY_COOP:
        return setup_c21.MODES.index('coop')
    mapping = {
        DIFF_NORMAL: setup_c21.MODES.index('relay'),
        DIFF_EASY: setup_c21.MODES.index('test'),
        DIFF_MANUAL: setup_c21.MODES.index('manual'),
    }
    if difficulty not in mapping:
        raise ValueError(f'Unknown difficulty index: {difficulty}')
    return mapping[difficulty]


def decompose_setup_mode(mode_index):
    """Map setup_c21.MODES index back to GUI (play_mode, difficulty)."""
    mode = setup_c21.MODES[mode_index] if 0 <= mode_index < len(setup_c21.MODES) else 'relay'
    if mode == 'coop':
        return PLAY_COOP, DIFF_NORMAL
    if mode == 'test':
        return PLAY_SINGLE, DIFF_EASY
    if mode == 'manual':
        return PLAY_SINGLE, DIFF_MANUAL
    return PLAY_SINGLE, DIFF_NORMAL


def apply_probe_to_state(state, probe_info):
    """Pre-fill map/mode/free from an existing installation probe without forcing shortcut on."""
    if not probe_info or not probe_info.get('installed'):
        return state
    state.map_index = int(probe_info.get('pick', 0))
    play_mode, difficulty = decompose_setup_mode(int(probe_info.get('mode', 1)))
    state.play_mode = play_mode
    state.difficulty = difficulty
    state.free_build = bool(probe_info.get('free', 0)) and play_mode == PLAY_SINGLE
    return state


def resolve_console_python(executable=None):
    """Prefer console python.exe over pythonw.exe for capturing subprocess output streams."""
    py = Path(executable) if executable is not None else Path(sys.executable)
    if py.name.lower() == 'pythonw.exe':
        sibling = py.with_name('python.exe')
        if sibling.is_file():
            return sibling
    return py


def validate_state(state):
    """Validate GUI selections before running. Returns a list of localized error strings."""
    lang = i18n.normalize(state.lang)
    s = get_strings(lang)
    errors = []
    if state.action in (setup_c21.INSTALL, setup_c21.CHECK):
        if state.play_mode == PLAY_COOP:
            if state.free_build:
                errors.append(s['err_coop_free'])
            if state.map_index == 1:
                errors.append(s['err_coop_map01'])
    return errors


def confirmations_needed(state, probe_info=None):
    """Return list of (title, body) confirmation dialogs required before executing state."""
    lang = i18n.normalize(state.lang)
    s = get_strings(lang)
    prompts = []
    if state.action == setup_c21.INSTALL:
        if probe_info and probe_info.get('known'):
            old_map = int(probe_info.get('map', 0))
            if state.map_index != old_map and state.map_index != 0:
                maps = map_choices(lang)
                modes = setup_c21.mode_names(lang)
                mode_idx = resolve_setup_mode(state.play_mode, state.difficulty)
                target = f'{maps[state.map_index]} / {modes[mode_idx]}'
                prompts.append((
                    s['confirm_map_change_title'],
                    s['confirm_map_change_body'].format(
                        current=probe_info.get('text', ''),
                        target=target,
                    ),
                ))
        if state.free_build and state.play_mode == PLAY_SINGLE:
            prompts.append((s['confirm_free_title'], s['confirm_free_body']))
    return prompts


def build_command(state, *, python_exe=None, src_dir=None):
    """Build ordered list of subprocess command argv lists for the selected GUI state."""
    py = str(resolve_console_python(python_exe))
    base = Path(src_dir) if src_dir is not None else Path(__file__).resolve().parent
    lang = i18n.normalize(state.lang)
    setup_script = str(base / 'setup_c21.py')
    logger_script = str(base / 'logger_c24.py')

    if state.action == setup_c21.RECORD:
        return [
            [py, '-X', 'utf8', '-B', logger_script, '--lang', lang],
            [py, '-X', 'utf8', '-B', setup_script, str(setup_c21.EXPORT), '0', '0', '0', '--lang', lang],
        ]
    if state.action == setup_c21.EXPORT:
        return [
            [py, '-X', 'utf8', '-B', setup_script, str(setup_c21.EXPORT), '0', '0', '0', '--lang', lang],
        ]
    if state.action == setup_c21.RESTORE:
        return [
            [py, '-X', 'utf8', '-B', setup_script, str(setup_c21.RESTORE), '0', '0', '0', '--lang', lang],
        ]
    mode_idx = resolve_setup_mode(state.play_mode, state.difficulty)
    free_flag = 1 if (state.free_build and state.play_mode == PLAY_SINGLE) else 0
    shortcut_flag = 1 if (state.action == setup_c21.INSTALL and state.shortcut) else 0
    return [[
        py, '-X', 'utf8', '-B', setup_script,
        str(state.action),
        str(state.map_index),
        str(mode_idx),
        str(free_flag),
        '--lang', lang,
        '--shortcut', str(shortcut_flag),
    ]]


def open_issues_url():
    if os.name == 'nt':
        os.startfile(ISSUES_URL)
    else:
        webbrowser.open(ISSUES_URL)


def open_road_names():
    path = setup_c21.names_file(logger_c24.folders()[0])
    if os.name == 'nt':
        os.startfile(str(path))
    return path


# ---------------------------------------------------------------------------
# Native Win32 GUI (loaded only on Windows when running the desktop installer)
# ---------------------------------------------------------------------------

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_SETFONT = 0x0030
WM_COMMAND = 0x0111
WM_CTLCOLORSTATIC = 0x0138
WM_APP_LOG = 0x8001
WM_APP_DONE = 0x8002

WS_OVERLAPPED = 0x00000000
WS_CAPTION = 0x00C00000
WS_SYSMENU = 0x00080000
WS_MINIMIZEBOX = 0x00020000
WS_VISIBLE = 0x10000000
WS_CHILD = 0x40000000
WS_TABSTOP = 0x00010000
WS_VSCROLL = 0x00200000
WS_BORDER = 0x00800000
WS_EX_CLIENTEDGE = 0x00000200

BS_PUSHBUTTON = 0x00000000
BS_DEFPUSHBUTTON = 0x00000001
BS_AUTOCHECKBOX = 0x00000003
BM_GETCHECK = 0x00F0
BM_SETCHECK = 0x00F1
BST_UNCHECKED = 0
BST_CHECKED = 1

CBS_DROPDOWNLIST = 0x0003
CB_ADDSTRING = 0x0143
CB_RESETCONTENT = 0x014B
CB_GETCURSEL = 0x0147
CB_SETCURSEL = 0x014E
CBN_SELCHANGE = 1

ES_MULTILINE = 0x0004
ES_AUTOVSCROLL = 0x0040
ES_READONLY = 0x0800
EM_SETSEL = 0x00B1
EM_REPLACESEL = 0x00C2
EM_SCROLLCARET = 0x00B7

SS_LEFT = 0x00000000
SS_NOPREFIX = 0x00000080
SS_CENTERIMAGE = 0x00000200

SW_SHOW = 5
COLOR_BTNFACE = 15
IDC_ARROW = 32512
TRANSPARENT = 1
CLEARTYPE_QUALITY = 5
FW_NORMAL = 400
FW_SEMIBOLD = 600
DEFAULT_CHARSET = 1
SPI_GETWORKAREA = 0x0030
CREATE_NO_WINDOW = 0x08000000

MB_OK = 0x00000000
MB_YESNO = 0x00000004
MB_ICONERROR = 0x00000010
MB_ICONQUESTION = 0x00000020
MB_ICONWARNING = 0x00000030
MB_ICONINFORMATION = 0x00000040
MB_DEFBUTTON2 = 0x00000100
IDYES = 6

ID_LANG = 101
ID_ACTION = 102
ID_MAP = 103
ID_PLAY_MODE = 104
ID_DIFF = 105
ID_FREE = 106
ID_SHORTCUT = 107
ID_EDIT_NAMES = 108
ID_RUN = 109
ID_ISSUES = 110
ID_CLOSE = 111
ID_LOG = 112


class Win32App:
    """Native Windows desktop installer powered by user32/gdi32/comctl32 via ctypes."""

    def __init__(self, initial_lang=None):
        if os.name != 'nt':
            raise RuntimeError('Win32App requires Windows')
        from ctypes import wintypes as w
        self.w = w
        self.user32 = ctypes.WinDLL('user32', use_last_error=True)
        self.gdi32 = ctypes.WinDLL('gdi32', use_last_error=True)
        self.kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
        self.comctl32 = ctypes.WinDLL('comctl32', use_last_error=True)
        self._bind_win32()
        self._enable_dpi_awareness()
        self._init_common_controls()

        lang = i18n.normalize(initial_lang) if initial_lang else detect_system_lang()
        self.state = GuiState(lang=lang)
        self.probe_info = None
        self.hwnd = None
        self.controls = {}
        self.fonts = {}
        self.brushes = {}
        self.busy = False
        self.current_proc = None
        self.log_queue = queue.Queue()
        self._last_output_lines = []
        self._wndproc_ref = None

    def _bind_win32(self):
        w = self.w
        LRESULT = ctypes.c_ssize_t
        WPARAM = ctypes.c_size_t
        LPARAM = ctypes.c_ssize_t
        self.LRESULT, self.WPARAM, self.LPARAM = LRESULT, WPARAM, LPARAM
        self.WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, WPARAM, LPARAM)

        class WNDCLASSEXW(ctypes.Structure):
            _fields_ = [
                ('cbSize', w.UINT), ('style', w.UINT), ('lpfnWndProc', self.WNDPROC),
                ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
                ('hInstance', w.HINSTANCE), ('hIcon', w.HICON), ('hCursor', w.HCURSOR),
                ('hbrBackground', w.HBRUSH), ('lpszMenuName', w.LPCWSTR),
                ('lpszClassName', w.LPCWSTR), ('hIconSm', w.HICON),
            ]

        class INITCOMMONCONTROLSEX(ctypes.Structure):
            _fields_ = [('dwSize', w.DWORD), ('dwICC', w.DWORD)]

        self.WNDCLASSEXW = WNDCLASSEXW
        self.INITCOMMONCONTROLSEX = INITCOMMONCONTROLSEX

        u, g, k, c = self.user32, self.gdi32, self.kernel32, self.comctl32
        def sig(dll, name, res, *args):
            fn = getattr(dll, name)
            fn.restype, fn.argtypes = res, args
            return fn

        self.GetModuleHandleW = sig(k, 'GetModuleHandleW', w.HMODULE, w.LPCWSTR)
        self.InitCommonControlsEx = sig(c, 'InitCommonControlsEx', w.BOOL, ctypes.POINTER(INITCOMMONCONTROLSEX))
        self.LoadCursorW = sig(u, 'LoadCursorW', w.HCURSOR, w.HINSTANCE, w.LPCWSTR)
        self.RegisterClassExW = sig(u, 'RegisterClassExW', w.ATOM, ctypes.POINTER(WNDCLASSEXW))
        self.CreateWindowExW = sig(
            u, 'CreateWindowExW', w.HWND,
            w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID,
        )
        self.DefWindowProcW = sig(u, 'DefWindowProcW', LRESULT, w.HWND, w.UINT, WPARAM, LPARAM)
        self.ShowWindow = sig(u, 'ShowWindow', w.BOOL, w.HWND, ctypes.c_int)
        self.UpdateWindow = sig(u, 'UpdateWindow', w.BOOL, w.HWND)
        self.DestroyWindow = sig(u, 'DestroyWindow', w.BOOL, w.HWND)
        self.PostQuitMessage = sig(u, 'PostQuitMessage', None, ctypes.c_int)
        self.GetMessageW = sig(u, 'GetMessageW', w.BOOL, ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT)
        self.TranslateMessage = sig(u, 'TranslateMessage', w.BOOL, ctypes.POINTER(w.MSG))
        self.DispatchMessageW = sig(u, 'DispatchMessageW', LRESULT, ctypes.POINTER(w.MSG))
        self.IsDialogMessageW = sig(u, 'IsDialogMessageW', w.BOOL, w.HWND, ctypes.POINTER(w.MSG))
        self.SendMessageW = sig(u, 'SendMessageW', LRESULT, w.HWND, w.UINT, WPARAM, LPARAM)
        self.PostMessageW = sig(u, 'PostMessageW', w.BOOL, w.HWND, w.UINT, WPARAM, LPARAM)
        self.SetWindowTextW = sig(u, 'SetWindowTextW', w.BOOL, w.HWND, w.LPCWSTR)
        self.EnableWindow = sig(u, 'EnableWindow', w.BOOL, w.HWND, w.BOOL)
        self.InvalidateRect = sig(u, 'InvalidateRect', w.BOOL, w.HWND, ctypes.POINTER(w.RECT), w.BOOL)
        self.MessageBoxW = sig(u, 'MessageBoxW', ctypes.c_int, w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT)
        self.SystemParametersInfoW = sig(u, 'SystemParametersInfoW', w.BOOL, w.UINT, w.UINT, w.LPVOID, w.UINT)
        self.GetDC = sig(u, 'GetDC', w.HDC, w.HWND)
        self.ReleaseDC = sig(u, 'ReleaseDC', ctypes.c_int, w.HWND, w.HDC)

        self.GetDeviceCaps = sig(g, 'GetDeviceCaps', ctypes.c_int, w.HDC, ctypes.c_int)
        self.CreateFontW = sig(
            g, 'CreateFontW', w.HFONT,
            ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.LPCWSTR,
        )
        self.CreateSolidBrush = sig(g, 'CreateSolidBrush', w.HBRUSH, w.COLORREF)
        self.DeleteObject = sig(g, 'DeleteObject', w.BOOL, w.HGDIOBJ)
        self.SetBkMode = sig(g, 'SetBkMode', ctypes.c_int, w.HDC, ctypes.c_int)
        self.SetBkColor = sig(g, 'SetBkColor', w.COLORREF, w.HDC, w.COLORREF)
        self.SetTextColor = sig(g, 'SetTextColor', w.COLORREF, w.HDC, w.COLORREF)

    def _enable_dpi_awareness(self):
        try:
            fn = self.user32.SetProcessDpiAwarenessContext
            fn.restype = self.w.BOOL
            fn.argtypes = [ctypes.c_void_p]
            if not fn(ctypes.c_void_p(-4)):  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
                self.user32.SetProcessDPIAware()
        except Exception:
            try:
                self.user32.SetProcessDPIAware()
            except Exception:
                pass

    def _init_common_controls(self):
        icc = self.INITCOMMONCONTROLSEX()
        icc.dwSize = ctypes.sizeof(icc)
        icc.dwICC = 0x000040FF  # ICC_STANDARD_CLASSES | ICC_WIN95_CLASSES
        self.InitCommonControlsEx(ctypes.byref(icc))

    def _dpi(self):
        hdc = self.GetDC(None)
        try:
            return self.GetDeviceCaps(hdc, 88) or 96  # LOGPIXELSX
        finally:
            if hdc:
                self.ReleaseDC(None, hdc)

    def _s(self, px):
        return max(1, round(px * self.scale))

    def _make_font(self, pt, face, weight=FW_NORMAL):
        height = -round(pt * self.dpi / 72.0)
        return self.CreateFontW(
            height, 0, 0, 0, weight, 0, 0, 0,
            DEFAULT_CHARSET, 0, 0, CLEARTYPE_QUALITY, 0, face,
        )

    def _rebuild_fonts(self):
        for hf in self.fonts.values():
            if hf:
                self.DeleteObject(hf)
        face = 'Microsoft YaHei UI' if self.state.lang == 'zh' else 'Segoe UI'
        self.fonts = {
            'ui': self._make_font(9.5, face, FW_NORMAL),
            'bold': self._make_font(9.5, face, FW_SEMIBOLD),
            'small': self._make_font(8.5, face, FW_NORMAL),
            'mono': self._make_font(9.0, 'Consolas', FW_NORMAL),
        }
        for key, hwnd in self.controls.items():
            if key == 'banner':
                hf = self.fonts['bold']
            elif key == 'log':
                hf = self.fonts['mono']
            elif key in ('footer_hint', 'status'):
                hf = self.fonts['small']
            else:
                hf = self.fonts['ui']
            self.SendMessageW(hwnd, WM_SETFONT, hf, 1)

    def _create_ctrl(self, cls, text, style, x, y, w_px, h_px, ctrl_id=0, ex_style=0):
        return self.CreateWindowExW(
            ex_style, cls, text, WS_CHILD | WS_VISIBLE | style,
            self._s(x), self._s(y), self._s(w_px), self._s(h_px),
            self.hwnd, ctypes.c_void_p(ctrl_id), self.hinst, None,
        )

    def _set_combo_items(self, hwnd, items, selected_index=0):
        self.SendMessageW(hwnd, CB_RESETCONTENT, 0, 0)
        for text in items:
            buf = ctypes.create_unicode_buffer(text)
            self.SendMessageW(hwnd, CB_ADDSTRING, 0, ctypes.addressof(buf))
        if items:
            idx = max(0, min(selected_index, len(items) - 1))
            self.SendMessageW(hwnd, CB_SETCURSEL, idx, 0)

    def _get_combo_sel(self, hwnd):
        idx = int(self.SendMessageW(hwnd, CB_GETCURSEL, 0, 0))
        return max(0, idx)

    def _get_check(self, hwnd):
        return int(self.SendMessageW(hwnd, BM_GETCHECK, 0, 0)) == BST_CHECKED

    def _set_check(self, hwnd, checked):
        self.SendMessageW(hwnd, BM_SETCHECK, BST_CHECKED if checked else BST_UNCHECKED, 0)

    def _append_log(self, text):
        if not text:
            return
        norm = text.replace('\r\n', '\n').replace('\n', '\r\n')
        edit = self.controls['log']
        end_pos = 0x7FFFFFFF
        self.SendMessageW(edit, EM_SETSEL, end_pos, end_pos)
        buf = ctypes.create_unicode_buffer(norm)
        self.SendMessageW(edit, EM_REPLACESEL, 0, ctypes.addressof(buf))
        self.SendMessageW(edit, EM_SCROLLCARET, 0, 0)

    def _refresh_probe(self):
        try:
            self.probe_info = setup_c21.probe(lang=self.state.lang)
            text = self.probe_info.get('text', '')
        except Exception as e:
            self.probe_info = None
            text = str(e)
        self.SetWindowTextW(self.controls['status'], text)

    def _refresh_texts(self):
        s = get_strings(self.state.lang)
        self._rebuild_fonts()
        self.SetWindowTextW(self.hwnd, s['window_title'])
        self.SetWindowTextW(self.controls['lang_label'], s['lang_label'])
        self.SetWindowTextW(self.controls['banner'], '  ' + s['beta_banner'])
        self.SetWindowTextW(self.controls['action_label'], s['action_label'])
        self.SetWindowTextW(self.controls['map_label'], s['map_label'])
        self.SetWindowTextW(self.controls['play_mode_label'], s['play_mode_label'])
        self.SetWindowTextW(self.controls['diff_label'], s['diff_label'])
        self.SetWindowTextW(self.controls['free'], s['free_check'])
        self.SetWindowTextW(self.controls['shortcut'], s['shortcut_check'])
        self.SetWindowTextW(self.controls['edit_names'], s['edit_names_btn'])
        self.SetWindowTextW(self.controls['footer_hint'], s['footer_hint'])
        self.SetWindowTextW(self.controls['log_label'], s['log_label'])
        self.SetWindowTextW(self.controls['run'], s['running_btn'] if self.busy else s['run_btn'])
        self.SetWindowTextW(self.controls['issues'], s['issues_btn'])
        self.SetWindowTextW(self.controls['close'], s['close_btn'])

        action_pos = GUI_ACTIONS.index(self.state.action) if self.state.action in GUI_ACTIONS else 0
        self._set_combo_items(self.controls['action'], action_choices(self.state.lang), action_pos)
        self._set_combo_items(self.controls['map'], map_choices(self.state.lang), self.state.map_index)
        self._set_combo_items(self.controls['play_mode'], play_mode_choices(self.state.lang), self.state.play_mode)
        self._set_combo_items(self.controls['diff'], difficulty_choices(self.state.lang), self.state.difficulty)
        self._refresh_probe()
        self._sync_enabled_states()
        self.InvalidateRect(self.hwnd, None, True)

    def _sync_enabled_states(self):
        is_install = self.state.action == setup_c21.INSTALL
        is_single = self.state.play_mode == PLAY_SINGLE
        if not is_single and self.state.free_build:
            self.state.free_build = False
            self._set_check(self.controls['free'], False)

        en = not self.busy
        self.EnableWindow(self.controls['lang'], en)
        self.EnableWindow(self.controls['action'], en)
        self.EnableWindow(self.controls['map'], en and is_install)
        self.EnableWindow(self.controls['play_mode'], en and is_install)
        self.EnableWindow(self.controls['diff'], en and is_install and is_single)
        self.EnableWindow(self.controls['free'], en and is_install and is_single)
        self.EnableWindow(self.controls['shortcut'], en and is_install)
        self.EnableWindow(self.controls['edit_names'], en)
        self.EnableWindow(self.controls['run'], en)

    def _sync_state_from_controls(self):
        act_idx = self._get_combo_sel(self.controls['action'])
        self.state.action = GUI_ACTIONS[act_idx] if 0 <= act_idx < len(GUI_ACTIONS) else setup_c21.INSTALL
        self.state.map_index = self._get_combo_sel(self.controls['map'])
        self.state.play_mode = self._get_combo_sel(self.controls['play_mode'])
        self.state.difficulty = self._get_combo_sel(self.controls['diff'])
        self.state.free_build = self._get_check(self.controls['free'])
        self.state.shortcut = self._get_check(self.controls['shortcut'])

    def _run_clicked(self):
        self._sync_state_from_controls()
        s = get_strings(self.state.lang)
        errors = validate_state(self.state)
        if errors:
            self.MessageBoxW(self.hwnd, '\n\n'.join(errors), s['err_title'], MB_OK | MB_ICONWARNING)
            return
        for title, body in confirmations_needed(self.state, self.probe_info):
            ans = self.MessageBoxW(self.hwnd, body, title, MB_YESNO | MB_DEFBUTTON2 | MB_ICONWARNING)
            if ans != IDYES:
                return

        commands = build_command(self.state)
        self.busy = True
        self._last_output_lines = []
        self.SetWindowTextW(self.controls['run'], s['running_btn'])
        self._sync_enabled_states()
        status_msg = s['status_record_wait'] if self.state.action == setup_c21.RECORD else s['status_running']
        self._append_log(f'\n=== {status_msg} ===\n')

        worker = threading.Thread(target=self._worker_run, args=(commands, self.state.lang), daemon=True)
        worker.start()

    def _worker_run(self, commands, lang):
        s = get_strings(lang)
        final_rc = 0
        try:
            for cmd in commands:
                self.log_queue.put(s['cmd_start'].format(cmd=' '.join(cmd)) + '\n')
                self.PostMessageW(self.hwnd, WM_APP_LOG, 0, 0)
                proc = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    bufsize=1,
                    creationflags=CREATE_NO_WINDOW,
                )
                self.current_proc = proc
                assert proc.stdout is not None
                for line in proc.stdout:
                    self._last_output_lines.append(line.rstrip('\r\n'))
                    self.log_queue.put(line)
                    self.PostMessageW(self.hwnd, WM_APP_LOG, 0, 0)
                rc = proc.wait()
                self.current_proc = None
                self.log_queue.put(s['cmd_exit'].format(code=rc) + '\n')
                self.PostMessageW(self.hwnd, WM_APP_LOG, 0, 0)
                if rc != 0:
                    final_rc = rc
                    break
        except Exception as e:
            final_rc = 1
            self.log_queue.put(f'ERROR: {e}\n{traceback.format_exc()}\n')
            self.PostMessageW(self.hwnd, WM_APP_LOG, 0, 0)
        finally:
            self.current_proc = None
            self.PostMessageW(self.hwnd, WM_APP_DONE, final_rc, 0)

    def _drain_logs(self):
        chunks = []
        while True:
            try:
                chunks.append(self.log_queue.get_nowait())
            except queue.Empty:
                break
        if chunks:
            self._append_log(''.join(chunks))

    def _on_worker_done(self, rc):
        self._drain_logs()
        self.busy = False
        s = get_strings(self.state.lang)
        self.SetWindowTextW(self.controls['run'], s['run_btn'])
        self._refresh_probe()
        self._sync_enabled_states()

        summary_line = next(
            (ln[3:].strip() for ln in reversed(self._last_output_lines) if ln.startswith('OK ')),
            None,
        ) or next(
            (ln[7:].strip() for ln in reversed(self._last_output_lines) if ln.startswith('FAILED ')),
            None,
        )
        if rc == 0:
            body = summary_line or s['status_done']
            self.MessageBoxW(self.hwnd, body, s['result_ok_title'], MB_OK | MB_ICONINFORMATION)
        else:
            body = (summary_line or s['status_failed']) + s['result_fail_footer']
            self.MessageBoxW(self.hwnd, body, s['result_fail_title'], MB_OK | MB_ICONERROR)

    def _on_close(self):
        s = get_strings(self.state.lang)
        if self.busy:
            if self.state.action == setup_c21.RECORD:
                ans = self.MessageBoxW(
                    self.hwnd, s['confirm_stop_record_body'], s['confirm_stop_record_title'],
                    MB_YESNO | MB_DEFBUTTON2 | MB_ICONQUESTION,
                )
                if ans != IDYES:
                    return
                proc = self.current_proc
                if proc is not None:
                    try:
                        proc.terminate()
                    except OSError:
                        pass
            else:
                self.MessageBoxW(
                    self.hwnd, s['confirm_close_busy_body'], s['confirm_close_busy_title'],
                    MB_OK | MB_ICONWARNING,
                )
                return
        self.DestroyWindow(self.hwnd)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_COMMAND:
            ctrl_id = wparam & 0xFFFF
            notify = (wparam >> 16) & 0xFFFF
            if ctrl_id == ID_LANG and notify == CBN_SELCHANGE:
                idx = self._get_combo_sel(self.controls['lang'])
                new_lang = LANG_CHOICES[idx] if 0 <= idx < len(LANG_CHOICES) else 'en'
                if new_lang != self.state.lang:
                    self.state.lang = new_lang
                    self._refresh_texts()
                return 0
            if ctrl_id in (ID_ACTION, ID_MAP, ID_PLAY_MODE, ID_DIFF) and notify == CBN_SELCHANGE:
                self._sync_state_from_controls()
                self._sync_enabled_states()
                return 0
            if ctrl_id in (ID_FREE, ID_SHORTCUT):
                self._sync_state_from_controls()
                return 0
            if ctrl_id == ID_EDIT_NAMES:
                try:
                    open_road_names()
                except Exception as e:
                    self._append_log(f'Edit road names error: {e}\n')
                return 0
            if ctrl_id == ID_RUN:
                self._run_clicked()
                return 0
            if ctrl_id == ID_ISSUES:
                try:
                    open_issues_url()
                except Exception as e:
                    self._append_log(f'Open URL error: {e}\n')
                return 0
            if ctrl_id == ID_CLOSE:
                self._on_close()
                return 0
        elif msg == WM_CTLCOLORSTATIC:
            hdc = self.w.HDC(wparam)
            ctrl = self.w.HWND(lparam)
            if ctrl.value == self.controls.get('banner'):
                self.SetBkMode(hdc, TRANSPARENT)
                self.SetBkColor(hdc, 0x00D8F3FF)
                self.SetTextColor(hdc, 0x00154B7A)  # dark amber-brown (BGR)
                return self.brushes['banner']
            self.SetBkMode(hdc, TRANSPARENT)
            return self.brushes['bg']
        elif msg == WM_APP_LOG:
            self._drain_logs()
            return 0
        elif msg == WM_APP_DONE:
            self._on_worker_done(int(wparam))
            return 0
        elif msg == WM_CLOSE:
            self._on_close()
            return 0
        elif msg == WM_DESTROY:
            for hf in self.fonts.values():
                if hf:
                    self.DeleteObject(hf)
            for hb in self.brushes.values():
                if hb:
                    self.DeleteObject(hb)
            self.PostQuitMessage(0)
            return 0
        return self.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self):
        self.dpi = self._dpi()
        self.scale = self.dpi / 96.0
        self.hinst = self.GetModuleHandleW(None)
        self.brushes = {
            'bg': self.CreateSolidBrush(0x00F5F5F5),
            'banner': self.CreateSolidBrush(0x00D8F3FF),  # soft warm yellow (BGR)
        }

        class_name = 'AutoRoadPortableGuiC54'
        self._wndproc_ref = self.WNDPROC(self._wndproc)
        wc = self.WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(wc)
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = self.hinst
        wc.hCursor = self.LoadCursorW(None, ctypes.cast(IDC_ARROW, self.w.LPCWSTR))
        wc.hbrBackground = self.brushes['bg']
        wc.lpszClassName = class_name
        self.RegisterClassExW(ctypes.byref(wc))

        win_w, win_h = self._s(720), self._s(610)
        work = self.w.RECT()
        self.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
        pos_x = work.left + max(0, (work.right - work.left - win_w) // 2)
        pos_y = work.top + max(0, (work.bottom - work.top - win_h) // 2)

        style = WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX
        s = get_strings(self.state.lang)
        self.hwnd = self.CreateWindowExW(
            0, class_name, s['window_title'], style,
            pos_x, pos_y, win_w, win_h, None, None, self.hinst, None,
        )
        if not self.hwnd:
            raise OSError(f'CreateWindowExW failed: {ctypes.get_last_error()}')

        # Top row: detected install status + Language switcher
        self.controls['status'] = self._create_ctrl('STATIC', s['status_detecting'], SS_LEFT | SS_NOPREFIX, 16, 14, 480, 22)
        self.controls['lang_label'] = self._create_ctrl('STATIC', s['lang_label'], SS_LEFT | SS_CENTERIMAGE, 504, 12, 68, 24)
        self.controls['lang'] = self._create_ctrl('COMBOBOX', '', CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 574, 10, 124, 120, ID_LANG)
        self._set_combo_items(self.controls['lang'], LANG_LABELS, LANG_CHOICES.index(self.state.lang))

        # Prominent Beta & 2P Co-op & GitHub Issues banner
        self.controls['banner'] = self._create_ctrl('STATIC', '  ' + s['beta_banner'], SS_LEFT | SS_NOPREFIX | WS_BORDER, 16, 42, 682, 36)

        # Action dropdown
        self.controls['action_label'] = self._create_ctrl('STATIC', s['action_label'], SS_LEFT, 16, 86, 200, 18)
        self.controls['action'] = self._create_ctrl('COMBOBOX', '', CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 16, 106, 682, 160, ID_ACTION)

        # Map + Play Mode
        self.controls['map_label'] = self._create_ctrl('STATIC', s['map_label'], SS_LEFT, 16, 140, 330, 18)
        self.controls['play_mode_label'] = self._create_ctrl('STATIC', s['play_mode_label'], SS_LEFT, 362, 140, 336, 18)
        self.controls['map'] = self._create_ctrl('COMBOBOX', '', CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 16, 160, 334, 240, ID_MAP)
        self.controls['play_mode'] = self._create_ctrl('COMBOBOX', '', CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 362, 160, 336, 120, ID_PLAY_MODE)

        # Crew & Difficulty + Edit Road Names button
        self.controls['diff_label'] = self._create_ctrl('STATIC', s['diff_label'], SS_LEFT, 16, 194, 480, 18)
        self.controls['diff'] = self._create_ctrl('COMBOBOX', '', CBS_DROPDOWNLIST | WS_TABSTOP | WS_VSCROLL, 16, 214, 480, 140, ID_DIFF)
        self.controls['edit_names'] = self._create_ctrl('BUTTON', s['edit_names_btn'], BS_PUSHBUTTON | WS_TABSTOP, 508, 212, 190, 28, ID_EDIT_NAMES)

        # Checkboxes (Free Construction + Optional Desktop Log Shortcut — both unchecked by default)
        self.controls['free'] = self._create_ctrl('BUTTON', s['free_check'], BS_AUTOCHECKBOX | WS_TABSTOP, 16, 250, 682, 22, ID_FREE)
        self.controls['shortcut'] = self._create_ctrl('BUTTON', s['shortcut_check'], BS_AUTOCHECKBOX | WS_TABSTOP, 16, 276, 682, 22, ID_SHORTCUT)

        # Footer note
        self.controls['footer_hint'] = self._create_ctrl('STATIC', s['footer_hint'], SS_LEFT | SS_NOPREFIX, 16, 304, 682, 34)

        # Live read-only log output box
        self.controls['log_label'] = self._create_ctrl('STATIC', s['log_label'], SS_LEFT, 16, 344, 200, 18)
        self.controls['log'] = self._create_ctrl(
            'EDIT', '',
            ES_MULTILINE | ES_AUTOVSCROLL | ES_READONLY | WS_VSCROLL | WS_TABSTOP,
            16, 364, 682, 152, ID_LOG, ex_style=WS_EX_CLIENTEDGE,
        )

        # Bottom action bar
        self.controls['run'] = self._create_ctrl('BUTTON', s['run_btn'], BS_DEFPUSHBUTTON | WS_TABSTOP, 16, 526, 160, 32, ID_RUN)
        self.controls['issues'] = self._create_ctrl('BUTTON', s['issues_btn'], BS_PUSHBUTTON | WS_TABSTOP, 188, 526, 200, 32, ID_ISSUES)
        self.controls['close'] = self._create_ctrl('BUTTON', s['close_btn'], BS_PUSHBUTTON | WS_TABSTOP, 588, 526, 110, 32, ID_CLOSE)

        # Pre-populate state from probe (if an installation already exists)
        try:
            self.probe_info = setup_c21.probe(lang=self.state.lang)
            apply_probe_to_state(self.state, self.probe_info)
        except Exception:
            self.probe_info = None
        self._set_check(self.controls['free'], self.state.free_build)
        self._set_check(self.controls['shortcut'], self.state.shortcut)
        self._refresh_texts()

        self.ShowWindow(self.hwnd, SW_SHOW)
        self.UpdateWindow(self.hwnd)

        msg = self.w.MSG()
        while self.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if not self.IsDialogMessageW(self.hwnd, ctypes.byref(msg)):
                self.TranslateMessage(ctypes.byref(msg))
                self.DispatchMessageW(ctypes.byref(msg))


def parse_gui_cli(argv):
    lang = None
    it = iter(argv)
    for tok in it:
        if tok == '--lang':
            try:
                lang = setup_c21.parse_lang(next(it))
            except StopIteration:
                raise ValueError('Missing value for --lang')
        elif tok.startswith('--lang='):
            lang = setup_c21.parse_lang(tok.split('=', 1)[1])
        else:
            raise ValueError(f'Unknown option: {tok}')
    return lang


def _show_fatal_error(exc):
    tb = traceback.format_exc()
    try:
        folder = logger_c24.folders()[0] / 'logs'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'gui-error.log').write_text(tb, encoding='utf-8')
    except Exception:
        pass
    if os.name == 'nt':
        try:
            ctypes.windll.user32.MessageBoxW(
                None,
                f'AutoRoad Setup failed to start:\n\n{exc}\n\nReport issues: {ISSUES_URL}',
                f'AutoRoad {DISPLAY_VERSION}',
                MB_OK | MB_ICONERROR,
            )
        except Exception:
            pass
    else:
        print(tb, file=sys.stderr)


def main(argv=None):
    try:
        lang = parse_gui_cli(sys.argv[1:] if argv is None else argv)
        app = Win32App(initial_lang=lang)
        app.run()
        return 0
    except Exception as exc:
        _show_fatal_error(exc)
        return 1


if __name__ == '__main__':
    sys.exit(main())
