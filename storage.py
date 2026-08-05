import os
import json
from datetime import datetime

SETTINGS_FILE = "settings.json"
HISTORY_FILE = "historico.json"
FAVORITES_FILE = "favoritos.json"


def load_settings(settings_lock):
    default_dir = os.path.join(os.path.expanduser("~"), "Downloads")
    defaults = {
        "download_directory": default_dir,
        "dark_theme": True,
        "concurrent_downloads": 1
    }
    if not os.path.exists(SETTINGS_FILE):
        save_settings(defaults, settings_lock)
        return defaults

    with settings_lock:
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"[Offstream] Configurações corrompidas: {e}. Resetando.")
            data = defaults

    return {
        "download_directory": data.get("download_directory", default_dir),
        "dark_theme": data.get("dark_theme", True),
        "concurrent_downloads": data.get("concurrent_downloads", 1)
    }


def save_settings(data, settings_lock):
    with settings_lock:
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4)
        except Exception as e:
            print(f"[Offstream] Erro ao salvar configurações: {e}")


def load_history(history_lock):
    if not os.path.exists(HISTORY_FILE):
        return []
    with history_lock:
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[Offstream] Histórico corrompido: {e}.")
            return []


def save_history_entry(title, formato, qualidade, file_path, thumbnail_url, url, source, history_lock, status="Concluído"):
    entry = {
        "titulo": title,
        "formato": formato,
        "qualidade": qualidade,
        "caminho": file_path,
        "data_hora": datetime.now().strftime("%d/%b/%Y %H:%M:%S"),
        "thumbnail_url": thumbnail_url,
        "fonte": source,
        "url": url,
        "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "status": status
    }
    with history_lock:
        history_data = []
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    history_data = json.load(f)
            except Exception as e:
                print(f"[Offstream] Erro ao ler histórico: {e}.")

        history_data.append(entry)
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(history_data, f, indent=4)
        except Exception as e:
            print(f"[Offstream] Erro ao salvar histórico: {e}")


def clear_history(history_lock):
    with history_lock:
        try:
            with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=4)
        except Exception as e:
            print(f"[Offstream] Erro ao limpar histórico: {e}")


def load_favorites(favorites_lock):
    if not os.path.exists(FAVORITES_FILE):
        return []
    with favorites_lock:
        try:
            with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[Offstream] Favoritos corrompidos: {e}.")
            return []


def save_favorite(data, favorites_lock):
    with favorites_lock:
        favorites_data = []
        if os.path.exists(FAVORITES_FILE):
            try:
                with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                    favorites_data = json.load(f)
            except Exception as e:
                print(f"[Offstream] Erro ao ler favoritos: {e}")

        if any(f.get("url") == data.get("url") for f in favorites_data):
            print(f"[Offstream] Item já está nos favoritos: {data.get('titulo')}")
            return False

        entry = {
            "titulo": data.get("titulo"),
            "url": data.get("url"),
            "thumbnail": data.get("thumbnail"),
            "data_adicao": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "formato_preferido": data.get("formato_preferido")
        }
        favorites_data.append(entry)

        try:
            with open(FAVORITES_FILE, "w", encoding="utf-8") as f:
                json.dump(favorites_data, f, indent=4)
            return True
        except Exception as e:
            print(f"[Offstream] Erro ao salvar favorito: {e}")
            return False


def remove_favorite(data, favorites_lock):
    with favorites_lock:
        favorites_data = []
        if os.path.exists(FAVORITES_FILE):
            try:
                with open(FAVORITES_FILE, "r", encoding="utf-8") as f:
                    favorites_data = json.load(f)
            except Exception as e:
                print(f"[Offstream] Erro ao ler favoritos: {e}")

        favorites_data = [f for f in favorites_data if f.get("url") != data.get("url")]
        try:
            with open(FAVORITES_FILE, "w", encoding="utf-8") as f:
                json.dump(favorites_data, f, indent=4)
        except Exception as e:
            print(f"[Offstream] Erro ao salvar favoritos após remoção: {e}")
