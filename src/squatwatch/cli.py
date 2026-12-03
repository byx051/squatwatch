import argparse
import json
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import __version__

UA = {"User-Agent": f"squatwatch/{__version__}"}
C = {"dim": "\033[2m", "b": "\033[1m", "g": "\033[32m", "y": "\033[33m", "r": "\033[31m", "c": "\033[36m", "x": "\033[0m"}

KEYBOARD = {
    "q": "12wa", "w": "23qase", "e": "34wsdr", "r": "45edft", "t": "56rfgy", "y": "67tghu", "u": "78yhji",
    "i": "89ujko", "o": "90iklp", "p": "0ol", "a": "qwsz", "s": "weadzx", "d": "erfcxs", "f": "rtgvcd",
    "g": "tyhbvf", "h": "yujnbg", "j": "uikmnh", "k": "iolmj", "l": "opk", "z": "asx", "x": "zsdc",
    "c": "xdfv", "v": "cfgb", "b": "vghn", "n": "bhjm", "m": "njk",
    "1": "2q", "2": "13wq", "3": "24ew", "4": "35re", "5": "46tr", "6": "57yt", "7": "68uy", "8": "79iu", "9": "80oi", "0": "9po",
}

HOMOGLYPHS = {
    "a": ["à", "á", "â", "ã", "ä", "å", "ɑ", "а"], "b": ["d", "lb", "ib", "ḃ"], "c": ["e", "ç", "ć", "с"],
    "d": ["b", "cl", "dl", "ď"], "e": ["c", "é", "è", "ê", "ë", "е"], "g": ["q", "ɡ", "ġ"], "h": ["lh", "ih", "һ"],
    "i": ["1", "l", "í", "ì", "ï", "і"], "k": ["lk", "ik", "lc"], "l": ["1", "i", "ł", "ӏ"], "m": ["n", "nn", "rn", "rr"],
    "n": ["m", "r", "ń", "ñ"], "o": ["0", "ò", "ó", "ö", "ø", "о"], "p": ["ρ", "р"], "q": ["g", "ԛ"], "r": ["ŕ", "ř"],
    "s": ["5", "ś", "ş", "ѕ"], "t": ["ţ", "ť"], "u": ["ü", "ú", "ù", "v"], "v": ["u", "ν"], "w": ["vv", "ŵ", "ԝ"],
    "x": ["х"], "y": ["ý", "ÿ", "у"], "z": ["ż", "ź", "ž"],
}
MULTI = {"rn": "m", "cl": "d", "vv": "w", "nn": "m", "ii": "u"}
VOWELS = "aeiou"
TLDS = ["com", "net", "org", "co", "io", "app", "info", "biz", "xyz", "online", "site", "shop", "store", "me", "us", "uk", "de", "nl", "eu", "cc", "ru", "cn"]
TWO_LEVEL = {"co.uk", "com.au", "co.nz", "co.jp", "com.br", "co.za", "org.uk", "com.tr", "com.mx"}
LABEL_OK = set("abcdefghijklmnopqrstuvwxyz0123456789-")


def split_domain(domain):
    d = domain.lower().strip().rstrip(".")
    for p in ("https://", "http://"):
        if d.startswith(p):
            d = d[len(p):]
    d = d.split("/")[0]
    parts = d.split(".")
    if len(parts) < 2:
        raise ValueError(f"not a domain: {domain}")
    if len(parts) >= 3 and ".".join(parts[-2:]) in TWO_LEVEL:
        return ".".join(parts[:-2]), ".".join(parts[-2:])
    return ".".join(parts[:-1]), parts[-1]


def valid_label(s):
    if not s or len(s) > 63 or s.startswith("-") or s.endswith("-"):
        return False
    try:
        ascii_ = s.encode("idna").decode()
    except UnicodeError:
        return False
    return all(ch in LABEL_OK for ch in ascii_)


def omission(n):
    return {n[:i] + n[i + 1:] for i in range(len(n))}


