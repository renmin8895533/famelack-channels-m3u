import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlsplit


def key(name: str) -> str:
    value = unicodedata.normalize('NFKC', name).casefold()
    # 仅忽略排版差异，不删除 HD、频道编号、时移或语言等区别。
    return ''.join(c for c in value if c.isalnum() or c in '+&')


def country_key(code: str) -> str:
    return {'uk': 'gb', 'el': 'gr'}.get(code.lower(), code.lower())


def read(path: Path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def public_https(url: object) -> bool:
    if not isinstance(url, str) or any(c.isspace() or c in '\\<>"' for c in url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname or ''
        return (parts.scheme == 'https' and not parts.username and parts.port in (None, 443)
                and re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,63}', host) is not None
                and not host.endswith(('.lan', '.local', '.internal', '.onion', '.test', '.localhost')))
    except ValueError:
        return False


def index_public(source: Path, channels: list[dict], logos: list[dict]) -> dict:
    if not isinstance(channels, list) or not isinstance(logos, list) or not channels or not logos:
        raise ValueError('公开频道或台标索引无效')
    identities = defaultdict(set)
    for entry in channels:
        name, code, ident = entry.get('name'), entry.get('country'), entry.get('id')
        if not (isinstance(name, str) and isinstance(code, str) and isinstance(ident, str) and not entry.get('closed')):
            continue
        for candidate in [name, *(entry.get('alt_names') or [])]:
            if isinstance(candidate, str) and (normalized := key(candidate)):
                identities[(country_key(code), normalized)].add(ident)
    assets = defaultdict(list)
    for entry in logos:
        url, ident = entry.get('url'), entry.get('channel')
        if (isinstance(ident, str) and entry.get('feed') is None and entry.get('in_use') is True
                and public_https(url) and entry.get('format') in {'PNG', 'JPEG', 'JPG', 'WebP', 'WEBP'}):
            assets[ident].append(url)
    tv = source / 'tv'
    countries = tv / ('countries' if (tv / 'countries').is_dir() else 'raw/countries')
    result = {}
    for path in sorted(countries.glob('*.json')):
        if not re.fullmatch('[a-z]{2}', path.stem):
            continue
        for entry in read(path):
            code, name, ident = entry.get('country'), entry.get('name'), entry.get('nanoid')
            if not all(isinstance(value, str) for value in (code, name, ident)):
                continue
            matches = identities[(country_key(code), key(name))]
            if len(matches) != 1:
                continue
            public_id = next(iter(matches))
            urls = sorted(set(assets[public_id]))
            if urls:
                result[ident] = {'name': name, 'country': code.lower(), 'id': public_id, 'url': urls[0]}
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description='按地区与名称精确匹配 iptv-org 的公开台标索引')
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--channels', type=Path, required=True)
    parser.add_argument('--logos', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = index_public(args.source, read(args.channels), read(args.logos))
    if not result:
        raise SystemExit('公开台标索引未匹配到频道，保留上次缓存。')
    args.output.parent.mkdir(exist_ok=True, parents=True)
    # 每条记录一行，便于查找，并避免大体积缩进。
    records = [f'  {json.dumps(ident)}: {json.dumps(data, ensure_ascii=False)}' for ident, data in sorted(result.items())]
    args.output.write_text('{\n' + ',\n'.join(records) + '\n}\n', encoding='utf-8', newline='\n')
    print(f'公开台标索引精确匹配 {len(result)} 个频道。')


if __name__ == '__main__':
    main()
