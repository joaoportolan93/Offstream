import os
import sys
from PySide6.QtCore import QTimer
from yt_dlp import YoutubeDL

from utils import MyLogger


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

        ydl_opts = {
            'format': get_format_string(formato, qualidade),
            'outtmpl': outtmpl,
            'progress_hooks': [lambda d: progress_hook(d, widget, is_cancelled_fn)],
            'quiet': True,
            'no_warnings': True,
            'ignoreerrors': True,
            'logger': MyLogger(),
        }
        
        postprocessors = build_postprocessors(formato, qualidade)
        if postprocessors:
            ydl_opts['postprocessors'] = postprocessors
        
        with YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            
            if info:
                title = info.get('title', 'Video')
                QTimer.singleShot(0, lambda: widget.title_lbl.setText(title))
                QTimer.singleShot(0, lambda: widget.set_progress(100))
                QTimer.singleShot(0, lambda: widget.status_lbl.setText("Concluído"))
                print(f"[Offstream] Download concluído: {title}")
                
                prepared_filename = ydl.prepare_filename(info)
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
                QTimer.singleShot(0, lambda: widget.status_lbl.setText("Indisponível"))
        
    except Exception as e:
        error_msg = str(e)
        QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {error_msg[:20]}..."))
        print(f"Download Critical Error: {e}")