def repetition(n):
    return {n[:i] + c + n[i:] for i, c in enumerate(n) if c.isalnum()}


def transposition(n):
    return {n[:i] + n[i + 1] + n[i] + n[i + 2:] for i in range(len(n) - 1) if n[i] != n[i + 1]}


def replacement(n):
    return {n[:i] + k + n[i + 1:] for i, c in enumerate(n) for k in KEYBOARD.get(c, "")}


def insertion(n):
    return {n[:i] + k + n[i:] for i, c in enumerate(n) for k in KEYBOARD.get(c, "")}


def homoglyph(n):
    out = set()
    for i, c in enumerate(n):
        for g in HOMOGLYPHS.get(c, []):
            out.add(n[:i] + g + n[i + 1:])
    for a, b in MULTI.items():
        if b in n:
            out.add(n.replace(b, a, 1))
        if a in n:
            out.add(n.replace(a, b, 1))
    return out


def bitsquat(n):
    out = set()
    for i, c in enumerate(n):
        for bit in range(8):
            f = chr(ord(c) ^ (1 << bit))
            if f in LABEL_OK and f != "-":
                out.add(n[:i] + f + n[i + 1:])
    return out


def hyphenation(n):
    return {n[:i] + "-" + n[i:] for i in range(1, len(n))}


def vowel_swap(n):
    return {n[:i] + v + n[i + 1:] for i, c in enumerate(n) if c in VOWELS for v in VOWELS if v != c}


def addition(n):
    return {n + c for c in "abcdefghijklmnopqrstuvwxyz0123456789"} | {n + w for w in ("-login", "-secure", "-support", "-verify", "-account", "-app", "-online", "-help")}


def subdomain(n):
    return {n[:i] + "." + n[i:] for i in range(1, len(n)) if n[i - 1] != "-" and n[i] != "-"}


FUZZERS = {
    "omission": omission, "repetition": repetition, "transposition": transposition, "replacement": replacement,
    "insertion": insertion, "homoglyph": homoglyph, "bitsquat": bitsquat, "hyphenation": hyphenation,
    "vowel-swap": vowel_swap, "addition": addition, "subdomain": subdomain,
}


def permutations(domain, tlds=None, kinds=None):
    name, tld = split_domain(domain)
    base = name.split(".")[-1]
    prefix = name[: -len(base)] if "." in name else ""
    seen, out = {f"{name}.{tld}"}, []
    for kind, fn in FUZZERS.items():
        if kinds and kind not in kinds:
            continue
        for v in sorted(fn(base)):
            labels = v.split(".")
            if not all(valid_label(x) for x in labels):
                continue
            d = f"{prefix}{v}.{tld}"
            if d not in seen:
                seen.add(d)
                out.append({"kind": kind, "domain": d})
    if not kinds or "tld-swap" in kinds:
        for t in tlds or TLDS:
            d = f"{name}.{t}"
            if d not in seen:
                seen.add(d)
                out.append({"kind": "tld-swap", "domain": d})
    for p in out:
        try:
            p["ascii"] = p["domain"].encode("idna").decode()
        except UnicodeError:
            p["ascii"] = p["domain"]
    return out


