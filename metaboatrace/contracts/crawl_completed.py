"""CrawlCompleted イベント契約 (crawlers → ml, AWS EventBridge) の wire 型.

crawlers (producer) が EventBridge カスタムバスへ ``PutEvents`` し、ml (consumer) の
予想 Lambda が subscribe する Published Language。EventBridge の routing 属性
(``source`` / ``detail-type``) と ``detail`` payload の wire 構造を固定する。

``metaboatrace.contracts`` の責務どおり **wire 構造の妥当性 (well-formed) まで**を担い、
ドメイン意味論は各 Bounded Context に残す:

- ``aspect`` の enum 網羅 (races / before-information / trifecta-odds / result) は producer のドメイン。
- ``stadium_tel_code`` の値域 (1-24)・``race_number`` の値域 (1-12)・``race_holding_date`` の
  暦日妥当性、およびこれらを連結した race_id の妥当性 (年≥2016 等) は consumer のドメイン。

版管理: この detail payload は ``schema_version`` フィールドを **持たない**。EventBridge の
``detail-type`` がイベント種別の識別子を兼ねるためで、wire を変えるときは ``detail-type`` を
別値 (``"CrawlCompleted"`` → ``"CrawlCompletedV2"``) にして新旧を分離する。これにより
EventBridge Rule レベルでも新旧を分離でき、旧 consumer は新イベントを routing 段階で
取りこぼす (sink せず黙殺) のではなく、そもそも受け取らない。
``SOURCE`` / ``DETAIL_TYPE`` / ``DETAIL_TYPE_V2`` は ``Literal`` 型の定数にして、両側の
ルーティング定数がドリフトしないよう型で固定する。

V1 (``CrawlCompleted`` / ``CrawlCompletedDetail``) と V2 (``CrawlCompletedV2`` /
``CrawlCompletedV2Detail``) は **併存** する。V2 は V1 を置き換えず別の detail-type として
足したもので、V1 の wire は一切変えていない (既存 consumer に影響しないので minor bump)。
移行は producer と consumer を同時に切り替える clean cutover ではなく、次の順で段階的に行う
(crawlers issue #12 のリリース順):

1. ml (consumer) が V1 / V2 の両方を受けられるようにする。
2. infra の予想 Lambda の EventBridge Rule を両 detail-type に一致させる。
3. crawlers (producer) が V2 だけを発行する。それまでは V1 だけを発行する。
4. V1 の発行元と配送待ちのイベントが無くなったことを確かめてから V1 を退役させる。

consumer が両方を受ける期間があるので、V1 の型をこの移行の途中で変えてはならない。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

# EventBridge ``PutEvents`` の Source。crawlers が put し、ml consumer / infra の
# EventBridge Rule (event pattern の ``source``) がこの値で一致させる。
SOURCE: Literal["metaboatrace.crawlers"] = "metaboatrace.crawlers"

# EventBridge ``PutEvents`` の DetailType。クロール完了イベントの種別。
# Rule の ``detail-type`` でこの値に一致させる。破壊的変更時はこの値を bump する。
DETAIL_TYPE: Literal["CrawlCompleted"] = "CrawlCompleted"

# V2 の DetailType。``odds_snapshot_id`` を持つ detail (``CrawlCompletedV2Detail``) を運ぶ。
# V1 と同じ ``SOURCE`` から発行し、Rule は ``detail-type`` で V1 / V2 を区別する。
DETAIL_TYPE_V2: Literal["CrawlCompletedV2"] = "CrawlCompletedV2"


class CrawlCompletedDetail(BaseModel):
    """``CrawlCompleted`` イベントの ``detail`` payload の wire 表現.

    EventBridge が Lambda へ届けるイベント外殻 (``id`` / ``time`` / ``account`` 等を含む)
    ではなく、producer が ``Detail`` に詰め consumer が ``event["detail"]`` で受け取る
    payload 本体を固定する。外殻のルーティング属性は ``SOURCE`` / ``DETAIL_TYPE`` を参照。
    """

    model_config = ConfigDict(extra="forbid")

    aspect: str
    """クロールした aspect (例 ``"trifecta-odds"``)。式別ならぬ aspect の enum 網羅は producer のドメインに残す。"""

    stadium_tel_code: int
    """電話投票コード (場識別)。値域 1-24 の検証は consumer のドメインに残す。"""

    race_holding_date: str
    """開催日 ``YYYYMMDD`` (例 ``"20260507"``)。暦日妥当性は consumer のドメインに残す。"""

    race_number: int
    """レース番号。値域 1-12 の検証は consumer のドメインに残す。"""


class CrawlCompletedV2Detail(BaseModel):
    """``CrawlCompletedV2`` イベントの ``detail`` payload の wire 表現.

    V1 (``CrawlCompletedDetail``) の全フィールドに ``odds_snapshot_id`` を足したもの。
    予想が「どの世代のオッズを見て決めたか」を後から再現できるよう、producer が保存した
    オッズの世代を consumer へ渡す (ml はこれを決定記録に保存する)。

    V1 を継承しないのは、``isinstance`` で V1 / V2 を振り分ける consumer が V2 を V1 として
    扱ってしまわないようにするため。フィールドは V1 と重複して宣言する。
    """

    model_config = ConfigDict(extra="forbid")

    aspect: str
    """クロールした aspect (例 ``"trifecta-odds"``)。aspect の enum 網羅は producer のドメインに残す。"""

    stadium_tel_code: int
    """電話投票コード (場識別)。値域 1-24 の検証は consumer のドメインに残す。"""

    race_holding_date: str
    """開催日 ``YYYYMMDD`` (例 ``"20260507"``)。暦日妥当性は consumer のドメインに残す。"""

    race_number: int
    """レース番号。値域 1-12 の検証は consumer のドメインに残す。"""

    odds_snapshot_id: str | None
    """crawlers が締切前収集 (aspect ``trifecta-odds``) で保存したオッズの世代 (``odds_snapshots.id``)。

    - オッズを保存しない aspect (``races`` / ``before-information`` / ``result``) では ``None``。
      どの aspect で値を持つかの判定は aspect の enum と同じく producer のドメインに残し、
      この型では aspect との組み合わせを検証しない。
    - キーは省略できない (既定値を持たない)。V2 を発行する producer は、値が無いことも
      ``null`` で明示する。キーの書き忘れを「世代なし」と黙って解釈させないため。
    - 型は ``str`` で、UUID としての書式は検証しない。他のフィールド (``race_holding_date``
      の ``YYYYMMDD`` など) と同じく、この契約は wire の構造までを担い、値の書式・値域は
      producer に残す方針に合わせる。世代の id は新規取得 (UUID v7) と既存行の移行
      (内容から決まる固定値) で作り方が違い、その規則は crawlers が所有する。consumer は
      この値を不透明な識別子として保存・照合するだけで、UUID として解釈しない。
    """
