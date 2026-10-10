import os
import sys
import platform
import subprocess
import urllib.request

def _fetch_image_bytes(url: str, timeout: int = 12) -> bytes:
    """Baixa bytes de uma URL de imagem usando headers de navegador.
    Necessário para CDNs como o YouTube que bloqueiam requisições sem User-Agent."""
    req = urllib.request.Request(
        url,
        headers={
            'User-Agent': (
                'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/125.0.0.0 Safari/537.36'
            ),
            'Accept': 'image/avif,image/webp,image/apng,image/*,*/*;q=0.8',
            'Accept-Language': 'pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7',
            'Referer': 'https://www.youtube.com/',
        }
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def open_file_folder(file_path):
    if not file_path:
        return
    dir_path = os.path.dirname(file_path) if os.path.isfile(file_path) or '.' in os.path.basename(file_path) else file_path
    if not os.path.exists(dir_path):
        return
    try:
        sys_name = platform.system()
        if sys_name == "Windows":
            os.startfile(dir_path)
        elif sys_name == "Darwin":
            subprocess.run(["open", dir_path])
        else:
            subprocess.run(["xdg-open", dir_path])
    except Exception as e:
        print(f"[Offstream] Erro ao abrir pasta: {e}")


def format_duration(dur_secs):
    if not dur_secs:
        return ""
    try:
        dur_secs = int(dur_secs)
        m, s = divmod(dur_secs, 60)
        h, m = divmod(m, 60)
        return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
    except (ValueError, TypeError):
        return ""


class MyLogger:
    """Logger do yt-dlp que mostra o erro real e guarda o último erro."""

    def __init__(self):
        self.last_error = ""

    def debug(self, msg):
        pass

    def warning(self, msg):
        # O aviso de "JavaScript runtime" aparece sempre e só polui o terminal
        if msg and "javascript runtime" not in str(msg).lower():
            print(f"[yt-dlp] Aviso: {msg}")

    def error(self, msg):
        self.last_error = str(msg)
        print(f"Error: {msg}")
        if "unavailable" in self.last_error.lower() or "not available" in self.last_error.lower():
            print("[Offstream] ⚠️ O yt-dlp reportou o vídeo como indisponível (veja a mensagem acima).")