"""Tests for the Phones list's Local IP and Public IP (azan_sip/web.py phone_addresses):
python3 -m unittest discover -s tests"""
import unittest

from azan_sip.web import phone_addresses

MAC = "805e0c1340ac"


def signin(contact, frm, device=""):
    return {"contact": contact, "from": frm, "device": device}


class PhoneAddresses(unittest.TestCase):
    def test_remote_phone_behind_a_router(self):
        s = [signin("sip:101@192.168.0.23:5060;transport=UDP", "45.146.61.162:5060", "Yealink W60B 805e0c1340ac")]
        self.assertEqual(phone_addresses(MAC, s, "45.146.61.162"), ("192.168.0.23", "45.146.61.162"))

    def test_phone_on_the_box_network(self):
        s = [signin("sip:103@192.168.1.50:5060", "192.168.1.50:5060")]
        self.assertEqual(phone_addresses(MAC, s, "192.168.1.50"), ("192.168.1.50", ""))

    def test_only_downloaded_from_outside(self):
        self.assertEqual(phone_addresses(MAC, [], "45.146.61.162"), ("", "45.146.61.162"))

    def test_only_downloaded_on_the_network(self):
        self.assertEqual(phone_addresses(MAC, [], "::ffff:10.0.0.9"), ("10.0.0.9", ""))

    def test_nothing_known(self):
        self.assertEqual(phone_addresses(MAC, [], ""), ("", ""))

    def test_shared_extension_picks_this_phones_signin(self):
        s = [signin("sip:103@10.0.0.4:5060", "81.2.69.160:1024", "Yealink 001565aabbcc"),
             signin("sip:103@192.168.0.23:5060", "45.146.61.162:5060", "Yealink 805e0c1340ac")]
        self.assertEqual(phone_addresses(MAC, s), ("192.168.0.23", "45.146.61.162"))

    def test_shared_extension_picks_by_download_address(self):
        s = [signin("sip:103@10.0.0.4:5060", "81.2.69.160:1024", "PolycomVVX-VVX_411-UA/6"),
             signin("sip:103@192.168.0.40:5060", "45.146.61.162:5062", "PolycomVVX-VVX_411-UA/6")]
        self.assertEqual(phone_addresses("64167f1796", s, "45.146.61.162"), ("192.168.0.40", "45.146.61.162"))

    def test_host_name_contact_and_ipv6(self):
        s = [signin("sip:101@phone.example.com", "[2001:4860::8888]:5060")]
        self.assertEqual(phone_addresses(MAC, s), ("", "2001:4860::8888"))


if __name__ == "__main__":
    unittest.main()
