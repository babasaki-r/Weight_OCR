"""
Receipt Reader Application
質量計レシート読み取りアプリケーション - メインGUI
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog, simpledialog
from pathlib import Path
import threading
import json
from datetime import datetime
from PIL import Image, ImageTk

from vlm_service import VLMService
from image_watcher_v2 import ImageWatcher
from data_parser import DataParser
from plc_service import PLCService
from history_manager import HistoryManager
from logger import AppLogger
from image_preprocessor import ImagePreprocessor


class ReceiptReaderApp:
    """レシート読み取りアプリケーションのメインクラス"""

    def __init__(self, root):
        self.root = root
        self.root.title("質量計レシート読み取りシステム")
        self.root.geometry("1600x900")

        # ロガー初期化
        self.file_logger = AppLogger()

        # サービス初期化
        self.config = self.load_config()
        # VLMサービスは後で初期化（ロガーが必要なため）
        self.vlm_service = None
        self.plc_service = PLCService(
            self.config.get('plc_ip', '192.168.1.1'),
            self.config.get('plc_port', 5007)
        )
        self.image_watcher = None
        self.watch_folder = self.config.get('watch_folder', r'C:\Users\Ryo Babasaki\Documents\CamBook')
        self.history_manager = HistoryManager()

        # 状態管理
        self.is_monitoring = False
        self.plc_connected = False
        self.latest_receipt_data = None
        self.current_processed_image_path = None  # 現在表示中の処理済み画像パス

        # GUI構築
        self.setup_gui()

        # VLMサービスを初期化（ログ関数が利用可能になったため）
        self.vlm_service = VLMService(
            self.config.get('lm_studio_url', 'http://localhost:1234/v1'),
            logger=self.log
        )

        # 起動時の接続チェック
        self.root.after(500, self.check_initial_connections)

    def load_config(self):
        """設定ファイルを読み込み"""
        config_path = Path(__file__).parent / "config.json"
        if config_path.exists():
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def save_config(self):
        """設定ファイルを保存"""
        config_path = Path(__file__).parent / "config.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)

    def setup_gui(self):
        """GUIをセットアップ"""
        # メニューバー
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)

        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="ファイル", menu=file_menu)
        file_menu.add_command(label="設定", command=self.show_settings)
        file_menu.add_separator()
        file_menu.add_command(label="終了", command=self.on_closing)

        # メインフレーム
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)

        # 左パネル（コントロール）
        left_frame = ttk.LabelFrame(main_frame, text="コントロール", padding="10")
        left_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))

        # 接続状態表示
        status_frame = ttk.LabelFrame(left_frame, text="接続状態", padding="5")
        status_frame.pack(fill=tk.X, pady=(0, 10))

        self.lm_status_label = ttk.Label(status_frame, text="LM Studio: 未接続", foreground="red")
        self.lm_status_label.pack(anchor=tk.W)

        self.plc_status_label = ttk.Label(status_frame, text="PLC: 未接続", foreground="orange")
        self.plc_status_label.pack(anchor=tk.W)

        self.monitor_status_label = ttk.Label(status_frame, text="画像監視: 停止中", foreground="gray")
        self.monitor_status_label.pack(anchor=tk.W)

        # 監視フォルダ
        folder_frame = ttk.LabelFrame(left_frame, text="監視フォルダ", padding="5")
        folder_frame.pack(fill=tk.X, pady=(0, 10))

        self.folder_path_var = tk.StringVar(value=self.watch_folder)
        folder_entry = ttk.Entry(folder_frame, textvariable=self.folder_path_var, width=30)
        folder_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)

        folder_btn = ttk.Button(folder_frame, text="参照", command=self.browse_folder, width=8)
        folder_btn.pack(side=tk.LEFT, padx=(5, 0))

        # 監視制御
        control_frame = ttk.LabelFrame(left_frame, text="監視制御", padding="5")
        control_frame.pack(fill=tk.X, pady=(0, 10))

        self.start_btn = ttk.Button(control_frame, text="監視開始", command=self.start_monitoring)
        self.start_btn.pack(fill=tk.X, pady=2)

        self.stop_btn = ttk.Button(control_frame, text="監視停止", command=self.stop_monitoring, state=tk.DISABLED)
        self.stop_btn.pack(fill=tk.X, pady=2)

        # 手動読み取り
        manual_frame = ttk.LabelFrame(left_frame, text="手動操作", padding="5")
        manual_frame.pack(fill=tk.X, pady=(0, 10))

        ttk.Button(manual_frame, text="画像を選択して読み取り", command=self.manual_read).pack(fill=tk.X, pady=2)
        ttk.Button(manual_frame, text="最新データをPLCに送信", command=self.send_to_plc).pack(fill=tk.X, pady=2)

        # PLC接続
        plc_frame = ttk.LabelFrame(left_frame, text="PLC接続", padding="5")
        plc_frame.pack(fill=tk.X, pady=(0, 10))

        self.plc_connect_btn = ttk.Button(plc_frame, text="PLC接続", command=self.connect_plc)
        self.plc_connect_btn.pack(fill=tk.X, pady=2)

        self.plc_disconnect_btn = ttk.Button(plc_frame, text="PLC切断", command=self.disconnect_plc, state=tk.DISABLED)
        self.plc_disconnect_btn.pack(fill=tk.X, pady=2)

        # 右パネル（タブ付き表示）
        right_frame = ttk.Frame(main_frame)
        right_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S))
        main_frame.columnconfigure(1, weight=1)
        main_frame.rowconfigure(0, weight=1)

        # ノートブック（タブ）作成
        self.notebook = ttk.Notebook(right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # タブ1: データ
        log_tab = ttk.Frame(self.notebook)
        self.notebook.add(log_tab, text="データ")

        # 横方向に分割
        left_pane = ttk.Frame(log_tab)
        left_pane.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))

        # ログ表示（左側）
        log_frame = ttk.LabelFrame(left_pane, text="ログ", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))

        self.log_text = scrolledtext.ScrolledText(log_frame, height=12, width=55)
        self.log_text.pack(fill=tk.BOTH, expand=True)

        # データ表示（左側）
        data_frame = ttk.LabelFrame(left_pane, text="最新レシートデータ", padding="5")
        data_frame.pack(fill=tk.BOTH, expand=True)

        self.data_text = scrolledtext.ScrolledText(data_frame, height=8, width=55)
        self.data_text.pack(fill=tk.BOTH, expand=True)

        # 画像表示エリア（右側）
        image_frame = ttk.LabelFrame(log_tab, text="処理済み画像", padding="5")
        image_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(5, 0))

        # 画像表示用のLabel
        self.image_label = ttk.Label(image_frame, text="画像が表示されていません", anchor=tk.CENTER)
        self.image_label.pack(fill=tk.BOTH, expand=True)

        # タブ2: 履歴
        self.setup_history_tab()

    def setup_history_tab(self):
        """履歴タブをセットアップ"""
        history_tab = ttk.Frame(self.notebook)
        self.notebook.add(history_tab, text="履歴")

        # 上部: 検索・フィルタ
        filter_frame = ttk.LabelFrame(history_tab, text="検索・フィルタ", padding="5")
        filter_frame.pack(fill=tk.X, pady=(0, 5))

        # 検索キーワード
        ttk.Label(filter_frame, text="キーワード:").grid(row=0, column=0, padx=5, pady=2, sticky=tk.W)
        self.search_keyword_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.search_keyword_var, width=20).grid(row=0, column=1, padx=5, pady=2)

        # 日付範囲
        ttk.Label(filter_frame, text="開始日:").grid(row=0, column=2, padx=5, pady=2, sticky=tk.W)
        self.start_date_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.start_date_var, width=12).grid(row=0, column=3, padx=5, pady=2)

        ttk.Label(filter_frame, text="終了日:").grid(row=0, column=4, padx=5, pady=2, sticky=tk.W)
        self.end_date_var = tk.StringVar()
        ttk.Entry(filter_frame, textvariable=self.end_date_var, width=12).grid(row=0, column=5, padx=5, pady=2)

        # ボタン
        ttk.Button(filter_frame, text="検索", command=self.search_history).grid(row=0, column=6, padx=5, pady=2)
        ttk.Button(filter_frame, text="リセット", command=self.reset_history_filter).grid(row=0, column=7, padx=5, pady=2)

        # 中央: テーブル
        table_frame = ttk.Frame(history_tab)
        table_frame.pack(fill=tk.BOTH, expand=True, pady=5)

        # スクロールバー
        scrollbar_y = ttk.Scrollbar(table_frame, orient=tk.VERTICAL)
        scrollbar_x = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL)

        # ツリービュー（テーブル）
        columns = ('ID', '登録日時', '種別', '日時', '生産番号', 'ケース', '条数', '総重', '風袋', '正味', 'トータル')
        self.history_tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show='headings',
            yscrollcommand=scrollbar_y.set,
            xscrollcommand=scrollbar_x.set,
            height=20,
            selectmode='extended'  # 複数選択を有効化
        )

        # 列の設定
        self.history_tree.heading('ID', text='ID')
        self.history_tree.heading('登録日時', text='登録日時')
        self.history_tree.heading('種別', text='種別')
        self.history_tree.heading('日時', text='日時')
        self.history_tree.heading('生産番号', text='生産番号')
        self.history_tree.heading('ケース', text='ケース')
        self.history_tree.heading('条数', text='条数')
        self.history_tree.heading('総重', text='総重(kg)')
        self.history_tree.heading('風袋', text='風袋(kg)')
        self.history_tree.heading('正味', text='正味(kg)')
        self.history_tree.heading('トータル', text='トータル(kg)')

        self.history_tree.column('ID', width=50, anchor=tk.CENTER)
        self.history_tree.column('登録日時', width=130, anchor=tk.CENTER)
        self.history_tree.column('種別', width=60, anchor=tk.CENTER)
        self.history_tree.column('日時', width=130, anchor=tk.CENTER)
        self.history_tree.column('生産番号', width=80, anchor=tk.CENTER)
        self.history_tree.column('ケース', width=60, anchor=tk.CENTER)
        self.history_tree.column('条数', width=50, anchor=tk.CENTER)
        self.history_tree.column('総重', width=70, anchor=tk.E)
        self.history_tree.column('風袋', width=70, anchor=tk.E)
        self.history_tree.column('正味', width=70, anchor=tk.E)
        self.history_tree.column('トータル', width=80, anchor=tk.E)

        scrollbar_y.config(command=self.history_tree.yview)
        scrollbar_x.config(command=self.history_tree.xview)

        self.history_tree.grid(row=0, column=0, sticky=(tk.N, tk.S, tk.E, tk.W))
        scrollbar_y.grid(row=0, column=1, sticky=(tk.N, tk.S))
        scrollbar_x.grid(row=1, column=0, sticky=(tk.E, tk.W))

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        # 下部: 統計情報とボタン
        bottom_frame = ttk.Frame(history_tab)
        bottom_frame.pack(fill=tk.X, pady=5)

        # 統計情報
        stats_frame = ttk.LabelFrame(bottom_frame, text="統計情報", padding="5")
        stats_frame.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))

        self.stats_label = ttk.Label(stats_frame, text="総件数: 0件 | 総重量: 0kg | 平均: 0kg")
        self.stats_label.pack()

        # 選択合計情報
        self.selection_label = ttk.Label(stats_frame, text="選択: 0件 | 正味合計: 0kg", foreground="blue")
        self.selection_label.pack(pady=(5, 0))

        # ボタン
        button_frame = ttk.Frame(bottom_frame)
        button_frame.pack(side=tk.RIGHT)

        ttk.Button(button_frame, text="選択合計", command=self.calculate_selection_total).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="削除", command=self.delete_selected_records).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="CSVエクスポート", command=self.export_history_csv).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="更新", command=self.refresh_history).pack(side=tk.LEFT, padx=2)
        ttk.Button(button_frame, text="全削除", command=self.clear_history).pack(side=tk.LEFT, padx=2)

        # イベントバインド
        self.history_tree.bind('<Double-1>', self.on_history_double_click)
        self.history_tree.bind('<<TreeviewSelect>>', self.on_selection_changed)

        # 初回読み込み
        self.refresh_history()

    def on_history_double_click(self, event):
        """履歴テーブルのダブルクリックイベント"""
        selection = self.history_tree.selection()
        if not selection:
            return

        # 選択されたアイテムのIDを取得
        item = self.history_tree.item(selection[0])
        record_id = int(item['values'][0])

        # 編集ダイアログを表示（画像表示機能付き）
        self.show_edit_dialog(record_id)

    def on_selection_changed(self, event):
        """履歴テーブルの選択変更イベント"""
        selection = self.history_tree.selection()
        if not selection:
            self.selection_label.config(text="選択: 0件 | 正味合計: 0kg")
            return

        # 選択されたアイテムの正味重量を合計
        total_net_weight = 0
        for item_id in selection:
            item = self.history_tree.item(item_id)
            # values[9]が正味重量の列
            net_weight = item['values'][9]
            total_net_weight += int(net_weight)

        # 表示を更新
        self.selection_label.config(
            text=f"選択: {len(selection)}件 | 正味合計: {total_net_weight}kg"
        )

    def calculate_selection_total(self):
        """選択された行の正味重量合計を計算して表示"""
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showinfo("選択合計", "レコードが選択されていません")
            return

        # 選択されたアイテムの詳細情報を収集
        selected_records = []
        total_net_weight = 0

        for item_id in selection:
            item = self.history_tree.item(item_id)
            values = item['values']
            record_id = values[0]
            date_time = values[3]
            production_number = values[4]
            case_number = values[5]
            lines = int(values[6])
            net_weight = int(values[9])

            selected_records.append({
                'id': record_id,
                'date_time': date_time,
                'production_number': production_number,
                'case_number': case_number,
                'lines': lines,
                'net_weight': net_weight
            })
            total_net_weight += net_weight

        # ダイアログを作成
        dialog = tk.Toplevel(self.root)
        dialog.title("選択合計")
        dialog.geometry("700x500")
        dialog.transient(self.root)

        # メインフレーム
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 合計表示
        summary_frame = ttk.LabelFrame(main_frame, text="合計", padding="10")
        summary_frame.pack(fill=tk.X, pady=(0, 10))

        summary_text = f"選択件数: {len(selection)}件\n正味重量合計: {total_net_weight}kg"
        ttk.Label(summary_frame, text=summary_text, font=('', 12, 'bold')).pack()

        # 詳細リスト
        detail_frame = ttk.LabelFrame(main_frame, text="選択詳細", padding="10")
        detail_frame.pack(fill=tk.BOTH, expand=True)

        # スクロール可能なテキストエリア（等幅フォント指定）
        detail_text = scrolledtext.ScrolledText(detail_frame, height=15, width=90, font=('MS Gothic', 10))
        detail_text.pack(fill=tk.BOTH, expand=True)

        # ヘッダー（スペースで調整）
        detail_text.insert(tk.END, "  ID  日時                       生産番号      ケース     条数      正味(kg)\n")
        detail_text.insert(tk.END, "-" * 80 + "\n")

        # データ
        for record in selected_records:
            # 各フィールドを固定幅で整形
            id_str = f"{record['id']:>4}"
            date_str = f"{record['date_time']:<20}"
            prod_str = f"{record['production_number']:>10}"
            case_str = f"{record['case_number']:>10}"
            lines_str = f"{record['lines']:>8}"
            weight_str = f"{record['net_weight']:>8}"

            line = f"{id_str}  {date_str}  {prod_str}  {case_str}  {lines_str}  {weight_str}\n"
            detail_text.insert(tk.END, line)

        detail_text.insert(tk.END, "-" * 80 + "\n")
        # 合計行
        total_line = f"{'合計:':>60}  {total_net_weight:>6}kg\n"
        detail_text.insert(tk.END, total_line)

        detail_text.config(state=tk.DISABLED)

        # 閉じるボタン
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=(10, 0))

        ttk.Button(button_frame, text="閉じる", command=dialog.destroy, width=15).pack(side=tk.RIGHT)

        # ログに記録
        self.log(f"選択合計: {len(selection)}件, 正味重量合計: {total_net_weight}kg")

    def delete_selected_records(self):
        """選択されたレコードを削除"""
        selection = self.history_tree.selection()
        if not selection:
            messagebox.showwarning("警告", "削除するレコードを選択してください")
            return

        # 確認ダイアログ
        count = len(selection)
        result = messagebox.askyesno(
            "削除確認",
            f"選択された{count}件のレコードを削除しますか？\nこの操作は取り消せません。"
        )

        if not result:
            return

        # 選択されたレコードのIDを取得
        record_ids = []
        for item_id in selection:
            item = self.history_tree.item(item_id)
            record_id = int(item['values'][0])
            record_ids.append(record_id)

        # レコードを削除
        deleted_count = 0
        for record_id in record_ids:
            if self.history_manager.delete_record(record_id):
                deleted_count += 1

        # 履歴を更新
        self.refresh_history()

        # 結果を通知
        self.log(f"レコードを削除しました: {deleted_count}件")
        messagebox.showinfo("削除完了", f"{deleted_count}件のレコードを削除しました")

    def show_edit_dialog(self, record_id: int):
        """レコード編集ダイアログを表示（画像表示機能付き）"""
        # レコードを取得
        record = self.history_manager.get_record_by_id(record_id)
        if not record:
            messagebox.showerror("エラー", "レコードが見つかりません")
            return

        # ダイアログウィンドウを作成
        dialog = tk.Toplevel(self.root)
        dialog.title(f"レコード編集 (ID: {record_id})")
        dialog.geometry("900x550")
        dialog.transient(self.root)
        dialog.grab_set()

        # メインフレーム（横方向に分割）
        main_frame = ttk.Frame(dialog, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # 左側：編集フォーム
        form_frame = ttk.Frame(main_frame)
        form_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        # 右側：画像表示
        image_display_frame = ttk.LabelFrame(main_frame, text="処理済み画像", padding="5")
        image_display_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=False)

        # 画像を表示
        processed_image_path = record.get('processed_image_path', '')
        dialog_image_label = ttk.Label(image_display_frame, text="画像なし", anchor=tk.CENTER)
        dialog_image_label.pack(fill=tk.BOTH, expand=True)

        if processed_image_path and Path(processed_image_path).exists():
            try:
                img = Image.open(processed_image_path)
                img.thumbnail((400, 500), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(img)
                dialog_image_label.config(image=photo, text='')
                dialog_image_label.image = photo
            except Exception as e:
                dialog_image_label.config(text=f"画像読み込みエラー\n{e}")
        else:
            dialog_image_label.config(text="処理済み画像が\n記録されていません")

        # 編集フィールド
        fields = {}
        row = 0

        # 日時
        ttk.Label(form_frame, text="日時", font=('', 10, 'bold')).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        row += 1

        ttk.Label(form_frame, text="年:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['year'] = tk.StringVar(value=str(record['year']))
        ttk.Entry(form_frame, textvariable=fields['year'], width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="月:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['month'] = tk.StringVar(value=str(record['month']))
        ttk.Entry(form_frame, textvariable=fields['month'], width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="日:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['day'] = tk.StringVar(value=str(record['day']))
        ttk.Entry(form_frame, textvariable=fields['day'], width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="時:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['hour'] = tk.StringVar(value=str(record['hour']))
        ttk.Entry(form_frame, textvariable=fields['hour'], width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="分:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['minute'] = tk.StringVar(value=str(record['minute']))
        ttk.Entry(form_frame, textvariable=fields['minute'], width=10).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        # 区切り
        ttk.Separator(form_frame, orient='horizontal').grid(row=row, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=10)
        row += 1

        # データ
        ttk.Label(form_frame, text="データ", font=('', 10, 'bold')).grid(row=row, column=0, columnspan=2, sticky=tk.W, pady=(0, 5))
        row += 1

        ttk.Label(form_frame, text="生産番号:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['production_number'] = tk.StringVar(value=str(record['production_number']))
        ttk.Entry(form_frame, textvariable=fields['production_number'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="ケース番号:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['case_number'] = tk.StringVar(value=str(record['case_number']))
        ttk.Entry(form_frame, textvariable=fields['case_number'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="条数:").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['lines'] = tk.StringVar(value=str(record['lines']))
        ttk.Entry(form_frame, textvariable=fields['lines'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="総重 (kg):").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['gross_weight'] = tk.StringVar(value=str(record['gross_weight']))
        ttk.Entry(form_frame, textvariable=fields['gross_weight'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="風袋 (kg):").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['tare_weight'] = tk.StringVar(value=str(record.get('tare_weight', 0)))
        ttk.Entry(form_frame, textvariable=fields['tare_weight'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        ttk.Label(form_frame, text="正味 (kg):").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
        fields['net_weight'] = tk.StringVar(value=str(record['net_weight']))
        ttk.Entry(form_frame, textvariable=fields['net_weight'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
        row += 1

        if record['total_weight'] > 0:
            ttk.Label(form_frame, text="トータル (kg):").grid(row=row, column=0, sticky=tk.W, padx=5, pady=2)
            fields['total_weight'] = tk.StringVar(value=str(record['total_weight']))
            ttk.Entry(form_frame, textvariable=fields['total_weight'], width=15).grid(row=row, column=1, sticky=tk.W, padx=5, pady=2)
            row += 1

        # 保存・キャンセルボタン
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=row, column=0, columnspan=2, pady=20)

        def save_changes():
            try:
                # 入力値を取得
                updated_data = {
                    'year': int(fields['year'].get()),
                    'month': int(fields['month'].get()),
                    'day': int(fields['day'].get()),
                    'hour': int(fields['hour'].get()),
                    'minute': int(fields['minute'].get()),
                    'production_number': int(fields['production_number'].get()),
                    'case_number': int(fields['case_number'].get()),
                    'lines': int(fields['lines'].get()),
                    'gross_weight': int(fields['gross_weight'].get()),
                    'tare_weight': int(fields['tare_weight'].get()),
                    'net_weight': int(fields['net_weight'].get()),
                }

                if 'total_weight' in fields:
                    updated_data['total_weight'] = int(fields['total_weight'].get())

                # バリデーション
                if updated_data['month'] < 1 or updated_data['month'] > 12:
                    messagebox.showerror("入力エラー", "月は1～12の範囲で入力してください")
                    return

                if updated_data['day'] < 1 or updated_data['day'] > 31:
                    messagebox.showerror("入力エラー", "日は1～31の範囲で入力してください")
                    return

                if updated_data['hour'] < 0 or updated_data['hour'] > 23:
                    messagebox.showerror("入力エラー", "時は0～23の範囲で入力してください")
                    return

                if updated_data['minute'] < 0 or updated_data['minute'] > 59:
                    messagebox.showerror("入力エラー", "分は0～59の範囲で入力してください")
                    return

                # 更新
                if self.history_manager.update_record(record_id, updated_data):
                    self.log(f"レコードID {record_id} を更新しました")
                    self.refresh_history()
                    dialog.destroy()
                    messagebox.showinfo("成功", "レコードを更新しました")
                else:
                    messagebox.showerror("エラー", "レコードの更新に失敗しました")

            except ValueError:
                messagebox.showerror("入力エラー", "すべての項目に数値を入力してください")

        ttk.Button(button_frame, text="保存", command=save_changes, width=15).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="キャンセル", command=dialog.destroy, width=15).pack(side=tk.LEFT, padx=5)

    def browse_folder(self):
        """フォルダ選択ダイアログを表示"""
        folder = filedialog.askdirectory(initialdir=self.watch_folder)
        if folder:
            self.watch_folder = folder
            self.folder_path_var.set(folder)
            self.config['watch_folder'] = folder
            self.save_config()
            self.log("監視フォルダを変更しました: " + folder)

    def check_initial_connections(self):
        """起動時の接続チェック"""
        # LM Studio接続チェック
        threading.Thread(target=self._check_lm_connection, daemon=True).start()

    def _check_lm_connection(self):
        """LM Studio接続チェック（バックグラウンド）"""
        if self.vlm_service.test_connection():
            self.root.after(0, lambda: self.update_lm_status(True))
        else:
            self.root.after(0, lambda: self.update_lm_status(False))

    def update_lm_status(self, connected):
        """LM Studio接続状態を更新"""
        if connected:
            self.lm_status_label.config(text="LM Studio: 接続済み", foreground="green")
            self.log("LM Studio接続確認済み")
        else:
            self.lm_status_label.config(text="LM Studio: 未接続", foreground="red")
            self.log("警告: LM Studioに接続できません")

    def update_plc_status(self, connected):
        """PLC接続状態を更新"""
        self.plc_connected = connected
        if connected:
            self.plc_status_label.config(text="PLC: 接続済み", foreground="green")
            self.plc_connect_btn.config(state=tk.DISABLED)
            self.plc_disconnect_btn.config(state=tk.NORMAL)
        else:
            self.plc_status_label.config(text="PLC: 未接続", foreground="orange")
            self.plc_connect_btn.config(state=tk.NORMAL)
            self.plc_disconnect_btn.config(state=tk.DISABLED)

    def update_monitor_status(self, monitoring):
        """監視状態を更新"""
        self.is_monitoring = monitoring
        if monitoring:
            self.monitor_status_label.config(text="画像監視: 実行中", foreground="green")
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
        else:
            self.monitor_status_label.config(text="画像監視: 停止中", foreground="gray")
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)

    def connect_plc(self):
        """PLCに接続"""
        self.log("PLCに接続中...")
        threading.Thread(target=self._connect_plc_thread, daemon=True).start()

    def _connect_plc_thread(self):
        """PLC接続処理（バックグラウンド）"""
        success = self.plc_service.connect()
        self.root.after(0, lambda: self._handle_plc_connect_result(success))

    def _handle_plc_connect_result(self, success):
        """PLC接続結果を処理"""
        if success:
            self.update_plc_status(True)
            self.log("PLC接続成功")
        else:
            self.update_plc_status(False)
            self.log("PLC接続失敗（PLCが接続されていない可能性があります）")
            messagebox.showwarning("接続失敗", "PLCに接続できませんでした。\nPLC未接続でもアプリケーションは使用できます。")

    def disconnect_plc(self):
        """PLCから切断"""
        self.plc_service.disconnect()
        self.update_plc_status(False)
        self.log("PLCから切断しました")

    def start_monitoring(self):
        """画像監視を開始"""
        try:
            if not Path(self.watch_folder).exists():
                messagebox.showerror("エラー", f"監視フォルダが見つかりません:\n{self.watch_folder}")
                return

            self.image_watcher = ImageWatcher(
                self.watch_folder,
                self.on_new_image,
                interval=2.0  # 2秒ごとにスキャン
            )
            self.image_watcher.start()
            self.update_monitor_status(True)
            self.log(f"画像監視を開始しました: {self.watch_folder}")

        except Exception as e:
            messagebox.showerror("エラー", f"監視開始に失敗しました:\n{e}")
            self.log(f"エラー: {e}")

    def stop_monitoring(self):
        """画像監視を停止"""
        if self.image_watcher:
            self.image_watcher.stop()
            self.image_watcher = None
        self.update_monitor_status(False)
        self.log("画像監視を停止しました")

    def on_new_image(self, image_path):
        """新しい画像が検出されたときの処理"""
        # _lowcontrastファイルは処理対象から除外（無限ループ防止）
        if "_lowcontrast" in Path(image_path).name:
            return
        self.root.after(0, lambda: self._process_image(image_path))

    def _process_image(self, image_path):
        """画像を処理"""
        self.log(f"新しい画像を検出: {Path(image_path).name}")
        threading.Thread(target=self._analyze_image_thread, args=(image_path,), daemon=True).start()

    def _analyze_image_thread(self, image_path):
        """画像解析処理（バックグラウンド）"""
        try:
            # 画像の前処理（コントラスト最小化）
            self.root.after(0, lambda: self.log("画像を前処理中（コントラスト調整）..."))
            try:
                processed_image_path = ImagePreprocessor.preprocess_for_ocr(image_path)
                self.root.after(0, lambda: self.log(f"前処理完了: {Path(processed_image_path).name}"))

                # 処理済み画像を表示
                self.root.after(0, lambda: self.display_processed_image(processed_image_path))

            except Exception as preprocess_error:
                # 前処理が失敗した場合は元の画像を使用
                self.root.after(0, lambda: self.log(f"警告: 前処理に失敗しました。元の画像を使用します。({preprocess_error})"))
                processed_image_path = image_path

            # VLMで解析
            self.root.after(0, lambda: self.log("VLMで画像を解析中..."))
            response = self.vlm_service.analyze_receipt(processed_image_path)

            if not response:
                self.root.after(0, lambda: self.log("エラー: VLMからの応答がありません"))
                self.file_logger.log_image_processing(image_path, False, "VLM応答なし")
                return

            # VLM応答をログ
            self.file_logger.log_vlm_response(image_path, len(response))

            # データをパース
            receipt_data = DataParser.parse(response)
            if not receipt_data:
                self.root.after(0, lambda: self.log("エラー: データの解析に失敗しました"))
                self.file_logger.log_image_processing(image_path, False, "データ解析失敗")
                return

            # レシートタイプをログ
            receipt_type = "トータル" if receipt_data.is_total() else "単品"
            self.file_logger.log_image_processing(image_path, True)
            self.file_logger.info(f"レシート種別: {receipt_type}")

            # データを表示（処理済み画像パスも渡す）
            self.root.after(0, lambda: self._display_receipt_data(receipt_data, image_path, processed_image_path))

            # PLCに送信（接続されている場合）
            if self.plc_connected:
                self.root.after(0, lambda: self._send_receipt_to_plc(receipt_data))

        except Exception as e:
            self.root.after(0, lambda: self.log(f"エラー: {e}"))
            self.file_logger.log_image_processing(image_path, False, str(e))

    def _display_receipt_data(self, receipt_data, image_path="", processed_image_path=""):
        """レシートデータを表示"""
        self.latest_receipt_data = receipt_data
        self.data_text.delete(1.0, tk.END)

        # 履歴に追加（処理済み画像パスも保存）
        self.history_manager.add_record(receipt_data, image_path, processed_image_path)
        self.log("履歴に保存しました")

        # 読み取り完了日時を表示
        read_datetime = datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")
        self.data_text.insert(tk.END, f"読み取り完了: {read_datetime}\n\n")

        if receipt_data.is_total():
            # トータル印字
            total_data = receipt_data.get_total_data()
            self.data_text.insert(tk.END, "=== トータル印字 ===\n\n")
            self.data_text.insert(tk.END, f"トータル重量: {total_data['total_weight']}kg\n")
            self.data_text.insert(tk.END, f"アイテム数: {len(total_data['items'])}\n\n")

            for i, item in enumerate(total_data['items'], 1):
                self.data_text.insert(tk.END, f"--- アイテム {i} ---\n")
                self.data_text.insert(tk.END, f"日時: {item['year']}年{item['month']}月{item['day']}日 {item['hour']}時{item['minute']}分\n")
                self.data_text.insert(tk.END, f"生産番号: {item['production_number']}\n")
                self.data_text.insert(tk.END, f"ケース番号: {item['case_number']}\n")
                self.data_text.insert(tk.END, f"条数: {item['lines']}\n")
                self.data_text.insert(tk.END, f"総重: {item['gross_weight']}kg\n")
                self.data_text.insert(tk.END, f"風袋: {item['tare_weight']}kg\n")
                self.data_text.insert(tk.END, f"正味: {item['net_weight']}kg\n\n")

            self.log(f"トータル印字データを取得（アイテム数: {len(total_data['items'])}）")
            # 履歴を更新
            self.refresh_history()
        else:
            # 単品印字
            single_data = receipt_data.get_single_data()
            self.data_text.insert(tk.END, "=== 単品印字 ===\n\n")
            self.data_text.insert(tk.END, f"日時: {single_data['year']}年{single_data['month']}月{single_data['day']}日 {single_data['hour']}時{single_data['minute']}分\n")
            self.data_text.insert(tk.END, f"生産番号: {single_data['production_number']}\n")
            self.data_text.insert(tk.END, f"ケース番号: {single_data['case_number']}\n")
            self.data_text.insert(tk.END, f"条数: {single_data['lines']}\n")
            self.data_text.insert(tk.END, f"総重: {single_data['gross_weight']}kg\n")
            self.data_text.insert(tk.END, f"風袋: {single_data['tare_weight']}kg\n")
            self.data_text.insert(tk.END, f"正味: {single_data['net_weight']}kg\n")

            self.log("単品印字データを取得")
            # 履歴を更新
            self.refresh_history()

    def _send_receipt_to_plc(self, receipt_data):
        """レシートデータをPLCに送信"""
        try:
            receipt_type = "トータル印字" if receipt_data.is_total() else "単品印字"

            if receipt_data.is_total():
                total_data = receipt_data.get_total_data()
                success = self.plc_service.write_total_receipt(total_data)
            else:
                single_data = receipt_data.get_single_data()
                success = self.plc_service.write_single_receipt(single_data)

            if success:
                self.log("PLCにデータを送信しました")
                self.file_logger.log_plc_communication(True, f"{receipt_type}データ送信")
            else:
                self.log("エラー: PLCへのデータ送信に失敗しました")
                self.file_logger.log_plc_communication(False, f"{receipt_type}データ送信", "送信失敗")

        except Exception as e:
            self.log(f"PLC送信エラー: {e}")
            self.file_logger.log_plc_communication(False, "データ送信", str(e))

    def manual_read(self):
        """手動で画像を選択して読み取り"""
        file_path = filedialog.askopenfilename(
            initialdir=self.watch_folder,
            title="画像ファイルを選択",
            filetypes=[("PNG files", "*.png"), ("All files", "*.*")]
        )

        if file_path:
            self._process_image(file_path)

    def send_to_plc(self):
        """最新のデータをPLCに送信"""
        if not self.latest_receipt_data:
            messagebox.showwarning("警告", "送信するデータがありません")
            return

        if not self.plc_connected:
            messagebox.showwarning("警告", "PLCに接続されていません")
            return

        self._send_receipt_to_plc(self.latest_receipt_data)

    def show_settings(self):
        """設定ダイアログを表示"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("設定")
        settings_window.geometry("500x300")
        settings_window.transient(self.root)

        frame = ttk.Frame(settings_window, padding="10")
        frame.pack(fill=tk.BOTH, expand=True)

        # LM Studio URL
        ttk.Label(frame, text="LM Studio URL:").grid(row=0, column=0, sticky=tk.W, pady=5)
        lm_url_var = tk.StringVar(value=self.config.get('lm_studio_url', 'http://localhost:1234/v1'))
        ttk.Entry(frame, textvariable=lm_url_var, width=40).grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)

        # PLC IP
        ttk.Label(frame, text="PLC IPアドレス:").grid(row=1, column=0, sticky=tk.W, pady=5)
        plc_ip_var = tk.StringVar(value=self.config.get('plc_ip', '192.168.1.1'))
        ttk.Entry(frame, textvariable=plc_ip_var, width=40).grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5)

        # PLC Port
        ttk.Label(frame, text="PLCポート:").grid(row=2, column=0, sticky=tk.W, pady=5)
        plc_port_var = tk.StringVar(value=str(self.config.get('plc_port', 5007)))
        ttk.Entry(frame, textvariable=plc_port_var, width=40).grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5)

        def save_settings():
            self.config['lm_studio_url'] = lm_url_var.get()
            self.config['plc_ip'] = plc_ip_var.get()
            self.config['plc_port'] = int(plc_port_var.get())
            self.save_config()

            # サービスを再初期化
            self.vlm_service = VLMService(self.config['lm_studio_url'], logger=self.log)
            if self.plc_connected:
                self.disconnect_plc()
            self.plc_service = PLCService(self.config['plc_ip'], self.config['plc_port'])

            messagebox.showinfo("設定", "設定を保存しました")
            settings_window.destroy()

        ttk.Button(frame, text="保存", command=save_settings).grid(row=3, column=1, sticky=tk.E, pady=20)

    def refresh_history(self):
        """履歴を更新"""
        # テーブルをクリア
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        # データを取得
        records = self.history_manager.get_all_records()

        # テーブルに追加（新しい順）
        for record in reversed(records):
            date_time = f"{record['year']}/{record['month']:02d}/{record['day']:02d} {record['hour']:02d}:{record['minute']:02d}"
            record_type = "トータル" if record['type'] == 'total' else "単品"
            total_str = str(record['total_weight']) if record['total_weight'] > 0 else ""

            self.history_tree.insert('', tk.END, values=(
                record['id'],
                record['timestamp'],
                record_type,
                date_time,
                record['production_number'],
                record['case_number'],
                record['lines'],
                record['gross_weight'],
                record.get('tare_weight', 0),
                record['net_weight'],
                total_str
            ))

        # 統計情報を更新
        stats = self.history_manager.get_statistics()
        self.stats_label.config(
            text=f"総件数: {stats['total_records']}件 | 総重量: {stats['total_weight']}kg | 平均: {stats['average_weight']:.1f}kg"
        )

    def search_history(self):
        """履歴を検索"""
        keyword = self.search_keyword_var.get()
        start_date = self.start_date_var.get()
        end_date = self.end_date_var.get()

        # 検索実行
        results = self.history_manager.search_records(keyword, start_date, end_date)

        # テーブルをクリア
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)

        # 検索結果を表示（新しい順）
        for record in reversed(results):
            date_time = f"{record['year']}/{record['month']:02d}/{record['day']:02d} {record['hour']:02d}:{record['minute']:02d}"
            record_type = "トータル" if record['type'] == 'total' else "単品"
            total_str = str(record['total_weight']) if record['total_weight'] > 0 else ""

            self.history_tree.insert('', tk.END, values=(
                record['id'],
                record['timestamp'],
                record_type,
                date_time,
                record['production_number'],
                record['case_number'],
                record['lines'],
                record['gross_weight'],
                record.get('tare_weight', 0),
                record['net_weight'],
                total_str
            ))

        self.log(f"検索結果: {len(results)}件")

    def reset_history_filter(self):
        """検索フィルタをリセット"""
        self.search_keyword_var.set("")
        self.start_date_var.set("")
        self.end_date_var.set("")
        self.refresh_history()

    def export_history_csv(self):
        """履歴をCSVエクスポート"""
        csv_file = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
            initialfile=f"receipt_history_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        )

        if csv_file:
            if self.history_manager.export_to_csv(csv_file):
                messagebox.showinfo("エクスポート", f"CSVファイルにエクスポートしました:\n{csv_file}")
                self.log(f"CSVエクスポート成功: {csv_file}")
            else:
                messagebox.showerror("エラー", "CSVエクスポートに失敗しました")
                self.log("CSVエクスポート失敗")

    def clear_history(self):
        """履歴を全削除"""
        result = messagebox.askyesno(
            "確認",
            "すべての履歴を削除しますか?\nこの操作は取り消せません。"
        )

        if result:
            self.history_manager.clear_all()
            self.refresh_history()
            self.log("すべての履歴を削除しました")

    def log(self, message):
        """ログメッセージを表示"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
        self.log_text.see(tk.END)

        # ファイルロガーにも出力
        if message.startswith("エラー:") or message.startswith("警告:"):
            self.file_logger.error(message)
        else:
            self.file_logger.info(message)

    def display_processed_image(self, image_path: str):
        """
        処理済み画像を表示

        Args:
            image_path: 表示する画像のパス
        """
        try:
            if not Path(image_path).exists():
                self.image_label.config(text="画像ファイルが見つかりません", image='')
                self.current_processed_image_path = None
                return

            # PIL Imageで画像を読み込み
            img = Image.open(image_path)

            # 表示エリアに合わせてリサイズ（アスペクト比を維持）
            # 最大サイズ: 幅600px、高さ800px
            img.thumbnail((600, 800), Image.Resampling.LANCZOS)

            # PhotoImageに変換
            photo = ImageTk.PhotoImage(img)

            # Labelに表示（参照を保持する必要がある）
            self.image_label.config(image=photo, text='')
            self.image_label.image = photo  # 参照を保持

            self.current_processed_image_path = image_path
            self.log(f"画像を表示しました: {Path(image_path).name}")

        except Exception as e:
            self.log(f"エラー: 画像の表示に失敗しました: {e}")
            self.image_label.config(text=f"画像の読み込みエラー\n{e}", image='')
            self.current_processed_image_path = None

    def clear_processed_image(self):
        """処理済み画像表示をクリア"""
        self.image_label.config(text="画像が表示されていません", image='')
        self.image_label.image = None
        self.current_processed_image_path = None

    def on_closing(self):
        """アプリケーション終了時の処理"""
        if self.is_monitoring:
            self.stop_monitoring()
        if self.plc_connected:
            self.disconnect_plc()

        # ロガーをシャットダウン
        self.file_logger.shutdown()

        self.root.destroy()


def main():
    root = tk.Tk()
    app = ReceiptReaderApp(root)
    root.protocol("WM_DELETE_WINDOW", app.on_closing)
    root.mainloop()


if __name__ == "__main__":
    main()
