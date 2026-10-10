import os
import re
import sys
import shutil
import tempfile
from PySide6.QtCore import QTimer
from yt_dlp import YoutubeDL

from utils import MyLogger


def _find_zen_profile():
    """
    Retorna o caminho do perfil do Zen Browser que contém cookies.sqlite.
    Prioriza o perfil com cookies reais em vez do marcado Default=1 (que pode estar vazio).
    """
    zen_base = os.path.join(os.environ.get('APPDATA', ''), 'zen')
    ini_path = os.path.join(zen_base, 'profiles.ini')
    if not os.path.isfile(ini_path):
        return None
    try:
        import configparser
        cfg = configparser.ConfigParser()
        cfg.read(ini_path, encoding='utf-8')

        all_paths = []
        default_path = None
        for section in cfg.sections():
            if not section.startswith('Profile'):
                continue
            rel = cfg.get(section, 'Path', fallback='')
            if not rel:
                continue
            is_relative = cfg.get(section, 'IsRelative', fallback='1') == '1'
            full_path = os.path.join(zen_base, rel) if is_relative else rel
            if not os.path.isdir(full_path):
                continue
            all_paths.append(full_path)
            if cfg.get(section, 'Default', fallback='0') == '1':
                default_path = full_path

        # Prefere o perfil que de fato tem cookies.sqlite
        for path in all_paths:
            if os.path.isfile(os.path.join(path, 'cookies.sqlite')):
                return path

        # Fallback: perfil marcado como default ou o primeiro encontrado
        return default_path or (all_paths[0] if all_paths else None)
    except Exception as e:
        print(f"[Offstream] Erro ao ler perfil do Zen: {e}")
    return None


def _copy_sqlite_safe(src_path, tmp_dir):
    """
    Copia cookies.sqlite e seus arquivos WAL/SHM para um diretório temp
    para evitar conflito de lock com o browser aberto.
    """
    for suffix in ['', '-wal', '-shm']:
        src = src_path + suffix
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(tmp_dir, os.path.basename(src)))


def get_cookie_file():
    """
    Detecta o browser padrão, copia o cookies.sqlite para um dir temp
    e retorna o caminho do cookies.txt gerado pelo yt-dlp.
    Retorna None se não conseguir.
    """
    try:
        import winreg
        reg_path = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, reg_path) as key:
            prog_id, _ = winreg.QueryValueEx(key, "ProgId")
            prog_id_clean = prog_id.split('-')[0] if prog_id else ''

            # Zen Browser (Firefox-based, perfil próprio)
            if 'firefox' in prog_id_clean.lower():
                zen_profile = _find_zen_profile()
                if zen_profile:
                    src_sqlite = os.path.join(zen_profile, 'cookies.sqlite')
                    if os.path.isfile(src_sqlite):
                        tmp_dir = tempfile.mkdtemp(prefix='offstream_zen_')
                        _copy_sqlite_safe(src_sqlite, tmp_dir)
                        tmp_profile = tmp_dir
                        print(f"[Offstream] Zen Browser: cookies copiados para {tmp_dir}")
                        return ('firefox', tmp_profile), tmp_dir

            # Browsers baseados em Chromium ou Firefox padrão
            progid_map = {
                'ChromeHTML':  'chrome',  'Chrome':      'chrome',
                'MSEdgeHTM':   'edge',    'MSEdge':      'edge',
                'FirefoxURL':  'firefox', 'Firefox':     'firefox',
                'BraveHTML':   'brave',   'Brave':       'brave',
                'OperaStable': 'opera',   'Opera':       'opera',
                'OperaGX':     'opera',   'ChromiumHTM': 'chromium',
                'Chromium':    'chromium','VivaldiHTM':  'vivaldi',
                'Vivaldi':     'vivaldi',
            }
            for key_part, browser in progid_map.items():
                if key_part.lower() in prog_id_clean.lower():
                    print(f"[Offstream] Navegador detectado: {browser}")
                    return (browser,), None
    except Exception as e:
        print(f"[Offstream] Não foi possível detectar o navegador: {e}")
    return None, None


