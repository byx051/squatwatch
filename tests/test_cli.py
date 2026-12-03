from squatwatch import cli


def test_split_domain_handles_urls_and_two_level_tlds():
    assert cli.split_domain("https://Example.com/login") == ("example", "com")
    assert cli.split_domain("shop.bbc.co.uk") == ("shop.bbc", "co.uk")


def test_fuzzers_produce_expected_lookalikes():
    assert "gogle" in cli.omission("google")
    assert "goolge" in cli.transposition("google")
    assert "g0ogle" in cli.homoglyph("google")
    assert "paypa1" in cli.homoglyph("paypal")
    assert "rnicrosoft" in cli.homoglyph("microsoft")
    assert "fopgle" not in cli.replacement("google")
    assert "foogle" in cli.replacement("google")
    assert "coogle" in cli.bitsquat("google")


def test_permutations_are_valid_unique_and_idna_encoded():
    perms = cli.permutations("paypal.com", tlds=["net"])
    names = [p["domain"] for p in perms]
    assert len(names) == len(set(names))
    assert "paypal.com" not in names
    assert "paypal.net" in names
    idn = next(p for p in perms if p["domain"] == "pаypal.com")
    assert idn["ascii"].startswith("xn--")
    assert all(cli.valid_label(x) for p in perms for x in p["ascii"].split(".")[:-1])


def test_scan_scores_registered_mail_domains_highest(monkeypatch):
    fake = {("paypa1.com", "A"): ["203.0.113.5"], ("paypa1.com", "MX"): ["10 mx.paypa1.com"], ("paypal.net", "NS"): ["ns1.host.test"]}
    monkeypatch.setattr(cli, "doh", lambda n, t: fake.get((n, t), []))
    res = cli.scan("paypal.com", threads=4, tlds=["net"], kinds={"homoglyph", "tld-swap"})
    hits = {r["domain"]: r for r in res if r["registered"]}
    assert set(hits) == {"paypa1.com", "paypal.net"}
    assert hits["paypa1.com"]["risk"] == 5 and hits["paypa1.com"]["mx"] == ["mx.paypa1.com"]
    assert hits["paypal.net"]["risk"] == 1
    out = cli.render("paypal.com", res, False, False)
    assert "paypa1.com" in out and "can receive email" in out


def test_list_mode_runs_offline(capsys):
    assert cli.main(["--list", "--kinds", "omission", "abc.com"]) == 0
    assert "bc.com" in capsys.readouterr().out
