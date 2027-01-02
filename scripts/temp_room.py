"""One temporary folder for each test run, gone when the run is over, however it ends (engine_fence.py opens it, and every test file imports that).

Until 2027-01-01 a test's tempfile.mkdtemp() stood in the PC's own Temp, and most tests never removed theirs: about 12,000 folders and 13 GB in four days. Now everything a test makes
through tempfile, and what the programs it starts put in TMP, lies in <Temp>/ktest-xxxxxxxx/t.

  the run ends       the folder goes at once; what a thread still holds open goes a moment later, when the process is gone (the keeper)
  the run is killed  the keeper, a tiny second Python, waits for the end of this process and removes the folder: it sees the end of its input, which no kill can prevent
  both are killed    (by the system, or in the first moment) the next test run finds the folder without an owner and removes it
Only folders named ktest- are ever touched, and never one whose owner still runs."""
import atexit
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time

PREFIX, ALIVE, MARK = 'ktest-', 'alive', 'KODI_TEST_ROOM'
YOUNG = 120      # seconds: a folder without its mark may just be being made


def remove(folder, patience=0.0):
    """The folder and all in it: read-only files and very long names too, links only themselves. True when it is gone."""
    path = os.path.abspath(folder)
    if os.name == 'nt' and not path.startswith('\\\\'):
        path = '\\\\?\\' + path

    def writable(work, name, _):
        try:
            os.chmod(name, stat.S_IRWXU)
            work(name)
        except OSError:
            pass
    end = time.monotonic() + patience
    while True:
        shutil.rmtree(path, **({'onexc': writable} if sys.version_info >= (3, 12) else {'onerror': writable}))
        if not os.path.lexists(path):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(.2)


def hold(folder):
    """The mark that the owner runs: a file it keeps open (Windows lets nobody remove that) and locks (elsewhere)."""
    stream = open(os.path.join(folder, ALIVE), 'w')
    if os.name != 'nt':
        import fcntl
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return stream


def owned(folder):
    mark = os.path.join(folder, ALIVE)
    try:
        if os.name == 'nt':
            os.remove(mark)
        else:
            import fcntl
            with open(mark) as stream:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except FileNotFoundError:
        try:
            return time.time() - os.stat(folder).st_mtime < YOUNG
        except OSError:
            return False
    except OSError:
        return True


def sweep(temp):
    """Folders of runs that were killed together with their keeper."""
    try:
        names = [name for name in os.listdir(temp) if name.startswith(PREFIX)]
    except OSError:
        return
    for name in names:
        folder = os.path.join(temp, name)
        if os.path.isdir(folder) and not os.path.islink(folder) and not owned(folder):
            remove(folder)


def keeper(room, *stay, stdin=subprocess.PIPE):
    """A second process that removes the room when this one is gone. It gets nothing but the end of its input. The first one only starts the one that stays and ends at once: so the
    keeper is nobody's child, and what stops a whole family of processes (a time limit in Git Bash, taskkill /T) does not find it."""
    quiet = {'creationflags': 0x08000000} if os.name == 'nt' else {'start_new_session': True}      # no window; not stopped by the Ctrl+C that stops the test
    return subprocess.Popen([sys.executable, '-I', '-S', '-B', os.path.abspath(__file__), os.path.abspath(room), *stay], stdin=stdin, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, cwd=os.path.abspath(os.sep), **quiet)      # it stands at the drive's root: a folder somebody stands in cannot go


def open_room():
    """Gives this process, and the programs it starts, a temporary folder of its own. Once per process; a test started by a test uses the room it is in."""
    temp = tempfile.gettempdir()
    if os.environ.get(MARK) and os.environ[MARK] == temp:
        return temp
    sweep(temp)
    room = tempfile.mkdtemp(prefix=PREFIX, dir=temp)
    inside = os.path.join(room, 't')
    mark = hold(room)
    os.mkdir(inside)
    watch = keeper(room)
    tempfile.tempdir = inside
    for name in ('TMP', 'TEMP', 'TMPDIR', MARK):
        os.environ[name] = inside
    here, owner = os.getpid(), (mark, watch)

    def close():
        if os.getpid() != here:      # a forked child ends: the room is its parent's
            return
        if os.path.normcase(os.path.abspath(os.getcwd())).startswith(os.path.normcase(os.path.abspath(room))):
            os.chdir(os.path.dirname(room))
        remove(inside)
        owner[0].close()
        remove(room)
        watch.returncode = 0      # it ends by itself in a moment; Python need not warn about it
    atexit.register(close)
    return inside


if __name__ == '__main__':
    target = sys.argv[1]
    if not os.path.basename(target).startswith(PREFIX):
        sys.exit('not a test room')
    if sys.argv[2:] != ['stay']:
        keeper(target, 'stay', stdin=sys.stdin)
        os._exit(0)
    sys.stdin.buffer.read()      # until the test process is gone
    remove(target, 20)