def _normalize_youtube_url(url):
    """music.youtube.com/watch?v=ID&si=... -> www.youtube.com/watch?v=ID
    (só para vídeo único; links com playlist 'list=' ficam como estão)."""
    if 'list=' in url:
        return url
    m = re.search(r'(?:[?&]v=|youtu\.be/)([\w-]{11})', url)
    return f'https://www.youtube.com/watch?v={m.group(1)}' if m else url


def fetch_youtube_info(url):
    """Primeira passagem: extrai metadados da playlist/vídeo sem baixar."""
    try:
        ydl_opts = {
            'extract_flat': True,
            'ignoreerrors': True,
            'quiet': True,
            'no_warnings': True,
        }
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                return None

            entries = [e for e in (info.get('entries') or []) if e]

            # Garante URLs válidas para cada entry
            for entry in entries:
                raw_url = entry.get('url') or entry.get('webpage_url') or ''
                vid_id = entry.get('id') or ''
                if not raw_url.startswith('http') and vid_id:
                    entry['url'] = f'https://www.youtube.com/watch?v={vid_id}'
                elif raw_url and not raw_url.startswith('http'):
                    entry['url'] = f'https://www.youtube.com/watch?v={raw_url}'

            # --- Resolve thumbnail confiável ---
            thumb_url = ''

            playlist_id = info.get('id', '')
            if playlist_id and info.get('_type') in ('playlist', 'multi_video', None):
                if entries:
                    first_id = entries[0].get('id', '')
                    if first_id:
                        thumb_url = f'https://i.ytimg.com/vi/{first_id}/hqdefault.jpg'

            if not thumb_url:
                vid_id = info.get('id', '')
                if vid_id:
                    thumb_url = f'https://i.ytimg.com/vi/{vid_id}/hqdefault.jpg'

            if not thumb_url:
                thumb_url = info.get('thumbnail', '')
                if not thumb_url and info.get('thumbnails'):
                    best = max(
                        info['thumbnails'],
                        key=lambda t: (t.get('width', 0) or 0) * (t.get('height', 0) or 0),
                        default=None
                    )
                    thumb_url = best.get('url', '') if best else ''

            print(f"[Thumb] URL resolvida: {thumb_url}")
            info['thumbnail'] = thumb_url
            return info

    except Exception as e:
        print(f"Error fetching video info: {e}")
        return None


def get_format_string(formato, qualidade):
    q = qualidade.lower()
    fmt = formato.lower()
    if 'mp4' in fmt:
        if 'média' in q or 'media' in q or '720' in q:
            return 'bestvideo[height<=720][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
        elif 'baixa' in q or 'low' in q or '480' in q:
            return 'bestvideo[height<=480][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
        else:
            return 'bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
    elif 'webm' in fmt:
        if 'média' in q or 'media' in q or '720' in q:
            return 'bestvideo[height<=720][ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
        elif 'baixa' in q or 'low' in q or '480' in q:
            return 'bestvideo[height<=480][ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
        else:
            return 'bestvideo[ext=webm]+bestaudio[ext=webm]/best[ext=webm]/best'
    else:  # Audio only (MP3, WAV, Opus, AAC)
        return 'bestaudio/best'


def build_postprocessors(formato, qualidade):
    fmt = formato.lower()
    q = qualidade.lower()
    if 'mp3' in fmt:
        if '320' in q:
            pq = '320'
        elif '128' in q:
            pq = '128'
        else:
            pq = '192'
        return [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': pq,
        }]
    elif 'wav' in fmt:
        return [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'wav',
        }]
    elif 'opus' in fmt:
        return [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'opus',
        }]
    elif 'aac' in fmt:
        return [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'm4a',
            'preferredquality': '256',
        }]
    return []


def progress_hook(d, widget, is_cancelled_fn):
    if is_cancelled_fn():
        raise Exception("Download Cancelado")

    if d['status'] == 'downloading':
        try:
            p = d.get('_percent_str', '0%').replace('%', '')
            progress = float(p)
            QTimer.singleShot(0, lambda: widget.set_progress(int(progress)))
            if int(progress) % 10 == 0:
                sys.stdout.write(f"\r[Offstream] Baixando: {int(progress)}%")
                sys.stdout.flush()
        except:
            pass
    elif d['status'] == 'finished':
        sys.stdout.write(f"\r[Offstream] Baixando: 100%\n")
        QTimer.singleShot(0, lambda: widget.set_progress(100))
        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Processando..."))


