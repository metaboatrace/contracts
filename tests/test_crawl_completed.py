"""CrawlCompleted イベント契約の wire 型テスト.

このパッケージが契約 (Published Language) の **正本**。crawlers (producer) は
「この golden を produce できる」、ml (consumer) は「この golden を consume できる」
という薄い適合テストだけを各リポに置き、両者がこの同一サンプルに conform する。
"""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from metaboatrace.contracts.crawl_completed import (
    DETAIL_TYPE,
    DETAIL_TYPE_V2,
    SOURCE,
    CrawlCompletedDetail,
    CrawlCompletedV2Detail,
)

# CrawlCompleted detail の黄金サンプル (場12 / 2026-05-07 / 5R / trifecta-odds)。
# crawlers の produce テスト・ml の consume テストと **リテラル一致** させること。
GOLDEN_DETAIL = {
    "aspect": "trifecta-odds",
    "stadium_tel_code": 12,
    "race_holding_date": "20260507",
    "race_number": 5,
}


def test_routing_constants() -> None:
    # EventBridge の Source / DetailType 定数が両側の合意値であること。
    assert SOURCE == "metaboatrace.crawlers"
    assert DETAIL_TYPE == "CrawlCompleted"


def test_parses_golden_detail() -> None:
    detail = CrawlCompletedDetail.model_validate(GOLDEN_DETAIL)

    assert detail.aspect == "trifecta-odds"
    assert detail.stadium_tel_code == 12
    assert detail.race_holding_date == "20260507"
    assert detail.race_number == 5


def test_round_trips_to_same_wire() -> None:
    # produce 側 (model → JSON) と consume 側 (JSON → model) が同一 wire で閉じる。
    detail = CrawlCompletedDetail.model_validate(GOLDEN_DETAIL)
    dumped = json.loads(detail.model_dump_json())

    assert dumped == GOLDEN_DETAIL


def test_rejects_unknown_key() -> None:
    # extra="forbid": 未知キーは drift として reject (黙って捨てない)。
    with pytest.raises(ValidationError):
        CrawlCompletedDetail.model_validate({**GOLDEN_DETAIL, "race_id": "202605071205"})


@pytest.mark.parametrize(
    "missing", ["aspect", "stadium_tel_code", "race_holding_date", "race_number"]
)
def test_rejects_missing_field(missing: str) -> None:
    payload = {k: v for k, v in GOLDEN_DETAIL.items() if k != missing}
    with pytest.raises(ValidationError):
        CrawlCompletedDetail.model_validate(payload)


# CrawlCompletedV2 detail の黄金サンプル。V1 の golden に、締切前収集で保存した
# オッズの世代 id (UUID v7 の例) を足したもの。produce / consume テストとリテラル一致させること。
GOLDEN_DETAIL_V2 = {
    **GOLDEN_DETAIL,
    "odds_snapshot_id": "019a9b8e-3c41-7d2a-9f0e-5b6c7d8e9f01",
}

# オッズを保存しない aspect の V2 detail。世代を持たないことを null で明示する。
GOLDEN_DETAIL_V2_WITHOUT_SNAPSHOT = {
    "aspect": "before-information",
    "stadium_tel_code": 12,
    "race_holding_date": "20260507",
    "race_number": 5,
    "odds_snapshot_id": None,
}


def test_routing_constants_v2() -> None:
    # V2 は V1 と同じ Source から、別の DetailType で発行する。
    assert DETAIL_TYPE_V2 == "CrawlCompletedV2"
    assert DETAIL_TYPE_V2 != DETAIL_TYPE


def test_parses_golden_detail_v2() -> None:
    detail = CrawlCompletedV2Detail.model_validate(GOLDEN_DETAIL_V2)

    assert detail.aspect == "trifecta-odds"
    assert detail.stadium_tel_code == 12
    assert detail.race_holding_date == "20260507"
    assert detail.race_number == 5
    assert detail.odds_snapshot_id == "019a9b8e-3c41-7d2a-9f0e-5b6c7d8e9f01"


@pytest.mark.parametrize("golden", [GOLDEN_DETAIL_V2, GOLDEN_DETAIL_V2_WITHOUT_SNAPSHOT])
def test_round_trips_v2_to_same_wire(golden: dict[str, object]) -> None:
    detail = CrawlCompletedV2Detail.model_validate(golden)
    dumped = json.loads(detail.model_dump_json())

    assert dumped == golden


def test_v2_wire_serializes_missing_snapshot_as_null() -> None:
    # 世代なしはキーごと落とさず null で出す (consumer がキーの欠落と区別できるように)。
    detail = CrawlCompletedV2Detail.model_validate(GOLDEN_DETAIL_V2_WITHOUT_SNAPSHOT)

    assert '"odds_snapshot_id":null' in detail.model_dump_json()


def test_v2_is_not_a_v1_detail() -> None:
    # isinstance で振り分ける consumer が V2 を V1 として扱わないこと。
    detail = CrawlCompletedV2Detail.model_validate(GOLDEN_DETAIL_V2)

    assert not isinstance(detail, CrawlCompletedDetail)


def test_v1_rejects_v2_payload() -> None:
    # V1 の型は V2 の wire を受け付けない (detail-type の取り違えを parse 時点で検出する)。
    with pytest.raises(ValidationError):
        CrawlCompletedDetail.model_validate(GOLDEN_DETAIL_V2)


def test_v2_rejects_v1_payload() -> None:
    # odds_snapshot_id のキーが無い payload (V1 の wire) は V2 として受け付けない。
    with pytest.raises(ValidationError):
        CrawlCompletedV2Detail.model_validate(GOLDEN_DETAIL)


def test_v2_rejects_unknown_key() -> None:
    with pytest.raises(ValidationError):
        CrawlCompletedV2Detail.model_validate({**GOLDEN_DETAIL_V2, "collected_at": "x"})


@pytest.mark.parametrize(
    "missing",
    ["aspect", "stadium_tel_code", "race_holding_date", "race_number", "odds_snapshot_id"],
)
def test_v2_rejects_missing_field(missing: str) -> None:
    payload = {k: v for k, v in GOLDEN_DETAIL_V2.items() if k != missing}
    with pytest.raises(ValidationError):
        CrawlCompletedV2Detail.model_validate(payload)


@pytest.mark.parametrize("bad", [123, ["019a9b8e"], {"id": "019a9b8e"}])
def test_v2_rejects_non_string_snapshot_id(bad: object) -> None:
    with pytest.raises(ValidationError):
        CrawlCompletedV2Detail.model_validate({**GOLDEN_DETAIL_V2, "odds_snapshot_id": bad})
