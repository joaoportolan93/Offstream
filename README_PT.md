<div align="center">
  <img src="assets/banner_offstream.png" alt="Offstream Pro" width="100%">
  
  # Offstream Pro
  
  **O Seu Downloader de Mídia Premium para Windows**
  
  [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
  [![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
  [![PySide6](https://img.shields.io/badge/PySide6-6.10+-green.svg)](https://pypi.org/project/PySide6/)
  [![yt-dlp](https://img.shields.io/badge/yt--dlp-latest-red.svg)](https://github.com/yt-dlp/yt-dlp)
  [![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-lightgrey.svg)]()

  [🇧🇷 Português](README_PT.md) | [🇺🇸 English](README.md)
  
</div>

---

### 📖 Documentação
| [CÓDIGO DE CONDUTA](CODE_OF_CONDUCT_PT.md) | [CONTRIBUINDO](CONTRIBUTING_PT.md) | [SEGURANÇA](SECURITY_PT.md) |
| :---: | :---: | :---: |
| [CODE OF CONDUCT](CODE_OF_CONDUCT.md) | [CONTRIBUTING](CONTRIBUTING.md) | [SECURITY](SECURITY.md) |

---

## 🌟 Sobre o Projeto

**Offstream Pro** é um downloader de mídia moderno, robusto e de alta performance desenvolvido especialmente para o ecossistema Windows desktop. Construído com **Python** e **PySide6 (Qt6)**, ele une um visual escuro refinado a uma arquitetura multithread resiliente.

Seja para baixar vídeos do YouTube em até 4K/8K, extrair playlists completas do Spotify, gravar metadados completos com capa 1:1 (quadrada) em músicas ou pesquisar faixas diretamente no aplicativo sem abrir o navegador, o Offstream Pro entrega uma experiência rápida e estável.

---

## 🧩 Arquitetura

```mermaid
graph TD
    subgraph UI ["Interface Desktop PySide6"]
        NAV[Barra de Navegação Moderna]
        P_HOME[Página Inicial & Preview]
        P_HIST[Página de Histórico]
        P_FAV[Página de Favoritos]
        P_SET[Página de Configurações]
        W_CARD[Cards de Download em Tempo Real]
    end

    subgraph Manager ["Núcleo de Concorrência & Downloads"]
        DM[DownloadManager - QObject]
        POOL[ThreadPoolExecutor]
        SIG[Sinais Qt Thread-Safe]
        CANCEL[Cancelamento Individual]
    end

    subgraph Engines ["Motores & Extratores"]
        YTDL[yt-dlp + Solver Node.js]
        SPOT[SpotDL + API Spotify]
        FFMPEG[Conversor de Áudio FFmpeg]
        COOKIES[Resolvedor de Cookies do Navegador]
    end

    subgraph Persistence ["Persistência & Integração Windows"]
        STORAGE[Armazenamento Atômico - %APPDATA%/Offstream]
        LOGS[Logger com Rotação]
        TRAY[QSystemTrayIcon & Notificações]
        LOCK[Instância Única QLockFile]
    end

    UI --> Manager
    Manager --> Engines
    Manager --> Persistence
```

---

## 🚀 Principais Funcionalidades

- 🎨 **Dark Theme Premium**: Interface gráfica moderna com paleta harmoniosa, animações suaves e layout responsivo.
- ⚡ **DownloadManager Assíncrono**: Gerenciador com pool de threads configurável, sinais Qt não bloqueantes e cancelamento individual de tarefas.
- 📊 **Métricas de Download em Tempo Real**: Barra de progresso nativa exibindo porcentagem, velocidade instantânea (`MB/s`), bytes transferidos (`X MB de Y MB`), estimativa de tempo (`ETA`) e etapas de conversão (*Baixando*, *Convertendo áudio*, *Gravando metadados*).
- 🏷️ **Metadados Ricos & Capa 1:1**: Identificação automática de Faixa, Artista e Álbum com incorporação de capas quadradas em arquivos MP3, Opus e M4A/AAC.
- 🎯 **Drag & Drop Global**: Arraste links diretamente do navegador (Chrome, Zen, Firefox, Edge) para qualquer área da janela para carregamento instantâneo.
- 🔍 **Busca Integrada no YouTube**: Digite termos diretamente no campo de link para pesquisar no YouTube (`ytsearch5`) e selecionar faixas com um clique.
- 🛡️ **Proteção Anti-Bot & Cookies**: Suporte ao runtime Node.js para desafios JavaScript e detecção automática de cookies de navegadores instalados (Zen Browser, Chrome, Firefox, Edge, Brave, Opera).
- 🪟 **Integração Nativa com o Windows**:
  - Ícone oficial e agrupamento correto na Barra de Tarefas via `AppUserModelID`.
  - Minimizar para a bandeja do sistema (`QSystemTrayIcon`) enquanto houver downloads ativos.
  - Notificações nativas do Windows ao concluir itens ou playlists.
  - Instância única segura (`QLockFile`) evitando processos concorrentes.
  - Criador de **Atalho na Área de Trabalho** (`Offstream Pro.lnk`) com 1 clique (executa sem console via `pythonw.exe` ou `.exe`).
- 💾 **Storage Atômico e Confiável**: Histórico, favoritos e preferências salvos em `%APPDATA%\Offstream` com escrita atômica (`.tmp` → replace) e recuperação automática via cópia `.bak`.

---

## 🛠️ Instalação e Execução

### Requisitos do Sistema
- **Windows 10 ou 11**
- **Python 3.10+**
- **FFmpeg** (detectado automaticamente via WinGet, caminhos padrão ou PATH)
- **Node.js** (recomendado para resolução de desafios anti-bot do YouTube)

### 1. Clonar o repositório
```bash
git clone https://github.com/joaoportolan93/Offstream.git
cd Offstream
```

### 2. Criar e ativar o ambiente virtual
```bash
python -m venv .venv
.venv\Scripts\activate
```

### 3. Instalar dependências
```bash
pip install -r requirements.txt
```

### 4. Iniciar a aplicação
```bash
python app.py
```
*(Ou execute em segundo plano sem console com `pythonw app.py` / use o atalho da Área de Trabalho)*

---

## 📦 Compilação do Executável Autônomo (`Offstream.exe`)

Você pode compilar o projeto em um executável `.exe` independente e sem janela de console usando o PyInstaller:

```bash
pyinstaller Offstream.spec --noconfirm
```

O executável final estará pronto em:
```
dist/Offstream.exe
```

---

## 🧪 Testes Automatizados

Execute a suíte de testes unitários para validar storage atômico, padding de faixas e concorrência:

```bash
python -m unittest discover tests
```

---

## 🤝 Contribuindo

Contribuições são muito bem-vindas! Consulte nossas [Diretrizes de Contribuição](CONTRIBUTING_PT.md) e o [Código de Conduta](CODE_OF_CONDUCT_PT.md).

---

## 📄 Licença

Este projeto está licenciado sob a Licença MIT - consulte o arquivo [LICENSE](LICENSE) para mais detalhes.
