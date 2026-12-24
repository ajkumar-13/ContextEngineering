from rag.eval import means


def test_a_missing_score_leaves_no_mean(capsys):
    scores = [{"faithfulness": 1.0, "context_recall": 1.0}, {"faithfulness": float("nan"), "context_recall": 0.5}]
    assert means(scores) == {"faithfulness": None, "context_recall": 0.75}
    assert "faithfulness: 1 of 2 scores missing" in capsys.readouterr().err
