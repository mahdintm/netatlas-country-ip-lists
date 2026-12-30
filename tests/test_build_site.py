import json
from pathlib import Path
import shutil
import tempfile
import unittest

from build_site import build


SITE_TEMPLATES = Path(__file__).resolve().parents[1] / 'site'


class BuildSiteTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        workspace = Path(temp_dir.name)
        self.root = workspace / 'source'
        self.output = workspace / 'published'
        shutil.copytree(SITE_TEMPLATES, self.root / 'site')

        country_dir = self.root / 'countries/CI'
        country_dir.mkdir(parents=True)
        prefixes = {'ipv4': ['192.0.2.0/24'], 'ipv6': ['2001:db8::/32']}
        downloads = {'country.json': json.dumps(prefixes) + '\n'}
        for family, networks in prefixes.items():
            downloads[f'{family}.cidr'] = '\n'.join(networks) + '\n'
            for extension in ('rsc', 'conf', 'nft', 'ipset'):
                downloads[f'{family}.{extension}'] = f'# {family}.{extension} fixture\n'
        for filename, content in downloads.items():
            (country_dir / filename).write_text(content, encoding='utf-8')

        self.routeros = 'countries/CI/list.rsc'
        (self.root / self.routeros).write_text('# Combined RouterOS fixture\n', encoding='utf-8')
        self.files = {filename: f'countries/CI/{filename}' for filename in downloads}
        self.country = {
            'name': "Côte d'Ivoire",
            'source': 'https://netatlas.negincloud.com/downloads/ci',
            'ipv4': len(prefixes['ipv4']),
            'ipv6': len(prefixes['ipv6']),
            'files': self.files,
            'routeros': self.routeros,
        }
        self.write_manifest()

    def write_manifest(self):
        manifest = {'countries': {'CI': self.country}}
        (self.root / 'countries/index.json').write_text(
            json.dumps(manifest, ensure_ascii=False), encoding='utf-8'
        )

    def test_build_publishes_country_downloads_and_favicon(self):
        build(self.root, self.output)

        page = (self.output / 'index.html').read_text(encoding='utf-8')
        self.assertIn('<span class="country-name">Côte d&#x27;Ivoire</span>', page)
        self.assertIn('data-name="Côte d&#x27;Ivoire"', page)
        self.assertIn('href="countries/CI/ipv4.cidr" download="CI-ipv4.cidr"', page)
        self.assertIn('rel="icon" type="image/svg+xml" href="favicon.svg"', page)
        self.assertEqual(
            (self.output / 'favicon.svg').read_bytes(),
            (SITE_TEMPLATES / 'favicon.svg').read_bytes(),
        )

        for path in (*self.files.values(), self.routeros):
            with self.subTest(path=path):
                self.assertEqual((self.output / path).read_bytes(), (self.root / path).read_bytes())

    def test_build_rejects_omitted_download_from_manifest(self):
        missing = self.files.pop('ipv6.cidr')
        (self.root / missing).unlink()
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, r'CI: missing manifest download ipv6\.cidr'):
            build(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_build_rejects_noncanonical_download_path(self):
        self.files['ipv6.cidr'] = self.files['ipv4.cidr']
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, r'CI: unexpected path for ipv6\.cidr'):
            build(self.root, self.output)

    def test_build_rejects_noncanonical_routeros_path(self):
        self.country['routeros'] = self.files['ipv4.rsc']
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, 'CI: unexpected combined RouterOS path'):
            build(self.root, self.output)

    def test_build_rejects_missing_files_mapping(self):
        del self.country['files']
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, 'CI: missing or invalid manifest files mapping'):
            build(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_build_rejects_missing_routeros_mapping(self):
        del self.country['routeros']
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, r'CI: missing manifest download list\.rsc \(routeros\)'):
            build(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_build_rejects_unsupported_download_from_manifest(self):
        self.files['extra.txt'] = 'site/style.css'
        self.write_manifest()

        with self.assertRaisesRegex(ValueError, r'CI: unsupported manifest downloads: extra\.txt'):
            build(self.root, self.output)
        self.assertFalse(self.output.exists())

    def test_build_reports_missing_combined_routeros_download(self):
        (self.root / self.routeros).unlink()

        with self.assertRaises(ValueError) as error:
            build(self.root, self.output)

        self.assertEqual(str(error.exception), f'Missing download: {self.routeros}')


if __name__ == '__main__':
    unittest.main()
