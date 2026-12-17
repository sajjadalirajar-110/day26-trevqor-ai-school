from app.evaluation import evaluate, run_evaluation


def test_evaluation_report() -> None:
    report = evaluate()
    assert report.retrieval_hit_rate_at_k == 1.0
    assert report.grounding_pass_rate == 1.0
    assert report.retrieval_hits == report.total_cases
    assert report.grounding_passes == report.total_cases
    assert run_evaluation() == 1.0
