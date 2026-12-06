import os
import sys
import time
import unittest

try:
    from campus_process import run_bounded
except ImportError:
    # pywin32 is a Windows-only dependency; keep discovery working elsewhere.
    run_bounded = None

@unittest.skipIf(run_bounded is None, 'Windows Job Object unavailable')
class ProcessTests(unittest.TestCase):
    def test_pre_cancel_does_not_launch(self):
        self.assertIsNone(run_bounded(['nonexistent'],1,lambda:True))

@unittest.skipUnless(run_bounded and os.environ.get('CAMPUS_PROCESS_TEST')=='1','Opt-in process lifecycle tests')
class ProcessIntegrationTests(unittest.TestCase):
    def test_complete_login_worker_with_offline_portal(self):
        code = '''import os
import campus_core
import portal_browser
from platforms.browser import browser_session
from test_portal_browser import FORM
original=portal_browser.prepare_form
pages=[]
def prepare(page):
    pages.append(page)
    page.route('**/*',lambda route: route.fulfill(status=200,content_type='text/html',body=FORM))
    return original(page)
portal_browser.prepare_form=prepare
campus_core.internet_ok=lambda: bool(pages) and pages[0].locator('#result').inner_text()=='accepted'
ok=portal_browser.login_once(lambda:False,lambda:('test-account','test-only-password'),browser_session)
os._exit(0 if ok else 2)
'''
        self.assertEqual(run_bounded([sys.executable,'-c',code],20,cwd=__import__('pathlib').Path(__file__).parent),0)
    def test_exit_status(self):
        self.assertEqual(run_bounded([sys.executable,'-c','raise SystemExit(7)'],5),7)
    def test_deadline_terminates_hanging_worker(self):
        start=time.monotonic()
        self.assertIsNone(run_bounded([sys.executable,'-c','import time; time.sleep(120)'],.5))
        self.assertLess(time.monotonic()-start,6)
    def test_cancel_terminates_worker(self):
        start=time.monotonic()
        self.assertIsNone(run_bounded([sys.executable,'-c','import time; time.sleep(120)'],30,lambda:time.monotonic()-start>.5))
        self.assertLess(time.monotonic()-start,6)

if __name__=='__main__':unittest.main()
