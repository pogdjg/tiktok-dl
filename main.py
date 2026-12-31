import os
import tempfile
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


def tmp_dir():
    return os.environ.get("ANDROID_PRIVATE") or tempfile.gettempdir()


def save_to_gallery(src, name):
    # Android 10+: MediaStore, no storage permission needed
    from jnius import autoclass
    PA = autoclass("org.kivy.android.PythonActivity")
    CV = autoclass("android.content.ContentValues")
    VM = autoclass("android.provider.MediaStore$Video$Media")
    MC = autoclass("android.provider.MediaStore$MediaColumns")
    FIS = autoclass("java.io.FileInputStream")
    FU = autoclass("android.os.FileUtils")
    res = PA.mActivity.getContentResolver()
    v = CV()
    v.put(MC.DISPLAY_NAME, name)
    v.put(MC.MIME_TYPE, "video/mp4")
    v.put(MC.RELATIVE_PATH, "Movies/TikTok")
    uri = res.insert(VM.EXTERNAL_CONTENT_URI, v)
    if uri is None:
        raise Exception("Could not create file in gallery")
    out = res.openOutputStream(uri)
    inp = FIS(src)
    FU.copy(inp, out)
    inp.close()
    out.close()
    return "Movies/TikTok/" + name


def download_video(url):
    r = requests.get(API, params={"url": url, "hd": 1}, timeout=30)
    j = r.json()
    if j.get("code") != 0:
        raise Exception(j.get("msg", "Invalid link"))
    d = j["data"]
    video_url = d.get("hdplay") or d.get("play")
    if video_url.startswith("/"):
        video_url = "https://www.tikwm.com" + video_url
    name = "tiktok_%s.mp4" % d["id"]
    if platform == "android":
        path = os.path.join(tmp_dir(), name)
    else:
        folder = os.path.expanduser("~/Videos/TikTok")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name)
    with requests.get(video_url, stream=True, timeout=60) as v:
        v.raise_for_status()
        with open(path, "wb") as f:
            for chunk in v.iter_content(65536):
                f.write(chunk)
    if platform == "android":
        try:
            return save_to_gallery(path, name)
        finally:
            try:
                os.remove(path)
            except Exception:
                pass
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
        self.status = Label(text="", font_size="18sp", halign="center", valign="middle")
        self.status.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - 20, None)))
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
            where = download_video(link)
            self.done("Done! Saved in gallery:\n" + where)
        except Exception as e:
            self.done("Error: %s" % e)

    @mainthread
    def done(self, msg):
        self.status.text = msg
        self.btn.disabled = False


class TikApp(App):
    def build(self):
        return Root()


if __name__ == "__main__":
    TikApp().run()
