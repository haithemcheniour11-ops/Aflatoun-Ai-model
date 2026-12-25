import pytest

from video_assistant.analytics import AnalyticsError, analyze_analytics_csv
from video_assistant.research import parse_search_results


def test_research_snippets_are_untrusted_unverified_source_leads():
    sources = parse_search_results(
        {
            "query": {
                "search": [
                    {
                        "pageid": 42,
                        "title": "Example topic",
                        "snippet": "Evidence <b>snippet</b>",
                    }
                ]
            }
        }
    )
    assert sources[0].source_id == "wiki-42"
    assert sources[0].excerpt == "Evidence snippet"
    assert sources[0].verified_by_user is False


def test_analytics_csv_requires_views_and_avoids_causal_claims():
    report = analyze_analytics_csv(
        "date,views,likes\n2026-12-01,40,2\n2026-12-02,65,4\n"
    )
    assert report["sample_size"] == 2
    assert report["period"] == {"start": "2026-12-01", "end": "2026-12-02"}
    assert report["totals"]["views"] == 105
    assert "do not prove" in report["causality_warning"]
    with pytest.raises(AnalyticsError, match="Views"):
        analyze_analytics_csv("date,title\n2026-12-01,No views\n")
