"""Regression check for authored workshop studies during Wolfram sync."""
import json
import subprocess
import sys
from pathlib import Path


def test_force_preserves_workshop(tmp_path):
    tool = Path(__file__).with_name('generate_explorer.py')
    page = tmp_path / 'explorer.html'
    original = b'<meta name="hz-study" content="authored"><h1>Local acoustics</h1>'
    page.write_bytes(original)
    urls = tmp_path / 'urls.json'
    urls.write_text(json.dumps([{'repo': tmp_path.name, 'cloud_url': 'https://www.wolframcloud.com/obj/example'}]))
    for flags in ([], ['--force']):
        subprocess.run([sys.executable, str(tool), str(tmp_path), '--embed-urls', str(urls), *flags], check=True)
        assert page.read_bytes() == original
