"""Fairness grouping on made-up rows: no database needed."""
from api.fairness import summarize


def rows(n, employee_id, refused=False, latency=1000, alerted=False):
    return [{"employee_id": employee_id, "refused": refused, "latency_ms": latency, "alerted": alerted} for _ in range(n)]


def people_at(site_id, gender, ids):
    return {i: {"site_id": site_id, "gender": gender} for i in ids}


PARIS = range(1, 6)      # 5 people in Paris, women
LYON = range(11, 16)     # 5 people in Lyon, men


def test_small_groups_are_hidden():
    people = people_at(1, "F", PARIS) | people_at(2, "M", range(11, 15))   # only 4 people in Lyon
    data = [r for i in PARIS for r in rows(1, i)] + [r for i in range(11, 15) for r in rows(3, i)]
    out = summarize(data, people, {1: "Paris", 2: "Lyon"})
    assert [g["group"] for g in out["site"]["groups"]] == ["Paris"]   # Lyon has 12 questions but 4 people
    assert out["site"]["hidden_groups"] == 1
    assert out["site"]["refusal_gap"] is None          # one visible group: no gap to report


def test_one_person_with_many_questions_is_hidden():
    people = people_at(1, "F", [1])
    out = summarize(rows(20, 1), people, {1: "Paris"})
    assert out["site"]["groups"] == [] and out["site"]["hidden_groups"] == 1
    assert out["gender"]["groups"] == [] and out["gender"]["hidden_groups"] == 1


def test_refusal_gap_between_groups():
    people = people_at(1, "F", PARIS) | people_at(2, "M", LYON)
    data = [r for i in PARIS for r in rows(1, i, refused=True)] + [r for i in LYON for r in rows(1, i)]
    out = summarize(data, people, {1: "Paris", 2: "Lyon"})
    assert out["site"]["refusal_gap"] == 1.0
    assert out["gender"]["refusal_gap"] == 1.0


def test_unknown_people_are_skipped_and_rates_are_right():
    people = people_at(1, None, PARIS)
    data = [r for i in range(1, 5) for r in rows(1, i, latency=100, alerted=True)] + rows(1, 5, latency=300) + rows(3, 99)  # 99 unknown
    out = summarize(data, people, {1: "Paris"})
    group = out["site"]["groups"][0]
    assert group["n"] == 5 and group["people"] == 5    # the 3 rows of id 99 are skipped
    assert group["alert_rate"] == 0.8 and group["median_ms"] == 100
    assert out["gender"]["groups"][0]["group"] == "non renseigné"


if __name__ == "__main__":
    test_small_groups_are_hidden()
    test_one_person_with_many_questions_is_hidden()
    test_refusal_gap_between_groups()
    test_unknown_people_are_skipped_and_rates_are_right()
    print("fairness tests: ok")
