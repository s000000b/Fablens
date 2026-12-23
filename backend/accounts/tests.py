import base64
from io import BytesIO

from PIL import Image
from django.urls import reverse
from rest_framework.test import APITestCase

from community.models import CaseReport
from fab.models import Lot, ProcessStep, Wafer

from .models import User


class AccountsApiTests(APITestCase):
    password = "fixture-only-Passphrase-290!"

    def setUp(self):
        self.user = User.objects.create_user(username="member", password=self.password)
        self.other = User.objects.create_user(username="other", password=self.password)
        self.step = ProcessStep.objects.create(code="ETCH", name="식각")

    def login(self, username):
        response = self.client.post(
            reverse("token_obtain_pair"),
            {"username": username, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        return response.data

    def test_avatar_upload_validation_and_removal(self):
        stream = BytesIO()
        Image.new("RGB", (256, 256)).save(stream, "PNG")
        prefix = "data:image/png;base64,"
        payload = {"username": "photo", "password": self.password, "avatar": "Scratch",
                   "avatar_image": prefix + base64.b64encode(stream.getvalue()).decode()}
        response = self.client.post(reverse("signup"), payload, format="json")
        self.assertEqual(response.status_code, 201)
        public = reverse("public_profile", args=["photo"])
        image = self.client.get(public).data["avatar_image"]
        self.assertTrue(image.startswith(prefix))
        self.client.force_authenticate(User.objects.get(username="photo"))
        me = reverse("me")
        for invalid in ("https://example.com", prefix + "AAAA", prefix + "!"):
            self.assertEqual(self.client.patch(me, {"avatar_image": invalid}, format="json").status_code, 400)
        self.assertEqual(self.client.patch(me, {"bio": "abc"}, format="json").data["avatar_image"], image)
        self.assertEqual(self.client.patch(me, {"avatar_image": ""}, format="json").status_code, 200)
        self.assertEqual(self.client.get(public).data["avatar_image"], "")
        self.assertEqual(self.client.get(public).data["avatar"], "Scratch")

    def test_profile_preferences_and_visibility(self):
        payload = {
            "username": "analyst", "password": self.password, "avatar": "Donut",
            "affiliation_type": "교육기관", "affiliation": "SSAFY", "role": "학생",
            "experience": "입문자", "interest_patterns": ["Center", "Center", "Scratch"],
            "interest_steps": [self.step.pk],
        }
        response = self.client.post(reverse("signup"), payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["interest_patterns"], ["Center", "Scratch"])
        url = reverse("public_profile", args=["analyst"])
        public = self.client.get(url).data
        self.assertEqual(public["avatar"], "Donut")
        for key in ("affiliation", "experience", "interest_patterns", "interest_step_names"):
            self.assertNotIn(key, public)
        self.client.force_authenticate(User.objects.get(username="analyst"))
        me = reverse("me")
        self.assertEqual(self.client.get(me).data["affiliation"], "SSAFY")
        for key in ("avatar", "role", "affiliation_type", "experience", "interest_patterns"):
            value = ["unknown"] if key == "interest_patterns" else "unknown"
            self.assertEqual(self.client.patch(me, {key: value}, format="json").status_code, 400)
        flags = {"show_affiliation": True, "show_experience": True, "show_interests": True}
        self.assertEqual(self.client.patch(me, flags, format="json").status_code, 200)
        self.client.force_authenticate(self.other)
        public = self.client.get(url).data
        self.assertEqual(public["interest_step_names"], ["식각"])
        self.assertEqual(public["affiliation"], "SSAFY")
        self.assertEqual(public["experience"], "입문자")

    def test_activity_counts_and_private_bookmarks(self):
        wafer = Wafer.objects.create(lot=Lot.objects.create(lot_name="L1"), wafer_index=1,
            die_size=1, map_data=[[1]], width=1, height=1, failure_type="none", yield_rate=1, defect_count=0)
        report = CaseReport.objects.create(author=self.other, title="sample")
        report.like_users.add(self.user, self.other)
        report.bookmark_users.add(self.user)
        wafer.bookmarked_by.add(self.user)
        data = self.client.get(reverse("public_profile", args=["other"])).data
        self.assertEqual((data["report_count"], data["received_likes"]), (1, 2))
        reports = self.client.get(reverse("user_reports", args=["other"])).data
        self.assertEqual(reports["results"][0]["like_count"], 2)
        for name in ("saved_reports", "saved_wafers"):
            url = reverse(name)
            self.client.force_authenticate(None)
            self.assertEqual(self.client.get(url).status_code, 401)
            self.client.force_authenticate(self.other)
            self.assertEqual(self.client.get(url, {"username": "member"}).data["count"], 0)
            self.client.force_authenticate(self.user)
            data = self.client.get(url).data
            self.assertEqual(data["count"], 1)
            if name == "saved_wafers":
                self.assertEqual(data["results"][0]["map_data"], [[1]])

    def test_signup_hashes_password_and_accepts_optional_interest_steps(self):
        signup = reverse("signup")
        response = self.client.post(
            signup, {"username": "new-member", "password": self.password}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("password", response.data)
        self.assertEqual(response.data["interest_steps"], [])
        self.assertTrue(User.objects.get(username="new-member").check_password(self.password))
        duplicate = self.client.post(
            signup, {"username": "new-member", "password": self.password}, format="json"
        )
        self.assertEqual(duplicate.status_code, 400)
        invalid = self.client.post(
            signup,
            {"username": "invalid", "password": self.password, "interest_steps": [9999]},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertFalse(User.objects.filter(username="invalid").exists())

    def test_profile_updates_only_authenticated_user(self):
        url = reverse("me")
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_authenticate(self.user)
        payload = {"nickname": "새 이름", "interest_steps": [self.step.pk]}
        response = self.client.patch(url, payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["interest_steps"], [self.step.pk])
        self.assertEqual(self.client.get(url).data["nickname"], "새 이름")
        self.assertEqual(
            self.client.patch(url, {"interest_steps": []}, format="json").data["interest_steps"],
            [],
        )
        public = reverse("public_profile", kwargs={"username": self.other.username})
        self.assertEqual(self.client.get(public).data["nickname"], "")
        self.assertNotIn("interest_steps", self.client.get(public).data)

    def test_follow_is_directional_and_repeatable(self):
        url = reverse("follow", kwargs={"username": self.other.username})
        other_profile = reverse("public_profile", kwargs={"username": self.other.username})
        self.assertEqual(self.client.post(url).status_code, 401)
        self.assertEqual(self.client.get(other_profile).status_code, 200)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.post(url).status_code, 201)
        self.assertEqual(self.client.post(url).status_code, 201)
        profile = self.client.get(other_profile).data
        self.assertEqual((profile["follower_count"], profile["following_count"]), (1, 0))
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.delete(url).status_code, 204)
        self.assertEqual(self.client.get(other_profile).data["follower_count"], 0)
        self.assertEqual(
            self.client.post(reverse("follow", kwargs={"username": self.user.username})).status_code,
            400,
        )

    def test_refresh_rotation_and_logout_restrict_token_owner(self):
        refresh_url = reverse("token_refresh")
        logout_url = reverse("token_blacklist")
        own, other = self.login(self.user.username), self.login(self.other.username)
        old = {"refresh": own["refresh"]}
        rotated = self.client.post(refresh_url, old, format="json")
        self.assertEqual(rotated.status_code, 200)
        self.assertEqual(self.client.post(refresh_url, old, format="json").status_code, 401)
        payload = {"refresh": rotated.data["refresh"]}
        self.assertEqual(self.client.post(logout_url, payload, format="json").status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {rotated.data['access']}")
        self.assertEqual(
            self.client.post(logout_url, {"refresh": other["refresh"]}, format="json").status_code,
            403,
        )
        response = self.client.post(logout_url, payload, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.client.credentials()
        self.assertEqual(self.client.post(refresh_url, payload, format="json").status_code, 401)
        self.assertEqual(
            self.client.post(refresh_url, {"refresh": other["refresh"]}, format="json").status_code,
            200,
        )
