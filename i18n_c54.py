"""Language for this resource build. No language flags in saves or on the wire."""
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar

LANG = 'zh'
SUPPORTED = ('zh', 'en')
REPO_URL = 'https://github.com/FMlag/RoadCraft-AutoRoad'
ISSUES_URL = REPO_URL + '/issues'
DISPLAY_VERSION = 'v1.0.1-beta'

_language = ContextVar('autoroad_language', default=None)


def normalize(lang) -> str:
    if isinstance(lang, str) and lang.strip().lower().replace('_', '-').split('-', 1)[0] == 'en':
        return 'en'
    return 'zh'


def current() -> str:
    return _language.get() or normalize(LANG)


def is_en() -> bool:
    return current() == 'en'


def tr(zh: str, en: str) -> str:
    return en if is_en() else zh


@contextmanager
def language(lang):
    token = _language.set(normalize(lang))
    try:
        yield current()
    finally:
        _language.reset(token)


class Messages(Mapping):
    """Late lookup also works for modules that imported the table before a build."""

    def __init__(self, zh, en):
        if zh.keys() != en.keys():
            raise ValueError(f'Unpaired translations: {zh.keys() ^ en.keys()}')
        self._zh, self._en = zh, en

    def __iter__(self):
        return iter(self._zh)

    def __len__(self):
        return len(self._zh)

    def __getitem__(self, key):
        return tr(self._zh[key], self._en[key])


RESCUE_RESULTS = Messages(
    {11: '房主接管和交还，所有人均可驾驶', 16: '该车由队友端控制，房主暂无法原地接管'},
    {11: 'Host takes over · Anyone can drive',
     16: "Run by a teammate · Can't take over"})
