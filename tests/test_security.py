import hashlib
import hmac

import pytest

from olcs.config import settings
from olcs.security.hashing import hash_email, hash_name, mask_email


class TestHashEmail:
    def test_produces_hmac_sha256_hex(self):
        result = hash_email("user@example.com")
        expected = hmac.new(
            settings.hmac_secret_key.encode(),
            "user@example.com".lower().encode(),
            hashlib.sha256,
        ).hexdigest()
        assert result == expected

    def test_normalizes_to_lowercase(self):
        assert hash_email("User@Example.com") == hash_email("user@example.com")

    def test_deterministic_for_dedup(self):
        assert hash_email("alice@example.com") == hash_email("alice@example.com")

    def test_different_emails_different_hashes(self):
        assert hash_email("alice@example.com") != hash_email("bob@example.com")


class TestHashName:
    def test_produces_sha256_hex(self):
        result = hash_name("Jane Doe")
        expected = hashlib.sha256("Jane Doe".encode()).hexdigest()
        assert result == expected

    def test_is_one_way_not_hmac(self):
        # SHA-256 is not keyed, so same input always gives same output
        # but it's not reversible like HMAC with a secret
        assert hash_name("Jane Doe") == hash_name("Jane Doe")

    def test_case_sensitive(self):
        assert hash_name("jane doe") != hash_name("Jane Doe")


class TestMaskEmail:
    def test_masks_local_part(self):
        assert mask_email("jonathan@example.com") == "j***@example.com"

    def test_short_local_part(self):
        assert mask_email("a@b.com") == "a***@b.com"

    def test_preserves_domain(self):
        result = mask_email("user@mail.example.org")
        assert result.endswith("@mail.example.org")

    def test_single_char_local(self):
        assert mask_email("x@test.com") == "x***@test.com"