"""Teachable Machine + 開發板 互動介面(印出類別名稱與信心度)
安裝:pip install tensorflow tf_keras opencv-python pillow pyserial
"""
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2
import numpy as np
import serial
from serial.tools import list_ports
from PIL import Image, ImageOps, ImageTk
from tf_keras.models import load_model


def lcd_text(s):
    """LCD 1602 只能顯示 ASCII,非 ASCII 字元(如中文)換成 ?,並限制 16 字元"""
    return "".join(c if 32 <= ord(c) < 127 else "?" for c in s)[:16]


class App:
    def __init__(self, root):
        self.root = root
        root.title("視覺辨識專案")
        self.model = self.ser = self.cam = None
        self.labels = []
        self.last = None  # 最新一次辨識結果 (類別名稱, 信心度)

        bar = ttk.Frame(root, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="載入模型", command=self.load).pack(side="left")
        self.port = ttk.Combobox(bar, width=14, state="readonly",
                                 postcommand=self.refresh)
        self.port.pack(side="left", padx=4)
        ttk.Button(bar, text="連接 開發板", command=self.connect).pack(side="left")
        ttk.Button(bar, text="開/關鏡頭", command=self.toggle_cam).pack(side="left", padx=4)
        ttk.Button(bar, text="匯入圖片", command=self.open_image).pack(side="left")
        self.view = ttk.Label(root, text="請先載入模型", anchor="center")
        self.view.pack(padx=8)
        self.result = ttk.Label(root, text="—", font=("", 24, "bold"))
        self.result.pack()
        self.log = tk.Listbox(root, height=6)
        self.log.pack(fill="x", padx=8, pady=8)
        self.refresh()
        self.tick()

    def say(self, text):
        line = time.strftime("%H:%M:%S ") + text
        self.log.insert(0, line)
        self.log.delete(100, "end")
        print(line)  # 同時印到終端機

    def refresh(self):
        self.port["values"] = [p.device for p in list_ports.comports()]

    def load(self):
        h5 = filedialog.askopenfilename(title="選 keras_model.h5",
                                        filetypes=[("Keras", "*.h5")])
        if not h5:
            return
        txt = filedialog.askopenfilename(title="選 labels.txt",
                                         filetypes=[("Labels", "*.txt")])
        if not txt:
            return
        try:
            self.model = load_model(h5, compile=False)
            with open(txt, encoding="utf-8") as f:
                # 每行格式為「0 類別名」
                self.labels = [l.strip().split(" ", 1)[-1] for l in f if l.strip()]
            self.last = None
            self.say("模型載入完成")
        except Exception as e:
            messagebox.showerror("模型載入失敗", str(e))

    def connect(self):
        try:
            if self.ser:
                self.ser.close()
            self.ser = serial.Serial(self.port.get(), 115200, timeout=0.1,
                                     write_timeout=0.5)
            self.say("已連接 " + self.port.get())
        except Exception as e:
            self.ser = None
            messagebox.showerror("連接失敗", str(e))

    def send(self, msg):
        if self.ser:
            try:
                self.ser.write((msg + "\n").encode())
            except serial.SerialException as e:
                self.ser = None
                self.say(f"序列埠中斷:{e}")

    def report(self):
        """印出類別名稱與信心度,並送到 開發板 的 LCD(P1/P2 指令)"""
        if not self.last:
            self.say("尚無辨識結果")
            return
        name, conf = self.last
        self.say(f"類別:{name},信心度:{conf:.1%}")
        self.send("P1" + lcd_text(name))
        self.send("P2" + lcd_text(f"{conf:.1%}"))

    def toggle_cam(self):
        if self.cam:
            self.cam.release()
            self.cam = None
            return
        self.cam = cv2.VideoCapture(0)
        if not self.cam.isOpened():
            self.cam = None
            messagebox.showerror("鏡頭", "無法開啟視訊鏡頭")

    def open_image(self):
        path = filedialog.askopenfilename(
            filetypes=[("圖片", "*.jpg *.jpeg *.png *.bmp")])
        if not path:
            return
        if self.cam:
            self.toggle_cam()
        img = Image.open(path).convert("RGB")
        self.show(img)
        self.classify(img)
        self.report()  # 匯入圖片時直接印出一次結果

    def show(self, img):
        preview = img.copy()
        preview.thumbnail((560, 420))
        self.photo = ImageTk.PhotoImage(preview)
        self.view.config(image=self.photo, text="")

    def classify(self, img):
        self.last = None
        if not self.model:
            self.result.config(text="尚未載入模型")
            return
        x = np.asarray(ImageOps.fit(img, (224, 224)), np.float32) / 127.5 - 1
        p = self.model(x[None], training=False).numpy()[0]
        k = int(np.argmax(p))
        if k >= len(self.labels):
            return
        self.last = (self.labels[k], float(p[k]))
        self.result.config(text=f"{self.labels[k]}  {p[k]:.1%}")

    def read_serial(self):
        try:
            while self.ser and self.ser.in_waiting:
                msg = self.ser.readline().decode(errors="ignore").strip()
                if msg == "BTN":  # 開發板 按鈕被按下時,印出目前辨識結果
                    self.report()
        except serial.SerialException as e:
            self.ser = None
            self.say(f"序列埠中斷:{e}")

    def tick(self):
        self.read_serial()
        if self.cam:
            ok, frame = self.cam.read()
            if ok:
                img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                self.show(img)
                self.classify(img)
        self.root.after(60, self.tick)

    def close(self):
        if self.cam:
            self.cam.release()
        if self.ser:
            self.ser.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()