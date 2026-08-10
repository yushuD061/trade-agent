import json
import tempfile
import unittest
from pathlib import Path

from rag_evaluation.dataset_builder import distribute, load_source_chunks
from rag_evaluation.metrics import summarize
from rag_evaluation.models import load_dataset
from trade_rag.contracts import Actor, DocumentStatus, QueryRequest
from trade_rag.loaders import ApprovalWorkflow, DocumentLoader
from trade_rag.pipeline import RagPipeline


class EvaluationHarnessTests(unittest.TestCase):
    def test_pipeline_retrieve_exposes_ranked_results(self):
        root = Path(tempfile.mkdtemp())
        source = root / "guide.md"
        source.write_text("# SKU-A\n\nSKU-A supports FOB shipping and warranty terms.", encoding="utf-8")
        document = DocumentLoader().load(source, document_id="doc-1", allowed_roles={"sales"})
        workflow = ApprovalWorkflow()
        workflow.transition(document, DocumentStatus.APPROVED)
        workflow.transition(document, DocumentStatus.PUBLISHED)
        pipeline = RagPipeline()
        pipeline.index(document)
        trace = pipeline.retrieve(QueryRequest(
            "SKU-A warranty", Actor("u", frozenset({"sales"})), top_k=5,
        ))
        self.assertEqual(trace.route, "rag")
        self.assertEqual(trace.results[0].source.document_id, "doc-1")
        self.assertIsNotNone(trace.results[0].parent)

    def test_dataset_validation_and_source_distribution(self):
        root = Path(tempfile.mkdtemp())
        path = root / "eval.jsonl"
        row = {
            "id": "s1", "question": "q", "reference_answer": "a",
            "relevant_document_ids": ["doc-1"], "actor": {"roles": ["sales"]},
        }
        path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        self.assertEqual(load_dataset(path)[0].actor.roles, frozenset({"sales"}))
        path.write_text(json.dumps(row) + "\n" + json.dumps(row) + "\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            load_dataset(path)
        sources, _ = load_source_chunks()
        quotas = distribute(1000, sources)
        self.assertEqual(sum(quotas.values()), 1000)
        self.assertLessEqual(max(quotas.values()) - min(quotas.values()), 1)

    def test_summary_reports_mrr_and_strict_quality_gates(self):
        generation = {
            "faithfulness": 0.81,
            "answer_relevancy": 0.81,
            "context_recall": 0.71,
        }
        rows = [
            {"hit_at_3": 1, "hit_at_5": 1, "reciprocal_rank_at_5": 1.0, "error": None},
            {"hit_at_3": 1, "hit_at_5": 1, "reciprocal_rank_at_5": 0.5, "error": None},
            {"hit_at_3": 1, "hit_at_5": 1, "reciprocal_rank_at_5": 0.25, "error": None},
            {"hit_at_3": 0, "hit_at_5": 1, "reciprocal_rank_at_5": 0.2, "error": None},
            {"hit_at_3": 0, "hit_at_5": 0, "reciprocal_rank_at_5": 0.0, "error": None},
        ]
        result = summarize(rows, [dict(id=str(index), **generation) for index in range(5)], judge_model="judge")
        self.assertEqual(result["retrieval"]["hit_at_5"], 0.8)
        self.assertEqual(result["retrieval"]["mrr_at_5"], 0.39)
        self.assertTrue(result["overall_pass"])

        equal_scores = {"faithfulness": 0.8, "answer_relevancy": 0.8, "context_recall": 0.7}
        result = summarize(
            [{"hit_at_3": 1, "hit_at_5": 1, "reciprocal_rank_at_5": 1.0, "error": None}],
            [equal_scores],
        )
        self.assertFalse(result["quality_gates"]["faithfulness"]["passed"])
        self.assertFalse(result["quality_gates"]["answer_relevancy"]["passed"])
        self.assertFalse(result["quality_gates"]["context_recall"]["passed"])
        self.assertFalse(result["overall_pass"])


if __name__ == "__main__":
    unittest.main()
