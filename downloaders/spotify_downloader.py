import os
import shutil
import traceback
from PySide6.QtCore import QTimer

from config import SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET


def fetch_spotify_info(url):
    """Extrai informações de faixas, álbuns ou playlists do Spotify."""
    try:
        from spotdl import Spotdl
        from spotdl.utils.config import DEFAULT_CONFIG
        from spotdl.types.playlist import Playlist as SpotdlPlaylist
        from spotdl.types.album import Album as SpotdlAlbum
        from spotdl.types.song import Song as SpotdlSong

        list_obj = None
        title = 'Spotify'
        thumb = ''
        raw_songs = []

        if 'open.spotify.com' in url and 'playlist' in url:
            list_obj = SpotdlPlaylist.from_url(url, fetch_songs=False)
            title = list_obj.name
            thumb = list_obj.cover_url
            raw_songs = list(list_obj.songs)
            print(f"[Spotify] Playlist '{title}': {len(raw_songs)} faixas encontradas (total API: {list_obj.length})")
            skipped = list_obj.length - len(raw_songs)
            if skipped > 0:
                print(f"[Spotify] ⚠️ {skipped} faixas ignoradas (tracks locais, podcasts ou sem ID — limitação da API do Spotify)")

        elif 'open.spotify.com' in url and 'album' in url:
            list_obj = SpotdlAlbum.from_url(url, fetch_songs=False)
            title = list_obj.name
            thumb = list_obj.cover_url
            raw_songs = list(list_obj.songs)
            print(f"[Spotify] Álbum '{title}': {len(raw_songs)} faixas encontradas")

        else:
            # Música única ou outro tipo — usa o search padrão
            spotdl_inst = Spotdl(client_id=SPOTIFY_CLIENT_ID, client_secret=SPOTIFY_CLIENT_SECRET, downloader_settings=DEFAULT_CONFIG)
            raw_songs = spotdl_inst.search([url])
            if raw_songs:
                title = raw_songs[0].name
                thumb = raw_songs[0].cover_url if raw_songs else ''
            print(f"[Spotify] Música única: '{title}'")

        if not raw_songs:
            print("[Spotify] Nenhuma faixa encontrada.")
            return None

        # Propaga list_name e list_url para cada música (necessário para o diálogo)
        if list_obj is not None:
            for i, song in enumerate(raw_songs):
                song_data = song.json
                song_data['list_name'] = list_obj.name
                song_data['list_url'] = list_obj.url
                song_data['list_position'] = i + 1
                song_data['list_length'] = list_obj.length
                raw_songs[i] = SpotdlSong.from_dict(song_data)

        return {
            'title': title,
            'thumbnail': thumb,
            'songs': raw_songs
        }
    except Exception as e:
        print(f"Error fetching spotify info: {e}")
        traceback.print_exc()
        return None


def execute_spotify_download_task(task, manager):
    """Executa o download de músicas do Spotify a partir de uma DownloadTask gerenciada."""
    try:
        from spotdl import Spotdl
        songs = task.spotify_songs or []
        if not songs:
            manager.task_error.emit(task.task_id, "Nenhuma faixa selecionada para download")
            return

        total = len(songs)
        manager.task_status.emit(task.task_id, "Inicializando SpotDL...")

        audio_format = "mp3"
        if "wav" in task.formato.lower():
            audio_format = "wav"
        elif "opus" in task.formato.lower():
            audio_format = "opus"
        elif "aac" in task.formato.lower():
            audio_format = "m4a"

        downloader_settings = {
            'output': task.download_directory,
            'format': audio_format,
            'ffmpeg': shutil.which('ffmpeg') or 'ffmpeg',
        }

        spotdl = Spotdl(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET,
            downloader_settings=downloader_settings
        )

        max_track = task.total_tracks or total
        digits = max(len(str(max_track)), 2)

        for i, song in enumerate(songs):
            if task.cancel_event.is_set():
                manager.task_cancelled.emit(task.task_id)
                return

            display_num = i + 1
            msg = f"Baixando {display_num}/{total}: {song.name}"
            manager.task_status.emit(task.task_id, msg)
            manager.task_progress.emit(task.task_id, float(i), float(total), 0.0, 0.0, "spotify")

            try:
                res = spotdl.download(song)
                if isinstance(res, tuple) and len(res) == 2:
                    song_obj, path_obj = res
                    if path_obj:
                        file_path = str(path_obj)
                        track_num = task.track_number if total == 1 else (i + 1)
                        if track_num is not None:
                            prefix = str(track_num).zfill(digits)
                            parent_dir = os.path.dirname(file_path)
                            original_name = os.path.basename(file_path)
                            if not original_name[:digits].isdigit():
                                numbered_name = f"{prefix} - {original_name}"
                                numbered_path = os.path.join(parent_dir, numbered_name)
                                try:
                                    os.rename(file_path, numbered_path)
                                    file_path = numbered_path
                                except Exception:
                                    pass

                        metadata = {
                            "title": song.name,
                            "artist": song.artist,
                            "album": getattr(song, 'album_name', '') or task.album,
                            "url": song.url,
                            "source": "Spotify",
                            "formato": task.formato,
                            "qualidade": "Melhor disponível",
                            "thumbnail_url": song.cover_url
                        }
                        if os.path.exists(file_path):
                            manager.task_finished.emit(task.task_id, file_path, metadata)
            except Exception as e:
                print(f"[Offstream] Erro ao baixar faixa '{song.name}': {e}")

        manager.task_progress.emit(task.task_id, float(total), float(total), 0.0, 0.0, "spotify")
        manager.task_status.emit(task.task_id, "Concluído")
    except Exception as e:
        if task.cancel_event.is_set():
            manager.task_cancelled.emit(task.task_id)
        else:
            manager.task_error.emit(task.task_id, str(e))


