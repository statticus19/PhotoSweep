from playwright.sync_api import sync_playwright
from pathlib import Path
import subprocess
with sync_playwright() as pw:
 b=pw.chromium.launch(args=['--no-sandbox'])
 p=b.new_page(viewport=dict(width=390,height=820))
 p.set_default_timeout(2500)
 p.on('pageerror',lambda e:print(e))
 p.goto(Path('PhotoSweep.html').resolve().as_uri())
 p.click('#keep')
 p.keyboard.press('ArrowLeft')
 assert p.inner_text('#trash')=='Queue · 1'
 p.click('#trash')
 p.click('#list button')
 assert p.inner_text('#name')=='Blue hour'
 p.click('#skip')
 p.click('#undo')
 assert p.inner_text('#name')=='Blue hour'
 p.mouse.move(300,300);p.mouse.down();p.mouse.move(65,300);p.mouse.up()
 assert p.inner_text('#trash')=='Queue · 1'
 p.click('#undo')
 assert p.inner_text('#trash')=='Queue · 0'
 p.click('#library')
 subprocess.run('ffmpeg -loglevel error -y -f lavfi -i color=blue:s=320x240:d=2 /tmp/test.webm'.split(),check=True)
 p.set_input_files('#files','/tmp/test.webm')
 p.click('#keep')
 assert p.inner_text('#name')=='Review complete'
 print('PASS')
