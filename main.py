#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import time
import threading
import webbrowser

def start_web_app():
    print("====================================================")
    print("  PyQTrans Web v2.0 - Khoi dong may chu dich thuat   ")
    print("====================================================")
    print("Dang khoi dong may chu tai dia chi http://127.0.0.1:8000 ...")

    # Mo trinh duyet web tu dong sau 1.5 giay de cho may chu khoi dong
    def open_browser():
        time.sleep(1.5)
        print("\n[He thong] Dang tu dong mo trinh duyet web...")
        try:
            webbrowser.open("http://127.0.0.1:8000")
        except Exception as e:
            print(f"[Canh bao] Khong the tu dong mo trinh duyet: {e}")
            print("Vui long truy cap thu cong dia chi: http://127.0.0.1:8000")

    threading.Thread(target=open_browser, daemon=True).start()

    try:
        import uvicorn
        # Chay may chu uvicorn
        uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)
    except ImportError:
        print("Loi: Chua cai dat thu vien 'uvicorn' hoac 'fastapi'.")
        print("Vui loi chay lenh sau de cai dat: pip install fastapi uvicorn")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[He thong] Da dung may chu dich thuat.")

if __name__ == "__main__":
    start_web_app()
