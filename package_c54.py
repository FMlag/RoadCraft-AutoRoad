"""Build the self-contained portable AutoRoad release ZIP (zero custom unsigned .exe files).

Layout inside AutoRoad-v1.0.0-beta-Portable.zip:
  AutoRoad/
    AutoRoad-Setup.bat
    AutoRoad-Record-Log.bat
    LICENSE
    THIRD-PARTY-LICENSES.txt
    README.md
    README.zh-CN.md
    runtime/               (official signed embedded Python 3.14 runtime + patched python314._pth)
    src/                   (plain .py source files)
"""
from hashlib import sha256
from pathlib import Path, PurePosixPath
import os
import sys
import zipfile

import i18n_c54 as i18n
import package_c13

DISPLAY_VERSION = i18n.DISPLAY_VERSION
ROOT_DIR = 'AutoRoad'
DEFAULT_OUTPUT = f'AutoRoad-{DISPLAY_VERSION}-Portable.zip'
DEFAULT_RUNTIME_ZIP = Path('.lab/c21/runtime.zip')
EXTRA_MODULES = ('setup_c21', 'logger_c24', 'gui_c54')
ROOT_DOCS = ('LICENSE', 'THIRD-PARTY-LICENSES.txt', 'README.md', 'README.zh-CN.md')
ALLOWED_EXES = frozenset({
    f'{ROOT_DIR}/runtime/python.exe',
    f'{ROOT_DIR}/runtime/pythonw.exe',
})
PTH_NAME = 'python314._pth'
SRC_PTH_ENTRY = r'..\src'


def source_modules(source_dir=None):
    """Return ordered, deduplicated list of Python module names to bundle in AutoRoad/src/."""
    base = Path(source_dir) if source_dir is not None else Path(__file__).resolve().parent
    names = list(package_c13.FILES)
    if (base / 'i18n_c54.py').is_file() and 'i18n_c54' not in names:
        names.append('i18n_c54')
    names.extend(EXTRA_MODULES)
    seen = set()
    ordered = []
    for name in names:
        if name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


def patch_pth(text: str) -> str:
    """Ensure embedded Python's python314._pth adds ..\\src so runtime\\pythonw.exe imports src\\*.py."""
    lines = [ln.rstrip('\r\n') for ln in text.splitlines()]
    norm_entries = {ln.strip().replace('/', '\\').lower() for ln in lines if ln.strip() and not ln.strip().startswith('#')}
    if SRC_PTH_ENTRY.lower() not in norm_entries:
        insert_at = 0
        for idx, ln in enumerate(lines):
            stripped = ln.strip()
            if stripped and not stripped.startswith('#'):
                insert_at = idx + 1
        lines.insert(insert_at, SRC_PTH_ENTRY)
    return '\r\n'.join(lines) + '\r\n'


def resolve_pth_entries(pth_text: str, runtime_dir: Path):
    """Simulate CPython's ._pth path resolution relative to runtime_dir."""
    paths = []
    for raw in pth_text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or line.startswith('import '):
            continue
        rel = Path(*line.replace('\\', '/').split('/'))
        paths.append((runtime_dir / rel).resolve())
    return paths


def setup_bat_text() -> str:
    return '\r\n'.join([
        '@echo off',
        'setlocal',
        'cd /d "%~dp0" || exit /b 1',
        'if not exist "runtime\\pythonw.exe" (',
        '    echo [AutoRoad] Missing runtime\\pythonw.exe. Please extract the full ZIP archive before running.',
        '    pause',
        '    exit /b 1',
        ')',
        'if not exist "src\\gui_c54.py" (',
        '    echo [AutoRoad] Missing src\\gui_c54.py. Please extract the full ZIP archive before running.',
        '    pause',
        '    exit /b 1',
        ')',
        'start "" /D "%~dp0" "runtime\\pythonw.exe" -X utf8 -B "src\\gui_c54.py" %*',
        'if errorlevel 1 (',
        '    echo.',
        '    echo [AutoRoad] Failed to start GUI launcher.',
        '    echo Try running: "runtime\\python.exe" -X utf8 -B "src\\gui_c54.py"',
        '    pause',
        '    exit /b 1',
        ')',
        'exit /b 0',
    ]) + '\r\n'


