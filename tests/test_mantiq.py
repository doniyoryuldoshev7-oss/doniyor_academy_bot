"""Bazasiz mantiq: Telegram imzosi va ball hisoblash."""
import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

from app.webapp import verify_init_data
from app.webapp_oquvchi import score_answers

TOKEN = "123456:TEST"


def signed(uid=7, age=0, token=TOKEN):
    p = {"auth_date": str(int(time.time()) - age), "user": json.dumps({"id": uid, "first_name": "A"})}
    chk = "\n".join(f"{k}={p[k]}" for k in sorted(p))
    sec = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    p["hash"] = hmac.new(sec, chk.encode(), hashlib.sha256).hexdigest()
    return urlencode(p)


def test_imzo_togri():
    assert verify_init_data(signed(), TOKEN)["id"] == 7


def test_imzo_boshqa_token():
    assert verify_init_data(signed(token="999:X"), TOKEN) is None


def test_imzo_eskirgan():
    assert verify_init_data(signed(age=25 * 3600), TOKEN) is None


def test_imzo_ozgartirilgan():
    assert verify_init_data(signed().replace("%22id%22%3A+7", "%22id%22%3A+8"), TOKEN) is None


def test_imzo_bosh():
    assert verify_init_data("", TOKEN) is None


def test_ball_faqat_testdagi_savollar():
    cmap = {1: "A", 2: "B", 3: "C"}
    total, correct, logs = score_answers([1, 2, 3, 3], [{"qid": 1, "sel": "A"}, {"qid": 2, "sel": "C"}, {"qid": 99, "sel": "A"}], cmap)
    assert (total, correct) == (3, 1)
    assert {x["qid"] for x in logs} == {1, 2}
