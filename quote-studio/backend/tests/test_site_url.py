"""The address in links that leave the site (WhatsApp, shared pages): a public address, never the load balancer's."""
import os
import unittest

import server
import track


class SiteUrl(unittest.TestCase):
    def setUp(self):
        self.saved_env = os.environ.pop("PUBLIC_URL", None)

    def tearDown(self):
        if self.saved_env is not None:
            os.environ["PUBLIC_URL"] = self.saved_env
        track._local.ctx = None

    def site_for(self, host, https=True):
        track._local.ctx = {"host": host, "https": https}
        return server.site_url()

    def test_the_public_addresses_are_used_over_https(self):
        self.assertEqual(self.site_for("manlink.in"), "https://manlink.in")
        self.assertEqual(self.site_for("www.manlink.in", https=False), "https://manlink.in")
        self.assertEqual(self.site_for("studio.snaplogo.in"), "https://studio.snaplogo.in")

    def test_the_load_balancer_address_is_never_used(self):
        host = "snaplogo-1234567890.ap-south-1.elb.amazonaws.com"
        self.assertEqual(self.site_for(host, https=False), "https://studio.snaplogo.in")

    def test_a_local_address_stays_local(self):
        self.assertEqual(self.site_for("127.0.0.1:8920", https=False), "http://127.0.0.1:8920")

    def test_public_url_wins_when_it_is_set(self):
        os.environ["PUBLIC_URL"] = "https://example.test/"
        self.assertEqual(self.site_for("manlink.in"), "https://example.test")


if __name__ == "__main__":
    unittest.main()
