"""
Logger Module
アプリケーションのログを管理するモジュール
"""
import logging
from pathlib import Path
from datetime import datetime
from logging.handlers import TimedRotatingFileHandler


class AppLogger:
    """アプリケーションログ管理クラス"""

    def __init__(self, log_dir: str = "logs", log_level: int = logging.INFO):
        """
        Args:
            log_dir: ログファイルを保存するディレクトリ
            log_level: ログレベル (DEBUG, INFO, WARNING, ERROR)
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)

        # ロガーを作成
        self.logger = logging.getLogger("ReceiptReaderApp")
        self.logger.setLevel(log_level)

        # 既存のハンドラーをクリア
        self.logger.handlers.clear()

        # ログファイル名（日付ごと）
        log_file = self.log_dir / f"app_{datetime.now().strftime('%Y%m%d')}.log"

        # ファイルハンドラー（日付ごとに自動切り替え）
        file_handler = TimedRotatingFileHandler(
            log_file,
            when='midnight',  # 深夜0時に切り替え
            interval=1,
            backupCount=30,  # 30日分のログを保持
            encoding='utf-8'
        )
        file_handler.suffix = "%Y%m%d"

        # フォーマット設定
        formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        file_handler.setFormatter(formatter)

        # ハンドラーを追加
        self.logger.addHandler(file_handler)

        # 初回起動ログ
        self.logger.info("=" * 60)
        self.logger.info("アプリケーション起動")
        self.logger.info("=" * 60)

    def debug(self, message: str):
        """DEBUGレベルのログ"""
        self.logger.debug(message)

    def info(self, message: str):
        """INFOレベルのログ"""
        self.logger.info(message)

    def warning(self, message: str):
        """WARNINGレベルのログ"""
        self.logger.warning(message)

    def error(self, message: str):
        """ERRORレベルのログ"""
        self.logger.error(message)

    def critical(self, message: str):
        """CRITICALレベルのログ"""
        self.logger.critical(message)

    def log_image_processing(self, image_path: str, success: bool, error_msg: str = ""):
        """画像処理のログ"""
        if success:
            self.info(f"画像処理成功: {Path(image_path).name}")
        else:
            self.error(f"画像処理失敗: {Path(image_path).name} - {error_msg}")

    def log_vlm_response(self, image_path: str, response_length: int, receipt_type: str = ""):
        """VLM応答のログ"""
        self.info(f"VLM応答受信: {Path(image_path).name} (応答長: {response_length}文字, 種別: {receipt_type})")

    def log_plc_communication(self, success: bool, action: str, error_msg: str = ""):
        """PLC通信のログ"""
        if success:
            self.info(f"PLC通信成功: {action}")
        else:
            self.error(f"PLC通信失敗: {action} - {error_msg}")

    def shutdown(self):
        """ロガーをシャットダウン"""
        self.logger.info("=" * 60)
        self.logger.info("アプリケーション終了")
        self.logger.info("=" * 60)

        # 全てのハンドラーをクローズ
        for handler in self.logger.handlers:
            handler.close()
            self.logger.removeHandler(handler)


if __name__ == "__main__":
    # テストコード
    logger = AppLogger()

    logger.info("テストメッセージ: INFO")
    logger.warning("テストメッセージ: WARNING")
    logger.error("テストメッセージ: ERROR")

    logger.log_image_processing("test_image.png", True)
    logger.log_image_processing("test_image2.png", False, "ファイルが見つかりません")

    logger.log_vlm_response("test_image.png", 256, "single")

    logger.log_plc_communication(True, "データ送信")
    logger.log_plc_communication(False, "接続", "タイムアウト")

    logger.shutdown()

    print(f"ログファイルが作成されました: logs/app_{datetime.now().strftime('%Y%m%d')}.log")
