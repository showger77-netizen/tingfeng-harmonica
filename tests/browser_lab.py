"""Isolated, offline Chrome/Edge tab for integration checks."""
from pathlib import Path
from contextlib import contextmanager
from playwright.sync_api import sync_playwright
import sys
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'tests/results'
OUT.mkdir(exist_ok=True)
sys.stdout.reconfigure(encoding='utf8')
sys.stderr.reconfigure(encoding='utf8')

def expect_discard(page):
    """Accept one intentional discard. Let unexpected later prompts fail the test."""
    seen=[]
    def discard(d):
        seen.append((d.type,d.message))
        if d.type=='confirm' and '放弃' in d.message:d.accept()
        else:d.dismiss()
    page.once('dialog',discard)
    return seen

@contextmanager
def lab(width=1366,height=850):
    with sync_playwright() as api:
        exe=next((x for x in [r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',api.chromium.executable_path] if Path(x).is_file()),None)
        browser=api.chromium.launch(headless=True,executable_path=exe)
        page=browser.new_page(viewport={'width':width,'height':height},accept_downloads=True)
        errors=[]
        def error(e):
            errors.append(str(e));print("Browser error",e,flush=True)
        page.on('pageerror',error)
        page.context.set_offline(True)
        target=OUT/'package-trial.html' if 'trial' in sys.argv else ROOT/('听风口琴-单文件版.html' if 'pack' in sys.argv else 'index.html')
        page.goto(target.as_uri())
        page.wait_for_function('window.Wind?.ready')
        try:
            yield page
            assert not errors,errors
        finally:browser.close()
