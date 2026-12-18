import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
from urllib.parse import quote, urlsplit

from channel_groups import GEOGRAPHIC_LABELS, LARGE_GROUP, alphabetical_band, refined_group

ROOT = Path(__file__).resolve().parent
REGIONS = ROOT / 'config/regions-zh.json'
LOGOS = ROOT / 'logos/index.json'
PUBLIC_LOGOS = ROOT / 'logos/public-index.json'
DACH = {'at', 'ch', 'de'}
# 专题优先于通用类型。每条频道只分到一个组，避免播放器里重复出现。
GENRES = {
    'top-news': '新闻', 'news': '新闻', 'sports': '体育', 'movies': '电影',
    'series': '电视剧', 'documentary': '纪录片', 'kids': '少儿', 'animation': '动漫',
    'music': '音乐', 'weather': '天气', 'business': '财经', 'legislative': '议会',
    'education': '教育', 'science': '科学', 'culture': '文化', 'travel': '旅游',
    'religious': '宗教', 'auto': '汽车', 'cooking': '美食', 'outdoor': '户外',
    'shop': '购物', 'comedy': '喜剧', 'classic': '经典', 'family': '家庭',
    'lifestyle': '生活', 'relax': '休闲', 'interactive': '互动', 'show': '综艺',
    'entertainment': '娱乐', 'public': '公共', 'general': '综合',
}
GENRE_PRIORITY = dict(zip(dict.fromkeys(GENRES.values()), range(len(GENRES))))
TECH_SUFFIX = re.compile(r'\s*[\[【]\s*(?:true|false|(?:\d{3,4}p|[248]k)|geo[ -]?blocked)\s*[\]】]\s*$', re.I)
REGION_CODE = re.compile(r'[a-z]{2}')
IDENTIFIER = re.compile(r'[A-Za-z0-9_-]+')


@dataclass(frozen=True)
class Channel:
    id: str
    name: str
    country: str
    stream: str


def read_json(path: Path):
    with path.open(encoding='utf-8-sig') as handle:
        return json.load(handle)


def records(path: Path) -> list:
    entries = read_json(path)
    if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
        raise ValueError(f'无效频道数据：{path}')
    return entries


def clean_name(name: str) -> str:
    # 只清理末尾明确的技术标签；保留频道名称里的正常括号、语言和 HD 品牌字样。
    name = ' '.join(name.split())
    while (trimmed := TECH_SUFFIX.sub('', name)) != name:
        name = trimmed.strip()
    return name


def allowed_url(value: object, *, https_only: bool = False) -> bool:
    if not isinstance(value, str) or any(c.isspace() or c in '\\<>"' for c in value):
        return False
    try:
        parsed = urlsplit(value)
        return (parsed.scheme in ({'https'} if https_only else {'http', 'https', 'rtmp', 'rtsp', 'udp', 'rtp', 'mms'})
                and bool(parsed.hostname) and (not https_only or not parsed.username))
    except ValueError:
        return False


def to_channel(entry: dict, default_country: str, regions: dict) -> Channel | None:
    ident, raw_name = entry.get('nanoid'), entry.get('name')
    if not isinstance(ident, str) or not IDENTIFIER.fullmatch(ident) or not isinstance(raw_name, str):
        raise ValueError(f'频道缺少可用的 ID 或名称：{default_country}')
    name = clean_name(raw_name)
    code = str(entry.get('country', '')).lower()
    country = code if code in regions else default_country
    streams = (entry.get('sources') or {}).get('streams', [])
    if not isinstance(streams, list):
        raise ValueError(f'频道的直播地址格式无效：{ident}')
    stream = next((url for url in streams if allowed_url(url)), None)
    return Channel(ident, name, country, stream) if name and stream else None


def logo_urls(repository: str, branch: str, index_path: Path) -> dict[str, str]:
    entries = read_json(index_path)
    urls = {}
    for key, entry in entries.items():
        if file := entry.get('file'):
            asset = index_path.parent / file
            # 资产只能引用本仓库 logos 目录中真实存在的文件。
            if not asset.is_file() or not asset.resolve().is_relative_to(index_path.parent.resolve()):
                raise ValueError(f'台标文件不存在或越过素材目录：{file}')
            if repository:
                urls[key] = f'https://raw.githubusercontent.com/{repository}/{quote(branch, safe="")}/logos/{quote(file)}'
        elif url := entry.get('url'):
            if not allowed_url(url, https_only=True):
                raise ValueError(f'无效台标地址：{key}')
            urls[key] = url
    return urls


def type_groups(categories: Path, known_ids: set[str]) -> dict[str, str]:
    assigned = {}
    for code in GENRES:
        path = categories / f'{code}.json'
        if path.is_file():
            for entry in records(path):
                ident = entry.get('nanoid')
                if isinstance(ident, str) and ident in known_ids:
                    assigned.setdefault(ident, code)
    return assigned


def attribute(value: str) -> str:
    return value.replace('"', '＂').replace('\r', ' ').replace('\n', ' ')


