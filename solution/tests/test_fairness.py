"""Fairness grouping on made-up rows: no database needed."""
from api.fairness import summarize


def rows(n, employee_id, refused=False, latency=1000, alerted=False):
    return [{"employee_id": employee_id, "refused": refused, "latency_ms": latency, "alerted": alerted} for _ in range(n)]


def test_small_groups_are_hidden():
    people = {1: {"site_id": 1, "gender": "F"}, 2: {"site_id": 2, "gender": "M"}}
    data = rows(5, 1) + rows(4, 2)
    out = summarize(data, people, {1: "Paris", 2: "Lyon"})
    assert [g["group"] for g in out["site"]["groups"]] == ["Paris"]
    assert out["site"]["hidden_groups"] == 1
    assert out["site"]["refusal_gap"] is None          # one visible group: no gap to report


def test_refusal_gap_between_groups():
    people = {1: {"site_id": 1, "gender": "F"}, 2: {"site_id": 2, "gender": "M"}}
    data = rows(5, 1, refused=True) + rows(5, 2, refused=False)
    out = summarize(data, people, {1: "Paris", 2: "Lyon"})
    assert out["site"]["refusal_gap"] == 1.0
    assert out["gender"]["refusal_gap"] == 1.0


def test_unknown_people_are_skipped_and_rates_are_right():
    people = {1: {"site_id": 1, "gender": None}}
    data = rows(4, 1, latency=100, alerted=True) + rows(1, 1, latency=300) + rows(3, 99)   # id 99 has no record
    out = summarize(data, people, {1: "Paris"})
    group = out["site"]["groups"][0]
    assert group["n"] == 5                              # the 3 rows of id 99 are skipped
    assert group["alert_rate"] == 0.8 and group["median_ms"] == 100
    assert out["gender"]["groups"][0]["group"] == "non renseigné"


if __name__ == "__main__":
    test_small_groups_are_hidden()
    test_refusal_gap_between_groups()
    test_unknown_people_are_skipped_and_rates_are_right()
    print("fairness tests: ok")
