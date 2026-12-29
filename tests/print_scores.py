"""Export annotated A4 practice copies through the same print path as the site."""
from pathlib import Path
import re, shutil, subprocess, sys
from playwright.sync_api import sync_playwright
import fitz
from pypdf import PdfReader
sys.stdout.reconfigure(encoding='utf-8')
sys.stderr.reconfigure(encoding='utf-8')
root=Path(__file__).resolve().parents[1]
dest=root/'output'/'pdf'
temp=root/'tmp'/'pdfs'
for d in (dest,temp): d.mkdir(parents=True,exist_ok=True)
poppler=shutil.which('pdftoppm')
with sync_playwright() as p:
    chrome=next((a for a in [r"C:\Program Files\Google\Chrome\Application\chrome.exe",r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"] if Path(a).is_file()),None)
    browser=p.chromium.launch(headless=True,executable_path=chrome)
    page=browser.new_page(viewport={'width':1200,'height':900},locale="zh-CN")
    page.context.set_offline(True)
    page.goto((root/('听风口琴-单文件版.html' if 'pack' in sys.argv else 'index.html')).as_uri())
    page.wait_for_function('Wind.ready')
    page.evaluate('document.fonts.ready')
    for song in ('sky','always','free'):
        page.evaluate('id=>{Wind.app.prefs.showChords=true;Wind.app.selectSong(id);}',song)
        name=page.locator('#title').inner_text()
        target=dest/(name+'-12孔口琴谱.pdf')
        page.pdf(path=target,format='A4',print_background=True,prefer_css_page_size=True)
        text=[p.extract_text() for p in PdfReader(target).pages]
        assert all(page_text.strip() for page_text in text),name
        assert name in text[0],name
        print(name,len(text),'pages',list(map(len,text)),text[0][:52].replace('\n',' '))
        with fitz.open(target) as pdf:
            for i,pdfpage in enumerate(pdf):
                print(i+1,pdfpage.get_text().replace('\n',' ')[-58:],pdfpage.rect.width)
                pdfpage.get_pixmap(matrix=fitz.Matrix(1.05,1.05)).save(temp/(song+'-fitz'+str(i+1)+'.png'))
        if poppler:
            result=subprocess.run([poppler,'-scale-to','1080','-png',str(target),str(temp/song)],capture_output=True)
            print('Poppler',result.returncode,result.stderr[:60])
    browser.close()
