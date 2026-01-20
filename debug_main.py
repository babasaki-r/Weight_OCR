"""
デバッグ用メインスクリプト
標準出力をコンソールに表示します
"""
import sys
import io
from main import main

if __name__ == "__main__":
    # 標準出力をフラッシュ
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', line_buffering=True)

    print("デバッグモードで起動しています...")
    print("エラーメッセージはこのコンソールに表示されます")
    print("-" * 60)

    main()
