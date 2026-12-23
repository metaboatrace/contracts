"""全 wire 型が継承する基底モデル.

未知キーの reject (``extra="forbid"``) はパッケージ全体の方針で、モデルごとの選択ではない。
wire に契約外のキーが載っていたら、黙って捨てずに producer/consumer 間の drift として
validation で落とす。モデルごとに宣言すると、新しい型で書き忘れたときに未知キーを黙って
受け入れてしまうため、基底クラスで一度だけ宣言する。
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class WireModel(BaseModel):
    """wire 型の基底。未知キーを reject する。"""

    model_config = ConfigDict(extra="forbid")
