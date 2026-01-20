"""
VLM接続テストスクリプト
LM Studioとの接続を確認し、画像解析をテストします
"""
import sys
import requests
from pathlib import Path
from vlm_service import VLMService

def test_lm_studio_connection():
    """LM Studioへの接続テスト"""
    print("=" * 60)
    print("LM Studio 接続テスト")
    print("=" * 60)

    base_url = "http://localhost:1234/v1"

    # モデル一覧を取得
    print(f"\n1. モデル一覧を取得中... ({base_url}/models)")
    try:
        response = requests.get(f"{base_url}/models", timeout=5)
        print(f"   ステータスコード: {response.status_code}")

        if response.status_code == 200:
            models = response.json()
            print(f"   ✓ 接続成功")
            print(f"\n   利用可能なモデル:")
            if 'data' in models:
                for model in models['data']:
                    print(f"     - {model.get('id', 'unknown')}")
            else:
                print(f"     レスポンス: {models}")
        else:
            print(f"   ✗ エラー: {response.text}")
            return False
    except Exception as e:
        print(f"   ✗ 接続失敗: {e}")
        return False

    return True

def test_image_analysis():
    """画像解析テスト"""
    print("\n" + "=" * 60)
    print("画像解析テスト")
    print("=" * 60)

    # テスト画像を探す
    watch_folder = Path(r"C:\Users\Ryo Babasaki\Documents\CamBook")

    if not watch_folder.exists():
        print(f"✗ フォルダが見つかりません: {watch_folder}")
        return False

    # PNG画像を探す
    image_files = list(watch_folder.glob("*.png"))
    if not image_files:
        print(f"✗ PNG画像が見つかりません: {watch_folder}")
        return False

    # 最新の画像を使用
    test_image = max(image_files, key=lambda p: p.stat().st_mtime)
    print(f"\nテスト画像: {test_image.name}")
    print(f"ファイルサイズ: {test_image.stat().st_size / 1024:.1f} KB")

    # VLMサービスで解析
    print("\nVLMで画像を解析中...")
    vlm_service = VLMService()

    try:
        response = vlm_service.analyze_receipt(str(test_image), timeout=120)

        if response:
            print("\n✓ 解析成功")
            print("\nVLMからの応答:")
            print("-" * 60)
            print(response)
            print("-" * 60)
            return True
        else:
            print("\n✗ VLMからの応答がありません")
            return False

    except Exception as e:
        print(f"\n✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    """メイン処理"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 15 + "VLM 接続診断ツール" + " " * 23 + "║")
    print("╚" + "=" * 58 + "╝")

    # LM Studio接続テスト
    if not test_lm_studio_connection():
        print("\n【重要】LM Studioの確認事項:")
        print("  1. LM Studioが起動しているか")
        print("  2. ビジョンモデル（Qwen3-VLなど）がロードされているか")
        print("  3. ローカルサーバーが起動しているか")
        print("  4. ポート番号が1234か（デフォルト）")
        sys.exit(1)

    # 画像解析テスト
    print("\n続行するには Enter キーを押してください...")
    input()

    if not test_image_analysis():
        print("\n【画像解析失敗時の確認事項】")
        print("  1. LM Studioでビジョンモデルがロードされているか")
        print("  2. モデルがマルチモーダル（画像対応）か")
        print("  3. APIエンドポイントが正しいか")
        sys.exit(1)

    print("\n" + "=" * 60)
    print("すべてのテストが成功しました！")
    print("=" * 60)

if __name__ == "__main__":
    main()
