"""使用者手動執行的單次行情檢查，不改動常駐離線設定。"""

import os
import runpy
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "runs" / "fubon-review.local.txt"


def login_form(root):
    from tkinter import ttk

    root.title("富邦｜單次行情測試")
    panel = ttk.Frame(root, padding=22)
    panel.pack()
    ttk.Label(panel, text="已選取憑證　•　每個圓點代表一個輸入字元").grid(
        row=0, columnspan=3, sticky="w", pady=10
    )
    import tkinter as tk

    fields, labels, result, variables = [], [], [], []

    def refresh(event=None):
        for i, (field, label) in enumerate(zip(variables, labels)):
            label.configure(
                text="已填寫" if field.get() else ("用預設" if i == 2 else "待填寫")
            )
        ready = variables[0].get().strip() and variables[1].get()
        submit.configure(state="normal" if ready else "disabled")

    def confirm():
        if fields[0].get().strip() and fields[1].get():
            result.extend(field.get() for field in fields)
            root.quit()

    for i, name in enumerate(("身分證字號", "電子平台登入密碼", "憑證密碼（選填）"), 1):
        ttk.Label(panel, text=name).grid(row=i, column=0, sticky="w")
        value = tk.StringVar(master=root)
        variables.append(value)
        field = ttk.Entry(
            panel, show="●", width=26, exportselection=False, textvariable=value
        )
        field.grid(row=i, column=1, padx=12, pady=8)
        fields.append(field)
        label = ttk.Label(panel, width=7)
        label.grid(row=i, column=2)
        labels.append(label)
        value.trace_add("write", lambda *_: refresh())
    ttk.Label(panel, text="憑證使用預設密碼時請留空。按下測試才會登入。").grid(
        row=4, columnspan=3, sticky="w", pady=10
    )
    ttk.Button(panel, text="取消", command=root.quit).grid(row=5, column=0)
    submit = ttk.Button(panel, text="登入並測試行情", command=confirm)
    submit.grid(row=5, column=1, sticky="e")
    root.protocol("WM_DELETE_WINDOW", root.quit)
    root.bind("<Escape>", lambda event: root.quit())
    refresh()
    root.deiconify()
    fields[0].focus_set()
    root.mainloop()
    return result


def main():
    if (
        not sys.stdin.isatty()
        or sys.stdin is not sys.__stdin__
        or not sys.flags.isolated
    ):
        return
    if not runpy.run_path(str(ROOT / "scripts/check_fubon_offline.py"))["check"]():
        print("離線設定檢查失敗，停止。")
        return
    review = runpy.run_path(str(ROOT / "scripts/fubon_review.py"))
    refs = review["references"]()
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("START\n", encoding="ascii")

    def record(line):
        with REPORT.open("a", encoding="ascii") as out:
            print(line, file=out)
        print(line)

    print("富邦單次行情測試，僅查 2330/2317/2454/6488/8069/5347，2026-12-21 至 12-23。")
    print("憑證登入可能有交易權限。本程式不操作交易。登入資料以圓點顯示。")
    if input("確認審核通過並同意本次連線，輸入 YES，其他取消 > ") != "YES":
        record("CANCEL")
        return
    import tkinter as tk
    from tkinter import filedialog

    print("請選取憑證，再於表單輸入登入資料。")
    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
        cert = filedialog.askopenfilename(
            parent=root,
            title="選取富邦憑證檔案",
            filetypes=[("個人憑證", "*.pfx *.p12"), ("所有檔案", "*.*")],
        )
        if not cert:
            record("CANCEL")
            return
        if (
            not Path(cert).drive.endswith(":")
            or not Path(cert).is_absolute()
            or not Path(cert).is_file()
        ):
            record("PATH FAIL")
            return
        values = login_form(root)
    finally:
        root.destroy()
    if not values:
        record("CANCEL")
        return
    from fubon_neo.sdk import FubonSDK

    cert = str(Path(cert))
    sdk = FubonSDK()
    uid, password, pin = values
    values.clear()
    uid = uid.strip()
    try:
        try:
            ok = sdk.login(uid, password, cert, pin or None).is_success
        finally:
            del uid, password, cert, pin
        if not ok:
            record("LOGIN FAIL")
            return
        record("LOGIN PASS")
        sdk.init_realtime()
        record("MARKET INIT PASS")
        review["compare"](sdk.marketdata.rest_client.stock, refs, record)
    finally:
        try:
            sdk.logout()
            record("LOGOUT CALLED")
        except Exception:
            record("LOGOUT ERROR")


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                main()
            finally:
                os.chdir(ROOT)
    except (Exception, KeyboardInterrupt):
        print("已中止，請勿分享帳密或原始錯誤訊息。")
    if sys.stdin.isatty():
        input("按 Enter 關閉。")