def record_bat_text() -> str:
    return '\r\n'.join([
        '@echo off',
        'setlocal',
        'cd /d "%~dp0" || exit /b 1',
        'chcp 65001 >nul',
        'if not exist "runtime\\python.exe" (',
        '    echo [AutoRoad] Missing runtime\\python.exe. Please extract the full ZIP archive before running.',
        '    pause',
        '    exit /b 1',
        ')',
        'if not exist "src\\logger_c24.py" (',
        '    echo [AutoRoad] Missing src\\logger_c24.py. Please extract the full ZIP archive before running.',
        '    pause',
        '    exit /b 1',
        ')',
        '"runtime\\python.exe" -X utf8 -B "src\\logger_c24.py" %*',
        'set "rc=%errorlevel%"',
        'if "%rc%"=="0" (',
        '    "runtime\\python.exe" -X utf8 -B "src\\setup_c21.py" 4 0 0 0 %*',
        ') else (',
        '    echo.',
        '    echo [AutoRoad] Logger exited with error code %rc%.',
        ')',
        'pause',
        'exit /b %rc%',
    ]) + '\r\n'


def verify_portable_zip(zip_path, *, expected_modules=None, required_docs=()):
    """Enforce zero-custom-exe security policy, ._pth validity, launchers, and source completeness."""
    zip_path = Path(zip_path)
    with zipfile.ZipFile(zip_path, 'r') as zf:
        names = zf.namelist()
        name_set = set(names)

        exes = sorted(n for n in names if n.lower().endswith('.exe'))
        unexpected = [n for n in exes if n not in ALLOWED_EXES]
        if unexpected:
            raise AssertionError(f'Forbidden .exe file(s) in portable archive: {unexpected}')
        missing_exes = sorted(ALLOWED_EXES - set(exes))
        if missing_exes:
            raise AssertionError(f'Missing official Python runtime executable(s): {missing_exes}')

        pth_arc = f'{ROOT_DIR}/runtime/{PTH_NAME}'
        if pth_arc not in name_set:
            raise AssertionError(f'Missing {pth_arc} in portable archive')
        pth_text = zf.read(pth_arc).decode('utf-8')
        pth_lines = [ln.strip() for ln in pth_text.splitlines() if ln.strip() and not ln.strip().startswith('#')]
        if 'python314.zip' not in pth_lines or '.' not in pth_lines:
            raise AssertionError(f'Invalid {pth_arc} base entries: {pth_lines}')
        if not any(ln.replace('/', '\\').lower() == SRC_PTH_ENTRY.lower() for ln in pth_lines):
            raise AssertionError(f'{pth_arc} must include {SRC_PTH_ENTRY} for src imports: {pth_lines}')

        setup_bat = f'{ROOT_DIR}/AutoRoad-Setup.bat'
        record_bat = f'{ROOT_DIR}/AutoRoad-Record-Log.bat'
        for bat in (setup_bat, record_bat):
            if bat not in name_set:
                raise AssertionError(f'Missing launcher batch script: {bat}')
        setup_body = zf.read(setup_bat).decode('utf-8')
        record_body = zf.read(record_bat).decode('utf-8')
        if r'runtime\pythonw.exe' not in setup_body or r'src\gui_c54.py' not in setup_body:
            raise AssertionError('AutoRoad-Setup.bat does not launch runtime\\pythonw.exe src\\gui_c54.py')
        if r'runtime\python.exe' not in record_body or r'src\logger_c24.py' not in record_body:
            raise AssertionError('AutoRoad-Record-Log.bat does not launch runtime\\python.exe src\\logger_c24.py')

        modules = list(expected_modules) if expected_modules is not None else source_modules()
        missing_mods = [m for m in modules if f'{ROOT_DIR}/src/{m}.py' not in name_set]
        if missing_mods:
            raise AssertionError(f'Missing source module(s) in archive: {missing_mods}')

        missing_docs = [d for d in required_docs if f'{ROOT_DIR}/{d}' not in name_set]
        if missing_docs:
            raise AssertionError(f'Missing required root document(s): {missing_docs}')

        included_docs = [d for d in ROOT_DOCS if f'{ROOT_DIR}/{d}' in name_set]
        return {
            'total_files': len(names),
            'exes': exes,
            'modules': modules,
            'docs': included_docs,
            'pth_entries': pth_lines,
        }


