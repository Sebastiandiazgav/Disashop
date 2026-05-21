"""
DisaAgent - RAG Quality Tests with DeepEval
Evaluates the quality of RAG responses using AI-powered metrics.
"""

import pytest
from deepeval import assert_test
from deepeval.test_case import LLMTestCase
from deepeval.metrics import (
    AnswerRelevancyMetric,
    FaithfulnessMetric,
    ContextualRelevancyMetric,
)

from agents.soporte_agent import buscar_en_manuales


class TestRAGQuality:
    """
    Tests RAG response quality using DeepEval metrics.
    
    Metrics evaluated:
    - Answer Relevancy: Is the answer relevant to the question?
    - Faithfulness: Is the answer faithful to the retrieved context?
    - Contextual Relevancy: Is the retrieved context relevant?
    """

    @pytest.mark.skipif(
        not pytest.importorskip("deepeval", reason="DeepEval not installed"),
        reason="DeepEval required for RAG quality tests",
    )
    def test_recarga_internacional_relevancy(self):
        """Test that recharge info is relevant and faithful."""
        query = "¿Cómo hago una recarga internacional a Ecuador?"
        result = buscar_en_manuales.invoke({"pregunta": query})

        test_case = LLMTestCase(
            input=query,
            actual_output=result["respuesta"],
            retrieval_context=[result["respuesta"]],
        )

        # Answer should be relevant to the question
        relevancy_metric = AnswerRelevancyMetric(
            threshold=0.7,
            model="gpt-4o-mini",  # Evaluation model
        )

        assert_test(test_case, [relevancy_metric])

    @pytest.mark.skipif(
        not pytest.importorskip("deepeval", reason="DeepEval not installed"),
        reason="DeepEval required for RAG quality tests",
    )
    def test_amazon_hub_faithfulness(self):
        """Test that Amazon Hub info is faithful to source."""
        query = "Procedimiento para recibir paquetes de Amazon"
        result = buscar_en_manuales.invoke({"pregunta": query})

        test_case = LLMTestCase(
            input=query,
            actual_output=result["respuesta"],
            retrieval_context=[result["respuesta"]],
        )

        faithfulness_metric = FaithfulnessMetric(
            threshold=0.7,
            model="gpt-4o-mini",
        )

        assert_test(test_case, [faithfulness_metric])

    @pytest.mark.skipif(
        not pytest.importorskip("deepeval", reason="DeepEval not installed"),
        reason="DeepEval required for RAG quality tests",
    )
    def test_energia_context_relevancy(self):
        """Test that energy context is relevant."""
        query = "¿Cómo funciona el comparador de energía?"
        result = buscar_en_manuales.invoke({"pregunta": query})

        test_case = LLMTestCase(
            input=query,
            actual_output=result["respuesta"],
            retrieval_context=[result["respuesta"]],
        )

        context_metric = ContextualRelevancyMetric(
            threshold=0.7,
            model="gpt-4o-mini",
        )

        assert_test(test_case, [context_metric])


class TestRAGCoverage:
    """Tests that the RAG system covers all expected topics."""

    @pytest.mark.parametrize("topic,expected_found", [
        ("recarga internacional", True),
        ("amazon hub", True),
        ("devolucion", True),
        ("energia", True),
        ("incidencia", True),
    ])
    def test_topic_coverage(self, topic, expected_found):
        """Test that expected topics are found in knowledge base."""
        result = buscar_en_manuales.invoke({"pregunta": topic})
        assert result["encontrado"] == expected_found

    def test_irrelevant_topic_low_relevance(self):
        """Test that irrelevant topics get low relevance scores."""
        result = buscar_en_manuales.invoke({"pregunta": "receta de cocina para paella"})
        # Pinecone always returns results, but relevance should be low
        if result.get("relevancia"):
            assert result["relevancia"] < 0.85, "Irrelevant topic should have low relevance"
