#!/usr/bin/env python3
"""Fetch a subset of the ProgressLabeller demo dataset (progresslabellerdemo.zip, 2.96 GB on
Dropbox) WITHOUT downloading the whole archive: the zip central directory and only the needed
members (object models, recon/ files, the first N rgb/depth frame pairs listed in campose.txt)
are read through HTTP range requests (~6 MB + ~1.6 MB per frame).

usage: fetch_demo_subset.py <out_dir> <n_frames> [url_or_local_zip]
"""
import io, os, sys, zipfile, urllib.request

URL = "https://www.dropbox.com/s/3z7ky2q1izdywm9/progresslabellerdemo.zip?dl=1"


class HttpRangeFile(io.RawIOBase):
    def __init__(self, url):
        if not url.startswith(("https://", "http://")):
            raise ValueError("not an http(s) URL or an existing local file: %s" % url)
        req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "curl/7.68.0"})
        with urllib.request.urlopen(req) as r:  # nosec B310 (scheme checked above)
            self.url = r.geturl()          # follow Dropbox redirects once
            self.size = int(r.headers["Content-Length"])
        self.pos = 0

    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        if n == 0 or self.pos >= self.size: return b""
        end = min(self.pos + n, self.size) - 1
        for attempt in range(5):
            try:
                req = urllib.request.Request(self.url, headers={
                    "Range": f"bytes={self.pos}-{end}", "User-Agent": "curl/7.68.0"})
                with urllib.request.urlopen(req, timeout=120) as r:  # nosec B310 (http(s) only)
                    data = r.read()
                break
            except Exception as e:  # transient network errors
                if attempt == 4: raise
                print(f"[fetch] retry after {e}", flush=True)
        self.pos += len(data)
        return data

    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d; return len(d)


def main():
    out, n = sys.argv[1], int(sys.argv[2])
    src = sys.argv[3] if len(sys.argv) > 3 else URL
    f = open(src, "rb") if os.path.exists(src) else io.BufferedReader(HttpRangeFile(src), 1 << 20)
    z = zipfile.ZipFile(f)
    names = z.namelist()
    root = "progresslabellerdemo/"
    want = [x for x in names if not x.endswith("/") and
            (x.startswith(root + "model/") or x.startswith(root + "demodataset/recon/")
             or x == root + "demodataset/configuration.json")]
    for m in want:
        z.extract(m, out)
    campose = os.path.join(out, root, "demodataset/recon/campose.txt")
    frames = [l.split()[-1] for l in open(campose) if l.strip() and l.split()[0].isnumeric()][:n]
    for i, fr in enumerate(frames):
        for sub in ("rgb", "depth"):
            z.extract(f"{root}demodataset/{sub}/{fr}", out)
        if (i + 1) % 25 == 0 or i + 1 == len(frames):
            print(f"[fetch] {i + 1}/{len(frames)} frame pairs", flush=True)
    print(f"[fetch] done: {len(want)} model/recon files, {len(frames)} frames -> {out}")


if __name__ == "__main__":
    main()
