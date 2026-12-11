from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from utils import neshan
from utils.test_helpers import make_accountant


@override_settings(NESHAN_SERVICE_KEY="k")
class NeshanReverseTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_maps_fields_and_survives_nulls(self):
        sample = {
            "status": "OK",
            "formatted_address": "مشهد، بلوار وکیل‌آباد، پلاک ۱۰",
            "state": "خراسان رضوی",
            "city": "مشهد",
            "village": None,
            "place": None,
            "neighbourhood": "وکیل‌آباد",
        }
        resp = mock.MagicMock(status_code=200)
        resp.json.return_value = sample
        with mock.patch("utils.neshan.requests.get", return_value=resp) as get_mock:
            out = neshan.reverse_geocode("36.31001", "59.51001", user_id=1)

        self.assertEqual(out, {
            "address": "مشهد، بلوار وکیل‌آباد، پلاک ۱۰",
            "state": "خراسان رضوی",
            "city": "مشهد",
            "neighbourhood": "وکیل‌آباد",
        })
        self.assertEqual(get_mock.call_args.kwargs["headers"], {"Api-Key": "k"})

        sample_no_addr = {
            "status": "OK",
            "formatted_address": None,
            "state": "خراسان رضوی",
            "county": None,
            "district": None,
            "city": None,
            "village": "طرقبه",
            "neighbourhood": None,
            "route_name": "خیابان اصلی",
        }
        resp2 = mock.MagicMock(status_code=200)
        resp2.json.return_value = sample_no_addr
        with mock.patch("utils.neshan.requests.get", return_value=resp2):
            out2 = neshan.reverse_geocode("36.32001", "59.52001", user_id=1)

        self.assertEqual(out2["city"], "طرقبه")
        self.assertEqual(out2["address"], "خراسان رضوی، طرقبه، خیابان اصلی")

    def test_missing_key_or_bad_status_raises_without_network(self):
        with override_settings(NESHAN_SERVICE_KEY=""):
            with mock.patch("utils.neshan.requests.get") as get_mock:
                with self.assertRaises(ValueError) as ctx:
                    neshan.reverse_geocode("36.33001", "59.53001", user_id=1)
                self.assertIn("کلید سرویس نشان", str(ctx.exception))
                get_mock.assert_not_called()

        bad_resp = mock.MagicMock(status_code=200)
        bad_resp.json.return_value = {"status": "ERROR"}
        with mock.patch("utils.neshan.requests.get", return_value=bad_resp):
            with self.assertRaises(ValueError) as ctx:
                neshan.reverse_geocode("36.34001", "59.54001", user_id=1)
            self.assertIn("دریافت آدرس از نشان ممکن نشد", str(ctx.exception))

        import requests as req_lib
        with mock.patch("utils.neshan.requests.get", side_effect=req_lib.exceptions.Timeout()):
            with self.assertRaises(ValueError) as ctx:
                neshan.reverse_geocode("36.35001", "59.55001", user_id=1)
            self.assertIn("دریافت آدرس از نشان ممکن نشد", str(ctx.exception))


@override_settings(NESHAN_SERVICE_KEY="k")
class NeshanViewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.tech = User.objects.create_user(username="ns_tech", password="pw", role=User.Role.EMPLOYEE)
        self.accountant = make_accountant("ns_acc")
        self.url = reverse("projects:reverse_geocode")

    def test_permission_and_validation(self):
        self.client.force_login(self.tech)
        self.assertEqual(self.client.get(self.url, {"lat": "36.3", "lng": "59.6"}).status_code, 404)

        self.client.force_login(self.accountant)
        r_bad = self.client.get(self.url, {"lat": "abc", "lng": "59.6"})
        self.assertEqual(r_bad.status_code, 400)
        self.assertEqual(r_bad.json()["ok"], False)

        ok_resp = mock.MagicMock(status_code=200)
        ok_resp.json.return_value = {
            "status": "OK",
            "formatted_address": "مشهد، خیابان امام رضا",
            "state": "خراسان رضوی",
            "city": "مشهد",
            "neighbourhood": "امام رضا",
        }
        with mock.patch("utils.neshan.requests.get", return_value=ok_resp):
            r_ok = self.client.get(self.url, {"lat": "36.36001", "lng": "59.56001"})
        self.assertEqual(r_ok.status_code, 200)
        self.assertEqual(r_ok.json(), {
            "ok": True,
            "address": "مشهد، خیابان امام رضا",
            "state": "خراسان رضوی",
            "city": "مشهد",
            "neighbourhood": "امام رضا",
        })
