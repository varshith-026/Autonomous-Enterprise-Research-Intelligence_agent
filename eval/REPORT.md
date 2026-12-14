# Meridian evaluation report

Metrics follow Ragas / DeepEval names: **Faithfulness** and **Answer Relevancy**.

| Case | Faithfulness | Answer relevance | Pass | Notes |
| --- | ---: | ---: | --- | --- |
| fintech-pricing-compliance | 0.814 | 1.000 | yes | — |
| dora-scope | 0.827 | 1.000 | yes | — |

Cases passed: **2/2**.

## Method

- Faithfulness: token overlap between each finding and its cited excerpts. Unsupported currency figures are penalised.
- Answer relevancy: overlap between goal tokens and the dossier body.
- Optional DeepEval / Ragas can be layered on the same traces with `pip install -r requirements-ml.txt` when an LLM judge key is available.

## Traces

```json
[
  {
    "id": "fintech-pricing-compliance",
    "scores": {
      "faithfulness": 0.814,
      "answer_relevance": 1.0,
      "unsupported_prices": 0,
      "findings": 8,
      "citations": 8,
      "harmonic": 0.898
    },
    "judge": {
      "metrics": [
        {
          "name": "Faithfulness",
          "score": 0.814,
          "threshold": 0.5,
          "success": true
        },
        {
          "name": "AnswerRelevancy",
          "score": 1.0,
          "threshold": 0.35,
          "success": true
        }
      ],
      "pass": true
    },
    "missing": [],
    "title": "Analyze competitor pricing and security compliance across top 3 European fintech APIs"
  },
  {
    "id": "dora-scope",
    "scores": {
      "faithfulness": 0.827,
      "answer_relevance": 1.0,
      "unsupported_prices": 0,
      "findings": 8,
      "citations": 8,
      "harmonic": 0.906
    },
    "judge": {
      "metrics": [
        {
          "name": "Faithfulness",
          "score": 0.827,
          "threshold": 0.5,
          "success": true
        },
        {
          "name": "AnswerRelevancy",
          "score": 1.0,
          "threshold": 0.35,
          "success": true
        }
      ],
      "pass": true
    },
    "missing": [],
    "title": "Summarise how DORA and GDPR apply to an open banking payments API vendor in the EU"
  }
]
```
