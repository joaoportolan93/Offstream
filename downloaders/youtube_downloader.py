import os
import re
import sys
import shutil
import tempfile
from PySide6.QtCore import QTimer
from yt_dlp import YoutubeDL

from utils import MyLogger, format_duration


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
    if sys.platform != 'win32':
        return None, None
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


def _extract_flat_info_with_cookie_fallback(target, cookie_tuple):
    """
    Executa extract_info em modo flat tentando primeiro com cookies e,
    se retornar vazio/None (ex.: ignoreerrors capturando erro de sessão/SABR)
    ou levantar exceção, tenta novamente sem cookies.
    """
    base_opts = {
        'extract_flat': True,
        'ignoreerrors': True,
        'quiet': True,
        'no_warnings': True,
        'js_runtimes': {'node': {}},
    }

    def _has_usable_info(data):
        if not data:
            return False
        if data.get('_type') == 'playlist' and not [e for e in (data.get('entries') or []) if e]:
            return False
        return True

    if cookie_tuple:
        opts_with_cookies = dict(base_opts, cookiesfrombrowser=cookie_tuple)
        try:
            with YoutubeDL(opts_with_cookies) as ydl:
                info = ydl.extract_info(target, download=False)
            if _has_usable_info(info):
                return info
            print("[Offstream] Extração com cookies retornou vazio. Tentando sem cookies...")
        except Exception as e:
            print(f"[Offstream] Extração com cookies falhou ({e}). Tentando sem cookies...")

    with YoutubeDL(base_opts) as ydl:
        return ydl.extract_info(target, download=False)


def fetch_youtube_info(url):
    """Primeira passagem: extrai metadados da playlist/vídeo sem baixar."""
    tmp_dir = None
    try:
        cookie_tuple, tmp_dir = get_cookie_file()
        info = _extract_flat_info_with_cookie_fallback(url, cookie_tuple)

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
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def search_youtube(query, limit=5):
    """
    Busca vídeos no YouTube usando ytsearchN:query (modo flat, sem download).
    Retorna lista de dicionários estruturados.
    """
    tmp_dir = None
    try:
        cookie_tuple, tmp_dir = get_cookie_file()
        search_target = f'ytsearch{limit}:{query}'
        info = _extract_flat_info_with_cookie_fallback(search_target, cookie_tuple)

        if not info:
            return []

        entries = [e for e in (info.get('entries') or []) if e]
        results = []
        for e in entries:
            vid_id = e.get('id', '')
            raw_url = e.get('url') or e.get('webpage_url') or ''
            if not raw_url.startswith('http') and vid_id:
                raw_url = f'https://www.youtube.com/watch?v={vid_id}'
            elif raw_url and not raw_url.startswith('http'):
                raw_url = f'https://www.youtube.com/watch?v={raw_url}'

            thumb_url = e.get('thumbnail', '')
            if not thumb_url and e.get('thumbnails'):
                bt = max(e['thumbnails'], key=lambda t: (t.get('width', 0) or 0) * (t.get('height', 0) or 0), default=None)
                thumb_url = bt.get('url', '') if bt else ''

            dur_secs = e.get('duration', 0) or 0

            results.append({
                'id': vid_id,
                'title': e.get('title', 'Sem título'),
                'artist': e.get('uploader') or e.get('channel') or '',
                'duration': format_duration(dur_secs),
                'url': raw_url,
                'thumbnail': thumb_url,
                'raw_entry': e,
            })
        return results
    except Exception as e:
        print(f"[Offstream] Erro na busca do YouTube: {e}")
        return []
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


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


import time
from yt_dlp.utils import DownloadCancelled


def build_postprocessors(formato, qualidade, embed_metadata=True):
    fmt = formato.lower()
    q = qualidade.lower()
    pps = []
    if 'mp3' in fmt:
        pq = '320' if '320' in q else ('128' if '128' in q else '192')
        pps.append({
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': pq,
        })
        if embed_metadata:
            pps.append({'key': 'FFmpegMetadata', 'add_metadata': True})
    elif 'wav' in fmt:
        pps.append({
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'wav',
        })
    elif 'opus' in fmt:
        pps.append({
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'opus',
        })
        if embed_metadata:
            pps.append({'key': 'FFmpegMetadata', 'add_metadata': True})
    elif 'aac' in fmt:
        pps.append({
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'm4a',
            'preferredquality': '256',
        })
        if embed_metadata:
            pps.append({'key': 'FFmpegMetadata', 'add_metadata': True})
    return pps


