import hashlib
import io
import unittest

from eda.prepare import split_role, key_from_row, verify_extract


class IsolationTests(unittest.TestCase):
    def test_hash_full_digest(self):
        for key in [b"0,1.0", b"0,1", b"x", b"2", b"3", b"4"]:
            h = int(hashlib.sha256(b"lzd-v1|20261214|" + key).hexdigest(), 16)
            self.assertEqual(split_role(key), "V" if 10*h < 2**256*3 else "F")

    def test_flag_and_label_never_decide_role(self):
        key = b",".join([b"1.0"] * 83)
        self.assertEqual(key_from_row(b"test_0,1,0," + key + b"\n"), key)
        self.assertEqual(key_from_row(b"test_1,0,1," + key + b"\r\n"), key)

    def test_reject_truncated(self):
        with self.assertRaises(ValueError):
            key_from_row(b"test_7,0,0,1,2\n")

    def test_reject_substituted_extract(self):
        with self.assertRaises(ValueError):
            verify_extract(io.BytesIO(b"wrong\n"), b"expected\n")