def doh(name, rtype):
    q = urllib.parse.urlencode({"name": name, "type": rtype})
    req = urllib.request.Request(f"https://cloudflare-dns.com/dns-query?{q}", headers={**UA, "Accept": "application/dns-json"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read())
    except Exception:
        return None
    if data.get("Status") == 3:
        return []
    return [a["data"].rstrip(".") for a in data.get("Answer", []) if a.get("type") in (1, 2, 15, 28)]


def resolve(p):
    a = doh(p["ascii"], "A")
    ns = doh(p["ascii"], "NS")
    mx = doh(p["ascii"], "MX") if (a or ns) else []
    p["a"] = a or []
    p["ns"] = ns or []
    p["mx"] = [m.split()[-1] for m in (mx or [])]
    p["registered"] = bool(p["a"] or p["ns"] or p["mx"])
    p["risk"] = score(p)
    return p


def score(p):
    if not p.get("registered"):
        return 0
    s = 1
    if p["a"]:
        s += 1
    if p["mx"]:
        s += 2
    if p["kind"] in ("homoglyph", "bitsquat", "transposition", "omission"):
        s += 1
    return min(s, 5)


def scan(domain, threads=24, tlds=None, kinds=None, progress=None):
    perms = permutations(domain, tlds, kinds)
    done = 0
    with ThreadPoolExecutor(max_workers=threads) as ex:
        futs = [ex.submit(resolve, p) for p in perms]
        for _ in as_completed(futs):
            done += 1
            if progress:
                progress(done, len(perms))
    return perms


def paint(s, c, on):
    return f"{C[c]}{s}{C['x']}" if on else s


def render(domain, results, color, show_all):
    hits = sorted([r for r in results if r.get("registered")], key=lambda r: (-r["risk"], r["kind"], r["domain"]))
    lines = [f"\n{paint('squatwatch', 'b', color)} > {domain}   {len(results)} permutations, {paint(str(len(hits)) + ' registered', 'y' if hits else 'g', color)}\n"]
    rows = hits if not show_all else hits + [r for r in results if not r.get("registered")]
    if not rows:
        lines.append(paint("  nothing registered. good.", "g", color))
    for r in rows:
        bar = "#" * r["risk"] + "." * (5 - r["risk"])
        col = "r" if r["risk"] >= 4 else "y" if r["risk"] >= 2 else "dim"
        name = r["domain"] if r["domain"] == r["ascii"] else f"{r['domain']} ({r['ascii']})"
        extra = []
        if r.get("mx"):
            extra.append("mx " + r["mx"][0])
        if r.get("a"):
            extra.append(r["a"][0])
        lines.append(f"  {paint(bar, col, color)}  {name:<34} {r['kind']:<14}{paint('  '.join(extra), 'dim', color)}")
    if hits:
        mx = sum(1 for r in hits if r["mx"])
        lines.append("")
        lines.append(paint(f"  {mx} can receive email, which is what phishing campaigns need.", "dim", color) if mx else paint("  none accept email.", "dim", color))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="squatwatch", description="find lookalike domains of yours that someone already registered")
    ap.add_argument("domain")
    ap.add_argument("-t", "--threads", type=int, default=24)
    ap.add_argument("--tlds", help="comma separated tlds for tld swaps")
    ap.add_argument("--kinds", help="only these fuzzers, comma separated: " + ", ".join(list(FUZZERS) + ["tld-swap"]))
    ap.add_argument("--list", action="store_true", help="only print permutations, no lookups")
    ap.add_argument("--all", action="store_true", help="also show unregistered permutations")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("-V", "--version", action="version", version=f"squatwatch {__version__}")
    a = ap.parse_args(argv)
    tlds = a.tlds.split(",") if a.tlds else None
    kinds = set(a.kinds.split(",")) if a.kinds else None
    try:
        split_domain(a.domain)
    except ValueError as e:
        ap.error(str(e))
    color = sys.stdout.isatty() and not a.no_color and not a.json
    if a.list:
        perms = permutations(a.domain, tlds, kinds)
        if a.json:
            print(json.dumps(perms, ensure_ascii=False, indent=2))
        else:
            for p in perms:
                print(f"{p['kind']:<14}{p['domain']}")
        return 0

    def prog(i, n):
        if color:
            sys.stderr.write(f"\r  checking {i}/{n}")
            sys.stderr.flush()

    results = scan(a.domain, a.threads, tlds, kinds, prog)
    if color:
        sys.stderr.write("\r" + " " * 30 + "\r")
    if a.json:
        print(json.dumps([r for r in results if r["registered"] or a.all], ensure_ascii=False, indent=2))
    else:
        print(render(a.domain, results, color, a.all))
    return 0


if __name__ == "__main__":
    sys.exit(main())
