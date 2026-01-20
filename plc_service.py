"""
PLC Service Module
MELSEC iQ-RシリーズPLCと通信するモジュール
"""
from typing import Optional, List, Dict, Any
import pymcprotocol


class PLCService:
    """MELSEC iQ-R PLCと通信するクラス"""

    def __init__(self, ip_address: str = "192.168.1.1", port: int = 5007):
        """
        Args:
            ip_address: PLCのIPアドレス
            port: 通信ポート（デフォルト: 5007）
        """
        self.ip_address = ip_address
        self.port = port
        self.plc = None
        self.is_connected = False

    def connect(self) -> bool:
        """
        PLCに接続

        Returns:
            接続成功時True、失敗時False
        """
        try:
            # MC Protocolクライアントを作成（iQ-RシリーズはQnAプロトコル互換）
            self.plc = pymcprotocol.Type3E()
            self.plc.network = 0
            self.plc.pc = 0xFF
            self.plc.dest_moduleio = 0x03FF
            self.plc.timer = 4

            # 接続
            self.plc.connect(self.ip_address, self.port)
            self.is_connected = True
            print(f"PLC接続成功: {self.ip_address}:{self.port}")
            return True

        except Exception as e:
            print(f"PLC接続エラー: {e}")
            self.is_connected = False
            return False

    def disconnect(self):
        """PLCから切断"""
        if self.plc and self.is_connected:
            try:
                self.plc.close()
                self.is_connected = False
                print("PLCから切断しました")
            except Exception as e:
                print(f"PLC切断エラー: {e}")

    def write_single_receipt(self, data: Dict[str, Any], start_device: str = "D10") -> bool:
        """
        単品印字データをPLCに書き込み

        Args:
            data: 単品印字データ
            start_device: 開始デバイス（デフォルト: D10）

        Returns:
            書き込み成功時True、失敗時False
        """
        if not self.is_connected:
            print("エラー: PLCに接続されていません")
            return False

        try:
            # D0にトータル値0を書き込み（単品印字なのでトータルなし）
            values = [0]  # D0: total_weight = 0

            # データを10ワード分に配置（D10～D19）
            values.extend([
                data.get('year', 0),              # D10: 年
                data.get('month', 0),             # D11: 月
                data.get('day', 0),               # D12: 日
                data.get('hour', 0),              # D13: 時
                data.get('minute', 0),            # D14: 分
                data.get('production_number', 0), # D15: 生産番号
                data.get('case_number', 0),       # D16: ケース番号
                data.get('lines', 0),             # D17: 条数
                data.get('gross_weight', 0),      # D18: 総重
                data.get('net_weight', 0),        # D19: 正味
            ])

            # PLCに書き込み
            self.plc.batchwrite_wordunits("D0", values)
            print(f"単品印字データをPLCに書き込みました: {len(values)}ワード")
            return True

        except Exception as e:
            print(f"PLC書き込みエラー: {e}")
            return False

    def write_total_receipt(self, data: Dict[str, Any]) -> bool:
        """
        トータル印字データをPLCに書き込み

        Args:
            data: トータル印字データ

        Returns:
            書き込み成功時True、失敗時False
        """
        if not self.is_connected:
            print("エラー: PLCに接続されていません")
            return False

        try:
            # D0にトータル値を書き込み
            values = [data.get('total_weight', 0)]

            # アイテムデータを取得（最大3件まで）
            items = data.get('items', [])
            max_items = min(len(items), 3)

            for i in range(max_items):
                item = items[i]
                # 各アイテムを10ワード分に配置
                values.extend([
                    item.get('year', 0),              # D10+i*10: 年
                    item.get('month', 0),             # D11+i*10: 月
                    item.get('day', 0),               # D12+i*10: 日
                    item.get('hour', 0),              # D13+i*10: 時
                    item.get('minute', 0),            # D14+i*10: 分
                    item.get('production_number', 0), # D15+i*10: 生産番号
                    item.get('case_number', 0),       # D16+i*10: ケース番号
                    item.get('lines', 0),             # D17+i*10: 条数
                    item.get('gross_weight', 0),      # D18+i*10: 総重
                    item.get('net_weight', 0),        # D19+i*10: 正味
                ])

            # 残りの枠を0で埋める（合計50ワード）
            while len(values) < 50:
                values.append(0)

            # PLCに書き込み（D0～D49の50ワード）
            self.plc.batchwrite_wordunits("D0", values[:50])
            print(f"トータル印字データをPLCに書き込みました: アイテム数={max_items}")
            return True

        except Exception as e:
            print(f"PLC書き込みエラー: {e}")
            return False

    def test_connection(self) -> bool:
        """
        PLC接続をテスト

        Returns:
            接続成功時True、失敗時False
        """
        if not self.is_connected:
            return self.connect()
        return True

    def read_device(self, device: str, count: int = 1) -> Optional[List[int]]:
        """
        PLCデバイスから読み取り（テスト用）

        Args:
            device: デバイス名（例: "D0"）
            count: 読み取りワード数

        Returns:
            読み取った値のリスト、失敗時はNone
        """
        if not self.is_connected:
            print("エラー: PLCに接続されていません")
            return None

        try:
            values = self.plc.batchread_wordunits(device, count)
            return values
        except Exception as e:
            print(f"PLC読み取りエラー: {e}")
            return None


if __name__ == "__main__":
    # テストコード
    plc = PLCService(ip_address="192.168.1.1", port=5007)

    print("PLC接続テスト...")
    if plc.connect():
        print("✓ 接続成功")

        # テストデータ
        test_data = {
            'year': 2025,
            'month': 1,
            'day': 7,
            'hour': 14,
            'minute': 30,
            'production_number': 1234,
            'case_number': 567,
            'lines': 8,
            'gross_weight': 1500,
            'net_weight': 1400,
        }

        print("\n単品印字データ書き込みテスト...")
        if plc.write_single_receipt(test_data):
            print("✓ 書き込み成功")

            # 読み取りテスト
            print("\nデータ読み取りテスト...")
            values = plc.read_device("D0", 20)
            if values:
                print(f"読み取り値: {values}")

        plc.disconnect()
    else:
        print("✗ 接続失敗（PLCが接続されていない可能性があります）")
        print("※ PLC未接続でもアプリケーションは動作します")
