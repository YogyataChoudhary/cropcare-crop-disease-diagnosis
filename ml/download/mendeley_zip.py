#!/usr/bin/env python3
"""Selective extraction from a Mendeley Data whole-dataset zip WITHOUT downloading the whole zip (stdlib only).
The public API (/public-api/datasets/<id>/files) returns at most 1000 files per folder, so folder-by-folder
listing truncates large classes. Instead we open the dataset zip
(https://data.mendeley.com/public-api/zip/<id>/download/<version>, a 302 to a presigned S3 URL that expires
after ~300 s) over HTTP Range requests, read only its central directory, and fetch only the members whose
path matches --include and not --exclude. Members are read in file-offset order with a large read-ahead block.
Resumable: files already extracted with the right size are skipped.
Usage: mendeley_zip.py SOURCE DATASET_ID VERSION [--include REGEX] [--exclude REGEX] [--list] [--url ZIP_URL] [--prefix SUBDIR]"""
import argparse, io, os, re, sys, time, urllib.request, urllib.error, zipfile, shutil
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
UA = "Mozilla/5.0 (cropcare-downloader)"

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None

class HTTPRangeFile(io.RawIOBase):
    BLOCK = 32 << 20
    def __init__(self, entry_url):
        self.entry_url, self.url, self.url_t, self.pos = entry_url, None, 0, 0
        self.cache_start, self.cache = -1, b""
        self.size = int(self._get(0, 0, want_total=True))
    def _resolve(self):
        op = urllib.request.build_opener(NoRedirect)
        try:
            op.open(urllib.request.Request(self.entry_url, headers={"User-Agent": UA}), timeout=60)
            raise IOError("expected redirect")
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307): raise
            self.url, self.url_t = e.headers["Location"], time.time()
    def _get(self, start, end, want_total=False):
        for i in range(8):
            try:
                if self.url is None or time.time() - self.url_t > 240: self._resolve()
                req = urllib.request.Request(self.url, headers={"User-Agent": UA, "Range": f"bytes={start}-{end}"})
                with urllib.request.urlopen(req, timeout=120) as r:
                    if want_total: return r.headers["Content-Range"].split("/")[-1]
                    data = r.read()
                    if len(data) != end - start + 1: raise IOError("short read")
                    return data
            except Exception as e:
                self.url = None
                if i == 7: raise
                time.sleep(3 * (i + 1))
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos
    def read(self, n=-1):
        if n is None or n < 0: n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0: return b""
        out = bytearray()
        while n > 0:
            if not (self.cache_start <= self.pos < self.cache_start + len(self.cache)):
                if n > self.BLOCK:  # big direct read
                    end = min(self.pos + n, self.size) - 1
                    chunk = self._get(self.pos, end); out += chunk; self.pos += len(chunk); n -= len(chunk); continue
                end = min(self.pos + self.BLOCK, self.size) - 1
                self.cache_start, self.cache = self.pos, self._get(self.pos, end)
            o = self.pos - self.cache_start
            chunk = self.cache[o:o + n]
            out += chunk; self.pos += len(chunk); n -= len(chunk)
        return bytes(out)
    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d; return len(d)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source"); ap.add_argument("dataset"); ap.add_argument("version")
    ap.add_argument("--include"); ap.add_argument("--exclude"); ap.add_argument("--list", action="store_true")
    ap.add_argument("--url", help="zip URL (e.g. a single file's download_url) instead of the whole-dataset zip")
    ap.add_argument("--unzip-nested", action="store_true", help="extract any .zip members in place and delete them")
    ap.add_argument("--prefix", default="", help="subfolder under data/raw/SOURCE to extract into")
    a = ap.parse_args()
    url = a.url or f"https://data.mendeley.com/public-api/zip/{a.dataset}/download/{a.version}"
    f = HTTPRangeFile(url)
    print(f"{a.source}: dataset zip {f.size/1e9:.2f} GB", flush=True)
    z = zipfile.ZipFile(f)
    members = [m for m in z.infolist() if not m.is_dir()]
    sel = [m for m in members if (not a.include or re.search(a.include, m.filename, re.I))
           and (not a.exclude or not re.search(a.exclude, m.filename, re.I))
           and "__MACOSX" not in m.filename and not os.path.basename(m.filename).startswith("._")]
    print(f"{len(members)} files in zip; {len(sel)} selected, {sum(m.compress_size for m in sel)/1e9:.2f} GB compressed", flush=True)
    if a.list:
        from collections import Counter
        c = Counter(os.path.dirname(m.filename) for m in members)
        for k in sorted(c): print(f"  {c[k]:6d}  {k}")
        return
    dest = os.path.join(ROOT, "data", "raw", a.source, a.prefix)
    sel.sort(key=lambda m: m.header_offset)
    done = 0
    for m in sel:
        out = os.path.join(dest, m.filename)
        if os.path.exists(out) and os.path.getsize(out) == m.file_size:
            done += 1; continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with z.open(m) as src, open(out + ".part", "wb") as g: shutil.copyfileobj(src, g, 1 << 20)
        os.replace(out + ".part", out); done += 1
        if done % 500 == 0: print(f"{done}/{len(sel)} extracted", flush=True)
    if a.unzip_nested:
        for m in sel:
            out = os.path.join(dest, m.filename)
            if out.lower().endswith(".zip") and os.path.exists(out):
                target = os.path.splitext(out)[0]
                with zipfile.ZipFile(out) as inner:
                    names = [n for n in inner.namelist() if "__MACOSX" not in n and not os.path.basename(n).startswith("._")]
                    inner.extractall(target, members=names)
                os.remove(out); print(f"unzipped nested {m.filename} -> {len(names)} entries", flush=True)
    print(f"finished: {done}/{len(sel)} files", flush=True)

if __name__ == "__main__":
    main()
