"""The look at Kodi's read hold (ios_read_hold_look.py), with a stand-in for the Mac and for Kodi: it must be red for every way the hold can be wrong."""
import contextlib, io, struct, threading, types, unittest, urllib.request
from unittest import mock

import ios_read_hold_look as hold
look, MB = hold.look, hold.MB


class Kodi:
    """A player with 72 MB of memory that runs on a clock of its own. `fault` names what is wrong with it."""
    def __init__(self, fault=''):
        self.fault, self.now, self.name, self.at, self.still, self.ahead, self.until, self.log, self.resting, self.taken = fault, 0.0, None, 0.0, False, 0.0, 0.0, '', False, {}
    def sleep(self, seconds):
        for _ in range(int(round(seconds * 10))): self.step()
    def step(self):
        self.now += .1
        if self.name is None: return
        rate = 663648
        if not self.still and self.ahead > 0: self.at += .1; self.ahead -= rate * .1
        held = self.now < self.until and self.fault != 'deaf'
        if held and self.ahead >= 5.3e6:
            if not self.resting: self.resting = True; self.log += 'Kodi iOS read hold: reading ahead rests, %d MB are here\n' % (self.ahead / MB)
            return
        if self.resting and not held and self.fault != 'for ever':
            self.resting = False; self.log += 'Kodi iOS read hold: over after 3 s, the player reads on\n'
        if self.fault == 'for ever' and self.resting or self.fault == 'starves' and held: return
        if self.ahead < (1 if self.fault == 'full' else 36) * MB: self.ahead += hold.LINK * .1; self.taken[self.name] = self.taken.get(self.name, 0) + hold.LINK * .1
    def builtins(self, *commands):
        for one in commands:
            if one.startswith('PlayMedia('): self.name, self.at, self.still, self.ahead = one.split('/')[-1][:-5], 0.0, False, 1.0
            if one.startswith('ReimaginedReadHold('): self.until = self.now + int(one[19:-1])
        self.sleep(.3)
    def rpc(self, method, params=None):
        if method == 'Player.GetActivePlayers': return [] if self.name is None else [{'playerid': 1, 'type': 'video'}]
        if method == 'Player.GetProperties': return {'time': {'hours': 0, 'minutes': int(self.at // 60), 'seconds': int(self.at % 60), 'milliseconds': int(self.at % 1 * 1000)}}
        if method == 'Player.PlayPause': self.still = not params['play']
        if method == 'Player.Seek' and self.fault != 'no jump': self.at, self.ahead = params['value']['time']['minutes'] * 60 + params['value']['time']['seconds'], .5 * MB
        if method == 'Player.Stop':
            if self.fault == 'slow stop': self.sleep(9)
            if self.resting: self.resting = False; self.log += '' if self.fault == 'silent' else 'Kodi iOS read hold: over after 3 s, the file was closed\n'
            self.name = None
    def share(self, url, seconds):
        before = sum(self.taken.values()); self.sleep(seconds)
        return .7 * hold.LINK / (2 if sum(self.taken.values()) - before > MB else 1)      # a busy Mac: never the whole link (run 53206889184)


class Look(unittest.TestCase):
    def go(self, fault='', today=False):
        kodi = Kodi(fault); pictures, result = [], {'wrong': []}
        server = types.SimpleNamespace(took=lambda name: kodi.taken.get(name, 0), url=lambda name: 'http://127.0.0.1:1/%s.avi' % name, close=lambda: pictures.append('closed'))
        def asking(one):      # no second thread here: one long hold, given up by asked_enough
            kodi.builtins('ReimaginedReadHold(1000)'); one.stop = True
        def enough(one):
            if one.stop: one.stop = None; kodi.until = min(kodi.until, kodi.now + hold.HOLD)
        clock = types.SimpleNamespace(monotonic=lambda: kodi.now, sleep=kodi.sleep)
        with mock.patch.multiple(look, rpc=kodi.rpc, builtins=kodi.builtins, time=clock), mock.patch.object(hold, 'time', clock), mock.patch.multiple(hold.Hold, asking=asking, asked_enough=enough):
            hold.tour(lambda: kodi.log, pictures.append, result, lambda text: None, today, server, kodi.share)
        self.assertEqual(pictures[-1], 'closed'); self.assertIsNone(kodi.name)
        return result['wrong'], pictures, result['hold']

    def test_all_is_right(self):
        wrong, pictures, found = self.go(); self.assertEqual(wrong, [], found); self.assertEqual(pictures, ['free', 'held', 'home-after', 'closed'])

    def test_an_older_kodi_is_looked_at_without_the_hold(self):
        wrong, pictures, _ = self.go('deaf', True); self.assertEqual((wrong, pictures), ([], ['free', 'home-after', 'closed']))

    def test_every_fault_is_red(self):
        for fault, word in (('deaf', 'takes nothing'), ('for ever', 'ends by itself'), ('starves', 'a jump lands|Play goes on'), ('no jump', 'a jump lands'), ('slow stop', 'Stop is quick'), ('silent', 'closed under it'), ('full', 'takes from the second reader')):
            wrong = self.go(fault)[0]; self.assertRegex(' '.join(wrong), word, fault)


class Made(unittest.TestCase):
    def test_the_film_is_the_same_wherever_it_is_read(self):
        film = hold.Film(4); whole = film.read(0, film.size + 99); self.assertEqual(len(whole), film.size)
        self.assertEqual(struct.unpack('<I', whole[4:8])[0], film.size - 8); self.assertEqual(whole[:4] + whole[8:12], b'RIFFAVI ')
        for at in (0, 200, film.body - 3, film.body + film.step - 5, film.body + film.frames * film.step - 7, film.size - 9): self.assertEqual(film.read(at, 70000), whole[at:at + 70000])
        where = film.body + 5 * film.step; self.assertEqual(whole[where:where + 4], b'00dc')

    def test_the_server_gives_parts_and_counts_them(self):
        film = hold.Film(4); server = hold.Server(film, 400 * MB); self.addCleanup(server.close)
        with urllib.request.urlopen(urllib.request.Request(server.url('a'), headers={'Range': 'bytes=1000-200999'}), timeout=10) as answer:
            self.assertEqual((answer.status, answer.read()), (206, film.read(1000, 200000)))
        self.assertTrue(look.within(3, lambda: server.took('a') == 200000)); self.assertEqual((server.took('b'), server.asked), (0, {'/a.avi': [1000]}))


if __name__ == '__main__': unittest.main()