def execute_youtube_download_task(task, manager):
    """Executa o download de uma DownloadTask via yt-dlp usando sinais thread-safe do DownloadManager."""
    tmp_dir = None
    try:
        manager.task_status.emit(task.task_id, "Iniciando download...")

        # Monta prefixo de numeração da faixa quando disponível
        if task.track_number is not None:
            max_num = task.total_tracks or task.track_number
            digits = max(len(str(max_num)), 2)
            prefix = str(task.track_number).zfill(digits)
            outtmpl = os.path.join(task.download_directory, f'{prefix} - %(title)s.%(ext)s')
        else:
            outtmpl = os.path.join(task.download_directory, '%(title)s.%(ext)s')

        dl_url = _normalize_youtube_url(task.url)
        logger = MyLogger()

        def task_progress_hook(d):
            if task.cancel_event.is_set():
                raise DownloadCancelled("Download cancelado pelo usuário")

            if d['status'] == 'downloading':
                downloaded = d.get('downloaded_bytes') or 0
                total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                speed = float(d.get('speed') or 0.0)
                eta = float(d.get('eta') or 0.0)
                stage = "downloading"

                now = time.time()
                if now - task.last_emit_time >= 0.12 or (total > 0 and downloaded >= total):
                    task.last_emit_time = now
                    manager.task_progress.emit(task.task_id, float(downloaded), float(total), speed, eta, stage)

            elif d['status'] == 'finished':
                manager.task_status.emit(task.task_id, "Processando arquivo...")

        def task_pp_hook(d):
            if task.cancel_event.is_set():
                raise DownloadCancelled("Download cancelado pelo usuário")
            if d.get('status') == 'started':
                pp_name = str(d.get('postprocessor', ''))
                if 'ExtractAudio' in pp_name:
                    manager.task_status.emit(task.task_id, "Convertendo áudio...")
                elif 'Metadata' in pp_name:
                    manager.task_status.emit(task.task_id, "Gravando metadados...")
                else:
                    manager.task_status.emit(task.task_id, "Processando...")

        def build_opts(cookie_tuple=None):
            opts = {
                'format': get_format_string(task.formato, task.qualidade),
                'outtmpl': outtmpl,
                'progress_hooks': [task_progress_hook],
                'postprocessor_hooks': [task_pp_hook],
                'concurrent_fragment_downloads': 3,
                'quiet': True,
                'no_warnings': True,
                # NÃO usar ignoreerrors aqui: precisamos que erros de bot/formato
                # levantem exceção para o fallback de cookies funcionar corretamente.
                'logger': logger,
                'js_runtimes': {'node': {}},
            }
            ff_bin = shutil.which('ffmpeg')
            if ff_bin:
                opts['ffmpeg_location'] = os.path.dirname(ff_bin)
            if cookie_tuple:
                opts['cookiesfrombrowser'] = cookie_tuple
            postprocessors = build_postprocessors(task.formato, task.qualidade)
            if postprocessors:
                opts['postprocessors'] = postprocessors
            return opts

        info = None
        prepared_filename = None
        cookie_tuple, tmp_dir = get_cookie_file()

        _BOT_KEYWORDS = ('sign in', 'confirm you', 'not a bot', 'login required')

        def _is_bot_error(exc):
            return any(kw in str(exc).lower() for kw in _BOT_KEYWORDS)

        # 1ª tentativa: com cookies (contorna anti-bot do YouTube)
        if cookie_tuple and not task.cancel_event.is_set():
            try:
                with YoutubeDL(build_opts(cookie_tuple)) as ydl:
                    info = ydl.extract_info(dl_url, download=True)
                    if info:
                        prepared_filename = ydl.prepare_filename(info)
            except DownloadCancelled:
                raise
            except Exception as e:
                if _is_bot_error(e):
                    logger.warning(f"[Offstream] YouTube pediu autenticação mesmo com cookies ({e}). Cookies podem estar expirados.")
                else:
                    logger.warning(f"[Offstream] 1ª tentativa falhou ({e}). Tentando sem cookies...")

        # 2ª tentativa: sem cookies se a 1ª falhou ou não havia cookies
        if not info and not task.cancel_event.is_set():
            try:
                with YoutubeDL(build_opts(None)) as ydl:
                    info = ydl.extract_info(dl_url, download=True)
                    if info:
                        prepared_filename = ydl.prepare_filename(info)
            except DownloadCancelled:
                raise
            except Exception as e:
                if _is_bot_error(e):
                    raise Exception(
                        "O YouTube bloqueou o download (anti-bot). "
                        "Abra o YouTube no navegador, faça login, e tente novamente."
                    ) from e
                raise

        if info:
            title = info.get('title', task.title or 'Vídeo')
            artist = info.get('artist') or info.get('uploader') or info.get('channel') or ''
            album = info.get('album') or ''

            # Extração heurística se for música e não tiver artista separado
            if not artist and ' - ' in title:
                parts = title.split(' - ', 1)
                artist = parts[0].strip()
                title_clean = parts[1].strip()
            else:
                title_clean = title

            # Detecta o caminho real final
            req_dls = info.get('requested_downloads') or []
            final_path = req_dls[0].get('filepath') if req_dls else None
            if not final_path or not os.path.exists(final_path):
                if task.formato in ["MP3", "WAV"]:
                    base, _ = os.path.splitext(prepared_filename)
                    final_path = f"{base}.{task.formato.lower()}"
                elif "opus" in task.formato.lower():
                    base, _ = os.path.splitext(prepared_filename)
                    final_path = f"{base}.opus"
                elif "aac" in task.formato.lower():
                    base, _ = os.path.splitext(prepared_filename)
                    final_path = f"{base}.m4a"
                else:
                    final_path = prepared_filename

            thumb_url = info.get('thumbnail', '') or task.thumbnail_url
            metadata = {
                "title": title_clean,
                "artist": artist,
                "album": album,
                "url": task.url,
                "source": "YouTube",
                "formato": task.formato,
                "qualidade": task.qualidade,
                "thumbnail_url": thumb_url
            }

            manager.task_finished.emit(task.task_id, final_path or "", metadata)
        else:
            err = logger.last_error or "Download indisponível ou falhou"
            manager.task_error.emit(task.task_id, err)

    except DownloadCancelled:
        manager.task_cancelled.emit(task.task_id)
    except Exception as e:
        if task.cancel_event.is_set():
            manager.task_cancelled.emit(task.task_id)
        else:
            manager.task_error.emit(task.task_id, str(e))
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def progress_hook(d, widget, is_cancelled_fn):
    """Wrapper para compatibilidade legada se chamado diretamente."""
    if is_cancelled_fn():
        raise Exception("Download Cancelado")

    if d['status'] == 'downloading':
        try:
            downloaded = d.get('downloaded_bytes') or 0
            total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
            if total > 0:
                progress = int(downloaded / total * 100)
                QTimer.singleShot(0, lambda: widget.set_progress(progress))
        except Exception:
            pass
    elif d['status'] == 'finished':
        QTimer.singleShot(0, lambda: widget.set_progress(100))
        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Processando..."))


