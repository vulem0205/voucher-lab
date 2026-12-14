"""Verify the public DESCN archive without extracting or modifying any file."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

MD5 = {
    "lzd_data_public.zip": "545bb0eae05cca58f0d813a990ed9cba",
    "full_trainset.csv": "efffc70375e700bcb91a9d41eddd7f66",
    "full_testset.csv": "9058fa57b984f0112a1ecf71dc52fb1e",
}
ZIP_SHA256 = "a657288e9a54539008004b321fcf986737e94aeea8468b9d70b96f6a974e73db"
PREFIX = "lzd_data_public/"


def fingerprint(stream, name):
    md5, sha, size = hashlib.md5(), hashlib.sha256(), 0
    while block := stream.read(2**20):
        md5.update(block)
        sha.update(block)
        size += len(block)
    if name in MD5 and md5.hexdigest() != MD5[name]:
        raise ValueError(f"DESCN MD5 mismatch for {name}")
    return dict(bytes=size, md5=md5.hexdigest(), sha256=sha.hexdigest())


def verify(path):
    archive = "lzd_data_public.zip"
    with Path(path).open("rb") as stream:
        result = {archive: fingerprint(stream, archive)}
    if result[archive]["sha256"] != ZIP_SHA256:
        raise ValueError("ZIP differs from the audited release")
    with zipfile.ZipFile(path) as z:
        for name in ["LICENSE", "full_trainset.csv", "full_testset.csv"]:
            with z.open(PREFIX + name) as stream:
                result[name] = fingerprint(stream, name)
        notice = z.read(PREFIX + "LICENSE")
        git_blob = b"blob %d\0" % len(notice) + notice
        result["LICENSE"]["git_blob"] = hashlib.sha1(git_blob).hexdigest()
    return result


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1]), indent=2))
