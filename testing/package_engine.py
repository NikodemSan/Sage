"""Verify one Sage playing build and optionally write a portable, reproducible ZIP."""
from pathlib import Path
import argparse
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ENGINE = {"agent.py", "zboard.py", "zengine.py", "zeval.py", "zpaired.py", "zsearch.py", "sl_spec.py", "zdense.py", "zwide.py",
          "netconfig.py", "params.json", "weights.npz"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def payload(root=ROOT):
    provenance = (root / "provenance.json").read_bytes()
    manifest = json.loads(provenance)
    pins = manifest["file_sha256"]
    expected = set(ENGINE)
    for extension in (".rtbw", ".rtbz"):
        tables = list((root / "syzygy").glob("*" + extension))
        check(len(tables) == 35, f"Missing or extra {extension} tables")
        expected.update("syzygy/" + p.name for p in tables)
    check(expected == set(pins), "Unexpected file list")
    check(pins["weights.npz"] == manifest["weights_sha256"], "Inconsistent network hash")
    data = {"provenance.json": provenance}
    for name, expected_hash in pins.items():
        path = root / name
        check(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(), name)
        data[name] = path.read_bytes()
        check(hashlib.sha256(data[name]).hexdigest() == expected_hash, f"SHA-256 mismatch for {name}")
    check(sum(map(len, data.values())) < 50_000_000, "Uncompressed size exceeds the competition cap")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="Create a new zip file. Existing files are never overwritten.")
    dest = parser.parse_args().zip
    data = payload()
    print(f"{len(data)} verified files, {sum(map(len, data.values())):,} bytes unpacked")
    if dest is None:
        return
    with zipfile.ZipFile(dest, "x") as archive:
        for name, content in sorted(data.items()):
            info = zipfile.ZipInfo(name, date_time=(2026, 12, 29, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, content)
    with zipfile.ZipFile(dest) as archive:
        check(archive.namelist() == sorted(data), "ZIP file list mismatch")
        for name, content in data.items():
            check(archive.read(name) == content, f"ZIP content mismatch for {name}")
    print(f"{dest.name}  {hashlib.sha256(dest.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
