"""
VLM Service Module
LM StudioでホストされているQwen3-VL-4Bと通信するモジュール
"""
import base64
import requests
import json
from typing import Optional, Dict, Any
from pathlib import Path


class VLMService:
    """LM Studio VLM APIとの通信を管理するクラス"""

    def __init__(self, base_url: str = "http://localhost:1234/v1", logger=None):
        """
        Args:
            base_url: LM StudioのAPIエンドポイント
            logger: ログ出力用の関数（オプション）
        """
        self.base_url = base_url
        self.api_endpoint = f"{base_url}/chat/completions"
        self.logger = logger or print

    def encode_image(self, image_path: str) -> str:
        """
        画像をBase64エンコード

        Args:
            image_path: 画像ファイルのパス

        Returns:
            Base64エンコードされた画像文字列
        """
        with open(image_path, "rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')

    def _load_digit_references(self) -> list:
        """
        ドット印刷数字の参照画像を読み込み

        Returns:
            参照画像のリスト（Base64エンコード済み）
        """
        digit_refs = []
        num_sample_dir = Path(__file__).parent / "sample" / "Num_Sample"

        if not num_sample_dir.exists():
            return digit_refs

        try:
            # 全数字（1-9）の参照画像を読み込み
            for digit in range(1, 10):
                digit_file = num_sample_dir / f"dot_letter_{digit}.png"
                if digit_file.exists():
                    digit_refs.append({
                        "digit": digit,
                        "image": self.encode_image(str(digit_file))
                    })
        except Exception as e:
            self.logger(f"警告: 数字参照画像の読み込みに失敗: {e}")

        return digit_refs

    def analyze_receipt(self, image_path: str, timeout: int = 60, verbose: bool = True) -> Optional[str]:
        """
        レシート画像をVLMで解析

        Args:
            image_path: 解析する画像ファイルのパス
            timeout: タイムアウト時間（秒）

        Returns:
            VLMからの応答テキスト、エラー時はNone
        """
        try:
            # ファイルの存在確認
            if not Path(image_path).exists():
                self.logger(f"エラー: 画像ファイルが見つかりません: {image_path}")
                return None

            # 画像をBase64エンコード
            base64_image = self.encode_image(image_path)

            # 数字参照画像を読み込み
            digit_refs = self._load_digit_references()

            # プロンプトを作成
            prompt = f"""この画像は質量計から出力されたドットインパクトプリンタで印刷されたレシートです。
以下の情報を正確に読み取ってJSON形式で出力してください。

【重要な判定基準】
- レシートの最後に「トータル:」という行がある場合は「トータル印字」
- レシートの最後に「トータル:」がない場合は「単品印字」

【レシートの項目説明】
- 日時: 「平成」で始まる日付と「時」「分」を含む時刻
- 生産番号: 整数値
- ケース番号: 整数値
- 条数: 整数値
- 総重: 総重量（kg）
- 風袋: 風袋重量（kg）
- 正味: 正味重量（kg）
- トータル: トータル印字の場合のみ、合計重量（kg）

【注意事項】
- 数値は整数で出力
- 日時は正確に読み取る
- ドット文字の読み取りに注意:
  * 7と9を間違えやすいので慎重に判定
  * 0と8を間違えやすいので慎重に判定
  * 1と7を間違えやすいので慎重に判定
- トータル印字の場合、itemsには1つ以上のアイテムが含まれる
- JSON形式のみを出力し、他の説明文は不要

【出力形式】
単品印字の場合（トータル行がない）:
{{
  "type": "single",
  "date": "平成NN年NN月NN日",
  "time": "NN時NN分",
  "production_number": NNNN,
  "case_number": NNN,
  "lines": N,
  "gross_weight": NNNN,
  "tare_weight": NNNN,
  "net_weight": NNNN
}}

トータル印字の場合（トータル行がある）:
{{
  "type": "total",
  "items": [
    {{
      "date": "平成NN年NN月NN日",
      "time": "NN時NN分",
      "production_number": NNNN,
      "case_number": NNN,
      "lines": N,
      "gross_weight": NNNN,
      "tare_weight": NNNN,
      "net_weight": NNNN
    }}
  ],
  "total_weight": NNNN
}}"""

            # APIリクエストを作成
            # 注意: LM Studioのモデル名は実際にロードされているモデル名に合わせる必要があります

            # メッセージコンテンツを構築
            content = [
                {
                    "type": "text",
                    "text": prompt
                }
            ]

            # 数字参照画像を追加（1～9）
            if digit_refs:
                content.append({
                    "type": "text",
                    "text": "\n【ドット印刷数字の参照例】以下の画像は数字1～9の正しい見本です:"
                })
                for ref in digit_refs:
                    content.append({
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{ref['image']}"
                        }
                    })
                    content.append({
                        "type": "text",
                        "text": f"↑これが数字「{ref['digit']}」です"
                    })

            # レシート画像を追加
            content.append({
                "type": "text",
                "text": "\n【読み取り対象のレシート画像】"
            })
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{base64_image}"
                }
            })

            payload = {
                "messages": [
                    {
                        "role": "user",
                        "content": content
                    }
                ],
                "temperature": 0.1,
                "max_tokens": 1000
            }

            # APIリクエストを送信
            response = requests.post(
                self.api_endpoint,
                headers={"Content-Type": "application/json"},
                json=payload,
                timeout=timeout
            )

            response.raise_for_status()

            # レスポンスから結果を取得
            result = response.json()
            content = result['choices'][0]['message']['content']

            return content

        except requests.exceptions.ConnectionError as e:
            self.logger(f"エラー: LM Studioに接続できません ({self.base_url})")
            self.logger(f"詳細: {e}")
            return None
        except requests.exceptions.Timeout:
            self.logger(f"エラー: リクエストがタイムアウトしました (timeout={timeout}秒)")
            return None
        except requests.exceptions.RequestException as e:
            self.logger(f"エラー: APIリクエスト中にエラーが発生しました: {e}")
            # レスポンスがある場合は詳細を表示
            if hasattr(e, 'response') and e.response is not None:
                self.logger(f"ステータスコード: {e.response.status_code}")
                self.logger(f"レスポンス: {e.response.text[:500]}")
            return None
        except Exception as e:
            self.logger(f"エラー: 予期しないエラーが発生しました: {e}")
            import traceback
            traceback.print_exc()
            return None

    def test_connection(self) -> bool:
        """
        LM Studioへの接続をテスト

        Returns:
            接続成功時True、失敗時False
        """
        try:
            response = requests.get(f"{self.base_url}/models", timeout=5)
            response.raise_for_status()
            return True
        except:
            return False


if __name__ == "__main__":
    # テストコード
    service = VLMService()

    print("LM Studio接続テスト...")
    if service.test_connection():
        print("✓ 接続成功")
    else:
        print("✗ 接続失敗")
