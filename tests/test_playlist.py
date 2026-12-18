import importlib.util
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest

from channel_groups import refined_group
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
                         ['新闻·非洲', '体育·综合赛事', '其他·非洲'])
        self.assertEqual(len(kinds), len(self.read_list('_all.m3u')))

    def test_refined_group_examples(self):
        cases = [
            ('新闻', 'BBC News UK HD', 'uk', False, '新闻·国际与焦点'),
            ('新闻', 'Sky News', 'uk', True, '新闻·国际与焦点'),
            ('新闻', 'CNBC Japan', 'jp', False, '新闻·财经'),
            ('新闻', '未知新闻频道', 'jp', False, '新闻·东亚'),
            ('体育', 'Real Madrid TV English', 'es', False, '体育·足球'),
            ('体育', 'American Football Channel', 'us', False, '体育·美式橄榄球'),
            ('体育', 'TVS Boxing', 'us', False, '体育·格斗'),
            ('体育', 'F1 Channel', 'gb', False, '体育·赛车'),
            ('体育', 'Sports HD', 'gb', False, '体育·综合赛事'),
            ('电影', 'Sony One Hits Comédie', 'fr', False, '电影·喜剧'),
            ('电影', 'ANTENNA Horror', 'de', False, '电影·惊悚恐怖'),
            ('电影', 'Goldmines Action', 'in', False, '电影·动作冒险'),
            ('电影', 'Football', 'gb', False, '电影·欧洲'),
            ('纪录片', 'Love Nature', 'ca', False, '纪录片·自然与动物'),
            ('少儿', 'Nick Jr Club', 'us', False, '少儿·学龄前'),
            ('音乐', 'Jazz TV', 'us', False, '音乐·古典与爵士'),
            ('综合', 'General TV', 'us', False, '综合·美国'),
            ('其他', 'News Sport', 'zz', False, '其他·其他地区'),
        ]
        for genre, name, country, focus, expected in cases:
            with self.subTest(name=name):
                self.assertEqual(refined_group(genre, name, country, spotlight=focus)[0], expected)

    def test_type_index_uses_top_news_and_group_order(self):
        rows = [channel(id_, name, 'uk', f'https://example.org/{id_}') for id_, name in [
            ('A', 'Z Music'), ('B', 'A News'), ('C', 'Z News'), ('D', 'B News'),
        ]]
        put(self.layout / 'countries/uk.json', rows)
        put(self.layout / 'categories/top-news.json', [rows[2]])
        put(self.layout / 'categories/news.json', rows[1:])
        put(self.layout / 'categories/music.json', [rows[0], rows[2]])
        self.build()
        kinds = self.read_list('_by_type.m3u')
        self.assertEqual([re.search(r'tvg-id="([^"]+)"', line)[1] for line in kinds[1::2]],
                         ['C', 'B', 'D', 'A'])
        self.assertIn('group-title="新闻·国际与焦点"', kinds[1])
        self.assertEqual({line for line in kinds[2::2]}, {line for line in self.read_list('_all.m3u')[2::2]})

    def test_large_geographic_groups_split_without_duplicates(self):
        entries = [playlist.Channel(f'A{i}', f'A Channel {i}', 'fr', '') for i in range(88)]
        entries += [playlist.Channel(f'B{i}', f'B Channel {i}', 'de', '') for i in range(104)]
        output = playlist.split_large_groups([(0, 30, '新闻·欧洲', c) for c in entries], {'fr': '法国', 'de': '德国'})
        self.assertEqual({g for _, _, g, _ in output}, {'新闻·法国', '新闻·德国'})
        self.assertEqual({c.id for _, _, _, c in output}, {c.id for c in entries})
        self.assertEqual(len(output), len(entries))
        entries = [playlist.Channel(f'Z{i}', f'{["A", "G", "中文"][i%3]}{i}', 'us', '') for i in range(190)]
        output = playlist.split_large_groups([(0, 20, '其他·美国', c) for c in entries], {'us': '美国'})
        self.assertEqual({g for _, _, g, _ in output}, {'其他·美国 A–F', '其他·美国 G–L', '其他·美国 其他名称'})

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
