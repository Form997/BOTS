"""Optional Chromium smoke check for public prefix and local VM modes."""
import os
import shutil
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import sync_playwright, expect
from INTERFACE.sun_dashboard.__main__ import Handler
from INTERFACE.sun_dashboard.export import ROOT
from INTERFACE.sun_mcp.session import SunSession
from INTERFACE.sun_runtime.session import PersistentSun


def check_page(page, url, local):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url)
    expect(page.locator('#trace-status')).to_have_text('Replay & kho nhớ đạt')
    expect(page.locator('#reserve')).to_have_text('60')
    expect(page.locator('.portrait img')).to_be_visible()
    page.wait_for_function('document.querySelector(".portrait img").complete && document.querySelector(".portrait img").naturalWidth>0')
    if local:
        expect(page.locator('#mode')).to_contain_text('VM cục bộ')
        expect(page.locator('#run')).to_be_visible()
        expect(page.locator('#dialogue-mode')).to_contain_text('VM cục bộ')
        page.locator('[data-intent=hello]').click()
        expect(page.locator('#talk-log')).to_contain_text('Tui nhận được lời chào')
        expect(page.locator('#live-state')).to_contain_text('đã nhận 1 khung')
    else:
        expect(page.locator('#mode')).to_have_text('Bản tái hiện công khai')
        expect(page.locator('#run')).to_be_hidden()
        page.locator('[data-intent=hello]').click()
        expect(page.locator('#talk-log')).to_contain_text('chưa tạo tín hiệu mới')
        page.locator('#talk-input').fill('Mặt Trời đang làm gì?')
        page.locator('#talk-send').click()
        expect(page.locator('#talk-log')).to_contain_text('khung mô phỏng đã ghi')
    page.locator('#next').click()
    expect(page.locator('#tick')).to_have_text('Tick 1')
    expect(page.locator('#memory-count')).to_have_text('1 mục')
    page.locator('#seek').fill('5')
    expect(page.locator('#task-phase')).to_have_text('Tạm nghỉ nhiệm vụ')
    page.locator('#seek').fill('16')
    expect(page.locator('#task-phase')).to_have_text('Tạm nghỉ nhiệm vụ')
    page.locator('#seek').fill('17')
    expect(page.locator('#task-phase')).to_have_text('Hoàn thành')
    expect(page.locator('#memory-count')).to_have_text('2 mục')
    expect(page.locator('#memories')).to_contain_text('Nhớ lại: Quan sát ban đầu')
    page.locator('#scenario').select_option('stop')
    if local:
        page.locator('#run').click()
        expect(page.locator('#notice')).to_contain_text('VM cục bộ đã chạy lại')
    page.locator('#end').click()
    expect(page.locator('#life-status')).to_have_text('Đã dừng')
    expect(page.locator('#tick')).to_have_text('Tick 7')
    expect(page.locator('#task-count')).to_have_text('1 / 2')
    page.locator('#scenario').select_option('unknown')
    page.locator('#end').click()
    expect(page.locator('#task-phase')).to_have_text('Hết ngân sách thời gian')
    expect(page.locator('#memory-count')).to_have_text('0 mục')
    page.locator('#reset').click()
    page.locator('#play').click()
    expect(page.locator('#tick')).not_to_have_text('Tick 0')
    page.locator('#play').click()
    frozen = page.locator('#tick').inner_text()
    page.wait_for_timeout(800)
    expect(page.locator('#tick')).to_have_text(frozen)
    for width in (320, 375, 768, 1440):
        page.set_viewport_size({'width':width, 'height':900})
        page.locator('#scenario').select_option('recovery')
        page.locator('#end').click()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
        expect(page.locator('#task-count')).to_have_text('2 / 2')
    assert not errors, errors
    if os.environ.get('SUN_SCREENSHOT_DIR'):
        dest=Path(os.environ['SUN_SCREENSHOT_DIR'])
        dest.mkdir(parents=True, exist_ok=True)
        page.evaluate('scrollTo(0,0)')
        page.screenshot(path=dest / ('local.png' if local else 'public.png'),full_page=True)
        page.set_viewport_size({'width':375,'height':812})
        page.screenshot(path=dest / ('local-mobile.png' if local else 'public-mobile.png'),full_page=True)


def check_persistent(page, server):
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    session=server.sun_session
    page.goto(f'http://127.0.0.1:{server.server_address[1]}/')
    expect(page.locator('#dialogue-mode')).to_have_text('VM cục bộ · lưu bền vững')
    expect(page.locator('#live-state')).to_contain_text('đồng hồ đang chạy')
    expect(page.locator('#talk-mode-note')).to_contain_text('độ ấm ảo theo lịch Phục hồi')
    # Advance from outside the page; polling must reflect actual committed state.
    session.advance(session.status()['trace_sha256'],{'greeting':1})
    expect(page.locator('#live-state')).to_contain_text('nhịp 1')
    expect(page.locator('#tick')).to_have_text('Tick 0')  # replay not mutated
    page.locator('[data-intent=hello]').click()
    expect(page.locator('#talk-log')).to_contain_text('Tui nhận được lời chào')
    expect(page.locator('#live-state')).to_contain_text('nhịp 2')
    page.once('dialog',lambda dialog: dialog.accept())
    page.locator('[data-intent=stop]').click()
    expect(page.locator('#live-state')).to_contain_text('đã dừng không thể tiếp tục')
    expect(page.locator('[data-intent=hello]')).to_be_disabled()
    page.set_viewport_size({'width':320,'height':900})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors


def main():
    with TemporaryDirectory() as tmp:
        site = Path(tmp) / 'BOTS'
        assets = site / 'INTERFACE/sun_dashboard'
        assets.mkdir(parents=True)
        shutil.copy(ROOT / 'index.html', site)
        for name in ('style.css','app.js','fixture.json','meet.js','sun-portrait.webp','voice-sample.mp3'):
            shutil.copy(ROOT / 'INTERFACE/sun_dashboard' / name, assets)
        with ThreadingHTTPServer(('127.0.0.1',0), partial(SimpleHTTPRequestHandler,directory=tmp)) as public, HTTPServer(('127.0.0.1',0), Handler) as local:
            local.sun_session=SunSession(True)
            for server in (public,local):
                Thread(target=server.serve_forever,daemon=True).start()
            try:
                with sync_playwright() as pw:
                    launch = {'headless':True}
                    chrome = os.environ.get('SUN_CHROMIUM')
                    if chrome:
                        launch['executable_path'] = chrome
                    browser = pw.chromium.launch(**launch)
                    for server, path, is_local in ((public,'/BOTS/',False),(local,'/',True)):
                        page=browser.new_page(viewport={'width':1440,'height':1000})
                        check_page(page,f'http://127.0.0.1:{server.server_address[1]}{path}',is_local)
                        page.close()
                    with HTTPServer(('127.0.0.1',0),Handler) as persistent:
                        persistent.sun_session=PersistentSun(Path(tmp)/'state.sqlite',60,'recovery')
                        persistent.sun_session.start_clock()
                        thread=Thread(target=persistent.serve_forever,daemon=True)
                        thread.start()
                        try:
                            page=browser.new_page(viewport={'width':1440,'height':1000})
                            check_persistent(page,persistent)
                            page.close()
                        finally:
                            persistent.shutdown()
                            thread.join(timeout=5)
                            persistent.sun_session.close()
                    browser.close()
            finally:
                public.shutdown()
                local.shutdown()
                local.sun_session.close()
    print('Chromium: static prefix, local VM, three scenarios, playback, responsive widths passed.')


if __name__ == '__main__':
    main()
