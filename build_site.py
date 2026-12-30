#!/usr/bin/env python3
"""Build a static, searchable, no-dependency GitHub Pages download catalog."""
import argparse
import html
import json
from pathlib import Path
import shutil

URL = 'https://mahdintm.github.io/netatlas-country-ip-lists/'
DOWNLOAD_FILENAMES = ('country.json',) + tuple(
    f'{family}.{extension}'
    for family in ('ipv4', 'ipv6')
    for extension in ('cidr', 'rsc', 'conf', 'nft', 'ipset')
)


def validate_downloads(root, code, data):
    # The client constructs these canonical URLs when a format is selected.
    files = data.get('files')
    if not isinstance(files, dict):
        raise ValueError(f'{code}: missing or invalid manifest files mapping')
    for filename in DOWNLOAD_FILENAMES:
        if filename not in files:
            raise ValueError(f'{code}: missing manifest download {filename}')
        if files[filename] != f'countries/{code}/{filename}':
            raise ValueError(f'{code}: unexpected path for {filename}')
    unexpected = files.keys() - DOWNLOAD_FILENAMES
    if unexpected:
        raise ValueError(f'{code}: unsupported manifest downloads: {", ".join(sorted(unexpected))}')
    if 'routeros' not in data:
        raise ValueError(f'{code}: missing manifest download list.rsc (routeros)')
    routeros = data['routeros']
    if routeros != f'countries/{code}/list.rsc':
        raise ValueError(f'{code}: unexpected combined RouterOS path')
    for path in (*files.values(), routeros):
        if not (root / path).is_file():
            raise ValueError(f'Missing download: {path}')


def build(root, output):
    countries = json.loads((root / 'countries/index.json').read_text(encoding='utf-8'))['countries']
    for code, data in countries.items():
        validate_downloads(root, code, data)
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(root / 'countries', output / 'countries', dirs_exist_ok=True)
    rows = []
    for code, data in sorted(countries.items(), key=lambda item: item[1]['name'].casefold()):
        name = html.escape(data['name'])
        name_attr = html.escape(data['name'], quote=True)
        source = html.escape(data['source'], quote=True)
        default_path = html.escape(data['files']['ipv4.cidr'], quote=True)
        rows.append(
            f'<tr role="row" data-code="{code}" data-name="{name_attr}">'
            f'<th scope="row" role="rowheader" class="country"><span class="country-code">{code}</span>'
            f'<div><span class="country-name">{name}</span><a class="source" href="{source}" '
            f'aria-label="NetAtlas source for {name_attr}">NetAtlas source <span aria-hidden="true">↗</span></a></div></th>'
            f'<td role="cell" class="prefix-count"><span class="mobile-label" aria-hidden="true">IPv4</span>{data["ipv4"]:,}</td>'
            f'<td role="cell" class="prefix-count"><span class="mobile-label" aria-hidden="true">IPv6</span>{data["ipv6"]:,}</td>'
            f'<td role="cell"><div class="downloads"><a class="download" href="{default_path}" download="{code}-ipv4.cidr" '
            f'aria-label="Download ipv4.cidr for {name_attr}"><span aria-hidden="true">↓</span> ipv4.cidr</a></div></td></tr>'
        )
    stats = [(len(countries), 'Countries & regions'), (sum(d['ipv4'] for d in countries.values()), 'IPv4 prefixes'),
             (sum(d['ipv6'] for d in countries.values()), 'IPv6 prefixes'), (6, 'Download formats')]
    template = (root / 'site/index.html').read_text(encoding='utf-8')
    template = template.replace('{{STATS}}', ''.join(f'<div class="stat"><strong>{n:,}</strong><span>{label}</span></div>' for n,label in stats))
    template = template.replace('{{COUNT}}', str(len(countries))).replace('{{ROWS}}', '\n'.join(rows))
    (output / 'index.html').write_text(template, encoding='utf-8')
    for asset in ('style.css', 'app.js', 'favicon.svg'):
        shutil.copyfile(root / 'site' / asset, output / asset)
    (output / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>' + URL + '</loc></url></urlset>\n')
    (output / '.nojekyll').touch()
    print(f'Built download catalog for {len(countries)} regions')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    p.add_argument('--output', type=Path, default=Path('_site'))
    args = p.parse_args()
    build(args.root, args.output)
