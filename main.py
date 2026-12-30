import os
import threading
import requests
from kivy.app import App
from kivy.clock import mainthread
from kivy.core.clipboard import Clipboard
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.utils import platform

API = "https://www.tikwm.com/api/"


def save_dir():
    if platform == "android":
        from android.storage import primary_external_storage_path
        d = os.path.join(primary_external_storage_path(), "Movies", "TikTok")
    else:
        d = os.path.expanduser("~/Videos/TikTok")
    os.makedirs(d, exist_ok=True)
    return d


def scan_file(path):
    if platform != "android":
        return
    try:
        from jnius import autoclass
        PA = autoclass("org.kivy.android.PythonActivity")
        MSC = autoclass("android.media.MediaScannerConnection")
        MSC.scanFile(PA.mActivity, [path], None, None)
    except Exception:
        pass


def download_video(url):
    r = requests.get(API, params={"url": url, "hd": 1}, timeout=30)
    j = r.json()
    if j.get("code") != 0:
        raise Exception(j.get("msg", "Invalid link"))
    d = j["data"]
    video_url = d.get("hdplay") or d.get("play")
    if video_url.startswith("/"):
        video_url = "https://www.tikwm.com" + video_url
    path = os.path.join(save_dir(), "tiktok_%s.mp4" % d["id"])
    with requests.get(video_url, stream=True, timeout=60) as v:
        v.raise_for_status()
        with open(path, "wb") as f:
            for chunk in v.iter_content(65536):
                f.write(chunk)
    scan_file(path)
    return path


class Root(BoxLayout):
    def __init__(self, **kw):
        super().__init__(orientation="vertical", padding=20, spacing=15, **kw)
        self.add_widget(Label(text="TikTok Downloader", font_size="26sp", size_hint_y=None, height=80))
        self.url = TextInput(hint_text="Paste TikTok link", multiline=False,
                             size_hint_y=None, height=120, font_size="16sp")
        self.add_widget(self.url)
        paste = Button(text="Paste", size_hint_y=None, height=110, font_size="20sp")
        paste.bind(on_release=lambda *_: setattr(self.url, "text", Clipboard.paste() or ""))
        self.add_widget(paste)
        self.btn = Button(text="Download", size_hint_y=None, height=140, font_size="24sp")
        self.btn.bind(on_release=self.start)
        self.add_widget(self.btn)
        self.status = Label(text="", font_size="16sp")
        self.add_widget(self.status)

    def start(self, *_):
        link = self.url.text.strip()
        if not link:
            self.status.text = "Paste a link first"
            return
        self.btn.disabled = True
        self.status.text = "Downloading..."
        threading.Thread(target=self.work, args=(link,), daemon=True).start()

    def work(self, link):
        try:
            path = download_video(link)
            self.done("Saved:\n" + path)
        except Exception as e:
            self.done("Error: %s" % e)

    @mainthread
    def done(self, msg):
        self.status.text = msg
        self.btn.disabled = False


class TikApp(App):
    def build(self):
        if platform == "android":
            from android.permissions import request_permissions, Permission
            request_permissions([Permission.WRITE_EXTERNAL_STORAGE,
                                 Permission.READ_EXTERNAL_STORAGE])
        return Root()


if __name__ == "__main__":
    TikApp().run()
