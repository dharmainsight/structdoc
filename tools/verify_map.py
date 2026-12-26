"""Optional offline browser smoke test for CLI exports.

Install Playwright and Chromium separately. Set CHROMIUM or STRUCTDOC_PYTHON
to override the browser or Python used to run this checkout's CLI.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'demo'


def cli(root, *args):
    return subprocess.check_output(
        [os.environ.get('STRUCTDOC_PYTHON', sys.executable), '-B', '-m', 'structdoc',
         '--root', str(root), *args], cwd=ROOT, encoding='utf-8')


def load(browser, file, *args):
    html = cli(file.parent, 'map', file.name, *args)
    p = browser.new_page(offline=True, reduced_motion='reduce',
                         viewport={'width': 1280, 'height': 810})
    p.set_default_timeout(4000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.on('request', lambda req: errors.append(req.url) if req.url.startswith('http') else None)
    p.set_content(html)
    assert not errors, errors
    expect(p.locator('#stats')).to_contain_text('項目')
    assert p.locator('canvas').evaluate("c => c.width > 100 && c.height > 100")
    payload = json.loads(p.locator('#map-data').text_content())
    assert payload == json.loads(cli(file.parent, 'map', file.name, *args, '--json'))
    assert set(payload['nodes']) == set(payload['coords'])
    assert all(len(point) == 4 for point in payload['coords'].values())
    expect(p.locator('#stats')).to_contain_text(f"{len(payload['nodes'])} 項目")
    expect(p.locator('#stats')).to_contain_text(f"{len(payload['edges'])} 関係")
    return p, errors


def search(p, query):
    box = p.locator('#search')
    box.fill(query)
    box.press('Enter')


def graph_check(p, name, file):
    expect(p.locator('#name')).to_have_text(name)
    expected = json.loads(cli(DEMO, 'graph', file, name))
    del expected['version']
    assert json.loads(p.locator('#json').text_content()) == expected
    assert expected['summary'] in p.locator('#note').text_content()
    assert 'summary' in p.locator('#source').text_content()


def box_widths(p):
    # Inspect the actual red and blue geometry, not just the angle readout.
    return p.locator('canvas').evaluate("""c => {
        const {width, height} = c;
        const {data} = c.getContext('2d').getImageData(0, 0, width, height);
        const left = [width, width], right = [0, 0];
        for (let i = 0; i < data.length; i += 4) {
            const [r, g, b] = [data[i], data[i+1], data[i+2]];
            const k = r > 200 && g < 100 && b < 130 ? 0 : b > 200 && r < 90 && g < 160 ? 1 : -1;
            if (k === -1) continue;
            const x = (i / 4) % width;
            left[k] = Math.min(left[k], x);
            right[k] = Math.max(right[k], x);
        }
        return right.map((r, k) => r - left[k]);
    }""")


def controls(p):
    p.locator('#plus').click()
    expect(p.locator('#scale')).not_to_have_text('100%')
    p.locator('#minus').click()
    p.locator('#panel').click()
    expect(p.locator('aside')).to_be_hidden()
    p.locator('#panel').click()
    expect(p.locator('aside')).to_be_visible()
    p.locator('#settings').click()
    p.locator('#only').check()
    expect(p.locator('#stats')).to_contain_text('16 頂点')
    red, blue = box_widths(p)
    assert red > blue > 0
    for i in range(3):
        p.locator('#plane').select_option(index=i)
        p.locator('#angle').press('Home')
        expect(p.locator('#degrees')).to_have_text('0°')
        p.locator('#flip').click()
        expect(p.locator('#degrees')).to_have_text('180°')
        red, blue = box_widths(p)
        assert blue > red > 0, (i, red, blue)
    p.locator('#settings').click()
    p.locator('#only').uncheck()
    p.locator('#closePrefs').click()
    p.locator('#slice').press('End')
    expect(p.locator('#zero')).to_have_text('+1.00')
    p.locator('#zero').click()
    expect(p.locator('#zero')).to_have_text('0.00')
    p.locator('#settings').click()
    p.locator('#projection').select_option(index=1)
    expect(p.locator('#flip')).to_be_disabled()
    p.locator('#frame').uncheck()
    p.locator('#frame').check()
    p.locator('#projection').select_option(index=0)
    with p.expect_download() as download:
        p.locator('#save').click()
    assert download.value.path().read_bytes().startswith(b'\x89PNG')
    p.locator('#settings').click()
    with p.expect_download() as download:
        p.locator('#positions').click()
    positions = json.loads(download.value.path().read_text(encoding='utf-8'))
    original = json.loads(p.locator('#map-data').text_content())
    assert positions['w_basis'] == original['w_basis']
    assert positions['coords'] == original['coords']
    assert positions['selectors'] == original['selectors']
    for width in (320, 375, 760):
        p.set_viewport_size({'width': width, 'height': 740})
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width


def verify(browser):
    p, errors = load(browser, DEMO / 'workflow.yaml')
    graph_check(p, 'レビュー待ち', 'workflow.yaml')
    expect(p.locator('#list button')).to_have_count(4)
    p.locator('#list button').filter(has_text='事前確認').click()
    graph_check(p, '事前確認', 'workflow.yaml')
    p.locator('#back').click()
    expect(p.locator('#name')).to_have_text('レビュー待ち')
    p.locator('#forward').click()
    expect(p.locator('#name')).to_have_text('事前確認')
    search(p, '要因の仮説')
    graph_check(p, '担当が不明', 'workflow.yaml')
    p.locator('#home').click()
    controls(p)
    assert not errors, errors
    p.close()

    p, errors = load(browser, DEMO / 'dhamma.yaml', '--node', '正思惟')
    graph_check(p, '正思惟', 'dhamma.yaml')
    for name in ['離欲', '無瞋', '無害', '八正道']:
        expect(p.locator('#list button').filter(has_text=name)).to_have_count(1)
    p.locator('#agent').click()
    p.locator('.tabs').get_by_text('論理', exact=True).click()
    expect(p.locator('#list button')).to_have_count(0)
    # Visual filters must not silently remove context delivered to an agent.
    graph_check(p, '正思惟', 'dhamma.yaml')
    p.locator('.tabs').get_by_text('すべて', exact=True).click()
    search(p, '正念')
    p.locator('#list button').filter(has_text='四念処').click()
    graph_check(p, '四念処', 'dhamma.yaml')
    p.locator('#chain').click()
    p.locator('#steps button').filter(has_text='七覚支').click()
    expect(p.locator('#name')).to_have_text('七覚支')
    p.locator('#overview').click()
    p.locator('#around').click()
    p.locator('#home').click()
    expect(p.locator('#name')).to_have_text('正思惟')
    assert not errors, errors
    p.close()

    p, errors = load(browser, DEMO / 'upanisa.yaml')
    expect(p.locator('#name')).to_have_text('苦')
    p.locator('#chain').click()
    p.locator('#steps button').filter(has_text='信').click()
    expect(p.locator('#name')).to_have_text('信')
    expect(p.locator('#coords span').last).to_contain_text('+0.09')
    expect(p.locator('#zero')).to_have_text('+0.09')
    assert not errors, errors
    p.close()

    p, errors = load(browser, DEMO / 'config.yaml', '--node', '["system","auth"]')
    expect(p.locator('#name')).to_contain_text('auth')
    expect(p.locator('#chain')).to_be_hidden()
    expect(p.locator('#cut label')).to_contain_text('文書順')
    expect(p.locator('#coords span')).to_have_count(4)
    search(p, 'port')
    expect(p.locator('#name')).to_contain_text('port')
    assert '5432' in p.locator('#source').text_content()
    search(p, 'api_key')
    assert 'api_key' in p.locator('#source').text_content()
    assert json.loads(p.locator('#json').text_content())['selector'] == ['system','auth','methods',1]
    assert not errors, errors
    p.close()

    with TemporaryDirectory() as tmp:
        f = Path(tmp) / 'sample.yaml'
        f.write_text("""'a.b':
  - {}
  - []
  - null
  - false
  - 0
  - 'literal </script> & <b>tag</b>'
other:
  'a.b': second
""", encoding='utf-8')
        p, errors = load(browser, f)
        search(p, 'literal')
        assert 'literal </script> & <b>tag</b>' in p.locator('#source').text_content()
        expect(p.locator('#source b')).to_have_count(0)
        assert not errors, errors
        p.close()

        f.write_text(''.join(f'key_{i}: {i}\n' for i in range(200)), encoding='utf-8')
        p, errors = load(browser, f)
        expect(p.locator('#stats')).to_contain_text('画面内 201 項目')
        search(p, 'key_199')
        expect(p.locator('#name')).to_have_text('key_199')
        assert not errors, errors
        p.close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get('CHROMIUM', shutil.which('chromium')))
        try:
            verify(browser)
            print('NenMap browser smoke test passed.')
        finally:
            browser.close()
