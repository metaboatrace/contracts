"""DecisionOddsCollected イベント契約 (crawlers → ml, AWS EventBridge) の wire 型.

crawlers (producer) が、予想の決定に使う締切前のオッズを 1 世代保存したことを通知する。
ml (consumer) の予想 Lambda はこのイベントで起動し、``odds_snapshot_id`` が指す世代だけを
読んで、決定記録に「どの世代のオッズを見て決めたか」を残す。

``CrawlCompleted`` (``metaboatrace.contracts.crawl_completed``) とは別のイベント種別にする。
あえて採らなかった形:

- ``CrawlCompleted`` に ``odds_snapshot_id: str | None`` を足して版を上げる形。世代を
  持たない aspect (races / before-information / result) が ``null`` を運ぶことになり、
  consumer は「締切前のオッズ収集なのに ``null``」という producer の不具合を実行時にしか
  検出できない。
- ``aspect`` を ``trifecta-odds`` に固定した ``CrawlCompletedV2`` を足す形。他の aspect は
  V1 のまま残るので、版の番号が「置き換え」を意味しなくなる。

このイベントは ``aspect`` を持たない。種別そのものが「決定用のオッズを収集した」ことを表す
ので、EventBridge Rule は ``detail-type`` だけで配送先を決められる。

発行の規約 (producer が守る):

- 1 回の締切前収集につき、予想を起動するイベントは 1 件だけ発行する。同じ収集で
  ``CrawlCompleted`` (aspect ``trifecta-odds``) を併せて発行しない。Rule が両方に一致する
  移行期間に、予想と投票が二重に起動するため。
- 決定に使わない収集 (確定オッズの収集、既存行の移行、将来の締切 10 分前・5 分前などの
  推移用の収集) ではこのイベントを発行しない。発行すると 1 レースで予想が複数回起動する。

``metaboatrace.contracts`` の責務どおり **wire 構造の妥当性 (well-formed) まで**を担う。
値域・書式の検証は ``CrawlCompleted`` と同じく各 Bounded Context に残す。

レースのキー 3 フィールドの名前と型は ``CrawlCompletedDetail`` と揃える。配送に失敗した
イベントを台帳へ書き戻す記録処理 (infra) が、``detail-type`` を見ずにこの 3 フィールドから
race_id を組み立てるため。名前を変えると、失われたレースを特定できなくなる。

版管理: ``CrawlCompleted`` と同じく ``schema_version`` を持たず、wire を変えるときは
``DETAIL_TYPE`` を別値にする。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from metaboatrace.contracts.crawl_completed import SOURCE

__all__ = ["DETAIL_TYPE", "SOURCE", "DecisionOddsCollectedDetail"]

# EventBridge ``PutEvents`` の DetailType。``SOURCE`` は ``CrawlCompleted`` と同じ値を使う
# (同じ producer が同じバスへ発行する。バスの Archive は ``source`` で一致させている)。
DETAIL_TYPE: Literal["DecisionOddsCollected"] = "DecisionOddsCollected"


class DecisionOddsCollectedDetail(BaseModel):
    """``DecisionOddsCollected`` イベントの ``detail`` payload の wire 表現."""

    model_config = ConfigDict(extra="forbid")

    stadium_tel_code: int
    """電話投票コード (場識別)。値域 1-24 の検証は consumer のドメインに残す。"""

    race_holding_date: str
    """開催日 ``YYYYMMDD`` (例 ``"20260507"``)。暦日妥当性は consumer のドメインに残す。"""

    race_number: int
    """レース番号。値域 1-12 の検証は consumer のドメインに残す。"""

    odds_snapshot_id: str = Field(min_length=1)
    """crawlers がこの収集で保存したオッズの世代 (``odds_snapshots.id``)。必須で ``null`` を取らない。

    型は ``str`` で、空文字だけを拒否する (「存在する」ことの検証)。UUID としての書式は検証しない。世代の id は新規取得 (UUID v7) と
    既存行の移行 (内容から決まる固定値) で作り方が違い、その規則は crawlers が所有する。
    consumer はこの値を不透明な識別子として保存・照合するだけで、UUID として解釈しない。
    """
