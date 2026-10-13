import os
import json
import shutil
import logging
from datetime import datetime

logger = logging.getLogger("offstream")

def get_app_data_dir() -> str:
    """Retorna o diretório fixo do Offstream no AppData do usuário."""
    base = os.environ.get("APPDATA")
    if base:
        app_dir = os.path.join(base, "Offstream")
    else:
        app_dir = os.path.join(os.path.expanduser("~"), ".offstream")
    os.makedirs(app_dir, exist_ok=True)
    return app_dir


def _migrate_legacy_files(app_dir: str):
    """Migra arquivos legados da raiz do projeto para o diretório AppData, se necessário."""
    legacy_files = ["settings.json", "historico.json", "favoritos.json"]
    for filename in legacy_files:
        dest = os.path.join(app_dir, filename)
        if not os.path.exists(dest) and os.path.exists(filename):
            try:
                shutil.copy2(filename, dest)
                logger.info(f"Arquivo migrado com sucesso: {filename} -> {dest}")
            except Exception as e:
                logger.warning(f"Falha ao migrar arquivo legado {filename}: {e}")


# Inicializa diretório e caminhos
APP_DATA_DIR = get_app_data_dir()
_migrate_legacy_files(APP_DATA_DIR)

SETTINGS_FILE = os.path.join(APP_DATA_DIR, "settings.json")
HISTORY_FILE = os.path.join(APP_DATA_DIR, "historico.json")
FAVORITES_FILE = os.path.join(APP_DATA_DIR, "favoritos.json")


def _atomic_write_json(file_path: str, data: any):
    """Salva dados em formato JSON usando escrita atômica com arquivo temporário."""
    dir_name = os.path.dirname(file_path)
    os.makedirs(dir_name, exist_ok=True)
    temp_path = f"{file_path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    os.replace(temp_path, file_path)


def _read_json_safe(file_path: str, default_factory):
    """Lê arquivo JSON de forma segura. Se corrompido, cria backup .bak e retorna default."""
    if not os.path.exists(file_path):
        return default_factory()
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bak_path = f"{file_path}.corrupted_{timestamp}.bak"
        try:
            shutil.copy2(file_path, bak_path)
            logger.error(f"Arquivo {file_path} corrompido ({e}). Backup salvo em {bak_path}")
        except Exception as bak_err:
            logger.error(f"Erro ao criar backup de arquivo corrompido {file_path}: {bak_err}")
        return default_factory()


def load_settings(settings_lock):
    default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    defaults = {
        "download_directory": default_dir,
        "dark_theme": True,
        "concurrent_downloads": 1,
        "spotify_client_id": "",
        "spotify_client_secret": ""
    }

    with settings_lock:
        data = _read_json_safe(SETTINGS_FILE, lambda: defaults)
        if not os.path.exists(SETTINGS_FILE):
            try:
                _atomic_write_json(SETTINGS_FILE, defaults)
            except Exception as e:
                logger.error(f"Erro ao salvar configurações padrão: {e}")

    return {
        "download_directory": data.get("download_directory", default_dir),
        "dark_theme": data.get("dark_theme", True),
        "concurrent_downloads": data.get("concurrent_downloads", 1),
        "spotify_client_id": data.get("spotify_client_id", ""),
        "spotify_client_secret": data.get("spotify_client_secret", "")
    }


def save_settings(data, settings_lock):
    with settings_lock:
        try:
            _atomic_write_json(SETTINGS_FILE, data)
        except Exception as e:
            logger.error(f"Erro ao salvar configurações: {e}")


def load_history(history_lock):
    with history_lock:
        return _read_json_safe(HISTORY_FILE, list)


def save_history_entry(title, formato, qualidade, file_path, thumbnail_url, url, source, history_lock, status="Concluído", artist="", album=""):
    now_dt = datetime.now()
    entry = {
        "titulo": title,
        "artista": artist,
        "album": album,
        "formato": formato,
        "qualidade": qualidade,
        "caminho": file_path,
        "data_hora": now_dt.strftime("%d/%b/%Y %H:%M:%S"),
        "thumbnail_url": thumbnail_url,
        "fonte": source,
        "url": url,
        "data": now_dt.strftime("%d/%m/%Y %H:%M"),
        "status": status
    }
    with history_lock:
        history_data = _read_json_safe(HISTORY_FILE, list)
        history_data.append(entry)
        try:
            _atomic_write_json(HISTORY_FILE, history_data)
        except Exception as e:
            logger.error(f"Erro ao salvar histórico: {e}")


def clear_history(history_lock):
    with history_lock:
        try:
            _atomic_write_json(HISTORY_FILE, [])
        except Exception as e:
            logger.error(f"Erro ao limpar histórico: {e}")


def load_favorites(favorites_lock):
    with favorites_lock:
        return _read_json_safe(FAVORITES_FILE, list)


def save_favorite(data, favorites_lock):
    with favorites_lock:
        favorites_data = _read_json_safe(FAVORITES_FILE, list)

        if any(f.get("url") == data.get("url") for f in favorites_data):
            logger.info(f"Item já está nos favoritos: {data.get('titulo')}")
            return False

        entry = {
            "titulo": data.get("titulo"),
            "artista": data.get("artista", ""),
            "album": data.get("album", ""),
            "url": data.get("url"),
            "thumbnail": data.get("thumbnail"),
            "data_adicao": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "formato_preferido": data.get("formato_preferido")
        }
        favorites_data.append(entry)

        try:
            _atomic_write_json(FAVORITES_FILE, favorites_data)
            return True
        except Exception as e:
            logger.error(f"Erro ao salvar favorito: {e}")
            return False


def remove_favorite(data, favorites_lock):
    with favorites_lock:
        favorites_data = _read_json_safe(FAVORITES_FILE, list)
        favorites_data = [f for f in favorites_data if f.get("url") != data.get("url")]
        try:
            _atomic_write_json(FAVORITES_FILE, favorites_data)
        except Exception as e:
            logger.error(f"Erro ao salvar favoritos após remoção: {e}")
