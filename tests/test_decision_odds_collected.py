"""DecisionOddsCollected イベント契約の wire 型テスト.

このパッケージが契約 (Published Language) の **正本**。crawlers (producer) は
「この golden を produce できる」、ml (consumer) は「この golden を consume できる」
という薄い適合テストだけを各リポに置き、両者がこの同一サンプルに conform する。
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from metaboatrace.contracts import crawl_completed
from metaboatrace.contracts.crawl_completed import CrawlCompletedDetail
from metaboatrace.contracts.decision_odds_collected import (
    DETAIL_TYPE,
    SOURCE,
    DecisionOddsCollectedDetail,
)

# DecisionOddsCollected detail の黄金サンプル (場12 / 2026-05-07 / 5R、世代 id は UUID v7 の例)。
# crawlers の produce テスト・ml の consume テストと **リテラル一致** させること。
GOLDEN_DETAIL = {
    "stadium_tel_code": 12,
    "race_holding_date": "20260507",
    "race_number": 5,
    "odds_snapshot_id": "019a9b8e-3c41-7d2a-9f0e-5b6c7d8e9f01",
}

# 同じレースの CrawlCompleted detail。2 つの種別の取り違えを検出するテストに使う。
CRAWL_COMPLETED_DETAIL = {
    "aspect": "trifecta-odds",
    "stadium_tel_code": 12,
    "race_holding_date": "20260507",
    "race_number": 5,
}


def test_routing_constants() -> None:
    # CrawlCompleted と同じ Source から、別の DetailType で発行する。
    assert SOURCE == "metaboatrace.crawlers"
    assert SOURCE == crawl_completed.SOURCE
    assert DETAIL_TYPE == "DecisionOddsCollected"


def test_parses_golden_detail() -> None:
    detail = DecisionOddsCollectedDetail.model_validate(GOLDEN_DETAIL)

    assert detail.stadium_tel_code == 12
    assert detail.race_holding_date == "20260507"
    assert detail.race_number == 5
    assert detail.odds_snapshot_id == "019a9b8e-3c41-7d2a-9f0e-5b6c7d8e9f01"


def test_round_trips_to_same_wire() -> None:
    # produce 側 (model → JSON) と consume 側 (JSON → model) が同一 wire で閉じる。
    detail = DecisionOddsCollectedDetail.model_validate(GOLDEN_DETAIL)
    dumped = json.loads(detail.model_dump_json())

    assert dumped == GOLDEN_DETAIL


def test_shares_race_key_fields_with_crawl_completed() -> None:
    # 配送失敗の記録処理が detail-type を見ずに race_id を組み立てるので、レースのキー
    # 3 フィールドは CrawlCompleted と同じ名前で持つ。
    race_key = {"stadium_tel_code", "race_holding_date", "race_number"}

    assert race_key <= set(DecisionOddsCollectedDetail.model_fields)
    assert race_key <= set(CrawlCompletedDetail.model_fields)


def test_rejects_null_snapshot_id() -> None:
    # 世代 id は必須。null は「保存せずに発行した」producer の不具合なので受け付けない。
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate({**GOLDEN_DETAIL, "odds_snapshot_id": None})


def test_rejects_empty_snapshot_id() -> None:
    # 空文字は「存在しない」と同じ。値域 (UUID 書式) は検証しないが、存在だけは契約で保証する。
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate({**GOLDEN_DETAIL, "odds_snapshot_id": ""})


@pytest.mark.parametrize("bad", [123, ["019a9b8e"], {"id": "019a9b8e"}])
def test_rejects_non_string_snapshot_id(bad: object) -> None:
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate({**GOLDEN_DETAIL, "odds_snapshot_id": bad})


def test_rejects_aspect_key() -> None:
    # このイベントは aspect を持たない (種別そのものが意味を表す)。
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate({**GOLDEN_DETAIL, "aspect": "trifecta-odds"})


def test_rejects_unknown_key() -> None:
    # extra="forbid": 未知キーは drift として reject (黙って捨てない)。
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate({**GOLDEN_DETAIL, "collected_at": "x"})


@pytest.mark.parametrize(
    "missing", ["stadium_tel_code", "race_holding_date", "race_number", "odds_snapshot_id"]
)
def test_rejects_missing_field(missing: str) -> None:
    payload = {k: v for k, v in GOLDEN_DETAIL.items() if k != missing}
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate(payload)


def test_rejects_crawl_completed_payload() -> None:
    # detail-type の取り違えを parse 時点で検出する (どちらの向きでも受け付けない)。
    with pytest.raises(ValidationError):
        DecisionOddsCollectedDetail.model_validate(CRAWL_COMPLETED_DETAIL)
    with pytest.raises(ValidationError):
        CrawlCompletedDetail.model_validate(GOLDEN_DETAIL)