def execute_spotify_download(formato, widget, songs, download_directory, save_history_callback, track_numbers=None):
    """Executa o download das músicas do Spotify via SpotDL.

    Args:
        track_numbers: Lista opcional de inteiros com a posição original de cada faixa
                       no álbum (ex: [3, 5, 7] para as faixas 3, 5 e 7 selecionadas).
                       Se None, os arquivos não são numerados.
    """
    try:
        from spotdl import Spotdl

        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Inicializando SpotDL..."))

        audio_format = "mp3"
        if "wav" in formato.lower():
            audio_format = "wav"
        elif "opus" in formato.lower():
            audio_format = "opus"
        elif "aac" in formato.lower():
            audio_format = "m4a"

        downloader_settings = {
            'output': download_directory,
            'format': audio_format,
            'ffmpeg': shutil.which('ffmpeg') or 'ffmpeg',
        }

        spotdl = Spotdl(
            client_id=SPOTIFY_CLIENT_ID,
            client_secret=SPOTIFY_CLIENT_SECRET,
            downloader_settings=downloader_settings
        )

        total = len(songs)
        # Número de dígitos para os zeros à esquerda (baseado no maior número do álbum)
        max_track = max(track_numbers) if track_numbers else total
        digits = max(len(str(max_track)), 2)

        for i, song in enumerate(songs):
            display_num = i + 1
            msg = f"Baixando {display_num}/{total}: {song.name}"
            progress = int(i / total * 100)

            QTimer.singleShot(0, lambda m=msg, p=progress: (
                widget.status_lbl.setText(m),
                widget.set_progress(p)
            ))

            try:
                res = spotdl.download(song)
                if isinstance(res, tuple) and len(res) == 2:
                    song_obj, path_obj = res
                    if path_obj:
                        file_path = str(path_obj)

                        # Prefixar com número da faixa se disponível
                        if track_numbers is not None and i < len(track_numbers):
                            track_num = track_numbers[i]
                            prefix = str(track_num).zfill(digits)
                            parent_dir = os.path.dirname(file_path)
                            original_name = os.path.basename(file_path)
                            # Evita duplicar o prefixo se o arquivo já tiver sido numerado
                            if not original_name[:digits].isdigit():
                                numbered_name = f"{prefix} - {original_name}"
                                numbered_path = os.path.join(parent_dir, numbered_name)
                                try:
                                    os.rename(file_path, numbered_path)
                                    file_path = numbered_path
                                    print(f"[Offstream] Faixa renomeada: {numbered_name}")
                                except Exception as rename_err:
                                    print(f"[Offstream] Erro ao renomear faixa: {rename_err}")

                        save_history_callback(
                            title=f"{song.artist} - {song.name}",
                            formato=formato,
                            qualidade="Melhor disponível",
                            file_path=file_path,
                            thumbnail_url=song.cover_url,
                            url=song.url,
                            source="Spotify"
                        )
            except Exception as e:
                print(f"[Offstream] Erro ao baixar '{song.name}': {e}")

        QTimer.singleShot(0, lambda: widget.set_progress(100))
        QTimer.singleShot(0, lambda: widget.status_lbl.setText("Download Spotify Concluído"))

    except Exception as e:
        error_msg = str(e)
        QTimer.singleShot(0, lambda: widget.status_lbl.setText(f"Erro: {error_msg[:20]}"))
