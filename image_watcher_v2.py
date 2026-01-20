"""
Image Watcher Module (ポーリング版)
指定されたフォルダを定期的にスキャンし、新しい画像を検出するモジュール
"""
import time
import threading
from pathlib import Path
from typing import Callable, Optional, Set


class ImageWatcher:
    """画像フォルダを監視するクラス（ポーリング方式）"""

    def __init__(self, watch_path: str, callback: Callable[[str], None],
                 file_extension: str = ".png", interval: float = 2.0):
        """
        Args:
            watch_path: 監視するフォルダのパス
            callback: 新しい画像が検出されたときに呼び出される関数
            file_extension: 監視する画像の拡張子
            interval: スキャン間隔（秒）
        """
        self.watch_path = Path(watch_path)
        self.callback = callback
        self.file_extension = file_extension.lower()
        self.interval = interval
        self.is_running = False
        self.processed_files: Set[str] = set()
        self.monitor_thread: Optional[threading.Thread] = None

        # 監視フォルダの存在確認
        if not self.watch_path.exists():
            raise FileNotFoundError(f"監視フォルダが見つかりません: {self.watch_path}")

        if not self.watch_path.is_dir():
            raise NotADirectoryError(f"指定されたパスはフォルダではありません: {self.watch_path}")

        # 既存ファイルを処理済みリストに追加
        self._initialize_processed_files()

    def _initialize_processed_files(self):
        """既存のファイルを処理済みリストに追加"""
        try:
            for file_path in self.watch_path.glob(f"*{self.file_extension}"):
                self.processed_files.add(str(file_path))
            print(f"初期化: {len(self.processed_files)}件の既存ファイルをスキップします")
        except Exception as e:
            print(f"初期化エラー: {e}")

    def _monitor_loop(self):
        """監視ループ（別スレッドで実行）"""
        print(f"監視ループ開始: {self.watch_path}")

        while self.is_running:
            try:
                # フォルダ内のファイルをスキャン
                current_files = list(self.watch_path.glob(f"*{self.file_extension}"))

                for file_path in current_files:
                    file_str = str(file_path)

                    # 未処理のファイルのみ処理
                    if file_str not in self.processed_files:
                        # ファイルが読み取り可能か確認
                        if self._is_file_ready(file_path):
                            self.processed_files.add(file_str)
                            print(f"新しいファイル検出: {file_path.name}")

                            # コールバック実行
                            try:
                                self.callback(file_str)
                            except Exception as e:
                                print(f"コールバック実行エラー: {e}")

                # 指定間隔で待機
                time.sleep(self.interval)

            except Exception as e:
                print(f"監視ループエラー: {e}")
                time.sleep(self.interval)

    def _is_file_ready(self, file_path: Path, max_attempts: int = 3) -> bool:
        """
        ファイルが読み取り可能か確認

        Args:
            file_path: 確認するファイルのパス
            max_attempts: 最大試行回数

        Returns:
            読み取り可能な場合True
        """
        for attempt in range(max_attempts):
            try:
                # ファイルを開いて少し読み取る
                with open(file_path, 'rb') as f:
                    f.read(1024)

                # ファイルサイズが0でないことを確認
                if file_path.stat().st_size > 0:
                    return True

            except (FileNotFoundError, PermissionError, OSError):
                # ファイルがまだ書き込み中の可能性
                if attempt < max_attempts - 1:
                    time.sleep(0.5)
                    continue
                return False

        return False

    def start(self):
        """監視を開始"""
        if self.is_running:
            print("警告: 監視は既に実行中です")
            return

        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        print(f"画像監視を開始しました: {self.watch_path}")

    def stop(self):
        """監視を停止"""
        if not self.is_running:
            return

        self.is_running = False

        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
            self.monitor_thread = None

        print("画像監視を停止しました")

    def process_existing_files(self):
        """既存のファイルを処理（初回スキャン用）"""
        if not self.watch_path.exists():
            return []

        # フォルダ内の既存の画像ファイルを取得
        image_files = sorted(
            self.watch_path.glob(f"*{self.file_extension}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )

        print(f"既存の画像ファイル: {len(image_files)}件")
        return image_files


if __name__ == "__main__":
    # テストコード
    def test_callback(file_path: str):
        print(f"[コールバック] 新しい画像: {file_path}")

    # 監視フォルダ
    watch_folder = r"C:\Users\Ryo Babasaki\Documents\CamBook"

    try:
        watcher = ImageWatcher(watch_folder, test_callback, interval=1.0)

        # 既存ファイルをチェック
        existing_files = watcher.process_existing_files()
        if existing_files:
            print(f"最新ファイル: {existing_files[0].name}")

        # 監視開始
        watcher.start()

        print("画像監視中... (Ctrl+Cで終了)")
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        print("\n監視を終了します")
        watcher.stop()
    except Exception as e:
        print(f"エラー: {e}")
