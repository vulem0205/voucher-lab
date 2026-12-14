"""Build and verify the Phase 03 boundary. Never parse F flags or labels."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

from audit.verify import PREFIX, verify

HEADER = b"data_id,label,is_treat," + b",".join(f"f{i}".encode() for i in range(83))
SALT = b"lzd-v1|20261214|"


def key_from_row(line):
    key = line.rstrip(b"\r\n").split(b",", 3)[-1]
    if key.count(b",") != 82:
        raise ValueError("Invalid feature vector")
    return key


def split_role(key):
    h = int.from_bytes(hashlib.sha256(SALT + key).digest(), "big")
    return "V" if 10 * h < 3 * 2**256 else "F"


def checksum(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def verify_extract(stream, expected):
    if stream.readline() != expected:
        raise ValueError("Extract or assignment differs from source")


def source(z, split):
    with z.open(PREFIX + "full_" + split + "set.csv") as stream:
        if stream.readline().rstrip(b"\r\n") != HEADER:
            raise ValueError("Source header changed")
        for i, line in enumerate(stream):
            row_id = f"{split}_{i}".encode()
            if not line.startswith(row_id + b","):
                raise ValueError("Source ID sequence changed")
            yield row_id, line


def build(z, folder):
    folder.mkdir(parents=True, exist_ok=False)
    known = set()
    with (folder / "roles.csv").open("xb") as roles:
        roles.write(b"data_id,role\n")
        for split, name in (("test", "V"), ("train", "train")):
            with (folder / (name + ".csv")).open("xb") as dest:
                dest.write(HEADER + b"\n")
                for uid, line in source(z, split):
                    key = key_from_row(line)
                    if split == "test":
                        known.add(key)
                        role = split_role(key)
                    else:
                        role = "quarantine" if key in known else "train"
                    roles.write(uid + b"," + role.encode() + b"\n")
                    if role == name:
                        dest.write(line)


def independent_check(z, folder):
    # Reconstruct with a separate parser and integer threshold. Compare all bytes in order.
    seen = {}
    sizes = Counter()
    with (folder / "roles.csv").open("rb") as roles:
        verify_extract(roles, b"data_id,role\n")
        for split, name in (("test", "V"), ("train", "train")):
            with (folder / (name + ".csv")).open("rb") as actual:
                verify_extract(actual, HEADER + b"\n")
                for uid, raw in source(z, split):
                    fields = raw.rstrip(b"\r\n").split(b",")
                    features = b",".join(fields[3:])
                    if split == "test":
                        digest = hashlib.sha256(b"lzd-v1|20261214|" + features).hexdigest()
                        role = "V" if int(digest, 16) <= (3*2**256-1)//10 else "F"
                        if seen.setdefault(features, role) != role:
                            raise ValueError("Profile appeared on both sides")
                    else:
                        role = "quarantine" if features in seen else "train"
                    verify_extract(roles, uid + b"," + role.encode() + b"\n")
                    sizes[role] += 1
                    if role == name:
                        verify_extract(actual, raw)
                verify_extract(actual, b"")
        verify_extract(roles, b"")
    if sizes["train"] + sizes["quarantine"] != 926669 or sizes["V"] + sizes["F"] != 181669:
        raise ValueError("Incomplete partition")
    return dict(sizes)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    folder = args.folder.resolve()
    if folder.is_relative_to(Path(__file__).resolve().parents[1]) or any(
            part.lower().startswith("onedrive") for part in folder.parts):
        raise ValueError("Use private unsynced storage outside the repository")
    fingerprints = verify(args.archive)
    with ZipFile(args.archive) as z:
        if not args.check:
            build(z, folder)
        counts = independent_check(z, folder)
    summary = dict(protocol="lzd-v1", seed=20261214, counts=counts, sources=fingerprints,
                   sha256={f: checksum(folder / f) for f in ("train.csv", "V.csv", "roles.csv")})
    target = folder / "manifest.json"
    if args.check:
        if json.loads(target.read_text()) != summary:
            raise ValueError("Manifest mismatch")
    else:
        with target.open("x", encoding="utf-8") as file:
            json.dump(summary, file, indent=2)
    print(json.dumps({"counts": counts, "sha256": summary["sha256"]}, indent=2))


if __name__ == "__main__":
    main()
