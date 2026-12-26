"""One writer per lab. Restore an interrupted route change before the next use."""
from contextlib import contextmanager
import os
import shutil

def plain(path):
    if path.is_symlink() or getattr(path,'is_junction',lambda:False)() or path.resolve()!=path:
        raise ValueError(f'Unexpected redirection: {path.name}')
    return path

@contextmanager
def exclusive(home):
    with plain(home/'.autoroad.lock').open('a+b') as lock:
        try:
            if os.name=='nt':
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError('AutoRoad is busy. Close other AutoRoad tools.') from exc
        yield

def need_space(path,amount):
    if shutil.disk_usage(path).free < amount:
        raise ValueError(f'Not enough free space. Need {amount/1024**3:.2f} GiB.')

def recover(home,targets):
    work=plain(home/'.route-change')
    if not work.exists():
        return
    if not (work/'owned').is_file():
        if not any(work.iterdir()):
            work.rmdir()
            return
        raise ValueError('Unknown files in .route-change. Inspect before proceeding.')
    if (work/'pending').exists():
        for dst in reversed(targets):
            plain(dst)
            old=plain(work/('previous-'+dst.name))
            if old.exists():
                os.replace(old,dst)
            elif (work/('absent-'+dst.name)).exists():
                dst.unlink(missing_ok=True)
        (work/'pending').unlink()
    shutil.rmtree(work)

@contextmanager
def changing(home,targets):
    recover(home,targets)
    work=home/'.route-change'
    work.mkdir()
    (work/'owned').touch()
    try:
        yield work
        for dst in targets:
            plain(dst)
            if dst.exists() and not dst.is_file():
                raise ValueError('Invalid target')
            if not dst.exists():
                (work/('absent-'+dst.name)).touch()
        (work/'pending').touch()
        for dst in targets:
            if dst.exists():
                os.replace(dst,work/('previous-'+dst.name))
            os.replace(work/dst.name,dst)
        (work/'pending').unlink()
    finally:
        recover(home,targets)
