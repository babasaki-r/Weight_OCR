"""
History Manager Module
レシート読み取り履歴を管理するモジュール
"""
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
from data_parser import ReceiptData


class HistoryManager:
    """履歴管理クラス"""

    def __init__(self, history_file: str = "receipt_history.json", max_records: int = 1000):
        """
        Args:
            history_file: 履歴ファイルのパス
            max_records: 保持する最大レコード数
        """
        self.history_file = Path(history_file)
        self.max_records = max_records
        self.history: List[Dict[str, Any]] = []
        self.load_history()

    def load_history(self):
        """履歴をファイルから読み込み"""
        if self.history_file.exists():
            try:
                with open(self.history_file, 'r', encoding='utf-8') as f:
                    self.history = json.load(f)
                print(f"履歴を読み込みました: {len(self.history)}件")
            except Exception as e:
                print(f"履歴読み込みエラー: {e}")
                self.history = []
        else:
            self.history = []

    def save_history(self):
        """履歴をファイルに保存"""
        try:
            # 最大レコード数を超えた場合は古いものから削除
            if len(self.history) > self.max_records:
                self.history = self.history[-self.max_records:]

            with open(self.history_file, 'w', encoding='utf-8') as f:
                json.dump(self.history, f, ensure_ascii=False, indent=2)
            print(f"履歴を保存しました: {len(self.history)}件")
        except Exception as e:
            print(f"履歴保存エラー: {e}")

    def add_record(self, receipt_data: ReceiptData, image_path: str = "", processed_image_path: str = "") -> int:
        """
        レコードを追加

        Args:
            receipt_data: レシートデータ
            image_path: 画像ファイルのパス
            processed_image_path: 処理済み画像ファイルのパス

        Returns:
            追加されたレコードのID
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if receipt_data.is_total():
            # トータル印字
            total_data = receipt_data.get_total_data()
            for item in total_data['items']:
                record = {
                    'id': len(self.history) + 1,
                    'timestamp': timestamp,
                    'type': 'total',
                    'image_path': image_path,
                    'processed_image_path': processed_image_path,
                    'year': item['year'],
                    'month': item['month'],
                    'day': item['day'],
                    'hour': item['hour'],
                    'minute': item['minute'],
                    'production_number': item['production_number'],
                    'case_number': item['case_number'],
                    'lines': item['lines'],
                    'gross_weight': item['gross_weight'],
                    'tare_weight': item['tare_weight'],
                    'net_weight': item['net_weight'],
                    'total_weight': total_data['total_weight']
                }
                self.history.append(record)
        else:
            # 単品印字
            single_data = receipt_data.get_single_data()
            record = {
                'id': len(self.history) + 1,
                'timestamp': timestamp,
                'type': 'single',
                'image_path': image_path,
                'processed_image_path': processed_image_path,
                'year': single_data['year'],
                'month': single_data['month'],
                'day': single_data['day'],
                'hour': single_data['hour'],
                'minute': single_data['minute'],
                'production_number': single_data['production_number'],
                'case_number': single_data['case_number'],
                'lines': single_data['lines'],
                'gross_weight': single_data['gross_weight'],
                'tare_weight': single_data['tare_weight'],
                'net_weight': single_data['net_weight'],
                'total_weight': 0
            }
            self.history.append(record)

        # 保存
        self.save_history()

        return record['id']

    def get_all_records(self) -> List[Dict[str, Any]]:
        """すべてのレコードを取得"""
        return self.history.copy()

    def get_records_by_date(self, year: int, month: int, day: int) -> List[Dict[str, Any]]:
        """日付でフィルタリング"""
        return [
            record for record in self.history
            if record['year'] == year and record['month'] == month and record['day'] == day
        ]

    def get_records_by_production_number(self, production_number: int) -> List[Dict[str, Any]]:
        """生産番号でフィルタリング"""
        return [
            record for record in self.history
            if record['production_number'] == production_number
        ]

    def get_records_by_case_number(self, case_number: int) -> List[Dict[str, Any]]:
        """ケース番号でフィルタリング"""
        return [
            record for record in self.history
            if record['case_number'] == case_number
        ]

    def search_records(self, keyword: str = "", start_date: str = "", end_date: str = "") -> List[Dict[str, Any]]:
        """
        レコードを検索

        Args:
            keyword: 検索キーワード（生産番号、ケース番号など）
            start_date: 開始日（YYYY-MM-DD）
            end_date: 終了日（YYYY-MM-DD）

        Returns:
            検索結果のリスト
        """
        results = self.history.copy()

        # キーワード検索
        if keyword:
            try:
                keyword_int = int(keyword)
                results = [
                    r for r in results
                    if r['production_number'] == keyword_int or r['case_number'] == keyword_int
                ]
            except ValueError:
                # 数値でない場合はスキップ
                pass

        # 日付範囲フィルタ
        if start_date:
            try:
                start = datetime.strptime(start_date, "%Y-%m-%d")
                results = [
                    r for r in results
                    if datetime(r['year'], r['month'], r['day']) >= start
                ]
            except ValueError:
                pass

        if end_date:
            try:
                end = datetime.strptime(end_date, "%Y-%m-%d")
                results = [
                    r for r in results
                    if datetime(r['year'], r['month'], r['day']) <= end
                ]
            except ValueError:
                pass

        return results

    def update_record(self, record_id: int, updated_data: Dict[str, Any]) -> bool:
        """
        レコードを更新

        Args:
            record_id: 更新するレコードのID
            updated_data: 更新するデータ

        Returns:
            更新成功時True
        """
        for i, record in enumerate(self.history):
            if record['id'] == record_id:
                # 指定されたフィールドのみ更新
                for key, value in updated_data.items():
                    if key in record and key != 'id' and key != 'timestamp':
                        record[key] = value
                self.save_history()
                return True
        return False

    def get_record_by_id(self, record_id: int) -> Optional[Dict[str, Any]]:
        """
        IDでレコードを取得

        Args:
            record_id: レコードのID

        Returns:
            レコード、見つからない場合はNone
        """
        for record in self.history:
            if record['id'] == record_id:
                return record.copy()
        return None

    def delete_record(self, record_id: int) -> bool:
        """
        レコードを削除

        Args:
            record_id: 削除するレコードのID

        Returns:
            削除成功時True
        """
        for i, record in enumerate(self.history):
            if record['id'] == record_id:
                del self.history[i]
                self.save_history()
                return True
        return False

    def clear_all(self):
        """すべての履歴をクリア"""
        self.history = []
        self.save_history()

    def export_to_csv(self, csv_file: str) -> bool:
        """
        CSVファイルにエクスポート

        Args:
            csv_file: エクスポート先CSVファイルのパス

        Returns:
            エクスポート成功時True
        """
        try:
            import csv

            with open(csv_file, 'w', newline='', encoding='utf-8-sig') as f:
                if not self.history:
                    return False

                # ヘッダー
                fieldnames = [
                    'ID', '登録日時', '種別', '年', '月', '日', '時', '分',
                    '生産番号', 'ケース番号', '条数', '総重(kg)', '風袋(kg)', '正味(kg)', 'トータル(kg)'
                ]
                writer = csv.DictWriter(f, fieldnames=fieldnames)
                writer.writeheader()

                # データ
                for record in self.history:
                    writer.writerow({
                        'ID': record['id'],
                        '登録日時': record['timestamp'],
                        '種別': 'トータル' if record['type'] == 'total' else '単品',
                        '年': record['year'],
                        '月': record['month'],
                        '日': record['day'],
                        '時': record['hour'],
                        '分': record['minute'],
                        '生産番号': record['production_number'],
                        'ケース番号': record['case_number'],
                        '条数': record['lines'],
                        '総重(kg)': record['gross_weight'],
                        '風袋(kg)': record['tare_weight'],
                        '正味(kg)': record['net_weight'],
                        'トータル(kg)': record['total_weight'] if record['total_weight'] > 0 else ''
                    })

            return True

        except Exception as e:
            print(f"CSVエクスポートエラー: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """統計情報を取得"""
        if not self.history:
            return {
                'total_records': 0,
                'total_weight': 0,
                'average_weight': 0
            }

        total_weight = sum(r['net_weight'] for r in self.history)
        return {
            'total_records': len(self.history),
            'total_weight': total_weight,
            'average_weight': total_weight / len(self.history) if self.history else 0
        }


if __name__ == "__main__":
    # テストコード
    manager = HistoryManager()

    print(f"履歴レコード数: {len(manager.get_all_records())}")

    stats = manager.get_statistics()
    print(f"\n統計情報:")
    print(f"  総レコード数: {stats['total_records']}")
    print(f"  総重量: {stats['total_weight']}kg")
    print(f"  平均重量: {stats['average_weight']:.2f}kg")