def build_portable(
    output=None,
    *,
    source_dir=None,
    runtime_zip=None,
    docs_dir=None,
    strict_docs=False,
    write_sha256=True,
):
    """Build AutoRoad portable ZIP, verify zero-custom-exe constraints, and write .sha256."""
    src_root = Path(source_dir).resolve() if source_dir is not None else Path(__file__).resolve().parent
    rt_zip = Path(runtime_zip) if runtime_zip is not None else (src_root / DEFAULT_RUNTIME_ZIP)
    doc_root = Path(docs_dir).resolve() if docs_dir is not None else src_root
    out_path = Path(output) if output is not None else (src_root / DEFAULT_OUTPUT)

    if not rt_zip.is_file():
        raise FileNotFoundError(f'Official Python runtime archive not found: {rt_zip}')

    modules = source_modules(src_root)
    missing_src = [m for m in modules if not (src_root / f'{m}.py').is_file()]
    if missing_src:
        raise FileNotFoundError(f'Missing source file(s): {missing_src}')

    docs_present = []
    docs_missing = []
    for doc in ROOT_DOCS:
        p = doc_root / doc
        if p.is_file():
            docs_present.append((doc, p))
        else:
            docs_missing.append(doc)
    if strict_docs and docs_missing:
        raise FileNotFoundError(f'Missing required release doc(s): {docs_missing}')
    if docs_missing:
        print('Warning: release doc(s) not found yet and skipped:', ', '.join(docs_missing), file=sys.stderr)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.name + '.tmp')
    try:
        with zipfile.ZipFile(tmp_path, 'w', zipfile.ZIP_DEFLATED) as out_zip:
            # 1. Official signed embedded Python 3.14 runtime under AutoRoad/runtime/
            pth_written = False
            with zipfile.ZipFile(rt_zip, 'r') as rt:
                for info in rt.infolist():
                    if info.is_dir():
                        continue
                    rel = PurePosixPath(info.filename.replace('\\', '/'))
                    if rel.is_absolute() or '..' in rel.parts:
                        raise ValueError(f'Unsafe path in runtime archive: {info.filename}')
                    arcname = f'{ROOT_DIR}/runtime/{rel.as_posix()}'
                    data = rt.read(info.filename)
                    if rel.as_posix().lower() == PTH_NAME.lower():
                        data = patch_pth(data.decode('utf-8')).encode('utf-8')
                        pth_written = True
                    out_zip.writestr(arcname, data)
            if not pth_written:
                raise ValueError(f'{PTH_NAME} not found in {rt_zip}')

            # 2. Plain .py source files under AutoRoad/src/
            for mod in modules:
                out_zip.write(src_root / f'{mod}.py', f'{ROOT_DIR}/src/{mod}.py')

            # 3. Clean Windows batch launchers at AutoRoad/ root
            out_zip.writestr(f'{ROOT_DIR}/AutoRoad-Setup.bat', setup_bat_text().encode('ascii'))
            out_zip.writestr(f'{ROOT_DIR}/AutoRoad-Record-Log.bat', record_bat_text().encode('ascii'))

            # 4. Root license and README documentation
            for doc_name, doc_path in docs_present:
                out_zip.write(doc_path, f'{ROOT_DIR}/{doc_name}')

        report = verify_portable_zip(
            tmp_path,
            expected_modules=modules,
            required_docs=ROOT_DOCS if strict_docs else (),
        )
        os.replace(tmp_path, out_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise

    digest = sha256(out_path.read_bytes()).hexdigest()
    if write_sha256:
        sha_path = Path(str(out_path) + '.sha256')
        sha_path.write_text(f'{digest}  {out_path.name}\n', encoding='utf-8')
    return out_path, digest, report


def main(argv=None):
    args = sys.argv[1:] if argv is None else list(argv)
    strict = '--strict-docs' in args
    pos = [a for a in args if not a.startswith('--')]
    output = Path(pos[0]) if pos else None
    out_path, digest, report = build_portable(output=output, strict_docs=strict)
    print(f'{out_path} ({out_path.stat().st_size} bytes, {report["total_files"]} files)')
    print(f'sha256: {digest}')
    print('exes:', ', '.join(report['exes']))
    print('docs:', ', '.join(report['docs']) or 'none')
    return 0


if __name__ == '__main__':
    sys.exit(main())
