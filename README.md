# squatwatch

<p>
  <a href="https://pypi.org/project/squatwatch-cli/"><img src="https://img.shields.io/pypi/v/squatwatch-cli?style=flat-square&labelColor=000&color=222&label=pypi" alt="pypi"></a>
  <a href="https://pypi.org/project/squatwatch-cli/"><img src="https://img.shields.io/pypi/pyversions/squatwatch-cli?style=flat-square&labelColor=000&color=222" alt="python"></a>
  <a href="https://github.com/byx051/squatwatch/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/byx051/squatwatch/ci.yml?style=flat-square&labelColor=000&label=tests" alt="tests"></a>
  <img src="https://img.shields.io/badge/dependencies-0-222?style=flat-square&labelColor=000" alt="zero dependencies">
  <img src="https://img.shields.io/github/license/byx051/squatwatch?style=flat-square&labelColor=000&color=222" alt="license">
</p>

find the lookalike domains of yours that someone already registered. typos, homoglyphs, bitflips, tld swaps. the ones that can receive email go to the top, because that is what a phishing campaign needs.

```bash
pip install squatwatch-cli
```

## use

example output, trimmed:

```
$ squatwatch paypal.com

squatwatch > paypal.com   190 permutations, 23 registered

  #####  paypa1.com                         homoglyph     mx mx1.paypa1.com  203.0.113.5
  #####  pаypal.com (xn--pypal-4ve.com)     homoglyph     mx mail.xn--pypal-4ve.com
  ####.  paypl.com                          omission      mx mx.paypl.com
  ###..  paypal-login.com                   addition      198.51.100.20
  ##...  paypal.net                         tld-swap      64.4.250.36
  ...

  14 can receive email, which is what phishing campaigns need.
```

## how it finds them

| fuzzer | example for `google` |
|---|---|
| omission | `gogle` |
| repetition | `gooogle` |
| transposition | `goolge` |
| replacement | `foogle` (keys next to each other) |
| insertion | `gioogle` |
| homoglyph | `g0ogle`, `gооgle` (cyrillic o), `rn` for `m` |
| bitsquat | `coogle` (one flipped bit in memory) |
| hyphenation | `goo-gle` |
| vowel swap | `guogle` |
| addition | `google-login`, `googlea` |
| subdomain | `goo.gle.com` |
| tld swap | `google.net`, `google.co` ... |

every candidate is checked over dns over https for A, NS and MX records, in parallel. unicode names are converted to punycode, so you see the real `xn--` name too.

## options

```
squatwatch DOMAIN [-t THREADS] [--tlds com,net] [--kinds homoglyph,omission] [--list] [--all] [--json]
```

- `--list` prints the permutations without any lookups
- `--kinds` limits the fuzzers, `--tlds` sets which tlds to swap to
- `--all` also shows names that are free, worth grabbing before someone else does
- `--json` for scripts

## risk score

one point for being registered, one for having an ip, two for having mail servers, one more if it is a visual trick (homoglyph, bitsquat, transposition, omission). five is the worst.

## license

mit
