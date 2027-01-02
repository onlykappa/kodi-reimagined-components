"""Kodi is told that an address is a film, so it opens it once (streaming/known_film.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import types
import unittest
from unittest import mock
import shared_files

sys.path.insert(0, str(shared_files.LIB))
import own_play  # noqa: E402

WATCH = shared_files.ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'
TOLD = [('mime', 'video/x-matroska'), ('lookup', False)]


class Item:
    def __init__(self, *_, path='', **__):
        self.path, self.calls = path, []

    def getPath(self):
        return self.path

    def setMimeType(self, value):
        self.calls.append(('mime', value))

    def setContentLookup(self, value):
        self.calls.append(('lookup', value))

    def getVideoInfoTag(self):
        return mock.MagicMock()

    def __getattr__(self, name):
        return lambda *_, **__: None


class KnownFilm(unittest.TestCase):
    def watch(self):
        spec = importlib.util.spec_from_file_location('ios_library_known', WATCH / 'ios_library.py')
        module = importlib.util.module_from_spec(spec)
        with mock.patch.dict(sys.modules), mock.patch.object(sys, 'path', [str(WATCH)] + sys.path):
            spec.loader.exec_module(module)
        return module

    def go_on(self, url):
        """What Kodi gets when a title in Continue Watching is pressed."""
        given = []
        fakes = dict(xbmc=mock.MagicMock(), xbmcvfs=mock.MagicMock(), xbmcgui=types.SimpleNamespace(ListItem=Item, Window=mock.MagicMock()), xbmcplugin=types.SimpleNamespace(setResolvedUrl=lambda *a: given.append(a)))
        library = self.watch()
        with mock.patch.dict(sys.modules, fakes), mock.patch.object(library, 'let_go', lambda *_: None), mock.patch.object(library, 'boot_path', lambda *_: None):
            library.play_stream(7, {'kind': 'episode', 'title': 'T', 'player': 'own'}, url, 300.0, 1400.0)
        self.assertEqual(given[0][:2], (7, True))
        return given[0][2].calls

    def fresh(self, url, system):
        with mock.patch.dict(sys.modules, xbmcgui=types.SimpleNamespace(ListItem=Item)), mock.patch.object(own_play, '_os_name', types.SimpleNamespace(name=system)), mock.patch.object(own_play, 'art_for', lambda *_: {}):
            return own_play.play_item(url, {'type': 'movie', 'title': 'T'}).calls

    def test_continue(self):
        self.assertEqual(self.go_on('https://host.example/dl/abc'), TOLD)
        self.assertEqual(self.go_on('http://127.0.0.1:8123/stream'), TOLD)

    def test_a_fresh_stream_on_every_device(self):
        for system in ('nt', 'posix'):
            self.assertEqual(self.fresh('https://host.example/dl/abc', system), TOLD)
            self.assertEqual(self.fresh('http://127.0.0.1:8123/stream', system), TOLD)

    def test_what_is_no_film_on_a_web_server_stays_as_it_was(self):
        for url in ('https://h.example/live/master.m3u8', 'https://h.example/play?file=a.m3u8', 'https://h.example/a.m3u8|User-Agent=x', 'https://h.example/a.ism/manifest', 'special://home/a.mkv', 'C:/a.mkv', 'plugin://x/?y=1', ''):
            self.assertEqual((self.fresh(url, 'posix'), self.go_on(url)), ([], []), url)

    def test_an_mp4_is_called_one(self):
        for url in ('https://h.example/a.MP4', 'https://h.example/dl?name=a.mp4', 'https://h.example/a.mp4|User-Agent=x', 'http://127.0.0.1:81/film-index/x'):
            self.assertEqual(self.fresh(url, 'posix')[0], ('mime', 'video/mp4'), url)

    def test_an_older_kodi_item_still_plays(self):
        import known_film
        self.assertFalse(known_film.tell(types.SimpleNamespace(), 'https://h.example/a.mkv'))


if __name__ == '__main__':
    unittest.main()