def split_large_groups(rows: list[tuple[int, int, str, Channel]], regions: dict) -> list[tuple[int, int, str, Channel]]:
    buckets = defaultdict(list)
    for priority, order, group, channel in rows:
        buckets[(priority, order, group)].append(channel)
    result = []
    for (priority, order, group), members in buckets.items():
        main, _, child = group.partition('·')
        subgroups = defaultdict(list)
        if child in GEOGRAPHIC_LABELS and len(members) > LARGE_GROUP:
            # 先按频道所属地拆分；很小的国家留在区域原组。
            countries = defaultdict(list)
            for channel in members:
                countries[regions.get(channel.country, child)].append(channel)
            for country, channels in countries.items():
                label = f'{main}·{country}' if len(channels) >= 40 else group
                subgroups[label].extend(channels)
        else:
            subgroups[group] = members
        for label, channels in subgroups.items():
            for channel in channels:
                final = f'{label} {alphabetical_band(channel.name)}' if child in GEOGRAPHIC_LABELS and len(channels) > LARGE_GROUP else label
                result.append((priority, order, final, channel))
    return result


def output_playlist(path: Path, channels: list[tuple[Channel, str]], urls: dict[str, str]) -> None:
    with path.open('w', encoding='utf-8', newline='\n') as out:
        out.write('#EXTM3U\n')
        for number, (channel, group) in enumerate(channels, 1):
            out.write(f'#EXTINF:-1 tvg-id="{channel.id}" tvg-chno="{number}" '
                      f'group-title="{attribute(group)}" tvg-logo="{attribute(urls.get(channel.id, ""))}",{channel.name}\n'
                      f'{channel.stream}\n')


def generate(source: Path, destination: Path, repository: str, branch: str, *,
             index_path: Path = LOGOS, public_path: Path = PUBLIC_LOGOS) -> dict:
    tv = source / 'tv'
    layout = tv if (tv / 'countries').is_dir() else tv / 'raw'
    paths = sorted(path for path in (layout / 'countries').glob('*.json') if REGION_CODE.fullmatch(path.stem))
    if not paths:
        raise ValueError('未找到地区频道数据；保留上次发布结果。')
    regions = read_json(REGIONS)
    urls = logo_urls('', branch, public_path) if public_path.is_file() else {}
    urls.update(logo_urls(repository, branch, index_path))
    lists = {}
    channels = {}
    for path in paths:
        entries = {}
        for entry in records(path):
            if channel := to_channel(entry, path.stem, regions):
                entries.setdefault(channel.id, channel)
        lists[path.stem] = list(entries.values())
        for ident, channel in entries.items():
            if ident not in channels or path.stem == channel.country:
                channels[ident] = channel
    if not channels:
        raise ValueError('总列表没有可用直播源；保留上次发布结果。')
    categories = layout / 'categories'
    if not categories.is_dir() and (tv / 'categories').is_dir():
        categories = tv / 'categories'
    groups = type_groups(categories, set(channels))
    def region_name(channel: Channel) -> str:
        return regions.get(channel.country, '其他地区')

    destination.mkdir(parents=True, exist_ok=True)
    for code, entries in lists.items():
        output_playlist(destination / f'{code}.m3u', [(c, region_name(c)) for c in entries], urls)
    ordered = sorted(channels.values(), key=lambda c: (c.country, c.name.casefold(), c.id))
    output_playlist(destination / '_all.m3u', [(c, region_name(c)) for c in ordered], urls)
    output_playlist(destination / '_dach.m3u', [(c, region_name(c)) for c in ordered if c.country in DACH], urls)
    by_type = []
    for channel in ordered:
        code = groups.get(channel.id, '')
        genre = GENRES.get(code, '其他')
        group, suborder = refined_group(genre, channel.name, channel.country, spotlight=code == 'top-news')
        by_type.append((GENRE_PRIORITY.get(genre, len(GENRES)), suborder, group, channel))
    by_type = split_large_groups(by_type, regions)
    by_type.sort(key=lambda item: (*item[:3], item[3].name.casefold(), item[3].id))
    output_playlist(destination / '_by_type.m3u', [(c, group) for _, _, group, c in by_type], urls)
    return {'lists': len(lists) + 3, 'channels': len(channels), 'typed': len(groups), 'logos': len(channels.keys() & urls.keys())}


def main() -> None:
    parser = argparse.ArgumentParser(description='生成简体中文分组的直播 M3U 播放列表')
    parser.add_argument('--source', type=Path, default=Path('famelack-channels'))
    parser.add_argument('--output', type=Path, default=Path('m3u'))
    parser.add_argument('--repository', default='')
    parser.add_argument('--branch', default='main')
    parser.add_argument('--public-logos', type=Path, default=PUBLIC_LOGOS)
    args = parser.parse_args()
    result = generate(args.source, args.output, args.repository, args.branch, public_path=args.public_logos)
    print('已生成 {lists} 份播放列表，共 {channels} 个频道；已分类 {typed} 个，含台标 {logos} 个。'.format(**result))


if __name__ == '__main__':
    main()
