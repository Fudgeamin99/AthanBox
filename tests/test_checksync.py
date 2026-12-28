"""Tests for "Update now" and "Reboot and update" (SipServer.check_sync): python3 -m unittest discover -s tests"""
import time
import unittest

from azan_sip import sipserver


def sent(reboot):
    srv = sipserver.SipServer(5060, "192.168.1.20", [sipserver.Account("101", "pw", kind="phone")])
    srv.bindings["101"] = {"sip:101@192.168.1.50:5062": sipserver.Binding(
        "101", "sip:101@192.168.1.50:5062", ("192.168.1.50", 5062), time.time() + 300, "Yealink SIP-T54W")}
    out = []
    srv.send = lambda data, addr: out.append(data.decode())
    srv.check_sync({"101"}, timeout=0.1, reboot=reboot)
    return out


class CheckSync(unittest.TestCase):
    def test_update_now(self):
        msgs = sent(False)
        self.assertTrue(msgs)
        self.assertIn("Event: check-sync;reboot=false", msgs[0])

    def test_reboot_and_update(self):
        msgs = sent(True)
        self.assertIn("Event: check-sync;reboot=true", msgs[0])


if __name__ == "__main__":
    unittest.main()