def execute_youtube_download(url, formato, qualidade, widget, download_directory, is_cancelled_fn, save_history_callback, track_number=None, total_tracks=None):
    """Função legada adaptada para compatibilidade retroativa."""
    from download_manager import DownloadTask
    task = DownloadTask(
        url=url,
        formato=formato,
        qualidade=qualidade,
        download_directory=download_directory,
        track_number=track_number,
        total_tracks=total_tracks
    )
    # Executa usando wrapper
    import tempfile
    tmp_dir = None
    try:
        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Baixando..."))
        if track_number is not None:
            digits = len(str(total_tracks)) if total_tracks else 2
            prefix = str(track_number).zfill(max(digits, 2))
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
                'concurrent_fragment_downloads': 3,
                'quiet': True,
                'no_warnings': True,
                'ignoreerrors': True,
                'logger': logger,
                'js_runtimes': {'node': {}},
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

        with YoutubeDL(build_opts()) as ydl:
            info = ydl.extract_info(dl_url, download=True)
            if info:
                prepared_filename = ydl.prepare_filename(info)
                title = info.get('title', 'Video')
                QTimer.singleShot(0, lambda: widget.title_lbl.setText(title))
                QTimer.singleShot(0, lambda: widget.set_progress(100))
                QTimer.singleShot(0, lambda: widget.status_lbl.setText("Concluído"))
                req_dls = info.get('requested_downloads') or []
                final_path = req_dls[0].get('filepath') if req_dls else prepared_filename
                save_history_callback(
                    title=title,
                    formato=formato,
                    qualidade=qualidade,
                    file_path=final_path or prepared_filename,
                    thumbnail_url=info.get('thumbnail', ''),
                    url=url,
                    source="YouTube"
                )
    except Exception as e:
        err_msg = str(e)
        QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {err_msg[:20]}..."))