"""
Image Watcher Module
指定されたフォルダを監視し、新しい画像が追加されたら処理を実行するモジュール
"""
import time
import threading
from pathlib import Path
from typing import Callable, Optional
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler, FileSystemEvent


class ImageFileHandler(FileSystemEventHandler):
    """画像ファイルの変更を監視するハンドラー"""

    def __init__(self, callback: Callable[[str], None], file_extension: str = ".png", watch_path: Path = None):
        """
        Args:
            callback: 新しい画像が検出されたときに呼び出される関数
            file_extension: 監視する画像の拡張子
            watch_path: 監視するディレクトリのパス
        """
        super().__init__()
        self.callback = callback
        self.file_extension = file_extension.lower()
        self.processed_files = set()
        self.lock = threading.Lock()
        self.watch_path = watch_path

    def on_created(self, event: FileSystemEvent):
        """ファイル作成時のイベント処理"""
        if event.is_directory:
            return

        file_path = event.src_path

        # 指定された拡張子のファイルのみ処理
        if not file_path.lower().endswith(self.file_extension):
            return

        # 重複処理を防ぐ
        with self.lock:
            if file_path in self.processed_files:
                return
            self.processed_files.add(file_path)

        # ファイルの書き込みが完了するまで待つ
        max_wait = 10  # 最大10秒待機
        file_found = False
        for i in range(max_wait):
            time.sleep(1)
            # ファイルが存在し、アクセス可能か確認
            try:
                path_obj = Path(file_path)
                if path_obj.exists():
                    # ファイルを開いて閉じることで、書き込みが完了しているか確認
                    with open(file_path, 'rb') as f:
                        f.read(1)
                    # 追加の安全マージン
                    time.sleep(0.5)
                    file_found = True
                    break
                else:
                    # ファイルが存在しない場合、同じディレクトリ内のファイルをチェック
                    parent_dir = path_obj.parent
                    if parent_dir.exists():
                        # 同じベース名のファイルを探す（Cambookがリネームした可能性）
                        base_name = path_obj.stem.replace('_1', '')
                        for existing_file in parent_dir.glob(f"{base_name}*.png"):
                            print(f"デバッグ: 代替ファイル発見: {existing_file}")
                            file_path = str(existing_file)
                            with open(file_path, 'rb') as f:
                                f.read(1)
                            time.sleep(0.5)
                            file_found = True
                            break
                    if file_found:
                        break
            except (FileNotFoundError, PermissionError) as e:
                if i == max_wait - 1:
                    print(f"警告: ファイルにアクセスできません: {file_path}, エラー: {e}")
                    return
                continue

        if not file_found:
            print(f"警告: ファイルが見つかりませんでした: {file_path}")
            return

        # コールバック関数を呼び出す
        try:
            self.callback(file_path)
        except Exception as e:
            print(f"コールバック実行中にエラーが発生: {e}")

    def on_modified(self, event: FileSystemEvent):
        """ファイル変更時のイベント処理（必要に応じて使用）"""
        pass


class ImageWatcher:
    """画像フォルダを監視するクラス"""

    def __init__(self, watch_path: str, callback: Callable[[str], None], file_extension: str = ".png"):
        """
        Args:
            watch_path: 監視するフォルダのパス
            callback: 新しい画像が検出されたときに呼び出される関数
            file_extension: 監視する画像の拡張子
        """
        self.watch_path = Path(watch_path)
        self.callback = callback
        self.file_extension = file_extension
        self.observer: Optional[Observer] = None
        self.is_running = False

        # 監視フォルダの存在確認
        if not self.watch_path.exists():
            raise FileNotFoundError(f"監視フォルダが見つかりません: {self.watch_path}")

        if not self.watch_path.is_dir():
            raise NotADirectoryError(f"指定されたパスはフォルダではありません: {self.watch_path}")

    def start(self):
        """監視を開始"""
        if self.is_running:
            print("警告: 監視は既に実行中です")
            return

        # イベントハンドラーとオブザーバーを作成
        event_handler = ImageFileHandler(self.callback, self.file_extension)
        self.observer = Observer()
        self.observer.schedule(event_handler, str(self.watch_path), recursive=False)

        # 監視を開始
        self.observer.start()
        self.is_running = True
        print(f"画像監視を開始しました: {self.watch_path}")

    def stop(self):
        """監視を停止"""
        if not self.is_running:
            return

        if self.observer:
            self.observer.stop()
            self.observer.join()
            self.observer = None

        self.is_running = False
        print("画像監視を停止しました")

    def process_existing_files(self):
        """既存のファイルを処理（初回スキャン用）"""
        if not self.watch_path.exists():
            return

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
        print(f"新しい画像が検出されました: {file_path}")

    # 監視フォルダ
    watch_folder = r"C:\Users\Ryo Babasaki\Documents\CamBook"

    try:
        watcher = ImageWatcher(watch_folder, test_callback)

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
