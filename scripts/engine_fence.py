"""No test may reach the real torrent engine on this PC. Importing this refuses every connection from this Python process to the engine's port, whatever makes it (urllib,
http.client, a bare socket, another thread). Nothing can take the hook away again. Sir's P2P round of 2026-12-26 14:46 was very likely broken by two tests that paused the engine.

And no test leaves this PC: a test file that imports this may only reach this PC itself, in every thread (2027-01-01: four files asked real film and torrent sites at every run, and a
site that is asked too often shuts Sir out). Looking a name up counts too. A test that truly needs the net says so with @engine_fence.needs_net and is skipped, unless it is asked for:
KODI_TEST_NET=test_its_name. Programs that a test starts are on their own, unless they import this.

A test file that imports this also gets a temporary folder of its own, which is gone after the run (temp_room.py). The tools that only run this file (source_fence.py) keep the real one."""
import os
import sys

PORT = 18220
_HOME = os.path.normcase(os.path.expanduser('~'))
REAL = tuple(os.path.join(_HOME, folder, 'kodi downloads') for folder in ('videos', 'downloads'))      # this PC's own download folders: a test's film would show up in the Library (2026-12-30)


def _refuse(event, args):
    if event == 'socket.connect':
        address = args[1]
        if isinstance(address, tuple) and len(address) > 1 and address[1] == PORT:
            raise ConnectionRefusedError('a test may not reach the engine on this PC (scripts/engine_fence.py)')
    elif os.name == 'nt' and (event == 'os.mkdir' or event == 'open' and isinstance(args[1], str) and any(letter in args[1] for letter in 'wax+')) and isinstance(args[0], str):
        if os.path.normcase(os.path.abspath(args[0])).startswith(REAL):
            raise RuntimeError('a test may not write in the real download folder of this PC (scripts/engine_fence.py)')


def _here(host):
    """Is this address, or name, this PC itself? Asks nobody."""
    import ipaddress
    import socket
    host = host.decode('ascii', 'replace') if isinstance(host, (bytes, bytearray)) else str(host or '')
    try:
        address = ipaddress.ip_address(host.split('%')[0])
    except ValueError:
        return host.lower().rstrip('.') in ('', 'localhost', socket.gethostname().lower())
    if address.is_loopback or address.is_unspecified:
        return True
    if address.is_multicast or host == '255.255.255.255':
        return False
    with socket.socket(socket.AF_INET6 if address.version == 6 else socket.AF_INET) as own:      # only an address of this PC can be taken
        try:
            own.bind((host, 0))
            return True
        except OSError:
            return False


def _number(host):
    import ipaddress
    try:
        return bool(ipaddress.ip_address(str(host).split('%')[0]))
    except ValueError:
        return False


_asked = []      # needs_net tests that run right now


def _stay(event, args):
    if event in ('socket.connect', 'socket.sendto', 'socket.sendmsg'):
        away = isinstance(args[1], tuple) and not _here(args[1][0])
    elif event in ('socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'):
        away = not _here(args[0]) and (event == 'socket.gethostbyaddr' or not _number(args[0]))      # a number is not looked up
    else:
        return
    if away and not _asked:
        raise ConnectionRefusedError('a test may not leave this PC (scripts/engine_fence.py)')


def needs_net(test):
    """For a test that truly needs an address outside this PC: skipped, unless KODI_TEST_NET names it."""
    import functools
    import unittest
    if test.__name__ not in os.environ.get('KODI_TEST_NET', '').split(','):
        return unittest.skip('needs the net; KODI_TEST_NET=%s runs it' % test.__name__)(test)

    @functools.wraps(test)
    def run(*args, **more):
        _asked.append(test)
        try:
            return test(*args, **more)
        finally:
            _asked.remove(test)
    return run


if not getattr(sys, '_engine_fence', False):
    sys._engine_fence = True
    sys.addaudithook(_refuse)
if __name__ == 'engine_fence' and not getattr(sys, '_test_stays', False):      # tests only: the tools that run this file need the net
    sys._test_stays = True
    sys.addaudithook(_stay)
if __name__ == 'engine_fence' and not getattr(sys, '_test_room', False):
    sys._test_room = True
    import temp_room
    temp_room.open_room()
