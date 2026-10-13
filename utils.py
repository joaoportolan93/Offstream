import os
import sys
import platform
import subprocess
import urllib.request
import re

import logging

logger = logging.getLogger("offstream")

def _safe_print(*args, **kwargs):
    if sys.stdout is not None:
        try:
            print(*args, **kwargs)
        except Exception:
            pass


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
        logger.error(f"Erro ao abrir pasta: {e}")
        _safe_print(f"[Offstream] Erro ao abrir pasta: {e}")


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


def format_bytes(num_bytes: int) -> str:
    if not num_bytes or num_bytes <= 0:
        return "—"
    num = float(num_bytes)
    for unit in ['B', 'KB', 'MB', 'GB']:
        if num < 1024.0:
            return f"{num:.1f} {unit}"
        num /= 1024.0
    return f"{num:.1f} TB"


def format_speed(speed_bytes_sec: float) -> str:
    if not speed_bytes_sec or speed_bytes_sec <= 0:
        return "—"
    if speed_bytes_sec < 1024 * 1024:
        return f"{speed_bytes_sec / 1024:.0f} KB/s"
    return f"{speed_bytes_sec / (1024 * 1024):.1f} MB/s"


def format_eta(eta_secs: float) -> str:
    if not eta_secs or eta_secs <= 0:
        return "—"
    try:
        s = int(eta_secs)
        m, s = divmod(s, 60)
        h, m = divmod(m, 60)
        return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"
    except (ValueError, TypeError):
        return "—"


class MyLogger:
    """Logger do yt-dlp integrado ao sistema de logs do Offstream."""

    def __init__(self):
        self.last_error = ""

    def debug(self, msg):
        pass

    def warning(self, msg):
        if msg:
            logger.warning(f"[yt-dlp] {msg}")
            _safe_print(f"[yt-dlp] Aviso: {msg}")

    def error(self, msg):
        self.last_error = str(msg)
        logger.error(f"[yt-dlp] {msg}")
        _safe_print(f"Error: {msg}")
        if "unavailable" in self.last_error.lower() or "not available" in self.last_error.lower():
            logger.warning("O yt-dlp reportou o vídeo como indisponível.")
            _safe_print("[Offstream] ⚠️ O yt-dlp reportou o vídeo como indisponível.")


def is_url(text: str) -> bool:
    """Verifica se o texto informado parece ser uma URL de mídia ou web válida."""
    if not text:
        return False
    text = text.strip()
    if text.startswith(('http://', 'https://')):
        return True

    # Domínios conhecidos sem esquema http/https
    known_domains = (
        'youtube.com', 'youtu.be', 'open.spotify.com', 'spotify.com',
        'music.youtube.com', 'soundcloud.com', 'vimeo.com', 'twitch.tv'
    )
    lower = text.lower()
    if any(lower.startswith(d) or lower.startswith(f'www.{d}') for d in known_domains):
        return True

    # Se contiver espaço, é busca textual e não URL
    if ' ' in text:
        return False

    url_pattern = re.compile(
        r'^(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,6}(?:[/?#]\S*)?$',
        re.IGNORECASE
    )
    return bool(url_pattern.match(text))


def get_resource_path(relative_path: str) -> str:
    """Retorna o caminho absoluto de um recurso, compatível com PyInstaller (_MEIPASS) e desenvolvimento."""
    base_path = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def create_desktop_shortcut() -> tuple[bool, str]:
    """
    Cria um atalho oficial na Área de Trabalho do Windows apontando para o Offstream Pro.
    Retorna (sucesso: bool, mensagem: str).
    """
    try:
        from PySide6.QtCore import QStandardPaths
        desktop_dir = QStandardPaths.writableLocation(QStandardPaths.DesktopLocation)
        if not desktop_dir or not os.path.exists(desktop_dir):
            desktop_dir = os.path.join(os.path.expanduser("~"), "Desktop")

        shortcut_path = os.path.join(desktop_dir, "Offstream Pro.lnk")
        icon_path = get_resource_path(os.path.join("assets", "icon.ico"))

        is_frozen = getattr(sys, 'frozen', False)
        if is_frozen:
            target_exe = sys.executable
            target_args = ""
            work_dir = os.path.dirname(sys.executable)
        else:
            root_dir = os.path.abspath(os.path.dirname(__file__))
            app_py = os.path.join(root_dir, "app.py")
            python_exe = sys.executable
            pythonw_path = os.path.join(os.path.dirname(python_exe), "pythonw.exe")
            target_exe = pythonw_path if os.path.exists(pythonw_path) else python_exe
            target_args = f'"{app_py}"'
            work_dir = root_dir

        ps_script = (
            f"$ws = New-Object -ComObject WScript.Shell; "
            f"$s = $ws.CreateShortcut('{shortcut_path}'); "
            f"$s.TargetPath = '{target_exe}'; "
            f"$s.Arguments = '{target_args}'; "
            f"$s.WorkingDirectory = '{work_dir}'; "
            f"$s.IconLocation = '{icon_path}'; "
            f"$s.Description = 'Offstream Pro - Media Downloader'; "
            f"$s.Save()"
        )

        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True
        )

        if res.returncode == 0 and os.path.exists(shortcut_path):
            logger.info(f"[Windows] Atalho criado na Área de Trabalho: {shortcut_path}")
            return True, "Atalho criado na Área de Trabalho!"
        else:
            err = res.stderr.strip() or res.stdout.strip() or "Falha ao gravar arquivo de atalho."
            logger.error(f"[Windows] Erro ao criar atalho: {err}")
            return False, err
    except Exception as e:
        logger.error(f"[Windows] Exceção ao criar atalho: {e}")
        return False, str(e)

