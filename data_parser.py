"""
Data Parser Module
VLMからの応答を解析し、構造化されたデータに変換するモジュール
"""
import json
import re
from typing import Dict, List, Optional, Any
from datetime import datetime


class ReceiptData:
    """レシート情報を格納するデータクラス"""

    def __init__(self, data: Dict[str, Any]):
        self.raw_data = data
        self.type = data.get('type', 'single')

    def get_year_month_day_time(self, date_str: str, time_str: str) -> Dict[str, int]:
        """
        日時文字列から年月日時分を抽出

        Args:
            date_str: "平成NN年NN月NN日" 形式の文字列
            time_str: "NN時NN分" 形式の文字列

        Returns:
            年、月、日、時、分の辞書
        """
        result = {
            'year': 0,
            'month': 0,
            'day': 0,
            'hour': 0,
            'minute': 0
        }

        try:
            # 日付から年月日を抽出
            date_match = re.search(r'平成(\d+)年(\d+)月(\d+)日', date_str)
            if date_match:
                heisei_year = int(date_match.group(1))
                # 平成を西暦に変換（平成1年 = 1989年）
                result['year'] = 1988 + heisei_year
                result['month'] = int(date_match.group(2))
                result['day'] = int(date_match.group(3))

            # 時刻から時分を抽出
            time_match = re.search(r'(\d+)時(\d+)分', time_str)
            if time_match:
                result['hour'] = int(time_match.group(1))
                result['minute'] = int(time_match.group(2))

        except Exception as e:
            print(f"日時解析エラー: {e}")

        return result

    def is_total(self) -> bool:
        """トータル印字かどうかを判定"""
        return self.type == 'total'

    def get_single_data(self) -> Optional[Dict[str, Any]]:
        """
        単品印字のデータを取得

        Returns:
            単品印字のデータ、トータル印字の場合はNone
        """
        if self.is_total():
            return None

        datetime_info = self.get_year_month_day_time(
            self.raw_data.get('date', ''),
            self.raw_data.get('time', '')
        )

        return {
            'year': datetime_info['year'],
            'month': datetime_info['month'],
            'day': datetime_info['day'],
            'hour': datetime_info['hour'],
            'minute': datetime_info['minute'],
            'production_number': self.raw_data.get('production_number', 0),
            'case_number': self.raw_data.get('case_number', 0),
            'lines': self.raw_data.get('lines', 0),
            'gross_weight': self.raw_data.get('gross_weight', 0),
            'tare_weight': self.raw_data.get('tare_weight', 0),
            'net_weight': self.raw_data.get('net_weight', 0),
        }

    def get_total_data(self) -> Optional[Dict[str, Any]]:
        """
        トータル印字のデータを取得

        Returns:
            トータル印字のデータ、単品印字の場合はNone
        """
        if not self.is_total():
            return None

        items = []
        for item_data in self.raw_data.get('items', []):
            datetime_info = self.get_year_month_day_time(
                item_data.get('date', ''),
                item_data.get('time', '')
            )

            items.append({
                'year': datetime_info['year'],
                'month': datetime_info['month'],
                'day': datetime_info['day'],
                'hour': datetime_info['hour'],
                'minute': datetime_info['minute'],
                'production_number': item_data.get('production_number', 0),
                'case_number': item_data.get('case_number', 0),
                'lines': item_data.get('lines', 0),
                'gross_weight': item_data.get('gross_weight', 0),
                'tare_weight': item_data.get('tare_weight', 0),
                'net_weight': item_data.get('net_weight', 0),
            })

        return {
            'total_weight': self.raw_data.get('total_weight', 0),
            'items': items
        }


class DataParser:
    """VLMの応答を解析するクラス"""

    @staticmethod
    def extract_json(text: str) -> Optional[str]:
        """
        テキストからJSON部分を抽出

        Args:
            text: VLMからの応答テキスト

        Returns:
            抽出されたJSON文字列、失敗時はNone
        """
        # コードブロック内のJSONを探す
        code_block_match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
        if code_block_match:
            return code_block_match.group(1)

        # 直接JSONを探す
        json_match = re.search(r'\{.*\}', text, re.DOTALL)
        if json_match:
            return json_match.group(0)

        return None

    @staticmethod
    def parse(response_text: str) -> Optional[ReceiptData]:
        """
        VLMの応答テキストを解析してReceiptDataオブジェクトを作成

        Args:
            response_text: VLMからの応答テキスト

        Returns:
            ReceiptDataオブジェクト、解析失敗時はNone
        """
        if not response_text:
            return None

        try:
            # JSON部分を抽出
            json_str = DataParser.extract_json(response_text)
            if not json_str:
                print("エラー: JSONが見つかりません")
                return None

            # JSONをパース
            data = json.loads(json_str)

            # ReceiptDataオブジェクトを作成
            return ReceiptData(data)

        except json.JSONDecodeError as e:
            print(f"JSON解析エラー: {e}")
            return None
        except Exception as e:
            print(f"データ解析エラー: {e}")
            return None


if __name__ == "__main__":
    # テストコード
    test_response_single = """
    {
      "type": "single",
      "date": "平成37年01月07日",
      "time": "14時30分",
      "production_number": 1234,
      "case_number": 567,
      "lines": 8,
      "gross_weight": 1500,
      "tare_weight": 100,
      "net_weight": 1400
    }
    """

    test_response_total = """
    ```json
    {
      "type": "total",
      "items": [
        {
          "date": "平成37年01月07日",
          "time": "14時30分",
          "production_number": 1234,
          "case_number": 567,
          "lines": 8,
          "gross_weight": 1500,
          "tare_weight": 100,
          "net_weight": 1400
        },
        {
          "date": "平成37年01月07日",
          "time": "14時35分",
          "production_number": 1235,
          "case_number": 568,
          "lines": 7,
          "gross_weight": 1300,
          "tare_weight": 100,
          "net_weight": 1200
        }
      ],
      "total_weight": 2600
    }
    ```
    """

    print("=== 単品印字テスト ===")
    receipt = DataParser.parse(test_response_single)
    if receipt:
        print(f"種類: {receipt.type}")
        print(f"データ: {receipt.get_single_data()}")

    print("\n=== トータル印字テスト ===")
    receipt = DataParser.parse(test_response_total)
    if receipt:
        print(f"種類: {receipt.type}")
        total_data = receipt.get_total_data()
        if total_data:
            print(f"トータル重量: {total_data['total_weight']}kg")
            print(f"アイテム数: {len(total_data['items'])}")
            for i, item in enumerate(total_data['items'], 1):
                print(f"  アイテム{i}: {item}")
