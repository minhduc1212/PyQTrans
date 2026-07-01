#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PyQTrans - Trình dịch Trung-Việt Chuyên Nghiệp sử dụng CustomTkinter
==================================================================
Thiết kế giao diện hiện đại phong cách tối giản (dark theme), tích hợp
nội dung dịch tương tác giống QuickTranslator gốc:
- Chia màn hình: Khung chữ Trung bên trái, Dịch nghĩa (VietPhrase) và Phiên âm (Hán Việt) bên phải.
- Đồng bộ hóa ba khung văn bản khi click, di chuyển con trỏ hoặc quét chọn khối văn bản tự do (Multi-word drag-selection).
- Hỗ trợ chọn quét qua nhiều từ dịch khác nhau để gộp thành cụm chữ Hán lớn, tạo thành VietPhrase mới hoặc Name mới.
- Hỗ trợ các phím tắt nhanh v, n, p để bật hộp thoại cập nhật từ điển nhanh.
- Nhấp đúp chuột vào từng ô để mở hộp thoại tương ứng.
"""

import os
import sys
import threading
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
from pathlib import Path
import customtkinter as ctk

# Nhập các thành phần cốt lõi từ core.py
from core import Translator, TranslationMode, WrapMode, Algorithm, CharRange

# ── Hộp Thoại Sửa Đổi Từ Vựng Nhanh (EditWordDialog) ──

class EditWordDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, chinese_word, current_meaning, on_save_callback):
        super().__init__(parent)
        self.title(title)
        self.geometry("500x200")
        self.resizable(False, False)
        
        # Căn giữa hộp thoại theo cửa sổ cha
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_w = parent.winfo_width()
        parent_h = parent.winfo_height()
        x = parent_x + (parent_w - 500) // 2
        y = parent_y + (parent_h - 200) // 2
        self.geometry(f"+{x}+{y}")
        
        # Thiết lập modal
        self.transient(parent)
        self.grab_set()
        
        self.on_save_callback = on_save_callback
        
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure((0, 1, 2, 3), weight=1)
        
        # Chữ Hán
        lbl_info = ctk.CTkLabel(
            self, 
            text=f"Chữ Hán gốc: {chinese_word}", 
            font=("Helvetica", 15, "bold"),
            text_color="#ffb703",
            anchor="w"
        )
        lbl_info.grid(row=0, column=0, padx=20, pady=(15, 5), sticky="w")
        
        # Ghi chú nhập liệu
        lbl_prompt = ctk.CTkLabel(self, text="Nhập nghĩa dịch / phiên âm mới (dùng dấu / nếu đa nghĩa):", anchor="w")
        lbl_prompt.grid(row=1, column=0, padx=20, pady=2, sticky="w")
        
        # Ô nhập nghĩa dịch
        self.entry_val = ctk.CTkEntry(self, font=("Helvetica", 13), width=460)
        self.entry_val.grid(row=2, column=0, padx=20, pady=5, sticky="ew")
        self.entry_val.insert(0, current_meaning)
        self.entry_val.focus()
        
        # Các nút hành động
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(row=3, column=0, padx=20, pady=(5, 15), sticky="ew")
        btn_frame.grid_columnconfigure((0, 1), weight=1)
        
        btn_save = ctk.CTkButton(
            btn_frame, 
            text="Lưu (Enter)", 
            fg_color="#2a9d8f", 
            hover_color="#21867a", 
            font=("Helvetica", 12, "bold"),
            command=self.save
        )
        btn_save.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        
        btn_cancel = ctk.CTkButton(
            btn_frame, 
            text="Hủy (Esc)", 
            fg_color="#5c677d", 
            hover_color="#495057", 
            font=("Helvetica", 12, "bold"),
            command=self.close
        )
        btn_cancel.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        
        # Bẫy phím nóng
        self.entry_val.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.close())
        
    def save(self):
        new_val = self.entry_val.get().strip()
        self.on_save_callback(new_val)
        self.close()
        
    def close(self):
        self.grab_release()
        self.destroy()


# ── Lớp Ứng Dụng Chính (PyQTransApp) ─────────

class PyQTransApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("PyQTrans - Trình dịch Trung-Việt")
        self.geometry("1250x850")
        self.minsize(1050, 750)
        
        # Thiết lập theme tối hiện đại
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")
        
        self.translator = Translator()
        
        # Lưu trữ trạng thái dịch và tương tác
        self.current_result_vp = None
        self.current_result_hv = None
        self.selected_chinese_word = None
        self.selected_source_dict = None
        self.font_size = 14
        
        # Hiển thị màn hình chờ khi khởi động (nạp từ điển)
        self.show_loading_screen()
        
        # Bắt đầu luồng phụ để tải từ điển
        threading.Thread(target=self.load_dictionaries_async, daemon=True).start()

    # ── Màn Hình Chờ (Loading Screen) ──────────

    def show_loading_screen(self):
        self.loading_frame = ctk.CTkFrame(self)
        self.loading_frame.pack(fill="both", expand=True)
        
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.loading_frame.grid(row=0, column=0, sticky="nsew")
        
        # Căn giữa trong loading_frame
        self.loading_frame.grid_rowconfigure((0, 1, 2, 3, 4), weight=1)
        self.loading_frame.grid_columnconfigure(0, weight=1)
        
        lbl_logo = ctk.CTkLabel(
            self.loading_frame, 
            text="PyQTrans", 
            font=("Helvetica", 42, "bold"),
            text_color="#1f77b4"
        )
        lbl_logo.grid(row=1, column=0, sticky="s", pady=5)
        
        self.lbl_status = ctk.CTkLabel(
            self.loading_frame, 
            text="Đang tải dữ liệu từ điển (VietPhrase, Names, Hán Việt...)\nVui lòng đợi trong giây lát...", 
            font=("Helvetica", 14),
            justify="center"
        )
        self.lbl_status.grid(row=2, column=0, sticky="n", pady=5)
        
        self.progress = ctk.CTkProgressBar(self.loading_frame, width=350)
        self.progress.grid(row=3, column=0, sticky="n", pady=5)
        self.progress.start()

    def load_dictionaries_async(self):
        try:
            # Đường dẫn từ điển mặc định (trong thư mục data)
            data_dir = Path("data")
            han_viet_path = data_dir / "ChinesePhienAmWords.txt"
            vietphrase_path = data_dir / "VietPhrase.txt"
            names_path = data_dir / "Names.txt"
            luat_nhan_path = data_dir / "LuatNhan.txt"
            
            # Nạp từ điển qua engine core.py
            self.translator.load_dictionaries(
                han_viet_path=han_viet_path,
                vietphrase_path=vietphrase_path,
                names_path=names_path,
                luat_nhan_path=luat_nhan_path,
            )
            # Sau khi thành công, chuyển sang giao diện chính
            self.after(0, self.on_loading_complete)
        except Exception as e:
            self.after(0, lambda: self.on_loading_failed(str(e)))

    def on_loading_failed(self, error_msg):
        self.progress.stop()
        messagebox.showerror(
            "Lỗi nạp từ điển", 
            f"Không thể khởi chạy ứng dụng do lỗi nạp từ điển:\n{error_msg}\n\nHãy đảm bảo các file từ điển (.txt) nằm cùng thư mục với script."
        )
        self.destroy()

    def on_loading_complete(self):
        # Hủy bỏ frame loading
        if hasattr(self, "loading_frame"):
            self.loading_frame.destroy()
            
        # Dựng layout giao diện chính
        self.build_main_ui()

    # ── Giao Diện Chính (Main UI) ─────────────

    def build_main_ui(self):
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        
        # Tab View chính
        self.tabview = ctk.CTkTabview(self, segmented_button_selected_color="#1f538d")
        self.tabview.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        
        # Thêm 3 tab chức năng
        self.tab_translate = self.tabview.add("Dịch Thuật")
        self.tab_dict_manager = self.tabview.add("Quản Lý Từ Điển")
        self.tab_settings = self.tabview.add("Cài Đặt")
        
        # Xây dựng chi tiết từng tab
        self.build_translate_tab()
        self.build_dict_manager_tab()
        self.build_settings_tab()

    # ── Tab 1: Dịch Thuật ─────────────────────

    def build_translate_tab(self):
        self.tab_translate.grid_rowconfigure(0, weight=0) # toolbar
        self.tab_translate.grid_rowconfigure(1, weight=1) # split editor
        self.tab_translate.grid_rowconfigure(2, weight=0) # bottom panel
        self.tab_translate.grid_columnconfigure(0, weight=1)
        
        # 1. Toolbar Frame
        toolbar = ctk.CTkFrame(self.tab_translate)
        toolbar.grid(row=0, column=0, sticky="ew", padx=5, pady=5)
        
        # Nút Mở File
        btn_open = ctk.CTkButton(toolbar, text="Mở File Trung", width=110, command=self.open_file)
        btn_open.pack(side="left", padx=5, pady=5)
        
        # Nút Lưu Dịch
        btn_save = ctk.CTkButton(toolbar, text="Lưu Bản Dịch", width=110, command=self.save_translation)
        btn_save.pack(side="left", padx=5, pady=5)
        
        # Dải ngăn cách nhỏ
        sep = ctk.CTkLabel(toolbar, text=" | ", text_color="#555555")
        sep.pack(side="left", padx=5)
        
        # Chọn chế độ dịch
        lbl_mode = ctk.CTkLabel(toolbar, text="Chế độ VietPhrase:")
        lbl_mode.pack(side="left", padx=5)
        self.combo_mode = ctk.CTkOptionMenu(
            toolbar, 
            values=["VietPhrase Đơn Nghĩa", "VietPhrase Đa Nghĩa", "Hán Việt"],
            width=160
        )
        self.combo_mode.pack(side="left", padx=5)
        self.combo_mode.set("VietPhrase Đơn Nghĩa")
        
        # Chọn thuật toán
        lbl_algo = ctk.CTkLabel(toolbar, text="Thuật toán:")
        lbl_algo.pack(side="left", padx=5)
        self.combo_algo = ctk.CTkOptionMenu(
            toolbar,
            values=["SMART (Khuyên dùng)", "LONGEST_MATCH"],
            width=160
        )
        self.combo_algo.pack(side="left", padx=5)
        self.combo_algo.set("SMART (Khuyên dùng)")
        
        # Chọn bọc dấu ngoặc
        lbl_wrap = ctk.CTkLabel(toolbar, text="Ngoặc [ ]:")
        lbl_wrap.pack(side="left", padx=5)
        self.combo_wrap = ctk.CTkOptionMenu(
            toolbar,
            values=["Không bọc", "Bọc từ đa nghĩa"],
            width=120
        )
        self.combo_wrap.pack(side="left", padx=5)
        self.combo_wrap.set("Không bọc")
        
        # Nút Dịch
        btn_translate = ctk.CTkButton(
            toolbar, 
            text="DỊCH (Ctrl+Enter)", 
            fg_color="#7b2cbf", 
            hover_color="#5a189a",
            width=150,
            command=self.translate_text
        )
        btn_translate.pack(side="right", padx=10, pady=5)
        
        # 2. Hai cột: Trái (Trung), Phải (VietPhrase trên, Hán Việt dưới)
        editor_frame = ctk.CTkFrame(self.tab_translate, fg_color="transparent")
        editor_frame.grid(row=1, column=0, sticky="nsew", padx=5, pady=5)
        editor_frame.grid_rowconfigure(0, weight=1)
        editor_frame.grid_columnconfigure(0, weight=1) # Cột 0: Trung
        editor_frame.grid_columnconfigure(1, weight=1) # Cột 1: Dịch nghĩa & Phiên âm
        
        # Cột trái: Gốc Trung Quốc
        left_editor = ctk.CTkFrame(editor_frame)
        left_editor.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        left_editor.grid_rowconfigure(0, weight=0)
        left_editor.grid_rowconfigure(1, weight=1)
        left_editor.grid_columnconfigure(0, weight=1)
        
        lbl_input = ctk.CTkLabel(left_editor, text="Văn bản tiếng Trung gốc (Trung)", font=("Helvetica", 13, "bold"), text_color="#a2d2ff")
        lbl_input.grid(row=0, column=0, sticky="w", padx=10, pady=3)
        
        self.txt_input = ctk.CTkTextbox(left_editor, font=("Helvetica", self.font_size), undo=True)
        self.txt_input.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 8))
        
        # Cột phải: Bao gồm VietPhrase (trên) và Hán Việt (dưới) - Bố cục QT cổ điển
        right_editor = ctk.CTkFrame(editor_frame, fg_color="transparent")
        right_editor.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        right_editor.grid_rowconfigure(0, weight=1) # Hàng 0: VietPhrase
        right_editor.grid_rowconfigure(1, weight=1) # Hàng 1: Hán Việt
        right_editor.grid_columnconfigure(0, weight=1)
        
        # Khung trên: VietPhrase
        vp_frame = ctk.CTkFrame(right_editor)
        vp_frame.grid(row=0, column=0, sticky="nsew", padx=0, pady=(0, 5))
        vp_frame.grid_rowconfigure(0, weight=0)
        vp_frame.grid_rowconfigure(1, weight=1)
        vp_frame.grid_columnconfigure(0, weight=1)
        
        lbl_output = ctk.CTkLabel(vp_frame, text="Dịch Nghĩa (VietPhrase)", font=("Helvetica", 13, "bold"), text_color="#a2d2ff")
        lbl_output.grid(row=0, column=0, sticky="w", padx=10, pady=3)
        
        self.txt_output = ctk.CTkTextbox(vp_frame, font=("Helvetica", self.font_size))
        self.txt_output.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 8))
        
        # Khung dưới: Hán Việt
        hv_frame = ctk.CTkFrame(right_editor)
        hv_frame.grid(row=1, column=0, sticky="nsew", padx=0, pady=(5, 0))
        hv_frame.grid_rowconfigure(0, weight=0)
        hv_frame.grid_rowconfigure(1, weight=1)
        hv_frame.grid_columnconfigure(0, weight=1)
        
        lbl_han_viet = ctk.CTkLabel(hv_frame, text="Phiên Âm (Hán Việt)", font=("Helvetica", 13, "bold"), text_color="#a2d2ff")
        lbl_han_viet.grid(row=0, column=0, sticky="w", padx=10, pady=3)
        
        self.txt_han_viet = ctk.CTkTextbox(hv_frame, font=("Helvetica", self.font_size))
        self.txt_han_viet.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 8))
        
        # Ràng buộc hành vi khi click, di chuyển con trỏ hoặc quét chọn khối
        self.txt_output._textbox.bind("<ButtonRelease-1>", self.on_output_cursor_move)
        self.txt_output._textbox.bind("<KeyRelease>", self.on_output_cursor_move)
        
        self.txt_han_viet._textbox.bind("<ButtonRelease-1>", self.on_hanviet_cursor_move)
        self.txt_han_viet._textbox.bind("<KeyRelease>", self.on_hanviet_cursor_move)
        
        self.txt_input._textbox.bind("<ButtonRelease-1>", self.on_input_selection_change)
        self.txt_input._textbox.bind("<KeyRelease>", self.on_input_selection_change)
        
        # Nhấp đúp mở hộp thoại sửa nhanh
        self.txt_output._textbox.bind("<Double-Button-1>", lambda e: self.on_double_click("vietphrase"))
        self.txt_han_viet._textbox.bind("<Double-Button-1>", lambda e: self.on_double_click("han_viet"))
        self.txt_input._textbox.bind("<Double-Button-1>", lambda e: self.on_double_click("names"))
        
        # Cho phép focus và copy nhưng chặn viết đè chữ bằng tay vào khung dịch
        self.make_read_only_with_hotkeys(self.txt_output)
        self.make_read_only_with_hotkeys(self.txt_han_viet)
        
        # Phím tắt Ctrl+Enter ở khung nhập để dịch nhanh
        self.txt_input.bind("<Control-Return>", lambda e: self.translate_text())
        
        # 3. Khung Tương Tác Chi Tiết Từ Dưới Cùng (Bottom Interactive Detail Panel)
        self.detail_panel = ctk.CTkFrame(self.tab_translate, height=140)
        self.detail_panel.grid(row=2, column=0, sticky="ew", padx=5, pady=5)
        self.detail_panel.grid_propagate(False) # Giữ nguyên độ cao cố định
        
        self.build_detail_panel()

    def build_detail_panel(self):
        self.detail_panel.grid_columnconfigure(0, weight=1) # Cột 0: Thông tin chữ Hán, phiên âm
        self.detail_panel.grid_columnconfigure(1, weight=2) # Cột 1: Nhập liệu sửa đổi
        self.detail_panel.grid_columnconfigure(2, weight=1) # Cột 2: Các nút hành động
        
        # Khung cột 0: Thông tin chi tiết từ được chọn
        col0 = ctk.CTkFrame(self.detail_panel, fg_color="transparent")
        col0.grid(row=0, column=0, sticky="nsew", padx=15, pady=8)
        col0.grid_columnconfigure(0, weight=1)
        
        self.lbl_selected_cn = ctk.CTkLabel(
            col0, 
            text="Chữ Hán: (Quét chọn hoặc click một từ ở trên)", 
            font=("Helvetica", 16, "bold"),
            anchor="w",
            text_color="#ffb703"
        )
        self.lbl_selected_cn.grid(row=0, column=0, sticky="ew", pady=1)
        
        self.lbl_selected_hv = ctk.CTkLabel(
            col0, 
            text="Hán Việt: --", 
            font=("Helvetica", 13),
            anchor="w"
        )
        self.lbl_selected_hv.grid(row=1, column=0, sticky="ew", pady=1)
        
        self.lbl_source_dict = ctk.CTkLabel(
            col0, 
            text="Nguồn từ điển: Không có", 
            font=("Helvetica", 11, "italic"),
            anchor="w",
            text_color="#999999"
        )
        self.lbl_source_dict.grid(row=2, column=0, sticky="ew", pady=1)
        
        # Khung cột 1: Nghĩa dịch hiện tại & Sửa đổi
        col1 = ctk.CTkFrame(self.detail_panel, fg_color="transparent")
        col1.grid(row=0, column=1, sticky="nsew", padx=15, pady=8)
        col1.grid_columnconfigure(0, weight=1)
        
        lbl_prompt = ctk.CTkLabel(col1, text="Sửa đổi nghĩa (Phím tắt: v - VietPhrase, n - Names, p - Phiên âm):", anchor="w")
        lbl_prompt.grid(row=0, column=0, sticky="ew", pady=2)
        
        self.entry_meaning = ctk.CTkEntry(col1, font=("Helvetica", 14))
        self.entry_meaning.grid(row=1, column=0, sticky="ew", pady=5)
        
        # Khung cột 2: Nút thao tác ghi đè từ điển
        col2 = ctk.CTkFrame(self.detail_panel, fg_color="transparent")
        col2.grid(row=0, column=2, sticky="nsew", padx=15, pady=8)
        col2.grid_columnconfigure((0, 1), weight=1)
        col2.grid_rowconfigure((0, 1), weight=1)
        
        self.btn_save_vp = ctk.CTkButton(
            col2, 
            text="Lưu VietPhrase (v)", 
            font=("Helvetica", 11, "bold"),
            command=self.update_vietphrase_word
        )
        self.btn_save_vp.grid(row=0, column=0, padx=3, pady=3, sticky="nsew")
        
        self.btn_save_name = ctk.CTkButton(
            col2, 
            text="Lưu Names (n)", 
            font=("Helvetica", 11, "bold"),
            fg_color="#2b6777",
            hover_color="#1f4e5b",
            command=self.update_name_word
        )
        self.btn_save_name.grid(row=0, column=1, padx=3, pady=3, sticky="nsew")
        
        self.btn_save_pa = ctk.CTkButton(
            col2, 
            text="Lưu Phiên Âm (p)", 
            font=("Helvetica", 11, "bold"),
            fg_color="#e07a5f",
            hover_color="#c85a3c",
            command=self.update_phien_am_word
        )
        self.btn_save_pa.grid(row=1, column=0, padx=3, pady=3, sticky="nsew")
        
        self.btn_del_word = ctk.CTkButton(
            col2, 
            text="Xóa Từ", 
            font=("Helvetica", 11, "bold"),
            fg_color="#c1121f",
            hover_color="#780000",
            command=self.delete_word_action
        )
        self.btn_del_word.grid(row=1, column=1, padx=3, pady=3, sticky="nsew")

    # ── Logic Chỉ Đọc & Bẫy Phím Nóng ───────────

    def make_read_only_with_hotkeys(self, textbox):
        textbox._textbox.bind("<KeyPress>", lambda e: self.on_textbox_keypress(e, textbox))

    def on_textbox_keypress(self, event, textbox):
        keysym = event.keysym.lower()
        state = event.state
        
        # Kiểm tra tổ hợp Ctrl
        is_ctrl = (state & 0x4) or "control" in event.keysym.lower()
        
        if is_ctrl:
            if keysym in ('c', 'a'):
                return None # Cho phép copy và select all
            return "break"
            
        if keysym in ('left', 'right', 'up', 'down', 'prior', 'next', 'home', 'end'):
            return None # Cho phép di chuyển con trỏ
            
        # Các phím nóng mở dialog sửa từ điển nhanh
        if keysym == 'v':
            self.on_hotkey_press("vietphrase", textbox)
            return "break"
        elif keysym == 'n':
            self.on_hotkey_press("names", textbox)
            return "break"
        elif keysym == 'p':
            self.on_hotkey_press("han_viet", textbox)
            return "break"
            
        return "break" # Chặn toàn bộ hành vi gõ văn bản khác

    def on_hotkey_press(self, dict_type, textbox):
        cn_word = self.get_selected_chinese()
        if not cn_word:
            # Tra cứu vị trí con trỏ trong ô văn bản hiện tại
            try:
                pos_str = textbox.index("insert")
                offset = len(textbox.get("1.0", pos_str))
                
                if textbox == self.txt_output._textbox:
                    result = self.current_result_vp
                elif textbox == self.txt_han_viet._textbox:
                    result = self.current_result_hv
                else:
                    result = None
                    
                if result:
                    matched_idx = -1
                    for i, r_out in enumerate(result.output_ranges):
                        if r_out.start <= offset < r_out.start + r_out.length:
                            matched_idx = i
                            break
                    if matched_idx != -1:
                        r_src = result.source_ranges[matched_idx]
                        cn_word = self.txt_input.get("1.0", "end-1c")[r_src.start : r_src.start + r_src.length]
            except Exception as e:
                print(f"Lỗi tra cứu hotkey: {e}")
                
        if not cn_word:
            cn_word = self.selected_chinese_word
            
        if cn_word:
            self.open_edit_dialog_for(cn_word, dict_type)

    def on_double_click(self, dict_type):
        cn_word = self.get_selected_chinese()
        if not cn_word:
            cn_word = self.selected_chinese_word
            
        if cn_word:
            self.open_edit_dialog_for(cn_word, dict_type)
        return "break"

    def get_selected_chinese_from_widget(self, textbox, result):
        if not result:
            return None
        try:
            # Kiểm tra xem widget có đang được quét chọn khối văn bản không
            sel_first = textbox.index("sel.first")
            sel_last = textbox.index("sel.last")
            
            start_offset = len(textbox.get("1.0", sel_first))
            end_offset = len(textbox.get("1.0", sel_last))
            
            if start_offset == end_offset:
                return None
                
            # Tìm toàn bộ những block dịch nghĩa/phiên âm nằm xen kẽ hoặc chồng lấn lên selection
            overlapping_indices = []
            for i, r_out in enumerate(result.output_ranges):
                r_start = r_out.start
                r_end = r_out.start + r_out.length
                
                # Có giao nhau nếu khoảng dịch bắt đầu trước khi selection kết thúc và kết thúc sau khi selection bắt đầu
                if r_start < end_offset and r_end > start_offset:
                    overlapping_indices.append(i)
                    
            if not overlapping_indices:
                return None
                
            # Gộp các ký tự chữ Hán tương ứng từ ranh giới tối thiểu đến tối đa
            min_src_start = min(result.source_ranges[i].start for i in overlapping_indices)
            max_src_end = max(result.source_ranges[i].start + result.source_ranges[i].length for i in overlapping_indices)
            
            chinese_text = self.txt_input.get("1.0", "end-1c")[min_src_start : max_src_end]
            return chinese_text
        except tk.TclError:
            return None

    def get_selected_chinese(self):
        # 1. Kiểm tra xem có quét chọn (selection) chữ Hán ở ô Input không
        try:
            sel_text = self.txt_input._textbox.get("sel.first", "sel.last").strip()
            if sel_text:
                return sel_text
        except tk.TclError:
            pass
            
        # 2. Kiểm tra selection ở ô VietPhrase (hỗ trợ chọn nhiều từ ở 2 cụm khác nhau)
        cn_from_vp = self.get_selected_chinese_from_widget(self.txt_output._textbox, self.current_result_vp)
        if cn_from_vp:
            return cn_from_vp
            
        # 3. Kiểm tra selection ở ô Hán Việt
        cn_from_hv = self.get_selected_chinese_from_widget(self.txt_han_viet._textbox, self.current_result_hv)
        if cn_from_hv:
            return cn_from_hv
            
        return None

    # ── Logic Tương Tác Dịch Thuật ─────────────

    def translate_text(self):
        input_text = self.txt_input.get("1.0", "end-1c").strip()
        if not input_text:
            return
        
        # Cấu hình dịch
        mode_val = self.combo_mode.get()
        if mode_val == "VietPhrase Đơn Nghĩa":
            mode_vp = TranslationMode.VIETPHRASE_ONE
        elif mode_val == "VietPhrase Đa Nghĩa":
            mode_vp = TranslationMode.VIETPHRASE
        else:
            mode_vp = TranslationMode.HAN_VIET
            
        algo_val = self.combo_algo.get()
        algorithm = Algorithm.SMART if "SMART" in algo_val else Algorithm.LONGEST_MATCH
        
        wrap_val = self.combo_wrap.get()
        wrap = WrapMode.BRACKET if "Bọc từ" in wrap_val else WrapMode.NONE
        
        # 1. Dịch sang Phiên âm Hán Việt word-by-word cho ô bên dưới
        self.current_result_hv = self.translator.translate(
            input_text,
            mode=TranslationMode.HAN_VIET,
            wrap=WrapMode.NONE,
            algorithm=algorithm
        )
        
        # 2. Dịch VietPhrase theo tùy chỉnh cho ô bên trên
        self.current_result_vp = self.translator.translate(
            input_text,
            mode=mode_vp,
            wrap=wrap,
            algorithm=algorithm
        )
        
        # Cập nhật văn bản dịch mới lên 2 khung
        self.txt_output.delete("1.0", "end")
        self.txt_output.insert("1.0", self.current_result_vp.text)
        
        self.txt_han_viet.delete("1.0", "end")
        self.txt_han_viet.insert("1.0", self.current_result_hv.text)
        
        self.update_settings_stats()

    def on_input_selection_change(self, event=None):
        """Khi người dùng quét chọn chữ Hán ở khung nguồn bên trái, tự động đồng bộ hóa tô sáng và cập nhật bảng chi tiết."""
        try:
            sel_text = self.txt_input._textbox.get("sel.first", "sel.last").strip()
            if not sel_text:
                return
                
            self.selected_chinese_word = sel_text
            self.lbl_selected_cn.configure(text=f"Chữ Hán: {sel_text}")
            
            hv_list = [self.translator.han_viet_char(ch) for ch in sel_text]
            self.lbl_selected_hv.configure(text=f"Hán Việt: {' '.join(hv_list)}")
            
            source_dict, current_val = self.lookup_word_sources(sel_text)
            self.selected_source_dict = source_dict
            self.lbl_source_dict.configure(text=f"Nguồn từ điển: {source_dict}")
            
            self.entry_meaning.delete(0, "end")
            self.entry_meaning.insert(0, current_val)
            
            # Quét tìm vị trí chữ Hán này để tô sáng 2 ô bên phải
            sel_start_char = len(self.txt_input._textbox.get("1.0", "sel.first"))
            self.select_by_chinese_range(sel_start_char, len(sel_text))
        except tk.TclError:
            pass

    def on_output_cursor_move(self, event=None):
        if not self.current_result_vp:
            return
            
        # 1. Kiểm tra quét chọn kéo (drag selection) nhiều cụm VietPhrase khác nhau
        cn_selected = self.get_selected_chinese_from_widget(self.txt_output._textbox, self.current_result_vp)
        if cn_selected:
            try:
                sel_first = self.txt_output._textbox.index("sel.first")
                sel_last = self.txt_output._textbox.index("sel.last")
                start_offset = len(self.txt_output._textbox.get("1.0", sel_first))
                end_offset = len(self.txt_output._textbox.get("1.0", sel_last))
                
                # Tìm toàn bộ cụm Hán Việt tương ứng
                overlapping = []
                for i, r_out in enumerate(self.current_result_vp.output_ranges):
                    if r_out.start < end_offset and r_out.start + r_out.length > start_offset:
                        overlapping.append(i)
                        
                if overlapping:
                    min_src_start = min(self.current_result_vp.source_ranges[idx].start for idx in overlapping)
                    max_src_end = max(self.current_result_vp.source_ranges[idx].start + self.current_result_vp.source_ranges[idx].length for idx in overlapping)
                    
                    r_src = CharRange(min_src_start, max_src_end - min_src_start)
                    r_out = CharRange(start_offset, end_offset - start_offset)
                    self.highlight_all_textboxes(r_src, r_out)
                    
                    self.selected_chinese_word = cn_selected
                    self.lbl_selected_cn.configure(text=f"Chữ Hán: {cn_selected}")
                    
                    hv_list = [self.translator.han_viet_char(ch) for ch in cn_selected]
                    self.lbl_selected_hv.configure(text=f"Hán Việt: {' '.join(hv_list)}")
                    
                    source_dict, current_val = self.lookup_word_sources(cn_selected)
                    self.selected_source_dict = source_dict
                    self.lbl_source_dict.configure(text=f"Nguồn từ điển: {source_dict}")
                    
                    self.entry_meaning.delete(0, "end")
                    self.entry_meaning.insert(0, current_val)
                    return
            except tk.TclError:
                pass

        # 2. Click đơn lẻ một từ
        idx_type = "current" if (event and event.type in ('4', '5', 'release', 'button')) else "insert"
        try:
            pos_str = self.txt_output._textbox.index(idx_type)
            offset = len(self.txt_output._textbox.get("1.0", pos_str))
            
            matched_idx = -1
            for i, r_out in enumerate(self.current_result_vp.output_ranges):
                if r_out.start <= offset < r_out.start + r_out.length:
                    matched_idx = i
                    break
            
            # Fallback nếu lệch ranh giới
            if matched_idx == -1:
                for i, r_out in enumerate(self.current_result_vp.output_ranges):
                    if r_out.start <= offset <= r_out.start + r_out.length:
                        matched_idx = i
                        break
                        
            if matched_idx != -1:
                r_src = self.current_result_vp.source_ranges[matched_idx]
                r_out = self.current_result_vp.output_ranges[matched_idx]
                
                cn_word = self.txt_input.get("1.0", "end-1c")[r_src.start : r_src.start + r_src.length]
                
                # Tô màu làm nổi bật cả 3 ô đồng bộ
                self.highlight_all_textboxes(r_src, r_out)
                
                # Cập nhật thông tin lên bảng detail dưới cùng
                self.selected_chinese_word = cn_word
                self.lbl_selected_cn.configure(text=f"Chữ Hán: {cn_word}")
                
                hv_list = [self.translator.han_viet_char(ch) for ch in cn_word]
                self.lbl_selected_hv.configure(text=f"Hán Việt: {' '.join(hv_list)}")
                
                source_dict, current_val = self.lookup_word_sources(cn_word)
                self.selected_source_dict = source_dict
                self.lbl_source_dict.configure(text=f"Nguồn từ điển: {source_dict}")
                
                self.entry_meaning.delete(0, "end")
                self.entry_meaning.insert(0, current_val)
        except Exception as e:
            print(f"Lỗi truy vấn kí tự VietPhrase click: {e}")

    def on_hanviet_cursor_move(self, event=None):
        if not self.current_result_hv:
            return
            
        # 1. Kiểm tra quét chọn kéo (drag selection) nhiều cụm Hán Việt khác nhau
        cn_selected = self.get_selected_chinese_from_widget(self.txt_han_viet._textbox, self.current_result_hv)
        if cn_selected:
            try:
                sel_first = self.txt_han_viet._textbox.index("sel.first")
                sel_last = self.txt_han_viet._textbox.index("sel.last")
                start_offset = len(self.txt_han_viet._textbox.get("1.0", sel_first))
                end_offset = len(self.txt_han_viet._textbox.get("1.0", sel_last))
                
                overlapping = []
                for i, r_out in enumerate(self.current_result_hv.output_ranges):
                    if r_out.start < end_offset and r_out.start + r_out.length > start_offset:
                        overlapping.append(i)
                        
                if overlapping:
                    min_src_start = min(self.current_result_hv.source_ranges[idx].start for idx in overlapping)
                    max_src_end = max(self.current_result_hv.source_ranges[idx].start + self.current_result_hv.source_ranges[idx].length for idx in overlapping)
                    
                    self.select_by_chinese_range(min_src_start, max_src_end - min_src_start)
                    return
            except tk.TclError:
                pass

        # 2. Click đơn lẻ một từ
        idx_type = "current" if (event and event.type in ('4', '5', 'release', 'button')) else "insert"
        try:
            pos_str = self.txt_han_viet._textbox.index(idx_type)
            offset = len(self.txt_han_viet._textbox.get("1.0", pos_str))
            
            matched_idx = -1
            for i, r_out in enumerate(self.current_result_hv.output_ranges):
                if r_out.start <= offset < r_out.start + r_out.length:
                    matched_idx = i
                    break
            
            if matched_idx == -1:
                for i, r_out in enumerate(self.current_result_hv.output_ranges):
                    if r_out.start <= offset <= r_out.start + r_out.length:
                        matched_idx = i
                        break
                        
            if matched_idx != -1:
                r_src = self.current_result_hv.source_ranges[matched_idx]
                self.select_by_chinese_range(r_src.start, r_src.length)
        except Exception as e:
            print(f"Lỗi truy vấn kí tự Hán Việt click: {e}")

    def select_by_chinese_range(self, src_start, src_length):
        if not self.current_result_vp:
            return
            
        src_end_offset = src_start + src_length
        
        # Tìm tất cả cụm từ VietPhrase giao cắt với vùng chữ Hán được chọn
        overlapping_vp = []
        for i, r_src in enumerate(self.current_result_vp.source_ranges):
            r_start = r_src.start
            r_end = r_src.start + r_src.length
            if r_start < src_end_offset and r_end > src_start:
                overlapping_vp.append(i)
                
        if overlapping_vp:
            min_out_start = min(self.current_result_vp.output_ranges[idx].start for idx in overlapping_vp)
            max_out_end = max(self.current_result_vp.output_ranges[idx].start + self.current_result_vp.output_ranges[idx].length for idx in overlapping_vp)
            
            cn_word = self.txt_input.get("1.0", "end-1c")[src_start : src_end_offset]
            
            # Đồng bộ tô màu 3 ô
            r_src = CharRange(src_start, src_length)
            r_out = CharRange(min_out_start, max_out_end - min_out_start)
            self.highlight_all_textboxes(r_src, r_out)
            
            # Cập nhật thông tin chi tiết từ
            self.selected_chinese_word = cn_word
            self.lbl_selected_cn.configure(text=f"Chữ Hán: {cn_word}")
            
            hv_list = [self.translator.han_viet_char(ch) for ch in cn_word]
            self.lbl_selected_hv.configure(text=f"Hán Việt: {' '.join(hv_list)}")
            
            source_dict, current_val = self.lookup_word_sources(cn_word)
            self.selected_source_dict = source_dict
            self.lbl_source_dict.configure(text=f"Nguồn từ điển: {source_dict}")
            
            self.entry_meaning.delete(0, "end")
            self.entry_meaning.insert(0, current_val)

    def highlight_all_textboxes(self, r_src, r_out):
        # Reset các tag highlight cũ
        self.txt_input._textbox.tag_remove("highlight", "1.0", "end")
        self.txt_output._textbox.tag_remove("highlight", "1.0", "end")
        self.txt_han_viet._textbox.tag_remove("highlight", "1.0", "end")
        
        # 1. Tô sáng ô tiếng Trung gốc
        src_start = f"1.0 + {r_src.start} chars"
        src_end = f"1.0 + {r_src.start + r_src.length} chars"
        self.txt_input._textbox.tag_add("highlight", src_start, src_end)
        self.txt_input._textbox.see(src_start)
        
        # 2. Tô sáng ô VietPhrase dịch nghĩa
        out_start = f"1.0 + {r_out.start} chars"
        out_end = f"1.0 + {r_out.start + r_out.length} chars"
        self.txt_output._textbox.tag_add("highlight", out_start, out_end)
        self.txt_output._textbox.see(out_start)
        
        # 3. Tô sáng ô Hán Việt tương ứng
        if self.current_result_hv:
            hv_start_offset = -1
            hv_end_offset = -1
            for r_hv_src, r_hv_out in zip(self.current_result_hv.source_ranges, self.current_result_hv.output_ranges):
                # Kiểm tra giao thoa khoảng chữ Hán
                if r_src.start <= r_hv_src.start < r_src.start + r_src.length:
                    if hv_start_offset == -1 or r_hv_out.start < hv_start_offset:
                        hv_start_offset = r_hv_out.start
                    if hv_end_offset == -1 or r_hv_out.start + r_hv_out.length > hv_end_offset:
                        hv_end_offset = r_hv_out.start + r_hv_out.length
                        
            if hv_start_offset != -1 and hv_end_offset != -1:
                hv_start_idx = f"1.0 + {hv_start_offset} chars"
                hv_end_idx = f"1.0 + {hv_end_offset} chars"
                self.txt_han_viet._textbox.tag_add("highlight", hv_start_idx, hv_end_idx)
                self.txt_han_viet._textbox.see(hv_start_idx)
                
        # Cấu hình phong cách màu nền nổi bật
        self.txt_input._textbox.tag_config("highlight", background="#4a154b", foreground="#ffffff")
        self.txt_output._textbox.tag_config("highlight", background="#4a154b", foreground="#ffffff")
        self.txt_han_viet._textbox.tag_config("highlight", background="#4a154b", foreground="#ffffff")

    def lookup_word_sources(self, cn_text):
        if cn_text in self.translator._names:
            return "Names.txt", self.translator._names[cn_text]
        elif cn_text in self.translator._vp_only:
            return "VietPhrase.txt", self.translator._vp_only[cn_text]
        elif cn_text in self.translator._han_viet:
            return "ChinesePhienAmWords.txt", self.translator._han_viet[cn_text]
        elif self.translator._luat_nhan_engine:
            if cn_text in self.translator._luat_nhan_raw:
                return "LuatNhan.txt", self.translator._luat_nhan_raw[cn_text]
        return "Không có sẵn trong từ điển (Dịch tự động Hán Việt)", ""

    # Các hộp thoại bật lên từ phím tắt / double click
    def open_edit_dialog_for(self, cn_word, dict_type):
        if not cn_word:
            return
            
        current_val = ""
        title = ""
        
        if dict_type == "vietphrase":
            current_val = self.translator._vp_only.get(cn_word, "")
            title = "Cập nhật VietPhrase"
            def save_cb(new_val):
                self.translator.add_or_update_vietphrase(cn_word, new_val)
                self.translate_text()
                self.reselect_word_by_key(cn_word)
                messagebox.showinfo("Thành công", f"Đã lưu VietPhrase: {cn_word} = {new_val}")
        elif dict_type == "names":
            current_val = self.translator._names.get(cn_word, "")
            title = "Cập nhật Tên (Names)"
            def save_cb(new_val):
                self.translator.add_or_update_name(cn_word, new_val)
                self.translate_text()
                self.reselect_word_by_key(cn_word)
                messagebox.showinfo("Thành công", f"Đã lưu Names: {cn_word} = {new_val}")
        elif dict_type == "han_viet":
            current_val = self.translator._han_viet.get(cn_word, "")
            title = "Cập nhật Phiên Âm Hán Việt"
            def save_cb(new_val):
                self.translator.add_or_update_han_viet(cn_word, new_val)
                self.translate_text()
                self.reselect_word_by_key(cn_word)
                messagebox.showinfo("Thành công", f"Đã lưu Phiên Âm: {cn_word} = {new_val}")
        else:
            return
            
        EditWordDialog(self, title, cn_word, current_val, save_cb)

    def reselect_word_by_key(self, cn_word):
        if not self.current_result_vp:
            return
        input_text = self.txt_input.get("1.0", "end-1c")
        start_pos = input_text.find(cn_word)
        if start_pos != -1:
            matched_idx = -1
            for i, r_src in enumerate(self.current_result_vp.source_ranges):
                if r_src.start <= start_pos < r_src.start + r_src.length:
                    matched_idx = i
                    break
            if matched_idx != -1:
                r_src = self.current_result_vp.source_ranges[matched_idx]
                r_out = self.current_result_vp.output_ranges[matched_idx]
                self.highlight_all_textboxes(r_src, r_out)

    # Các nút cập nhật nhanh từ dưới cùng
    def update_vietphrase_word(self):
        if not self.selected_chinese_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng click chọn một từ ở ô kết quả trước!")
            return
        meaning = self.entry_meaning.get().strip()
        if not meaning:
            messagebox.showwarning("Cảnh báo", "Nghĩa dịch không được rỗng!")
            return
            
        self.translator.add_or_update_vietphrase(self.selected_chinese_word, meaning)
        self.lbl_source_dict.configure(text="Nguồn từ điển: VietPhrase.txt")
        self.selected_source_dict = "VietPhrase.txt"
        
        self.translate_text()
        messagebox.showinfo("Thành công", f"Đã lưu '{self.selected_chinese_word}' vào VietPhrase.txt với nghĩa '{meaning}'")

    def update_name_word(self):
        if not self.selected_chinese_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng click chọn một từ ở ô kết quả trước!")
            return
        meaning = self.entry_meaning.get().strip()
        if not meaning:
            messagebox.showwarning("Cảnh báo", "Tên dịch không được rỗng!")
            return
            
        self.translator.add_or_update_name(self.selected_chinese_word, meaning)
        self.lbl_source_dict.configure(text="Nguồn từ điển: Names.txt")
        self.selected_source_dict = "Names.txt"
        
        self.translate_text()
        messagebox.showinfo("Thành công", f"Đã lưu '{self.selected_chinese_word}' vào Names.txt với tên dịch '{meaning}'")

    def update_phien_am_word(self):
        if not self.selected_chinese_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng click chọn một từ ở ô kết quả trước!")
            return
        meaning = self.entry_meaning.get().strip()
        if not meaning:
            messagebox.showwarning("Cảnh báo", "Phiên âm không được rỗng!")
            return
            
        self.translator.add_or_update_han_viet(self.selected_chinese_word, meaning)
        self.lbl_source_dict.configure(text="Nguồn từ điển: ChinesePhienAmWords.txt")
        self.selected_source_dict = "ChinesePhienAmWords.txt"
        
        self.translate_text()
        messagebox.showinfo("Thành công", f"Đã lưu phiên âm '{self.selected_chinese_word}' -> '{meaning}'")

    def delete_word_action(self):
        if not self.selected_chinese_word:
            messagebox.showwarning("Cảnh báo", "Vui lòng click chọn một từ ở ô kết quả trước!")
            return
            
        confirm = messagebox.askyesno(
            "Xác nhận xóa", 
            f"Bạn có chắc muốn xóa từ '{self.selected_chinese_word}' khỏi tất cả các từ điển đang nạp?"
        )
        if not confirm:
            return
            
        deleted_files = []
        if self.translator.delete_name(self.selected_chinese_word):
            deleted_files.append("Names.txt")
        if self.translator.delete_vietphrase(self.selected_chinese_word):
            deleted_files.append("VietPhrase.txt")
        if self.translator.delete_han_viet(self.selected_chinese_word):
            deleted_files.append("ChinesePhienAmWords.txt")
        if self.translator.delete_luat_nhan(self.selected_chinese_word):
            deleted_files.append("LuatNhan.txt")
            
        if deleted_files:
            self.lbl_source_dict.configure(text="Nguồn từ điển: Đã xóa")
            self.entry_meaning.delete(0, "end")
            self.selected_chinese_word = None
            
            self.translate_text()
            messagebox.showinfo("Thành công", f"Đã xóa hoàn toàn từ này khỏi các tệp từ điển: {', '.join(deleted_files)}")
        else:
            messagebox.showinfo("Thông báo", "Không tìm thấy từ này trong bất kỳ từ điển nào để xóa.")

    # ── Tab 2: Quản Lý Từ Điển (Dictionary Manager) ──

    def build_dict_manager_tab(self):
        self.tab_dict_manager.grid_rowconfigure(0, weight=1)
        self.tab_dict_manager.grid_columnconfigure(0, weight=3) # Cột hiển thị bảng tìm kiếm
        self.tab_dict_manager.grid_columnconfigure(1, weight=2) # Cột form chỉnh sửa chi tiết
        
        # BẢNG TÌM KIẾM BÊN TRÁI
        left_panel = ctk.CTkFrame(self.tab_dict_manager)
        left_panel.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        left_panel.grid_rowconfigure(0, weight=0) # Controls tìm kiếm
        left_panel.grid_rowconfigure(1, weight=1) # Bảng Treeview hiển thị dữ liệu
        left_panel.grid_columnconfigure(0, weight=1)
        
        # Khung công cụ tìm kiếm
        search_bar = ctk.CTkFrame(left_panel, fg_color="transparent")
        search_bar.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        
        lbl_sel_dict = ctk.CTkLabel(search_bar, text="Chọn từ điển:")
        lbl_sel_dict.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        
        self.combo_mgr_dict = ctk.CTkOptionMenu(
            search_bar,
            values=["VietPhrase", "Names", "Phiên Âm Hán Việt", "Luật Nhân"],
            command=self.on_mgr_dict_change,
            width=150
        )
        self.combo_mgr_dict.grid(row=0, column=1, padx=5, pady=5)
        
        lbl_keyword = ctk.CTkLabel(search_bar, text="Từ khóa:")
        lbl_keyword.grid(row=0, column=2, padx=(15, 5), pady=5, sticky="w")
        
        self.entry_mgr_search = ctk.CTkEntry(search_bar, placeholder_text="Nhập chữ Hán hoặc Nghĩa dịch...", width=200)
        self.entry_mgr_search.grid(row=0, column=3, padx=5, pady=5)
        self.entry_mgr_search.bind("<Return>", lambda e: self.search_dictionary())
        
        btn_mgr_search = ctk.CTkButton(search_bar, text="Tìm kiếm", width=80, command=self.search_dictionary)
        btn_mgr_search.grid(row=0, column=4, padx=5, pady=5)
        
        btn_mgr_reset = ctk.CTkButton(
            search_bar, 
            text="Làm mới", 
            width=80, 
            fg_color="#5c677d",
            hover_color="#495057",
            command=self.reset_dictionary_view
        )
        btn_mgr_reset.grid(row=0, column=5, padx=5, pady=5)
        
        # Khung chứa Treeview + Scrollbar
        tree_frame = ctk.CTkFrame(left_panel)
        tree_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        tree_frame.grid_rowconfigure(0, weight=1)
        tree_frame.grid_columnconfigure(0, weight=1)
        
        scrollbar_y = ttk.Scrollbar(tree_frame, orient="vertical")
        scrollbar_y.grid(row=0, column=1, sticky="ns")
        
        # Tạo bảng Treeview và style theo theme tối
        self.tree_dict = ttk.Treeview(
            tree_frame, 
            columns=("Key", "Value"), 
            show="headings", 
            yscrollcommand=scrollbar_y.set
        )
        self.tree_dict.heading("Key", text="Từ gốc (Chữ Hán / Pattern)")
        self.tree_dict.heading("Value", text="Nghĩa dịch (Template / Value)")
        self.tree_dict.column("Key", width=180, anchor="w")
        self.tree_dict.column("Value", width=250, anchor="w")
        self.tree_dict.grid(row=0, column=0, sticky="nsew")
        
        scrollbar_y.config(command=self.tree_dict.yview)
        self.tree_dict.bind("<<TreeviewSelect>>", self.on_tree_select)
        
        # FORM CHỈNH SỬA CHI TIẾT BÊN PHẢI
        right_panel = ctk.CTkFrame(self.tab_dict_manager)
        right_panel.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        right_panel.grid_columnconfigure(0, weight=1)
        
        lbl_form_title = ctk.CTkLabel(right_panel, text="Quản Lý Bản Ghi Từ Điển", font=("Helvetica", 16, "bold"), text_color="#a2d2ff")
        lbl_form_title.pack(padx=10, pady=15)
        
        # Dòng nhập Chữ Hán/Khóa
        key_input_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        key_input_frame.pack(fill="x", padx=20, pady=5)
        lbl_mgr_key = ctk.CTkLabel(key_input_frame, text="Từ gốc / Chữ Hán / Pattern:", anchor="w")
        lbl_mgr_key.pack(fill="x", pady=2)
        self.entry_mgr_key = ctk.CTkEntry(key_input_frame, font=("Helvetica", 13))
        self.entry_mgr_key.pack(fill="x", pady=2)
        
        # Dòng nhập Nghĩa/Giá trị dịch
        val_input_frame = ctk.CTkFrame(right_panel, fg_color="transparent")
        val_input_frame.pack(fill="x", padx=20, pady=5)
        lbl_mgr_val = ctk.CTkLabel(val_input_frame, text="Nghĩa dịch / Template:", anchor="w")
        lbl_mgr_val.pack(fill="x", pady=2)
        self.entry_mgr_val = ctk.CTkEntry(val_input_frame, font=("Helvetica", 13))
        self.entry_mgr_val.pack(fill="x", pady=2)
        
        # Nhãn hiển thị trạng thái
        self.lbl_mgr_info = ctk.CTkLabel(
            right_panel, 
            text="Chọn hoặc điền thông tin để Thêm/Sửa/Xóa.\nBất kỳ thay đổi nào cũng ghi đè file trên đĩa ngay lập tức.",
            font=("Helvetica", 11, "italic"),
            text_color="#888888"
        )
        self.lbl_mgr_info.pack(padx=20, pady=20)
        
        # Lưới các nút quản lý
        action_grid = ctk.CTkFrame(right_panel, fg_color="transparent")
        action_grid.pack(fill="x", padx=20, pady=10)
        action_grid.grid_columnconfigure((0, 1), weight=1)
        action_grid.grid_rowconfigure((0, 1), weight=1)
        
        self.btn_mgr_add = ctk.CTkButton(
            action_grid, 
            text="Thêm Mới", 
            fg_color="#2a9d8f", 
            hover_color="#21867a",
            font=("Helvetica", 12, "bold"),
            command=self.mgr_add_entry
        )
        self.btn_mgr_add.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        
        self.btn_mgr_update = ctk.CTkButton(
            action_grid, 
            text="Cập Nhật", 
            fg_color="#e9c46a", 
            hover_color="#dfb448",
            text_color="#1e1e1e",
            font=("Helvetica", 12, "bold"),
            command=self.mgr_update_entry
        )
        self.btn_mgr_update.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        
        self.btn_mgr_delete = ctk.CTkButton(
            action_grid, 
            text="Xóa Khỏi Tệp", 
            fg_color="#e76f51", 
            hover_color="#d65a3d",
            font=("Helvetica", 12, "bold"),
            command=self.mgr_delete_entry
        )
        self.btn_mgr_delete.grid(row=1, column=0, padx=5, pady=5, sticky="nsew")
        
        self.btn_mgr_clear = ctk.CTkButton(
            action_grid, 
            text="Làm Trống Form", 
            fg_color="#5c677d", 
            hover_color="#495057",
            font=("Helvetica", 12, "bold"),
            command=self.mgr_clear_form
        )
        self.btn_mgr_clear.grid(row=1, column=1, padx=5, pady=5, sticky="nsew")
        
        # Load dữ liệu mặc định ban đầu sau khi UI dựng xong
        self.after(200, self.reset_dictionary_view)

    # ── Logic Tab Quản Lý Từ Điển ──────────────

    def on_mgr_dict_change(self, value):
        self.mgr_clear_form()
        self.reset_dictionary_view()

    def reset_dictionary_view(self):
        self.entry_mgr_search.delete(0, "end")
        self.load_mgr_entries()

    def load_mgr_entries(self, query=None):
        for item in self.tree_dict.get_children():
            self.tree_dict.delete(item)
            
        dict_type = self.combo_mgr_dict.get()
        
        if dict_type == "VietPhrase":
            target_dict = self.translator._vp_only
        elif dict_type == "Names":
            target_dict = self.translator._names
        elif dict_type == "Phiên Âm Hán Việt":
            target_dict = self.translator._han_viet
        elif dict_type == "Luật Nhân":
            target_dict = self.translator._luat_nhan_raw
        else:
            return
            
        count = 0
        max_rows = 200
        query_lower = query.lower() if query else None
        
        for k, v in target_dict.items():
            if query_lower:
                if query_lower not in k.lower() and query_lower not in v.lower():
                    continue
                    
            self.tree_dict.insert("", "end", values=(k, v))
            count += 1
            if count >= max_rows:
                break
                
        self.lbl_mgr_info.configure(text=f"Đã nạp {count} dòng kết quả từ từ điển {dict_type}.")

    def search_dictionary(self):
        query = self.entry_mgr_search.get().strip()
        if not query:
            self.reset_dictionary_view()
            return
        self.load_mgr_entries(query)

    def on_tree_select(self, event):
        selected = self.tree_dict.selection()
        if not selected:
            return
        item_data = self.tree_dict.item(selected[0])
        values = item_data.get("values", ["", ""])
        
        self.entry_mgr_key.delete(0, "end")
        self.entry_mgr_key.insert(0, values[0])
        
        self.entry_mgr_val.delete(0, "end")
        self.entry_mgr_val.insert(0, values[1])

    def mgr_clear_form(self):
        self.entry_mgr_key.delete(0, "end")
        self.entry_mgr_val.delete(0, "end")

    def mgr_add_entry(self):
        key = self.entry_mgr_key.get().strip()
        val = self.entry_mgr_val.get().strip()
        if not key or not val:
            messagebox.showwarning("Cảnh báo", "Vui lòng điền đầy đủ cả Từ gốc và Nghĩa dịch!")
            return
            
        dict_type = self.combo_mgr_dict.get()
        
        target_dict = None
        if dict_type == "VietPhrase":
            target_dict = self.translator._vp_only
        elif dict_type == "Names":
            target_dict = self.translator._names
        elif dict_type == "Phiên Âm Hán Việt":
            target_dict = self.translator._han_viet
        elif dict_type == "Luật Nhân":
            target_dict = self.translator._luat_nhan_raw
            
        if target_dict and key in target_dict:
            overwrite = messagebox.askyesno(
                "Từ đã tồn tại", 
                f"Khóa '{key}' đã tồn tại trong từ điển {dict_type}.\nBạn có muốn cập nhật nó với nghĩa dịch mới?"
            )
            if not overwrite:
                return
                
        if dict_type == "VietPhrase":
            self.translator.add_or_update_vietphrase(key, val)
        elif dict_type == "Names":
            self.translator.add_or_update_name(key, val)
        elif dict_type == "Phiên Âm Hán Việt":
            self.translator.add_or_update_han_viet(key, val)
        elif dict_type == "Luật Nhân":
            self.translator.add_or_update_luat_nhan(key, val)
            
        messagebox.showinfo("Thành công", f"Đã lưu từ mới '{key}' -> '{val}' vào {dict_type}")
        self.reset_dictionary_view()
        self.mgr_clear_form()
        self.update_settings_stats()

    def mgr_update_entry(self):
        key = self.entry_mgr_key.get().strip()
        val = self.entry_mgr_val.get().strip()
        if not key or not val:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn hoặc nhập đầy đủ cả Từ gốc và Nghĩa dịch!")
            return
            
        dict_type = self.combo_mgr_dict.get()
        
        if dict_type == "VietPhrase":
            self.translator.add_or_update_vietphrase(key, val)
        elif dict_type == "Names":
            self.translator.add_or_update_name(key, val)
        elif dict_type == "Phiên Âm Hán Việt":
            self.translator.add_or_update_han_viet(key, val)
        elif dict_type == "Luật Nhân":
            self.translator.add_or_update_luat_nhan(key, val)
            
        messagebox.showinfo("Thành công", f"Đã cập nhật từ '{key}' -> '{val}' trong {dict_type}")
        self.reset_dictionary_view()
        self.mgr_clear_form()
        self.update_settings_stats()

    def mgr_delete_entry(self):
        key = self.entry_mgr_key.get().strip()
        if not key:
            messagebox.showwarning("Cảnh báo", "Vui lòng chọn từ cần xóa từ bảng hoặc nhập vào ô Từ gốc!")
            return
            
        dict_type = self.combo_mgr_dict.get()
        confirm = messagebox.askyesno(
            "Xác nhận xóa", 
            f"Bạn có chắc muốn xóa từ '{key}' khỏi từ điển {dict_type}?"
        )
        if not confirm:
            return
            
        deleted = False
        if dict_type == "VietPhrase":
            deleted = self.translator.delete_vietphrase(key)
        elif dict_type == "Names":
            deleted = self.translator.delete_name(key)
        elif dict_type == "Phiên Âm Hán Việt":
            deleted = self.translator.delete_han_viet(key)
        elif dict_type == "Luật Nhân":
            deleted = self.translator.delete_luat_nhan(key)
            
        if deleted:
            messagebox.showinfo("Thành công", f"Đã xóa thành công từ '{key}' khỏi từ điển {dict_type}")
            self.reset_dictionary_view()
            self.mgr_clear_form()
            self.update_settings_stats()
        else:
            messagebox.showinfo("Thông báo", f"Không tìm thấy từ '{key}' trong từ điển {dict_type} để xóa.")

    # ── Tab 3: Cài Đặt (Settings) ─────────────

    def build_settings_tab(self):
        self.tab_settings.grid_columnconfigure(0, weight=1)
        self.tab_settings.grid_rowconfigure(0, weight=1)
        
        scrollable_container = ctk.CTkScrollableFrame(self.tab_settings)
        scrollable_container.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)
        scrollable_container.grid_columnconfigure(0, weight=1)
        
        # Khung Giao Diện
        lbl_sec_ui = ctk.CTkLabel(scrollable_container, text="Thiết Lập Giao Diện & Hiển Thị", font=("Helvetica", 16, "bold"), anchor="w", text_color="#a2d2ff")
        lbl_sec_ui.pack(fill="x", padx=15, pady=(15, 5))
        
        ui_box = ctk.CTkFrame(scrollable_container)
        ui_box.pack(fill="x", padx=15, pady=5)
        
        # Hàng Theme
        theme_row = ctk.CTkFrame(ui_box, fg_color="transparent")
        theme_row.pack(fill="x", padx=15, pady=8)
        lbl_theme = ctk.CTkLabel(theme_row, text="Chế độ hiển thị:")
        lbl_theme.pack(side="left", padx=5)
        self.combo_theme = ctk.CTkOptionMenu(
            theme_row, 
            values=["Dark", "Light", "System"],
            command=self.change_theme
        )
        self.combo_theme.pack(side="right", padx=5)
        self.combo_theme.set("Dark")
        
        # Hàng Font Size
        font_row = ctk.CTkFrame(ui_box, fg_color="transparent")
        font_row.pack(fill="x", padx=15, pady=8)
        self.lbl_font_size = ctk.CTkLabel(font_row, text=f"Kích thước chữ biên soạn: {self.font_size}px")
        self.lbl_font_size.pack(side="left", padx=5)
        
        self.slider_font = ctk.CTkSlider(
            font_row, 
            from_=10, 
            to=28, 
            number_of_steps=18,
            command=self.change_font_size
        )
        self.slider_font.pack(side="right", padx=5, fill="x", expand=True)
        self.slider_font.set(self.font_size)
        
        # Khung Thống Kê
        lbl_sec_stats = ctk.CTkLabel(scrollable_container, text="Dữ Liệu Từ Điển Hệ Thống", font=("Helvetica", 16, "bold"), anchor="w", text_color="#a2d2ff")
        lbl_sec_stats.pack(fill="x", padx=15, pady=(20, 5))
        
        stats_box = ctk.CTkFrame(scrollable_container)
        stats_box.pack(fill="x", padx=15, pady=5)
        
        self.lbl_stat_vp = ctk.CTkLabel(stats_box, text="- Từ điển VietPhrase (VietPhrase.txt): --", anchor="w")
        self.lbl_stat_vp.pack(fill="x", padx=15, pady=4)
        
        self.lbl_stat_names = ctk.CTkLabel(stats_box, text="- Từ điển Tên Riêng (Names.txt): --", anchor="w")
        self.lbl_stat_names.pack(fill="x", padx=15, pady=4)
        
        self.lbl_stat_pa = ctk.CTkLabel(stats_box, text="- Phiên âm Hán Việt đơn (ChinesePhienAmWords.txt): --", anchor="w")
        self.lbl_stat_pa.pack(fill="x", padx=15, pady=4)
        
        self.lbl_stat_ln = ctk.CTkLabel(stats_box, text="- Quy tắc Luật Nhân (LuatNhan.txt): --", anchor="w")
        self.lbl_stat_ln.pack(fill="x", padx=15, pady=4)
        
        # Cập nhật số liệu ban đầu
        self.update_settings_stats()
        
        # Khung Hướng Dẫn Sử Dụng
        lbl_sec_help = ctk.CTkLabel(scrollable_container, text="Hướng Dẫn Vận Hành", font=("Helvetica", 16, "bold"), anchor="w", text_color="#a2d2ff")
        lbl_sec_help.pack(fill="x", padx=15, pady=(20, 5))
        
        help_box = ctk.CTkFrame(scrollable_container)
        help_box.pack(fill="x", padx=15, pady=(5, 20))
        
        guide_lines = (
            "📌 BẮT ĐẦU DỊCH:\n"
            "   1. Nhập hoặc dán chữ Hán vào ô trái (Trung) tại Tab [Dịch Thuật].\n"
            "   2. Bấm [DỊCH] hoặc tổ hợp phím tắt Ctrl+Enter.\n\n"
            "📌 CỰC KỲ DỄ SỬ DỤNG - PHÍM TẮT DIỆU KỲ (QuickTranslator Hotkeys):\n"
            "   Quét chọn khối văn bản HOẶC click chuột vào từ cần hiệu chỉnh ở bất kỳ khung kết quả nào:\n"
            "   - Nhấn phím 'v' hoặc Nhấp đúp vào ô VietPhrase: Mở hộp thoại sửa/thêm VietPhrase.\n"
            "   - Nhấn phím 'n' hoặc Nhấp đúp vào ô Trung gốc: Mở hộp thoại sửa/thêm Tên riêng (Names.txt).\n"
            "   - Nhấn phím 'p' hoặc Nhấp đúp vào ô Hán Việt: Mở hộp thoại sửa/thêm Phiên âm Hán Việt.\n"
            "   * Sau khi nhấn Enter trong hộp thoại, kết quả sẽ tự động lưu và làm mới bản dịch ngay lập tức!\n\n"
            "📌 QUÉT CHỌN GỘP TỪ TỰ DO (Multi-word drag-selection):\n"
            "   - Nếu bạn quét chọn (bôi đen kéo chuột) qua nhiều cụm từ dịch khác nhau,\n"
            "     hệ thống sẽ tự động gộp và tìm ra cụm chữ Hán lớn tương ứng (ví dụ: gộp 2 từ ở 2 vp khác nhau)\n"
            "     để giúp bạn tạo thành cụm VietPhrase hoặc Name mới cực kỳ chính xác!\n\n"
            "📌 ĐỒNG BỘ BA KHUNG (Triple-sync):\n"
            "   - Bấm hoặc bôi đen văn bản ở bất kỳ khung nào, hệ thống sẽ tự động tô màu và cuộn\n"
            "     đồng bộ khoảng ký tự đó trên cả 3 khung (Trung - VietPhrase - Hán Việt)!\n"
        )
        lbl_guide = ctk.CTkLabel(help_box, text=guide_lines, justify="left", anchor="w", font=("Helvetica", 12))
        lbl_guide.pack(fill="x", padx=15, pady=10)

    def update_settings_stats(self):
        if hasattr(self, "lbl_stat_vp") and self.lbl_stat_vp:
            self.lbl_stat_vp.configure(text=f"- Từ điển VietPhrase (VietPhrase.txt): {len(self.translator._vp_only):,} từ cụm")
        if hasattr(self, "lbl_stat_names") and self.lbl_stat_names:
            self.lbl_stat_names.configure(text=f"- Từ điển Tên Riêng (Names.txt): {len(self.translator._names):,} tên riêng")
        if hasattr(self, "lbl_stat_pa") and self.lbl_stat_pa:
            self.lbl_stat_pa.configure(text=f"- Phiên âm Hán Việt đơn (ChinesePhienAmWords.txt): {len(self.translator._han_viet):,} chữ")
        if hasattr(self, "lbl_stat_ln") and self.lbl_stat_ln:
            self.lbl_stat_ln.configure(text=f"- Quy tắc Luật Nhân (LuatNhan.txt): {len(self.translator._luat_nhan_raw):,} biểu thức luật")

    def change_theme(self, mode):
        ctk.set_appearance_mode(mode.lower())

    def change_font_size(self, val):
        self.font_size = int(val)
        self.lbl_font_size.configure(text=f"Kích thước chữ biên soạn: {self.font_size}px")
        self.txt_input.configure(font=("Helvetica", self.font_size))
        self.txt_output.configure(font=("Helvetica", self.font_size))
        self.txt_han_viet.configure(font=("Helvetica", self.font_size))

    # ── Mở File & Lưu File ─────────────────────

    def open_file(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Text files", "*.txt"), ("HTML files", "*.html"), ("All files", "*.*")]
        )
        if not file_path:
            return
            
        try:
            encodings = ["utf-8", "gb18030", "gbk", "utf-16", "replace"]
            content = None
            for enc in encodings:
                try:
                    with open(file_path, "r", encoding=enc) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is not None:
                self.txt_input.delete("1.0", "end")
                self.txt_input.insert("1.0", content)
                self.translate_text()
            else:
                messagebox.showerror("Lỗi", "Không thể đọc tệp tin bằng bất cứ bảng mã thông dụng nào.")
        except Exception as e:
            messagebox.showerror("Lỗi", f"Có lỗi xảy ra khi đọc tệp: {e}")

    def save_translation(self):
        output_text = self.txt_output.get("1.0", "end-1c").strip()
        if not output_text:
            messagebox.showwarning("Cảnh báo", "Bản dịch hiện tại đang rỗng!")
            return
            
        file_path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text file", "*.txt"), ("All files", "*.*")]
        )
        if not file_path:
            return
            
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(output_text)
            messagebox.showinfo("Thành công", f"Bản dịch đã được lưu tại: {file_path}")
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể ghi bản dịch ra tệp: {e}")

if __name__ == "__main__":
    app = PyQTransApp()
    app.mainloop()
