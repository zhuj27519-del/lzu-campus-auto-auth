import unittest
from unittest.mock import MagicMock, patch
import platforms.win.wlan as wifi
import campus_core as app

class SelectionTests(unittest.TestCase):
    def test_strongest_saved_campus(self):
        values=[wifi.Candidate(b'iLZU','iLZU',40),wifi.Candidate(b'LZU','LZU',80)]
        self.assertEqual(wifi.choose(values,b'iLZU').ssid,b'LZU')
    def test_excludes_unsaved_unconnectable_and_other(self):
        values=[wifi.Candidate(b'iLZU','',100),wifi.Candidate(b'LZU','LZU',90,False),wifi.Candidate(b'other','other',100)]
        self.assertIsNone(wifi.choose(values,None))
    def test_preserves_other_connection(self):
        self.assertIsNone(wifi.choose([wifi.Candidate(b'LZU','LZU',100)],b'home'))
    def test_tie_keeps_current(self):
        values=[wifi.Candidate(b'iLZU','iLZU',80),wifi.Candidate(b'LZU','LZU',80)]
        self.assertEqual(wifi.choose(values,b'LZU').ssid,b'LZU')
    def test_no_visible_network(self):
        self.assertIsNone(wifi.choose([],None))

class RecoveryTests(unittest.TestCase):
    # Recovery is core logic now, so the Wi-Fi and portal collaborators are
    # arguments instead of module attributes the test has to patch.
    def setUp(self):
        self.connected=False

    def recover(self, stopped, ensure=None, login=None):
        return app.recover_connection(stopped,ensure or MagicMock(),login or MagicMock(),
                                      lambda: self.connected)

    def test_online_does_not_switch_or_login(self):
        connect,login=MagicMock(),MagicMock()
        with patch.object(app,'internet_ok',return_value=True):
            self.assertTrue(self.recover(lambda:False,connect,login))
            connect.assert_not_called(); login.assert_not_called()
    def test_wifi_before_portal(self):
        order=[]
        connect=MagicMock(side_effect=lambda _:order.append('wifi') or True)
        login=MagicMock(side_effect=lambda _:order.append('login') or True)
        with patch.object(app,'internet_ok',return_value=False):
            self.assertTrue(self.recover(lambda:False,connect,login))
        self.assertEqual(order,['wifi','login'])
    def test_wifi_recovers_without_login(self):
        login=MagicMock()
        with patch.object(app,'internet_ok',side_effect=[False,True]):
            self.assertTrue(self.recover(lambda:False,MagicMock(return_value=True),login))
            login.assert_not_called()
    def test_failed_connection_skips_login(self):
        login=MagicMock()
        with patch.object(app,'internet_ok',return_value=False):
            self.assertFalse(self.recover(lambda:False,MagicMock(return_value=False),login))
            login.assert_not_called()
    def test_cancel_skips_network(self):
        with patch.object(app,'internet_ok') as check:
            self.assertFalse(self.recover(lambda:True))
            check.assert_not_called()

    def test_connected_campus_authenticates_without_reconnect(self):
        self.connected=True
        connect,login=MagicMock(),MagicMock(return_value=True)
        with patch.object(app,'internet_ok',return_value=False):
            self.assertTrue(self.recover(lambda:False,connect,login))
            login.assert_called_once(); connect.assert_not_called()

    def test_failed_login_preserves_wifi(self):
        self.connected=True
        connect,login=MagicMock(return_value=True),MagicMock(return_value=False)
        with patch.object(app,'internet_ok',return_value=False):
            self.assertFalse(self.recover(lambda:False,connect,login))
            login.assert_called_once(); connect.assert_not_called()

    def test_form_timeout_keeps_campus_connection(self):
        # The portal form never became usable: the attempt fails, but the
        # working association is left alone so the next cycle can retry.
        self.connected=True
        connect,login=MagicMock(return_value=True),MagicMock(return_value=False)
        with patch.object(app,'internet_ok',return_value=False):
            self.assertFalse(self.recover(lambda:False,connect,login))
            connect.assert_not_called()

class WifiRaceTests(unittest.TestCase):
    def test_online_after_scan_does_not_reconnect(self):
        with patch.object(wifi,'Wlan') as factory, patch.object(wifi,'pause',return_value=True):
            client=factory.return_value
            client.interfaces.return_value=[wifi.Interface(state=wifi.WLAN_DISCONNECTED)]
            client.current.return_value=b'iLZU'
            client.networks.return_value=[wifi.Candidate(b'LZU','LZU',90)]
            self.assertTrue(wifi.ensure_campus_wifi(lambda:False,online=lambda:True))
            client.connect.assert_not_called()
            client.close.assert_called_once()

    def test_user_changes_network_during_scan(self):
        with patch.object(wifi,'Wlan') as factory, patch.object(wifi,'pause',return_value=True):
            client=factory.return_value
            client.interfaces.side_effect=[[wifi.Interface(state=wifi.WLAN_DISCONNECTED)], [wifi.Interface(state=1)]]
            client.networks.return_value=[wifi.Candidate(b'LZU','LZU',90)]
            self.assertTrue(wifi.ensure_campus_wifi(lambda:False,online=lambda:False))
            client.connect.assert_not_called()

class LoginPrivacyTests(unittest.TestCase):
    def test_sensitive_exception_message_not_logged(self):
        failed=MagicMock()
        failed.done.return_value=True
        failed.result.side_effect=RuntimeError('sensitive-sentinel')
        with self.assertLogs('campus',level='WARNING') as logs:
            app._collect([[failed,0.0]],app.RetryPolicy(),300)
        self.assertNotIn('sensitive-sentinel',' '.join(logs.output))

if __name__=='__main__': unittest.main()
