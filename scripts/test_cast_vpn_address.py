"""With a VPN on, Play on TV used the tunnel's own address: the search asked the wrong network, and a TV got a link it cannot reach. Made-up cards and routes; nothing is asked from the network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

sys.dont_write_bytecode = True
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/android/bootstrap'))
import android_tv  # noqa: E402
import cache_tune  # noqa: E402
import cast  # noqa: E402

WIFI, TUNNEL, MOBILE = '192.168.1.20', '10.2.0.2', '100.70.1.2'
LO = ('lo', '127.0.0.1')


class Net(unittest.TestCase):
    def phone(self, way, cards):
        """A phone whose way out has the address `way` (None: no way) and that has these cards; an Exception stands for cards that cannot be read."""
        class Socket:
            def __init__(self, *args):
                pass

            def connect(self, target):
                if way is None:
                    raise OSError('no route')

            def getsockname(self):
                return way, 50000

            def close(self):
                pass

        def table():
            if isinstance(cards, Exception):
                raise cards
            return cards
        for patcher in (mock.patch.object(cast, 'socket', types.SimpleNamespace(socket=Socket, AF_INET=2, SOCK_DGRAM=2)), mock.patch.object(cache_tune, 'interfaces', table)):
            patcher.start()
            self.addCleanup(patcher.stop)


class TheAddress(Net):
    def test_with_a_vpn_it_is_the_wifi_cards(self):
        for tunnel, wifi in (('tun0', 'wlan0'), ('utun4', 'en0'), ('ipsec0', 'en0'), ('wg0', 'wlan0'), ('tun0', 'eth0')):
            with self.subTest(tunnel=tunnel, wifi=wifi):
                self.phone(TUNNEL, [LO, ('rmnet0', MOBILE), (tunnel, TUNNEL), (wifi, 'fe80::1'), (wifi, WIFI)])
                self.assertEqual(cast.phone_address(), WIFI)

    def test_without_a_vpn_nothing_changes(self):
        self.phone(WIFI, [LO, ('wlan0', WIFI), ('wlan1', '192.168.43.1')])
        self.assertEqual(cast.phone_address(), WIFI)
        self.phone('192.168.43.1', [LO, ('wlan0', WIFI), ('wlan1', '192.168.43.1')])
        self.assertEqual(cast.phone_address(), '192.168.43.1')
        self.phone(MOBILE, [LO, ('pdp_ip0', MOBILE), ('en0', '169.254.3.3')])
        self.assertEqual(cast.phone_address(), MOBILE)
        self.phone(None, [LO])
        self.assertIsNone(cast.phone_address())

    def test_a_helper_tunnel_that_is_not_the_way_out_changes_nothing(self):
        self.phone(WIFI, [LO, ('utun3', '10.7.0.1'), ('en0', WIFI)])
        self.assertEqual(cast.phone_address(), WIFI)

    def test_the_main_wifi_card_comes_before_the_others(self):
        self.phone(TUNNEL, [('tun0', TUNNEL), ('wlan1', '192.168.43.1'), ('eth0', '192.168.7.7'), ('wlan0', WIFI)])
        self.assertEqual(cast.phone_address(), WIFI)

    def test_an_address_that_is_not_a_home_networks_is_not_taken(self):
        self.phone(TUNNEL, [('tun0', TUNNEL), ('en2', '169.254.9.9'), ('wlan0', '8.8.8.8')])
        self.assertEqual(cast.phone_address(), TUNNEL)

    def test_cards_that_cannot_be_read_change_nothing(self):
        """Windows has no such list."""
        self.phone(WIFI, TypeError('no such list'))
        self.assertEqual(cast.phone_address(), WIFI)

    def test_the_real_cards_never_raise(self):
        self.assertIn(type(cast.phone_address()), (str, type(None)))


class TheSearch(Net):
    def search(self):
        asked = []

        def locations(hosts, wait):
            asked.append(list(hosts))
            return {}
        said = []
        with mock.patch.object(cast, 'ssdp_locations', locations), mock.patch.object(android_tv, 'answering', lambda places, wait: {(h, 8060) for h, p in places if h == '192.168.1.50'}), \
                mock.patch.object(cast, 'http_get', lambda url, timeout: b'<device-info><user-device-name>Roku</user-device-name></device-info>'):
            return android_tv.find(cast, cast.phone_address(), said.append), asked, said

    def test_with_a_vpn_the_tv_on_the_wifi_is_found(self):
        self.phone(TUNNEL, [('tun0', TUNNEL), ('wlan0', WIFI)])
        self.assertEqual(self.search()[0], [{'kind': 'roku', 'host': '192.168.1.50', 'name': 'Roku'}])

    def test_without_any_wifi_no_other_network_is_searched(self):
        """The sheet then says at once: No TV found. Check that it is on and on the same Wi-Fi."""
        for way, cards in ((TUNNEL, [('tun0', TUNNEL), ('rmnet0', MOBILE)]), (MOBILE, [('rmnet0', MOBILE)]), (None, [])):
            with self.subTest(way=way):
                self.phone(way, cards)
                tvs, asked, said = self.search()
                self.assertEqual((tvs, asked), ([], []))
                self.assertEqual(len(said), 1)
                self.assertNotIn(str(way), said[0])


class NoneFound(Net):
    PLAIN = 'No TV found. Check that it is on and on the same Wi-Fi.'

    def words(self, way, out, cards):
        self.phone(way, cards)
        with mock.patch.object(cache_tune, 'local_address', lambda: out):
            return android_tv.none_found(self.PLAIN)

    def test_a_vpn_is_named_when_one_is_on(self):
        """Also a VPN that leaves the home network alone: the phone's way to the TV is then the Wi-Fi card, its way out the tunnel."""
        for way in (TUNNEL, WIFI):
            self.assertEqual(self.words(way, TUNNEL, [('tun0', TUNNEL), ('wlan0', WIFI)]), android_tv.VPN_ON)

    def test_else_the_words_stay(self):
        self.assertEqual(self.words(WIFI, WIFI, [('wlan0', WIFI)]), self.PLAIN)
        self.assertEqual(self.words(WIFI, WIFI, [('tun1', '10.9.0.1'), ('wlan0', WIFI)]), self.PLAIN)           # a helper tunnel
        self.assertEqual(self.words(TUNNEL, TUNNEL, [('tun0', TUNNEL), ('rmnet0', MOBILE)]), self.PLAIN)        # no Wi-Fi: that is what is missing
        self.assertEqual(self.words(WIFI, WIFI, TypeError('no such list')), self.PLAIN)


if __name__ == '__main__':
    unittest.main()
