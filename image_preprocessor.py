"""
Image Preprocessor Module
画像の前処理を行うモジュール
"""
from PIL import Image, ImageEnhance
from pathlib import Path
import cv2
import numpy as np


class ImagePreprocessor:
    """画像前処理クラス"""

    @staticmethod
    def reduce_contrast(image_path: str, output_path: str = None, contrast_factor: float = 0.0, blur_kernel: int = 0) -> str:
        """
        画像のコントラストを調整し、オプションでぼかしを適用

        Args:
            image_path: 入力画像のパス
            output_path: 出力画像のパス（指定しない場合は元のファイル名に"_lowcontrast"を付ける）
            contrast_factor: コントラスト係数（0.0で最小、1.0でオリジナル、2.0で2倍）
            blur_kernel: ぼかしのカーネルサイズ（0でぼかしなし、3,5,7など奇数値を指定）

        Returns:
            処理後の画像パス
        """
        import time

        # ファイルが完全に書き込まれるまで待機
        max_retries = 5
        img_cv = None
        for attempt in range(max_retries):
            try:
                # OpenCV経由で画像を読み込む（より堅牢）
                img_cv = cv2.imread(image_path, cv2.IMREAD_UNCHANGED)
                if img_cv is None:
                    raise Exception("OpenCVで画像を読み込めませんでした")

                # 正常に開けたらループを抜ける
                break
            except Exception as e:
                if attempt < max_retries - 1:
                    # まだリトライできる場合は少し待つ
                    time.sleep(0.5)
                else:
                    # 最後のリトライでも失敗した場合は例外を再発生
                    raise

        # ぼかし処理を適用（OpenCVで実行）
        if blur_kernel > 0:
            # カーネルサイズは奇数である必要がある
            if blur_kernel % 2 == 0:
                blur_kernel += 1
            img_cv = cv2.GaussianBlur(img_cv, (blur_kernel, blur_kernel), 0)

        # PIL Imageに変換
        # グレースケールの場合はRGBに変換
        if len(img_cv.shape) == 2:
            img_cv = cv2.cvtColor(img_cv, cv2.COLOR_GRAY2RGB)
        # BGRの場合はRGBに変換
        elif len(img_cv.shape) == 3 and img_cv.shape[2] == 3:
            img_cv = cv2.cvtColor(img_cv, cv2.COLOR_BGR2RGB)
        # BGRAの場合はRGBAに変換
        elif len(img_cv.shape) == 3 and img_cv.shape[2] == 4:
            img_cv = cv2.cvtColor(img_cv, cv2.COLOR_BGRA2RGBA)

        img = Image.fromarray(img_cv)

        # コントラストを調整
        enhancer = ImageEnhance.Contrast(img)
        img_processed = enhancer.enhance(contrast_factor)

        # 出力パスを決定
        if output_path is None:
            input_path = Path(image_path)
            output_path = input_path.parent / f"{input_path.stem}_lowcontrast{input_path.suffix}"

        # 保存
        img_processed.save(str(output_path))

        return str(output_path)

    @staticmethod
    def preprocess_for_ocr(image_path: str, output_path: str = None) -> str:
        """
        OCR用の前処理を実行（コントラスト強調+ぼかし）

        Args:
            image_path: 入力画像のパス
            output_path: 出力画像のパス

        Returns:
            処理後の画像パス
        """
        # コントラスト係数: 1.5-2.0で黒色が強調される
        # 0.0だと真っ白、1.0だと元のまま、1.0より大きいとコントラスト強調
        # ぼかしカーネル: 7で強めのぼかし（ドット感を大幅に軽減）
        return ImagePreprocessor.reduce_contrast(
            image_path,
            output_path,
            contrast_factor=1.8,
            blur_kernel=7
        )


if __name__ == "__main__":
    # テストコード
    import sys

    if len(sys.argv) < 2:
        print("使用法: python image_preprocessor.py <画像ファイルパス>")
        sys.exit(1)

    input_file = sys.argv[1]

    if not Path(input_file).exists():
        print(f"エラー: ファイルが見つかりません: {input_file}")
        sys.exit(1)

    print(f"画像を処理中: {input_file}")
    output_file = ImagePreprocessor.preprocess_for_ocr(input_file)
    print(f"処理完了: {output_file}")
