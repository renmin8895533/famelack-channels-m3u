import importlib.util
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

from tools.build_logo_index import index_public


SCRIPT = Path(__file__).resolve().parents[1] / 'famelack-channels.py'
SPEC = importlib.util.spec_from_file_location('playlist', SCRIPT)
playlist = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = playlist
SPEC.loader.exec_module(playlist)


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')


def channel(ident, name, country, *urls, blocked=False):
    return {'nanoid': ident, 'name': name, 'country': country, 'isGeoBlocked': blocked,
            'sources': {'streams': list(urls)}}


class PlaylistTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / 'source'
        self.layout = self.source / 'tv'
        self.output = self.root / 'out'
        self.logos = self.root / 'logos/index.json'
        self.public = self.root / 'public-index.json'
        put(self.logos, {})
        put(self.public, {})

    def build(self):
        return playlist.generate(self.source, self.output, 'owner/repo', 'main',
                                 index_path=self.logos, public_path=self.public)

    def read_list(self, name):
        return (self.output / name).read_text(encoding='utf-8').splitlines()

    def test_regions_and_genres(self):
        a = channel('A', ' A2i   Music [1080p] [True] ', 'sn', 'https://example.org/a', blocked=True)
        b = channel('B', '新闻 (国语) HD', 'sn', 'https://example.org/b')
        c = channel('C', 'Sport', 'de', None, 'https://example.org/c')
        d = channel('D', 'No stream', 'sn', 'bad', 'https://example.org/d\n#EXTINF:0')
        put(self.layout / 'countries/sn.json', [a, b, d, a])
        put(self.layout / 'countries/de.json', [c, a])
        put(self.layout / 'categories/news.json', [b])
        put(self.layout / 'categories/general.json', [b, d])
        put(self.layout / 'categories/sports.json', [c])
        self.assertEqual(self.build(), {'lists': 5, 'channels': 3, 'typed': 2, 'logos': 0})
        sn = self.read_list('sn.m3u')
        self.assertEqual(sn[0], '#EXTM3U')
        self.assertEqual(len(sn), 5)
        self.assertEqual(sn[1], '#EXTINF:-1 tvg-id="A" tvg-chno="1" group-title="塞内加尔" tvg-logo="",A2i Music')
        self.assertIn('新闻 (国语) HD', sn[3])
        self.assertEqual(len(self.read_list('_dach.m3u')), 3)
        self.assertIn('group-title="塞内加尔"', self.read_list('de.m3u')[3])
        kinds = self.read_list('_by_type.m3u')
        self.assertEqual([re.search(r'group-title="([^"]+)"', line)[1] for line in kinds[1::2]],
                         ['新闻', '体育', '其他'])
        self.assertEqual(len(kinds), len(self.read_list('_all.m3u')))

    def test_old_layout_and_logo_priority(self):
        self.layout /= 'raw'
        a = channel('A', 'One', 'sn', 'https://example.org/a')
        put(self.layout / 'countries/sn.json', [a])
        put(self.public, {'A': {'url': 'https://example.org/remote.png'}})
        self.assertEqual(self.build()['logos'], 1)
        self.assertIn('https://example.org/remote.png', self.read_list('sn.m3u')[1])
        asset = self.logos.parent / 'assets/café.png'
        asset.parent.mkdir()
        asset.write_bytes(b'fixture')
        put(self.logos, {'A': {'file': 'assets/café.png'}})
        self.build()
        self.assertIn('https://raw.githubusercontent.com/owner/repo/main/logos/assets/caf%C3%A9.png',
                      self.read_list('sn.m3u')[1])
        put(self.logos, {'A': {'file': '../public-index.json'}})
        with self.assertRaisesRegex(ValueError, '越过素材目录'):
            self.build()

    def test_damaged_input_does_not_publish(self):
        put(self.layout / 'countries/sn.json', {})
        with self.assertRaisesRegex(ValueError, '无效频道数据'):
            self.build()
        self.assertFalse(self.output.exists())

    def test_public_matching(self):
        a = channel('A', 'A2i Music', 'sn', 'https://example.org/live')
        b = channel('B', 'Same', 'sn', 'https://example.org/live')
        c = channel('C', 'A2i Music HD', 'sn', 'https://example.org/live')
        put(self.layout / 'countries/sn.json', [a, b, c])
        exact = {'id': 'Music.sn', 'name': 'A2i-Music', 'country': 'SN'}
        channels = [exact, {**exact, 'id': 'Music.us', 'country': 'US'},
                    {**exact, 'id': 'One.sn', 'name': 'Same'}, {**exact, 'id': 'Two.sn', 'name': 'Same'}]
        image = {'channel': 'Music.sn', 'feed': None, 'url': 'https://img.example.org/a.webp',
                 'format': 'WebP', 'in_use': True}
        alternatives = [{**image, 'url': 'https://127.0.0.1/a.png'},
                        {**image, 'url': 'https://login@img.example.org/a.png'},
                        {**image, 'feed': 'regional'}, {**image, 'channel': 'One.sn'}]
        self.assertEqual(index_public(self.source, channels, alternatives), {})
        self.assertEqual(index_public(self.source, channels, [image, *alternatives]),
                        {'A': {'name': 'A2i Music', 'country': 'sn', 'id': 'Music.sn', 'url': image['url']}})

        put(self.layout / 'countries/uk.json', [channel('U', 'Travel TV', 'uk', 'https://example.org/u')])
        uk = {'id': 'TravelTV.uk', 'name': 'Travel TV', 'country': 'GB'}
        uk_logo = {**image, 'channel': 'TravelTV.uk'}
        self.assertIn('U', index_public(self.source, [uk], [uk_logo]))


if __name__ == '__main__':
    unittest.main()
