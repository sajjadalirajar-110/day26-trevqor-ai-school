from app.evaluation import run_evaluation


def test_evaluation_hit_rate() -> None:
    assert run_evaluation() == 1.0
