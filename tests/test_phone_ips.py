"""Tests for the Phones list's Local IP and Public IP (azan_sip/web.py phone_addresses):
python3 -m unittest discover -s tests"""
import unittest

from azan_sip.web import own_signins, phone_addresses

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


class OwnSignins(unittest.TestCase):
    """An extension shared by two phones: each sign-in counts for one phone only."""
    POLY, OTHER = "64167f17966b", "64167f163162"

    def test_phone_that_never_fetched_isnt_signed_in(self):
        b = signin("sip:103@192.168.0.40:5060", "45.146.61.162:5060", "PolycomVVX-VVX_411-UA/6.4.0.0001")
        got = own_signins({self.POLY: ["103"], self.OTHER: ["103"]}, {"103": [b]},
                          {self.POLY: {"ip": "45.146.61.162", "brand": "Polycom", "at": 10}})
        self.assertEqual(got.get((self.POLY, "103")), [b])
        self.assertFalse(got.get((self.OTHER, "103")))

    def test_mac_in_user_agent_wins(self):
        b = signin("sip:105@192.168.0.41", "45.146.61.162:5060", f"Yealink SIP-T54W 96.86 {MAC}")
        got = own_signins({MAC: ["105"], self.OTHER: ["105"]}, {"105": [b]},
                          {self.OTHER: {"ip": "45.146.61.162", "brand": "Yealink", "at": 10}})
        self.assertEqual(got.get((MAC, "105")), [b])
        self.assertFalse(got.get((self.OTHER, "105")))

    def test_two_sign_ins_two_phones(self):
        a = signin("sip:103@192.168.0.40", "45.146.61.162:5060", "PolycomVVX-VVX_411-UA/6.4")
        b = signin("sip:103@192.168.30.2", "45.86.9.97:5060", "PolycomVVX-VVX_411-UA/6.4")
        got = own_signins({self.POLY: ["103"], self.OTHER: ["103"]}, {"103": [a, b]},
                          {self.POLY: {"ip": "45.146.61.162", "brand": "Polycom", "at": 10},
                           self.OTHER: {"ip": "45.86.9.97", "brand": "Polycom", "at": 5}})
        self.assertEqual(got[(self.POLY, "103")], [a])
        self.assertEqual(got[(self.OTHER, "103")], [b])

    def test_both_phones_signed_in_before_either_fetched(self):
        # after a restart, before the phones download their settings again: two sign-ins, two phones
        a = signin("sip:103@192.168.0.40", "45.146.61.162:5060", "PolycomVVX-VVX_411-UA/6.4")
        b = signin("sip:103@192.168.0.41", "45.146.61.162:5061", "PolycomVVX-VVX_411-UA/6.4")
        got = own_signins({self.POLY: ["103"], self.OTHER: ["103"]}, {"103": [a, b]}, {})
        self.assertTrue(got.get((self.POLY, "103")))
        self.assertTrue(got.get((self.OTHER, "103")))

    def test_both_behind_one_router_both_fetched(self):
        a = signin("sip:103@192.168.0.40", "45.146.61.162:5060", "PolycomVVX-VVX_411-UA/6.4")
        b = signin("sip:103@192.168.0.41", "45.146.61.162:5061", "PolycomVVX-VVX_411-UA/6.4")
        seen = {self.POLY: {"ip": "45.146.61.162", "brand": "Polycom", "at": 10},
                self.OTHER: {"ip": "45.146.61.162", "brand": "Polycom", "at": 5}}
        got = own_signins({self.POLY: ["103"], self.OTHER: ["103"]}, {"103": [a, b]}, seen)
        self.assertEqual(len(got[(self.POLY, "103")]) + len(got[(self.OTHER, "103")]), 2)
        self.assertTrue(got[(self.POLY, "103")] and got[(self.OTHER, "103")])

    def test_extension_on_one_phone_keeps_every_sign_in(self):
        a = signin("sip:101@10.0.0.2", "10.0.0.2:5060")
        self.assertEqual(own_signins({MAC: ["101"]}, {"101": [a]}, {}), {(MAC, "101"): [a]})


if __name__ == "__main__":
    unittest.main()