def execute_youtube_download(url, formato, qualidade, widget, download_directory, is_cancelled_fn, save_history_callback, track_number=None, total_tracks=None):
    tmp_dir = None
    try:
        print(f"\n[Offstream] Iniciando download: {url}")
        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Baixando..."))

        # Monta o prefixo de numeração da faixa quando disponível
        if track_number is not None:
            digits = len(str(total_tracks)) if total_tracks else 2
            digits = max(digits, 2)  # mínimo 2 dígitos (01, 02...)
            prefix = str(track_number).zfill(digits)
            outtmpl = os.path.join(download_directory, f'{prefix} - %(title)s.%(ext)s')
        else:
            outtmpl = os.path.join(download_directory, '%(title)s.%(ext)s')

        dl_url = _normalize_youtube_url(url)
        logger = MyLogger()

        def build_opts(cookie_tuple=None):
            opts = {
                'format': get_format_string(formato, qualidade),
                'outtmpl': outtmpl,
                'progress_hooks': [lambda d: progress_hook(d, widget, is_cancelled_fn)],
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': True,
                'logger': logger,
            }
            ff_bin = shutil.which('ffmpeg')
            if ff_bin:
                opts['ffmpeg_location'] = os.path.dirname(ff_bin)
            if cookie_tuple:
                opts['cookiesfrombrowser'] = cookie_tuple
            postprocessors = build_postprocessors(formato, qualidade)
            if postprocessors:
                opts['postprocessors'] = postprocessors
            return opts

        info = None
        prepared_filename = None

        # 1ª tentativa: SEM cookies e com os clientes padrão do yt-dlp
        with YoutubeDL(build_opts()) as ydl:
            info = ydl.extract_info(dl_url, download=True)
            if info:
                prepared_filename = ydl.prepare_filename(info)

        # 2ª tentativa: com cookies do navegador (ex.: vídeos com restrição de idade)
        if not info and not is_cancelled_fn():
            cookie_tuple, tmp_dir = get_cookie_file()
            if cookie_tuple:
                print("[Offstream] Tentando de novo com cookies do navegador...")
                try:
                    with YoutubeDL(build_opts(cookie_tuple)) as ydl:
                        info = ydl.extract_info(dl_url, download=True)
                        if info:
                            prepared_filename = ydl.prepare_filename(info)
                except Exception as e:
                    print(f"[Offstream] Falha ao usar cookies: {e}")

        if info:
            title = info.get('title', 'Video')
            QTimer.singleShot(0, lambda: widget.title_lbl.setText(title))
            QTimer.singleShot(0, lambda: widget.set_progress(100))
            QTimer.singleShot(0, lambda: widget.status_lbl.setText("Concluído"))
            print(f"[Offstream] Download concluído: {title}")

            if formato in ["MP3", "WAV"]:
                target_ext = formato.lower()
                base, _ = os.path.splitext(prepared_filename)
                file_path = f"{base}.{target_ext}"
            elif "opus" in formato.lower():
                base, _ = os.path.splitext(prepared_filename)
                file_path = f"{base}.opus"
            elif "aac" in formato.lower():
                base, _ = os.path.splitext(prepared_filename)
                file_path = f"{base}.m4a"
            else:
                file_path = prepared_filename

            thumb_url = info.get('thumbnail', '')
            save_history_callback(
                title=title,
                formato=formato,
                qualidade=qualidade,
                file_path=file_path,
                thumbnail_url=thumb_url,
                url=url,
                source="YouTube"
            )
        else:
            err = logger.last_error or "sem detalhes"
            label = "Indisponível" if "unavailable" in err.lower() else f"Erro: {err[:30]}"
            QTimer.singleShot(0, lambda: widget.status_lbl.setText(label))

    except Exception as e:
        error_msg = str(e)
        QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {error_msg[:20]}..."))
        print(f"Download Critical Error: {e}")
    finally:
        # Apaga a cópia temporária dos cookies
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)