from src.services.web_research import _extract_grounded_response


def test_extract_grounded_response_returns_citations_and_queries():
    response = {
        "output": [
            {"type": "web_search_call", "action": {"type": "search", "query": "quy du phong khan cap viet nam"}},
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Quy du phong can uu tien chi phi thiet yeu.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://example.gov.vn/finance",
                                "title": "Finance authority",
                                "start_index": 0,
                                "end_index": 14,
                            }
                        ],
                    }
                ],
            },
        ]
    }

    answer, citations, queries = _extract_grounded_response(response)

    assert answer == "Quy du phong can uu tien chi phi thiet yeu."
    assert queries == ["quy du phong khan cap viet nam"]
    assert len(citations) == 1
    assert citations[0].url == "https://example.gov.vn/finance"
    assert citations[0].source_tier == "official"


def test_extract_grounded_response_drops_unsafe_citation_urls():
    response = {
        "output": [
            {
                "type": "message",
                "content": [
                    {
                        "type": "output_text",
                        "text": "Untrusted social content.",
                        "annotations": [
                            {
                                "type": "url_citation",
                                "url": "https://www.reddit.com/r/finance",
                                "title": "Reddit",
                                "start_index": 0,
                                "end_index": 10,
                            }
                        ],
                    }
                ],
            }
        ]
    }

    _, citations, _ = _extract_grounded_response(response)

    assert citations == []
