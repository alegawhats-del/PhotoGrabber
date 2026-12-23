# dw_foto_site_3.0_PRO_AI_ONNX_GUI.py
# -*- coding: utf-8 -*-

"""
Photo Grabber PRO v3.4
- Встроенная AI модель (ONNX CLIP)
- Поддержка AutoScout24 и Otomoto.pl
- Извлечение информации об автомобиле
- Thread-safe статистика
"""

import os
import re
import sys
import json
import html as html_lib
import time
import threading
import logging
import traceback
import hashlib
import subprocess
import shutil
import zipfile
import platform
import ctypes
import gc
from io import BytesIO
from datetime import datetime
from urllib.parse import urlparse, urljoin, urlunparse, unquote
import socket
import base64
from pathlib import Path
from queue import Queue, Empty
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Callable, Tuple, Set, Any
from threading import Thread, Event, Lock
import requests
from PIL import (Image, ImageTk, ImageEnhance, ImageFilter, ImageOps, ImageChops, ImageDraw,
                 ImageFont, UnidentifiedImageError)
import numpy as np

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.edge.service import Service as EdgeService
from webdriver_manager.chrome import ChromeDriverManager

# Для обхода Cloudflare защиты (openlane.eu)
try:
    import undetected_chromedriver as uc
    UC_AVAILABLE = True
except ImportError:
    UC_AVAILABLE = False

import customtkinter as ctk
from tkinter import filedialog, messagebox
import tkinter as tk

import onnxruntime as ort
import regex


# ═══════════════════════════════════════════════════════════════
# COLORS - PYQT5 STYLE
# ═══════════════════════════════════════════════════════════════

PYQT5_COLORS = {
    "card_bg": "#FFFFFF",
    "title": "#1F2937",
    "title_font": ("Segoe UI", 22, "bold"),
    "version": "#6B7280",
    "version_font": ("Segoe UI", 12),
    "label": "#374151",
    "label_font": ("Segoe UI", 12),
    "input_bg": "#FFFFFF",
    "input_border": "#E5E7EB",
    "input_focus": "#3B82F6",
    "input_font": ("Consolas", 13),
    "btn_activate": "#3B82F6",
    "btn_activate_hover": "#2563EB",
    "btn_demo": "#F3F4F6",
    "btn_demo_hover": "#E5E7EB",
    "btn_text": "#FFFFFF",
    "btn_demo_text": "#374151",
    "footer": "#9CA3AF",
    "footer_font": ("Segoe UI", 10),
    "close": "#6B7280",
    "close_hover": "#EF4444",
    "success": "#10B981",
    "error": "#EF4444",
    "warning": "#F59E0B",
}


# ═══════════════════════════════════════════════════════════════
# PATHS
# ═══════════════════════════════════════════════════════════════

def is_frozen() -> bool:
    return getattr(sys, 'frozen', False) and hasattr(sys, '_MEIPASS')

def get_bundle_dir() -> Path:
    if is_frozen():
        return Path(sys._MEIPASS)
    return Path(__file__).parent.resolve()

def get_app_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    else:
        base = Path.home() / ".config"
    app_dir = base / "PhotoGrabberPRO"
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir

def get_app_dir() -> Path:
    """Папка, где лежит exe (или .py при запуске из исходников)"""
    if is_frozen():
        return Path(sys.executable).parent
    return Path(__file__).parent.resolve()

BUNDLE_DIR = get_bundle_dir()
APP_DIR = get_app_dir()
APP_DATA_DIR = get_app_data_dir()

def find_resource(name: str) -> Path:
    """Ищет файл сначала РЯДОМ С EXE, потом внутри сборки.
    Это позволяет менять fon.webp/иконку без пересборки exe."""
    for base in (APP_DIR, BUNDLE_DIR):
        p = base / name
        if p.exists():
            return p
    return BUNDLE_DIR / name

# ФИКС СБОРКИ EXE: раньше models искались только внутри exe (_MEIPASS),
# куда они не были упакованы -> в собранной программе AI не работал.
# Теперь папка models просто лежит РЯДОМ с exe.
MODELS_DIR = next((p for p in (APP_DIR / "models", BUNDLE_DIR / "models") if p.exists()),
                  APP_DIR / "models")
CONFIG_FILE = APP_DATA_DIR / "config.json"
LOG_FILE = APP_DATA_DIR / "debug.log"
ICON_NAME = "icon_luxury_car.ico"


# ═══════════════════════════════════════════════════════════════
# WINDOWS TASKBAR & ICON
# ═══════════════════════════════════════════════════════════════

def setup_windows_taskbar():
    """Настройка AppUserModelID для панели задач Windows"""
    if sys.platform != "win32":
        return
    try:
        app_id = "PhotoGrabber.PRO.AI"
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except:
        pass

setup_windows_taskbar()


def set_taskbar_icon(window, icon_path: str) -> bool:
    """Устанавливает иконку для панели задач Windows через WinAPI"""
    if sys.platform != "win32":
        return False
    if not os.path.exists(icon_path):
        return False
    try:
        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        if not hwnd:
            hwnd = window.winfo_id()
        WM_SETICON = 0x0080
        ICON_SMALL = 0
        ICON_BIG = 1
        IMAGE_ICON = 1
        LR_LOADFROMFILE = 0x0010
        hicon_big = ctypes.windll.user32.LoadImageW(None, icon_path, IMAGE_ICON, 48, 48, LR_LOADFROMFILE)
        hicon_small = ctypes.windll.user32.LoadImageW(None, icon_path, IMAGE_ICON, 16, 16, LR_LOADFROMFILE)
        if hicon_big:
            ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG, hicon_big)
        if hicon_small:
            ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, hicon_small)
        return bool(hicon_big or hicon_small)
    except:
        return False


# ═══════════════════════════════════════════════════════════════
# CONSTANTS
# ═══════════════════════════════════════════════════════════════

VERSION = "4.3.3"
APP_NAME = "Photo Grabber PRO AI"

# ═══ РЕДАКЦИЯ ═══
# "pro"  = при запуске окно с лицензионным ключом (KeyAuth) + демо-режим
# "free" = программа открывается СРАЗУ в полном режиме (версия для своих менеджеров)
# Файл _edition.py создаёт конвейер сборки; без него (запуск из исходников) — "pro".
try:
    from _edition import EDITION
except Exception:
    EDITION = "pro"
AUTH_ENABLED = EDITION != "free"

# ═══ ОБНОВЛЕНИЯ С GITHUB ═══
GITHUB_REPO = "alegawhats-del/PhotoGrabber"
VERSION_URL = f"https://raw.githubusercontent.com/{GITHUB_REPO}/main/version.json"
RELEASES_URL = f"https://github.com/{GITHUB_REPO}/releases/latest"
# installed.flag кладёт установщик: по нему программа понимает, что она установлена
# и может обновить себя сама. Копия без флага просто открывает страницу релиза.
INSTALLED = (APP_DIR / "installed.flag").exists()

# ═══ ПРЕМИАЛЬНАЯ ПАЛИТРА (графит + золото) ═══
DARK = {
    "bg":            "#15181D",   # фон рабочей области
    "sidebar":       "#0D0F13",   # боковая панель — тёмная в обеих темах, в тон студийным кадрам
    "card":          "#1D2128",   # карточки
    "card_inner":    "#272C35",   # поля и вторичные кнопки
    "border":        "#3A404C",
    "hover":         "#333945",
    "gold":          "#DDBB70",   # единственный акцент: шампань-золото
    "gold_hover":    "#EACD8C",
    "gold_dim":      "#8A7442",
    "on_gold":       "#17140C",   # текст на золотой кнопке
    "accent_text":   "#DDBB70",   # акцентный текст
    "text":          "#F4F5F8",
    "text_dim":      "#B1B7C3",
    "text_faint":    "#868D9B",
    "success":       "#52CC92",
    "success_hover": "#45B581",
    "warn":          "#EDB45A",
    "danger":        "#F0706E",
    "danger_hover":  "#40202A",
    "info":          "#8DB4F0",
    "log_bg":        "#111318",
    "log_text":      "#D6DAE3",
}

LIGHT = {
    "bg":            "#F1F2F5",
    "sidebar":       "#0D0F13",
    "card":          "#FFFFFF",
    "card_inner":    "#F0F2F6",
    "border":        "#D3D8E1",
    "hover":         "#E3E7EE",
    "gold":          "#D2A63C",
    "gold_hover":    "#C29630",
    "gold_dim":      "#C2A562",
    "on_gold":       "#1B1608",
    "accent_text":   "#8A6510",   # золото на белом читается плохо — для текста берём тёмное
    "text":          "#171A21",
    "text_dim":      "#4E5564",
    "text_faint":    "#737B8B",
    "success":       "#17935B",
    "success_hover": "#128050",
    "warn":          "#A86C12",
    "danger":        "#CF3F3F",
    "danger_hover":  "#FBE6E6",
    "info":          "#2F6FD0",
    "log_bg":        "#F8F9FB",
    "log_text":      "#2B303B",
}

PALETTE = dict(DARK)


def current_theme() -> str:
    return "light" if PALETTE["bg"] == LIGHT["bg"] else "dark"


def apply_theme(name: str) -> str:
    """Переключает палитру. Всё, что не «light», считается тёмной темой."""
    name = "light" if str(name).lower() == "light" else "dark"
    PALETTE.clear()
    PALETTE.update(LIGHT if name == "light" else DARK)
    try:
        ctk.set_appearance_mode(name)
    except Exception:
        pass
    return name


# Домены CDN с фотографиями объявлений — для каждого сайта скачиваем ТОЛЬКО с них,
# чтобы не тянуть логотипы, баннеры и фото "похожих объявлений" с чужих CDN
SITE_IMAGE_CDN = {
    "autoscout24": ["pictures.autoscout24", "autoscout24.net"],
    "otomoto":     ["apollo.olxcdn.com", "otomotopl", "statics.otomoto"],
    "mobile_de":   ["images.mobile.de", "classistatic.de"],
    "autoplius":   ["autoplius-img", "autoplius.lt"],
    "openlane":    ["images.openlane.eu"],
}
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
DEFAULT_SCROLLS = 10
DEFAULT_PAUSE = 1.2
PHOTO_BASE_DIR = Path.home() / "Pictures" / "PhotoGrabber"
MIN_ASPECT_RATIO = 0.5
MAX_ASPECT_RATIO = 3.0
REQUEST_TIMEOUT = 30

COLORS = {
    "primary": "#2563EB",
    "success": "#10B981",
    "warning": "#F59E0B",
    "danger": "#EF4444",
}

# Поддерживаемые сайты
SUPPORTED_SITES = {
    "autoscout24": ["autoscout24.ru", "autoscout24.com", "autoscout24.de", "autoscout24.pl"],
    "otomoto": ["otomoto.pl"],
    "mobile_de": ["mobile.de"],
    "autoplius": ["autoplius.lt", "m.autoplius.lt"],
    "openlane": ["openlane.eu", "www.openlane.eu"],
}


# ═══════════════════════════════════════════════════════════════
# LOGGER
# ═══════════════════════════════════════════════════════════════

def setup_logger():
    log = logging.getLogger("PhotoGrabber")
    log.setLevel(logging.DEBUG)
    ch = logging.StreamHandler()
    ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    log.addHandler(ch)
    try:
        fh = logging.FileHandler(LOG_FILE, encoding='utf-8', mode='w')
        fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        log.addHandler(fh)
    except:
        pass
    return log

logger = setup_logger()
logger.info("=" * 60)
logger.info(f"Photo Grabber PRO v{VERSION}")
logger.info(f"Frozen: {is_frozen()}, Bundle: {BUNDLE_DIR}")
logger.info(f"Models: {MODELS_DIR}, Exists: {MODELS_DIR.exists()}")
logger.info("=" * 60)


# ═══════════════════════════════════════════════════════════════
# KEYAUTH
# ═══════════════════════════════════════════════════════════════

import hashlib as keyauth_hashlib

def getchecksum():
    """Получение хеша файла для проверки целостности"""
    try:
        path = os.path.dirname(os.path.realpath(__file__))
        if is_frozen():
            path = sys._MEIPASS
        
        md5_hash = keyauth_hashlib.md5()
        file_path = sys.executable if is_frozen() else __file__
        
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                md5_hash.update(chunk)
        
        return md5_hash.hexdigest()
    except:
        return "unknown"


class api:
    name = ownerid = secret = version = hash_to_check = ""

    def __init__(self, name, ownerid, version, hash_to_check):
        self.name = name
        self.ownerid = ownerid
        self.version = version
        self.hash_to_check = hash_to_check
        # ФИКС: раньше init() выполнялся синхронно при старте программы и при
        # медленном интернете замораживал запуск до 30 секунд. Теперь — в фоне.
        # Если авторизация выключена — в интернет вообще не ходим.
        if AUTH_ENABLED:
            Thread(target=self.init, daemon=True, name="KeyAuth-Init").start()

    sessionid = enckey = ""
    initialized = False

    def init(self):
        try:
            init_iv = str(uuid.uuid4())[:8]
            
            post_data = {
                "type": "init",
                "ver": self.version,
                "hash": self.hash_to_check,
                "name": self.name,
                "ownerid": self.ownerid
            }

            response = self.__do_request(post_data)
            
            if response == "KeyAuth_Invalid":
                logger.error("KeyAuth: Invalid Application")
                self.initialized = False
                return
                
            try:
                json_response = json.loads(response)
            except:
                logger.error("KeyAuth: Invalid response")
                self.initialized = False
                return

            if json_response.get("success"):
                self.sessionid = json_response.get("sessionid", "")
                self.initialized = True
                logger.info("KeyAuth: Initialized successfully")
            else:
                self.initialized = False
                logger.warning(f"KeyAuth: {json_response.get('message', 'Init failed')}")
                
        except Exception as e:
            logger.error(f"KeyAuth init error: {e}")
            self.initialized = False

    def license(self, key):
        """Проверка лицензионного ключа"""
        if not self.initialized:
            return False, "Сервис не инициализирован"
            
        try:
            hwid = self.__get_hwid()
            
            post_data = {
                "type": "license",
                "key": key,
                "hwid": hwid,
                "sessionid": self.sessionid,
                "name": self.name,
                "ownerid": self.ownerid
            }

            response = self.__do_request(post_data)
            
            try:
                json_response = json.loads(response)
            except:
                return False, "Ошибка сервера"

            if json_response.get("success"):
                logger.info("KeyAuth: License valid")
                return True, "Лицензия активирована!"
            else:
                message = json_response.get("message", "Неверный ключ")
                logger.warning(f"KeyAuth: {message}")
                return False, message
                
        except Exception as e:
            logger.error(f"KeyAuth license error: {e}")
            return False, str(e)

    def __get_hwid(self):
        """Получение уникального ID оборудования"""
        try:
            if sys.platform == "win32":
                import subprocess
                result = subprocess.check_output(
                    'wmic csproduct get uuid', 
                    shell=True, 
                    stderr=subprocess.DEVNULL
                ).decode().split('\n')[1].strip()
                return result
            else:
                import uuid as uuid_module
                return str(uuid_module.getnode())
        except:
            import uuid as uuid_module
            return str(uuid_module.uuid4())

    def __do_request(self, post_data):
        """Отправка запроса к KeyAuth API"""
        try:
            response = requests.post(
                "https://keyauth.win/api/1.2/",
                data=post_data,
                timeout=30
            )
            return response.text
        except Exception as e:
            logger.error(f"KeyAuth request error: {e}")
            return ""


import uuid

# Инициализация KeyAuth
keyauthapp = api(
    name="Eagles",
    ownerid="IJoPRCSjQ0",
    version="1.0",
    hash_to_check=getchecksum()
)

# Глобальная переменная режима
LICENSE_MODE = "none"  # "licensed", "demo", "none"


# ═══════════════════════════════════════════════════════════════
# TOKENIZER
# ═══════════════════════════════════════════════════════════════

class SimpleTokenizer:
    def __init__(self, vocab_path: Path, merges_path: Path):
        with open(vocab_path, 'r', encoding='utf-8') as f:
            self.encoder = json.load(f)
        self.decoder = {v: k for k, v in self.encoder.items()}
        
        with open(merges_path, 'r', encoding='utf-8') as f:
            lines = f.read().split('\n')
            start = 1 if lines and lines[0].startswith('#') else 0
            merges = [tuple(l.split()) for l in lines[start:] if len(l.split()) == 2]
        
        self.bpe_ranks = {m: i for i, m in enumerate(merges)}
        self.cache = {}
        self.sot_token = 49406
        self.eot_token = 49407
        self.context_length = 77
        self.pat = regex.compile(
            r"""'s|'t|'re|'ve|'m|'ll|'d|[\p{L}]+|[\p{N}]|[^\s\p{L}\p{N}]+""",
            regex.IGNORECASE
        )
    
    def bpe(self, token: str) -> str:
        if token in self.cache:
            return self.cache[token]
        word = tuple(token[:-1]) + (token[-1] + '</w>',)
        pairs = set(zip(word[:-1], word[1:]))
        if not pairs:
            return token + '</w>'
        while True:
            bigram = min(pairs, key=lambda p: self.bpe_ranks.get(p, float('inf')))
            if bigram not in self.bpe_ranks:
                break
            first, second = bigram
            new_word = []
            i = 0
            while i < len(word):
                try:
                    j = word.index(first, i)
                    new_word.extend(word[i:j])
                    i = j
                except ValueError:
                    new_word.extend(word[i:])
                    break
                if word[i] == first and i < len(word) - 1 and word[i + 1] == second:
                    new_word.append(first + second)
                    i += 2
                else:
                    new_word.append(word[i])
                    i += 1
            word = tuple(new_word)
            if len(word) == 1:
                break
            pairs = set(zip(word[:-1], word[1:]))
        result = ' '.join(word)
        self.cache[token] = result
        return result
    
    def encode(self, text: str) -> List[int]:
        tokens = []
        for match in self.pat.findall(text.lower().strip()):
            for t in self.bpe(match).split(' '):
                if t in self.encoder:
                    tokens.append(self.encoder[t])
        return tokens
    
    def tokenize(self, texts: List[str]) -> np.ndarray:
        result = np.zeros((len(texts), self.context_length), dtype=np.int64)
        for i, text in enumerate(texts):
            tokens = [self.sot_token] + self.encode(text)[:75] + [self.eot_token]
            result[i, :len(tokens)] = tokens
        return result


# ═══════════════════════════════════════════════════════════════
# CLIP MODEL
# ═══════════════════════════════════════════════════════════════

class CLIPModelONNX:
    CAR_PROMPTS = {
        "exterior": [
            "a photograph of a car exterior",
            "a photo of a vehicle from outside",
            "car parked on the street",
            "front view of a car",
            "side view of a car",
            "rear view of a car",
        ],
        "interior": [
            "a photograph of a car interior",
            "car dashboard and steering wheel",
            "inside of a vehicle with seats",
            "car cabin interior view",
            "driver seat and dashboard",
        ],
        "not_car": [
            "a photograph without any car",
            "random photograph of nature",
            "picture of people without cars",
        ],
        # рекламные слайды дилера в галерее: текст, таблицы рассрочки, QR-коды
        "promo": [
            "a document page with a lot of text",
            "a table with prices and numbers",
            "a poster with QR codes",
            "a page of text on a white background",
            "an infographic with text",
            "a brochure page with several small pictures and text",
        ],
    }
    # Эмбеддинги этих фраз посчитаны заранее и лежат в models/text_embeddings.npz.
    # Если меняете фразы — файл нужно пересчитать текстовой моделью CLIP (в сборку она не входит).
    
    def __init__(self):
        self._probe: Optional[Tuple[np.ndarray, float]] = None
        self.models_dir = MODELS_DIR
        self.visual_session = None
        self.text_session = None
        self.tokenizer = None
        self._loaded = False
        self._lock = Lock()
        self._text_embeddings = {}
        self._load_error = None
        self._vis_in = None
        self._vis_out = None
        self._txt_in = None
        self._txt_out = None
    
    @property
    def is_loaded(self) -> bool:
        return self._loaded
    
    @property
    def load_error(self) -> Optional[str]:
        return self._load_error
    
    def check_files(self) -> Tuple[bool, List[str]]:
        """ОБЛЕГЧЁННАЯ СХЕМА: нужны только визуальная модель и файл эмбеддингов.
        Текстовая модель (243 МБ) и словари больше не требуются — текстовые
        эмбеддинги посчитаны заранее и лежат в text_embeddings.npz (7 КБ)."""
        missing = []
        if not self._visual_path():
            missing.append("clip_visual_int8.onnx (или clip_visual.onnx)")
        if not (self.models_dir / "text_embeddings.npz").exists():
            # запасной путь: старая схема с текстовой моделью
            legacy = ["clip_text.onnx", "vocab.json", "merges.txt"]
            if any(not (self.models_dir / f).exists() for f in legacy):
                missing.append("text_embeddings.npz")
        return len(missing) == 0, missing
    
    def _visual_path(self) -> Optional[Path]:
        """Сначала лёгкая INT8-модель (84 МБ), потом обычная (336 МБ)"""
        for name in ("clip_visual_int8.onnx", "clip_visual.onnx"):
            p = self.models_dir / name
            if p.exists():
                return p
        return None
    
    def get_models_info(self) -> str:
        lines = [f"📁 Models: {self.models_dir}", f"   Exists: {self.models_dir.exists()}"]
        if self.models_dir.exists():
            for f in sorted(self.models_dir.iterdir()):
                if f.is_file():
                    lines.append(f"   ✓ {f.name}: {f.stat().st_size/1024/1024:.2f} MB")
        return "\n".join(lines)
    
    def load(self) -> bool:
        with self._lock:
            if self._loaded:
                return True
            self._load_error = None
            try:
                if not self.models_dir.exists():
                    self._load_error = f"Папка не найдена: {self.models_dir}"
                    return False
                
                ok, missing = self.check_files()
                if not ok:
                    self._load_error = f"Нет файлов: {', '.join(missing)}"
                    return False
                
                opts = ort.SessionOptions()
                opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                opts.intra_op_num_threads = 4
                
                providers = ['CPUExecutionProvider']
                if 'CUDAExecutionProvider' in ort.get_available_providers():
                    providers = ['CUDAExecutionProvider'] + providers
                
                vis_path = self._visual_path()
                logger.info(f"📥 Loading Visual model: {vis_path.name}")
                self.visual_session = ort.InferenceSession(
                    str(vis_path), opts, providers=providers
                )
                self._vis_in = self.visual_session.get_inputs()[0].name
                self._vis_out = self.visual_session.get_outputs()[0].name
                
                # Текстовые эмбеддинги: готовый файл (мгновенно) вместо
                # загрузки 243-мегабайтной текстовой модели
                npz_path = self.models_dir / "text_embeddings.npz"
                if npz_path.exists():
                    logger.info("📥 Loading precomputed text embeddings...")
                    data = np.load(str(npz_path))
                    self._text_embeddings = {k: data[k].astype(np.float32) for k in data.files
                                             if not k.startswith("probe_")}
                    # дообученный на реальных фото объявлений классификатор «автомобиль / не автомобиль»
                    if "probe_w" in data.files and "probe_b" in data.files:
                        self._probe = (data["probe_w"].astype(np.float32).flatten(),
                                       float(data["probe_b"].flatten()[0]))
                else:
                    logger.info("📥 Legacy mode: loading text model + tokenizer...")
                    self.text_session = ort.InferenceSession(
                        str(self.models_dir / "clip_text.onnx"), opts, providers=providers
                    )
                    self._txt_in = self.text_session.get_inputs()[0].name
                    self._txt_out = self.text_session.get_outputs()[0].name
                    self.tokenizer = SimpleTokenizer(
                        self.models_dir / "vocab.json",
                        self.models_dir / "merges.txt"
                    )
                    self._precompute()
                
                self._loaded = True
                logger.info("✅ CLIP loaded!")
                return True
            except Exception as e:
                self._load_error = str(e)
                logger.error(f"❌ {e}")
                traceback.print_exc()
                return False
    
    def _precompute(self):
        for cat, prompts in self.CAR_PROMPTS.items():
            if not prompts:
                continue
            tokens = self.tokenizer.tokenize(prompts)
            if 'int32' in self.text_session.get_inputs()[0].type:
                tokens = tokens.astype(np.int32)
            emb = self.text_session.run([self._txt_out], {self._txt_in: tokens})[0]
            emb = emb / (np.linalg.norm(emb, axis=-1, keepdims=True) + 1e-8)
            self._text_embeddings[cat] = emb.mean(axis=0).flatten()
    
    def _preprocess(self, image: Image.Image) -> np.ndarray:
        image = image.convert("RGB").resize((224, 224), Image.LANCZOS)
        arr = np.array(image).astype(np.float32) / 255.0
        mean = np.array([0.48145466, 0.4578275, 0.40821073])
        std = np.array([0.26862954, 0.26130258, 0.27577711])
        arr = (arr - mean) / std
        return np.expand_dims(arr.transpose(2, 0, 1), 0).astype(np.float32)
    
    def classify(self, image: Image.Image) -> Tuple[str, Dict[str, float]]:
        if not self._loaded:
            return "unknown", {}
        try:
            emb = self.visual_session.run([self._vis_out], {self._vis_in: self._preprocess(image)})[0]
            emb = emb.flatten()
            emb = emb / (np.linalg.norm(emb) + 1e-8)
            scores = {cat: float(np.dot(emb, te)) for cat, te in self._text_embeddings.items()}
            exp_s = {k: np.exp(v * 100) for k, v in scores.items()}
            total = sum(exp_s.values())
            probs = {k: v / total for k, v in exp_s.items()}
            if self._probe is not None:
                # итоговая уверенность «это фото автомобиля»: среднее двух независимых оценок —
                # по описаниям классов и по классификатору, обученному на фото из объявлений
                w, b = self._probe
                trained = 1.0 / (1.0 + float(np.exp(-(float(np.dot(emb, w)) + b))))
                zero = probs.get("exterior", 0) + probs.get("interior", 0)
                probs["_car"] = (zero + trained) / 2
            return max((k for k in probs if not k.startswith("_")), key=probs.get), probs
        except Exception as e:
            logger.warning(f"Classify error: {e}")
            return "unknown", {}
    
    def is_car_photo(self, image: Image.Image, target: str = "any", 
                     threshold: float = 0.5) -> Tuple[bool, str, float]:
        cat, probs = self.classify(image)
        if cat not in ("exterior", "interior"):
            # в имя файла идёт только «exterior» или «interior»
            cat = "exterior" if probs.get("exterior", 0) >= probs.get("interior", 0) else "interior"
        zero = probs.get("exterior", 0) + probs.get("interior", 0)
        car = probs.get("_car", zero)
        if target == "any":
            return bool(car > threshold), cat, float(car)
        elif target in ("exterior", "interior"):
            # доля нужного вида среди «кузов + салон», умноженная на уверенность, что это вообще автомобиль
            conf = float(car * probs.get(target, 0) / zero) if zero > 1e-9 else 0.0
            return bool(conf > threshold), cat, conf
        else:
            conf = 1 - probs.get("not_car", 0)
            return cat != "not_car", cat, conf

clip_model = CLIPModelONNX()


# ═══════════════════════════════════════════════════════════════
# CACHE
# ═══════════════════════════════════════════════════════════════

class LRUCache:
    def __init__(self, max_mb: int = 512):
        self.max_bytes = max_mb * 1024 * 1024
        self.size = 0
        self.cache: OrderedDict = OrderedDict()
        self.lock = Lock()
    
    def get(self, key: str) -> Optional[bytes]:
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
        return None
    
    def put(self, key: str, data: bytes):
        sz = len(data)
        if sz > self.max_bytes * 0.5:
            return
        with self.lock:
            while self.size + sz > self.max_bytes and self.cache:
                _, old = self.cache.popitem(last=False)
                self.size -= len(old)
            self.cache[key] = data
            self.size += sz
    
    def clear(self):
        with self.lock:
            self.cache.clear()
            self.size = 0
        gc.collect()


# ═══════════════════════════════════════════════════════════════
# CONFIG
# ═══════════════════════════════════════════════════════════════

@dataclass
class AppConfig:
    save_folder: str = str(PHOTO_BASE_DIR)
    headless: bool = True
    skip_validation: bool = False
    use_ai_filter: bool = True
    ai_filter_type: str = "any"
    ai_threshold: float = 0.7
    scrolls: int = DEFAULT_SCROLLS
    pause: float = DEFAULT_PAUSE
    proxy: str = ""               # список прокси, по одному в строке
    proxy_enabled: bool = False
    proxy_rotate: bool = False    # по очереди на каждое объявление
    keep_rejected: bool = False   # отсеянные ИИ фото складывать в подпапку
    theme: str = "system"
    sound_notification: bool = True
    auto_open_folder: bool = True
    folder_confirmed: bool = False
    auto_update: bool = True
    skipped_version: str = ""
    cache_size_mb: int = 512
    prefetch_count: int = 15
    download_workers: int = 8
    process_workers: int = 2
    
    def active_proxies(self) -> list:
        """Прокси, через которые сейчас нужно работать (пусто — напрямую)"""
        if not self.proxy_enabled:
            return []
        return parse_proxy_list(self.proxy)[0]
    
    def save(self):
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(self._to_dict(), f, indent=2, ensure_ascii=False)
        except:
            pass
    
    def _to_dict(self) -> dict:
        return {
            "save_folder": self.save_folder,
            "headless": self.headless,
            "skip_validation": self.skip_validation,
            "use_ai_filter": self.use_ai_filter,
            "ai_filter_type": self.ai_filter_type,
            "ai_threshold": self.ai_threshold,
            "scrolls": self.scrolls,
            "pause": self.pause,
            "proxy": self.proxy,
            "proxy_enabled": self.proxy_enabled,
            "proxy_rotate": self.proxy_rotate,
            "keep_rejected": self.keep_rejected,
            "theme": self.theme,
            "sound_notification": self.sound_notification,
            "auto_open_folder": self.auto_open_folder,
            "folder_confirmed": self.folder_confirmed,
            "auto_update": self.auto_update,
            "skipped_version": self.skipped_version,
            "cache_size_mb": self.cache_size_mb,
            "prefetch_count": self.prefetch_count,
            "download_workers": self.download_workers,
            "process_workers": self.process_workers,
        }
    
    @classmethod
    def load(cls) -> "AppConfig":
        try:
            if CONFIG_FILE.exists():
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                valid = {
                    "save_folder", "headless", "skip_validation", "use_ai_filter",
                    "ai_filter_type", "ai_threshold", "scrolls", "pause", "proxy",
                    "theme", "sound_notification", "auto_open_folder", "folder_confirmed",
                    "auto_update", "skipped_version", "cache_size_mb", "prefetch_count",
                    "download_workers", "process_workers",
                    "proxy_enabled", "proxy_rotate", "keep_rejected"
                }
                if "proxy_enabled" not in data and str(data.get("proxy") or "").strip():
                    data["proxy_enabled"] = True   # настройки прежней версии: прокси был вписан — значит включён
                return cls(**{k: v for k, v in data.items() if k in valid})
        except:
            pass
        return cls()


# ═══════════════════════════════════════════════════════════════
# ПРОКСИ
# ═══════════════════════════════════════════════════════════════

@dataclass
class ProxySpec:
    scheme: str
    host: str
    port: int
    user: str = ""
    password: str = ""

    @property
    def label(self) -> str:
        """Адрес без пароля — для журнала и окна настроек"""
        return f"{self.scheme}://{self.host}:{self.port}"

    @property
    def needs_bridge(self) -> bool:
        # браузер не умеет логин/пароль у прокси, а requests — SOCKS без доп. библиотек
        return bool(self.user) or self.scheme.startswith("socks")


def parse_proxy(line: str) -> Optional[ProxySpec]:
    """Понимает привычные записи: ip:port, ip:port:логин:пароль, логин:пароль@ip:port,
    логин:пароль:ip:port и то же самое с http://, https://, socks5:// в начале."""
    s = (line or "").strip()
    if not s or s.startswith("#"):
        return None
    scheme = "http"
    m = re.match(r"^([a-zA-Z][a-zA-Z0-9]*)://(.*)$", s)
    if m:
        scheme, s = m.group(1).lower(), m.group(2)
    s = s.strip().rstrip("/")
    scheme = {"https": "http", "socks": "socks5", "socks5h": "socks5", "socks4a": "socks4"}.get(scheme, scheme)
    if scheme not in ("http", "socks5", "socks4"):
        return None
    user = password = ""
    if "@" in s:
        cred, s = s.rsplit("@", 1)
        user, _, password = cred.partition(":")
    parts = s.split(":")
    try:
        if len(parts) == 2:
            host, port = parts[0], int(parts[1])
        elif len(parts) == 4 and parts[1].isdigit():
            host, port, user, password = parts[0], int(parts[1]), parts[2], parts[3]
        elif len(parts) == 4 and parts[3].isdigit():
            user, password, host, port = parts[0], parts[1], parts[2], int(parts[3])
        else:
            return None
    except ValueError:
        return None
    if not host or not (0 < port < 65536) or not re.match(r"^[A-Za-z0-9.\-_]+$", host):
        return None
    return ProxySpec(scheme, host, port, unquote(user), unquote(password))


def parse_proxy_list(text: str) -> Tuple[List[ProxySpec], List[str]]:
    """(распознанные прокси, строки с ошибкой)"""
    good, bad = [], []
    for line in re.split(r"[\r\n;]+", text or ""):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        spec = parse_proxy(line)
        if spec is None:
            bad.append(line)
        elif not any((p.scheme, p.host, p.port, p.user) == (spec.scheme, spec.host, spec.port, spec.user) for p in good):
            good.append(spec)
    return good, bad


class ProxyBridge:
    """Маленький локальный прокси на 127.0.0.1. Браузер ходит в него без пароля, а он сам
    подставляет логин/пароль и пересылает дальше — на HTTP- или SOCKS-прокси."""
    _bridges: Dict[Tuple, "ProxyBridge"] = {}
    _lock = Lock()

    @classmethod
    def address_for(cls, spec: ProxySpec) -> str:
        """Адрес, который можно отдать браузеру и requests"""
        if not spec.needs_bridge:
            return spec.label
        key = (spec.scheme, spec.host, spec.port, spec.user, spec.password)
        with cls._lock:
            bridge = cls._bridges.get(key)
            if bridge is None:
                bridge = cls._bridges[key] = ProxyBridge(spec)
        return f"http://127.0.0.1:{bridge.port}"

    def __init__(self, spec: ProxySpec):
        self.spec = spec
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(64)
        self.port = self.sock.getsockname()[1]
        Thread(target=self._serve, daemon=True, name="ProxyBridge").start()

    def _serve(self):
        while True:
            try:
                client, _ = self.sock.accept()
            except OSError:
                return
            Thread(target=self._handle, args=(client,), daemon=True).start()

    @staticmethod
    def _read_head(sock) -> bytes:
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = sock.recv(4096)
            if not chunk:
                break
            data += chunk
        return data

    @staticmethod
    def _recv_exact(sock, n: int) -> bytes:
        data = b""
        while len(data) < n:
            chunk = sock.recv(n - len(data))
            if not chunk:
                raise OSError("прокси закрыл соединение")
            data += chunk
        return data

    def _socks_connect(self, host: str, port: int):
        s = socket.create_connection((self.spec.host, self.spec.port), timeout=20)
        if self.spec.scheme == "socks4":
            ip = socket.inet_aton(socket.gethostbyname(host))
            s.sendall(b"\x04\x01" + port.to_bytes(2, "big") + ip + self.spec.user.encode() + b"\x00")
            if self._recv_exact(s, 8)[1] != 0x5A:
                raise OSError("SOCKS4: отказ")
            return s
        s.sendall(b"\x05\x02\x00\x02" if self.spec.user else b"\x05\x01\x00")
        ver, method = self._recv_exact(s, 2)
        if method == 0x02:
            u, p = self.spec.user.encode(), self.spec.password.encode()
            s.sendall(b"\x01" + bytes([len(u)]) + u + bytes([len(p)]) + p)
            if self._recv_exact(s, 2)[1] != 0:
                raise PermissionError("SOCKS5: неверный логин или пароль")
        elif method != 0x00:
            raise OSError("SOCKS5: способ входа не поддерживается")
        h = host.encode("idna")
        s.sendall(b"\x05\x01\x00\x03" + bytes([len(h)]) + h + port.to_bytes(2, "big"))
        rep = self._recv_exact(s, 4)
        if rep[1] != 0:
            raise OSError(f"SOCKS5: прокси не смог соединиться (код {rep[1]})")
        self._recv_exact(s, {1: 4, 4: 16}.get(rep[3]) or self._recv_exact(s, 1)[0])
        self._recv_exact(s, 2)
        return s

    def _handle(self, client):
        upstream = None
        try:
            client.settimeout(30)
            head = self._read_head(client)
            if not head:
                return
            first, _, rest = head.partition(b"\r\n")
            parts = first.split()
            if len(parts) < 3:
                return
            method, target = parts[0].upper(), parts[1].decode("latin-1")
            auth = b""
            if self.spec.user:
                token = base64.b64encode(f"{self.spec.user}:{self.spec.password}".encode()).decode()
                auth = f"Proxy-Authorization: Basic {token}\r\n".encode()

            if self.spec.scheme == "http":
                upstream = socket.create_connection((self.spec.host, self.spec.port), timeout=20)
                if method == b"CONNECT":
                    upstream.sendall(first + b"\r\n" + auth + rest)
                else:
                    upstream.sendall(first + b"\r\n" + auth + b"Connection: close\r\n" + rest)
            else:
                if method == b"CONNECT":
                    host, _, port = target.rpartition(":")
                    upstream = self._socks_connect(host.strip("[]"), int(port or 443))
                    client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
                    extra = head.partition(b"\r\n\r\n")[2]
                    if extra:
                        upstream.sendall(extra)
                else:
                    u = urlparse(target)
                    upstream = self._socks_connect(u.hostname or "", u.port or 80)
                    path = (u.path or "/") + (("?" + u.query) if u.query else "")
                    upstream.sendall(parts[0] + b" " + path.encode("latin-1") + b" " + parts[2] + b"\r\n"
                                     + b"Connection: close\r\n" + rest)
            self._pipe(client, upstream)
        except PermissionError:
            self._reply(client, 407, "Proxy Authentication Required")
        except Exception:
            self._reply(client, 502, "Bad Gateway")
        finally:
            for s in (client, upstream):
                try:
                    if s:
                        s.close()
                except Exception:
                    pass

    @staticmethod
    def _reply(client, code: int, text: str):
        try:
            client.sendall(f"HTTP/1.1 {code} {text}\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".encode())
        except Exception:
            pass

    @staticmethod
    def _pipe(a, b):
        import select
        a.settimeout(None)
        b.settimeout(None)
        socks = [a, b]
        while True:
            ready, _, bad = select.select(socks, [], socks, 120)
            if bad or not ready:
                return
            for s in ready:
                data = s.recv(65536)
                if not data:
                    return
                (b if s is a else a).sendall(data)


def check_proxy(spec: ProxySpec, timeout: float = 12.0) -> Tuple[bool, str]:
    """Пробует выйти в интернет через прокси. (работает?, что показать человеку)"""
    address = ProxyBridge.address_for(spec)
    started = time.time()
    last = "не отвечает"
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            r = requests.get(url, proxies={"http": address, "https": address}, timeout=timeout,
                             headers={"User-Agent": USER_AGENT})
            ip = r.text.strip()
            if r.status_code == 200 and re.match(r"^[0-9a-fA-F:.]{7,45}$", ip):
                return True, f"работает · IP {ip} · {time.time() - started:.1f} с"
            last = f"ответ {r.status_code}"
        except requests.exceptions.ProxyError as e:
            text = str(e)
            last = "неверный логин или пароль" if "407" in text else "прокси не соединяется"
            if "407" in text:
                break
        except requests.exceptions.Timeout:
            last = f"не отвечает за {int(timeout)} с"
        except Exception as e:
            last = "прокси не соединяется"
    return False, last


# ═══════════════════════════════════════════════════════════════
# THREAD-SAFE STATS
# ═══════════════════════════════════════════════════════════════

class DownloadStats:
    """Thread-safe статистика загрузок"""
    
    def __init__(self):
        self._lock = Lock()
        self._total_found = 0
        self._duplicates = 0
        self._filtered_size = 0
        self._filtered_ai = 0
        self._saved = 0
        self._errors = 0
        self._start_time = 0.0
        self._exterior_count = 0
        self._interior_count = 0
    
    @property
    def total_found(self) -> int:
        with self._lock:
            return self._total_found
    
    @total_found.setter
    def total_found(self, value: int):
        with self._lock:
            self._total_found = value
    
    @property
    def duplicates(self) -> int:
        with self._lock:
            return self._duplicates
    
    @property
    def filtered_size(self) -> int:
        with self._lock:
            return self._filtered_size
    
    @property
    def filtered_ai(self) -> int:
        with self._lock:
            return self._filtered_ai
    
    @property
    def saved(self) -> int:
        with self._lock:
            return self._saved
    
    @property
    def errors(self) -> int:
        with self._lock:
            return self._errors
    
    @property
    def start_time(self) -> float:
        with self._lock:
            return self._start_time
    
    @start_time.setter
    def start_time(self, value: float):
        with self._lock:
            self._start_time = value
    
    @property
    def exterior_count(self) -> int:
        with self._lock:
            return self._exterior_count
    
    @property
    def interior_count(self) -> int:
        with self._lock:
            return self._interior_count
    
    @property
    def elapsed(self) -> str:
        with self._lock:
            if self._start_time == 0:
                return "0:00"
            s = int(time.time() - self._start_time)
            return f"{s // 60}:{s % 60:02d}"
    
    def inc_duplicates(self):
        with self._lock:
            self._duplicates += 1
    
    def inc_filtered_size(self):
        with self._lock:
            self._filtered_size += 1
    
    def inc_filtered_ai(self):
        with self._lock:
            self._filtered_ai += 1
    
    def inc_saved(self):
        with self._lock:
            self._saved += 1
            return self._saved
    
    def inc_errors(self):
        with self._lock:
            self._errors += 1
    
    def inc_exterior(self):
        with self._lock:
            self._exterior_count += 1
    
    def inc_interior(self):
        with self._lock:
            self._interior_count += 1
    
    def reset(self):
        with self._lock:
            self._total_found = 0
            self._duplicates = 0
            self._filtered_size = 0
            self._filtered_ai = 0
            self._saved = 0
            self._errors = 0
            self._start_time = 0.0
            self._exterior_count = 0
            self._interior_count = 0
    
    def snapshot(self) -> dict:
        with self._lock:
            return {
                "total_found": self._total_found,
                "duplicates": self._duplicates,
                "filtered_size": self._filtered_size,
                "filtered_ai": self._filtered_ai,
                "saved": self._saved,
                "errors": self._errors,
                "exterior_count": self._exterior_count,
                "interior_count": self._interior_count,
                "elapsed": f"{int(time.time() - self._start_time) // 60}:{int(time.time() - self._start_time) % 60:02d}" if self._start_time else "0:00"
            }


# ═══════════════════════════════════════════════════════════════
# UTILS
# ═══════════════════════════════════════════════════════════════

_DCT32 = None

def phash64(img: Image.Image) -> int:
    """Перцептивный хеш 64 бита (DCT 32x32, как в imagehash.phash), только на numpy —
    без scipy и PyWavelets, которые добавляли к установщику десятки мегабайт."""
    global _DCT32
    if _DCT32 is None:
        k = np.arange(32)
        _DCT32 = np.cos(np.pi * (2 * k[None, :] + 1) * k[:, None] / 64.0)
    a = np.asarray(img.convert("L").resize((32, 32), Image.LANCZOS), dtype=np.float64)
    low = (_DCT32 @ a @ _DCT32.T)[:8, :8]
    bits = (low > np.median(low)).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def html_to_text(raw: str) -> str:
    """Описание из данных страницы приходит в HTML — превращаем в обычный текст с абзацами."""
    if not raw:
        return ""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", str(raw))
    t = re.sub(r"(?i)<li[^>]*>", "\n• ", t)
    t = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>|</ul>|</ol>|</h[1-6]>|</tr>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = html_lib.unescape(t).replace("\xa0", " ").replace("\r", "")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")]
    out: List[str] = []
    for ln in lines:
        if ln == "•":
            continue
        if not ln and (not out or not out[-1]):
            continue
        if ln.startswith("•") and len(out) >= 2 and not out[-1] and out[-2].startswith("•"):
            out.pop()                        # пункты одного списка идут подряд, без пустых строк
        out.append(ln)
    return "\n".join(out).strip()


def parse_price_text(text: str) -> str:
    """«€ 38.888,-» -> «€ 38888», «12 500 €» -> «€ 12500». Пустая строка, если цены нет."""
    text = (text or "").replace("\xa0", " ").replace(" ", " ")
    m = re.search(r"([€$£])\s*(\d[\d.,' ]*)|(\d[\d.,' ]*)\s*([€$£])", text)
    if not m:
        return ""
    currency = m.group(1) or m.group(4)
    amount = (m.group(2) or m.group(3)).strip()
    amount = re.sub(r"[.,]\d{1,2}$", "", amount)  # копейки/центы
    digits = re.sub(r"\D", "", amount)
    return f"{currency} {digits}" if digits else ""


def safe_slug(name: str, maxlen=80) -> str:
    if not name:
        return "site"
    name = re.sub(r'[\/:*?"<>|]+', "", name).strip()
    name = re.sub(r"\s+", "_", name)
    return (name[:maxlen].strip("_") or "site")


def validate_image(content: bytes, min_w=300, min_h=200):
    try:
        img = Image.open(BytesIO(content))
        img.verify()
        img = Image.open(BytesIO(content))
        w, h = img.size
        if w < min_w or h < min_h:
            return False, f"Small: {w}x{h}"
        ar = w / h if h else 0
        if ar < MIN_ASPECT_RATIO or ar > MAX_ASPECT_RATIO:
            return False, f"Ratio: {ar:.2f}"
        return True, "OK"
    except:
        return False, "Format error"


def normalize_url(url: str, base: str = "") -> str:
    if not url or url.startswith("data:") or "blob:" in url:
        return ""
    url = url.strip()
    
    # Проверка на пустые или слишком короткие URL
    if len(url) < 10:
        return ""
    
    if url.startswith("///"):
        url = "https://" + url.lstrip("/")
    elif url.startswith("//"):
        url = "https:" + url
    elif url.startswith("/") and base:
        url = urljoin(base, url)
    
    # Проверка что это валидный URL
    if not url.startswith("http"):
        return ""
    
    try:
        parsed = urlparse(url)
        if not parsed.netloc or not parsed.scheme:
            return ""
        
        scheme = parsed.scheme
        domain = parsed.netloc.lower()
        
        # Специальная обработка для classistatic.de (CDN Mobile.de)
        if "classistatic.de" in domain:
            # ВАЖНО: Сохраняем query параметры для classistatic.de!
            query = parsed.query
            # Меняем rule на максимальный размер
            if "rule=mo-" in query:
                query = re.sub(r'rule=mo-\d+', 'rule=mo-1600', query)
            clean = urlunparse((scheme, parsed.netloc, parsed.path, "", query, ""))
            return clean
        
        # Специальная обработка для Autoplius CDN
        if "autoplius-img.dgn.lt" in domain or "autoplius.lt" in domain:
            # Для Autoplius просто возвращаем чистый URL без query
            clean = urlunparse((scheme, parsed.netloc, parsed.path, "", "", ""))
            # Конвертируем миниатюры в полноразмерные (ann_4_ -> ann_3_)
            # ann_2_ — полный размер (до 1920 px); остальные номера — уменьшенные копии того же фото
            clean = re.sub(r"/ann_(?:3|4|5|7|25)_", "/ann_2_", clean)
            return clean
        
        # Специальная обработка для Openlane CDN
        if "images.openlane.eu" in domain or "openlane.eu" in domain:
            # Для Openlane просто возвращаем чистый URL без query
            clean = urlunparse((scheme, parsed.netloc, parsed.path, "", "", ""))
            return clean
        
        # Otomoto / OLX CDN: ...files/xxxx;s=320x240 -> убираем ;s=WxH,
        # получаем оригинал И схлопываем все размерные варианты одного фото в один URL
        if "apollo.olxcdn.com" in domain or "olxcdn" in domain:
            # Адрес без размера отдаёт уменьшенную картинку 1000 px. С размером «5120x0» (его же
            # использует сам сайт в полноэкранной галерее) CDN отдаёт оригинал и больше оригинала
            # не растягивает. Все варианты одного фото дают один адрес.
            if parsed.path.endswith("/image"):
                return urlunparse((scheme, parsed.netloc, parsed.path, "s=5120x0;q=90", "", ""))
            return urlunparse((scheme, parsed.netloc, parsed.path, "", "", ""))
        
        # Для других сайтов
        clean = urlunparse((scheme, parsed.netloc, parsed.path, "", "", ""))
        
        if "mobile.de" in domain:
            clean = re.sub(r'/\d+x\d+/', '/1600x1200/', clean)
            clean = re.sub(r'_\d+x\d+\.', '_1600x1200.', clean)
        elif "autoscout24" in domain:
            # Новый CDN: .../listing-images/xxx.jpg/250x188.webp -> убираем трансформ-суффикс,
            # остаётся оригинальный .jpg (схлопывает все превью одного фото в один URL)
            clean = re.sub(r'(\.(?:jpe?g|png|webp))/\d+x\d+(?:\.(?:webp|jpe?g|png|avif))?$', r'\1', clean, flags=re.I)
            clean = re.sub(r'/\d+x\d+/', '/1920x1080/', clean)
        
        return clean
    except:
        return ""


def is_service_image(src: str) -> bool:
    if not src:
        return True
    src = src.lower()
    block = ["icon", "logo", "favicon", "badge", "placeholder", "avatar",
             "loading", "spinner", "cursor", ".svg", ".gif", "pixel", "button",
             "tracking", "analytics", "ad.", "ads.", "banner",
             # доп. мусор: карты, флаги, спрайты, соцсети, аватары дилеров, платёжки
             "sprite", "flag", "payment", "captcha", "maps.google", "gravatar",
             "doubleclick", "facebook.com", "fbcdn", "twitter", "linkedin",
             "dealer-", "seller-", "emblem", "watermark-", "/static/img/ui",
             "cookie", "consent", "newsletter", "promo-", "widget"]
    return any(b in src for b in block)


def detect_site(url: str) -> str:
    """Определяет сайт по URL"""
    domain = urlparse(url).netloc.lower()
    for site_name, domains in SUPPORTED_SITES.items():
        for d in domains:
            if d in domain:
                return site_name
    return "unknown"


def get_folder_name_from_title(title: str, save_root: str) -> str:
    """Создаёт путь папки из названия объявления"""
    today = datetime.now().strftime("%Y-%m-%d")
    safe_title = safe_slug(title or "auto", maxlen=60)
    return str(Path(save_root) / today / safe_title)


def get_folder_name(url: str, save_root: str, title: str = None) -> str:
    """Получает имя папки для сохранения"""
    try:
        if title:
            return get_folder_name_from_title(title, save_root)
        
        parsed = urlparse(url)
        today = datetime.now().strftime("%Y-%m-%d")
        
        # Пробуем получить заголовок из страницы
        fetch_title = None
        try:
            r = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=8)
            if r.ok:
                m = re.search(r"<title>(.*?)</title>", r.text, re.I | re.S)
                if m:
                    fetch_title = safe_slug(m.group(1))
        except:
            pass
        
        fetch_title = fetch_title or f"site_{parsed.netloc}"
        return str(Path(save_root) / today / fetch_title)
    except:
        return str(Path(save_root) / datetime.now().strftime("%Y-%m-%d") / "unknown")


def open_folder(path: str):
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", path])
        else:
            subprocess.run(["xdg-open", path])
    except:
        pass


# ═══════════════════════════════════════════════════════════════
# SELENIUM
# ═══════════════════════════════════════════════════════════════

class BrowserNotFound(Exception):
    """На компьютере нет ни Chrome, ни Edge"""


BROWSER_NAMES = {"chrome": "Google Chrome", "edge": "Microsoft Edge"}


def find_browsers() -> List[Tuple[str, str]]:
    """Установленные браузеры в порядке предпочтения: Chrome, затем Edge.
    Edge есть в любой Windows 10/11, поэтому без Chrome программа работает через него."""
    found = []
    if sys.platform == "win32":
        roots = [os.environ.get(v) for v in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
        for kind, rel in (("chrome", r"Google\Chrome\Application\chrome.exe"),
                          ("edge", r"Microsoft\Edge\Application\msedge.exe")):
            for root in roots:
                if root and (Path(root) / rel).exists():
                    found.append((kind, str(Path(root) / rel)))
                    break
    else:
        import shutil
        for kind, names in (("chrome", ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")),
                            ("edge", ("microsoft-edge", "microsoft-edge-stable"))):
            for name in names:
                path = shutil.which(name)
                if path:
                    found.append((kind, path))
                    break
    return found


# Окно «за краем экрана»: сайт видит обычный браузер, а человек его не видит и оно не мешает работать.
# Нужно для сайтов, которые не пускают по-настоящему скрытый браузер (Mobile.de).
OFFSCREEN_ARGS = ("--window-position=-32000,-32000", "--disable-backgrounding-occluded-windows",
                  "--disable-renderer-backgrounding", "--disable-background-timer-throttling")


def _browser_options(kind: str, binary: str, headless: bool, proxy: Optional[str], offscreen: bool = False):
    opts = Options() if kind == "chrome" else EdgeOptions()
    opts.binary_location = binary
    for arg in ("--disable-blink-features=AutomationControlled", "--disable-infobars", "--no-sandbox",
                "--disable-dev-shm-usage", "--disable-gpu", "--window-size=1920,1080",
                "--disable-notifications", "--no-first-run", "--no-default-browser-check"):
        opts.add_argument(arg)
    opts.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
    opts.add_experimental_option("prefs", {"profile.default_content_setting_values.notifications": 2})
    if headless:
        opts.add_argument("--headless=new")
    elif offscreen:
        for arg in OFFSCREEN_ARGS:
            opts.add_argument(arg)
    if proxy:
        opts.add_argument(f"--proxy-server={proxy}")
    return opts


def _start_browser(kind: str, opts):
    """Драйвер под установленную версию браузера подбирает Selenium сам;
    если не вышло — пробуем webdriver-manager."""
    no_window = 0x08000000 if sys.platform == "win32" else 0  # без чёрного окна консоли
    service_cls, driver_cls = (Service, webdriver.Chrome) if kind == "chrome" else (EdgeService, webdriver.Edge)
    try:
        svc = service_cls()
        svc.creation_flags = no_window
        return driver_cls(service=svc, options=opts)
    except Exception as first:
        logger.warning(f"{kind}: Selenium Manager не запустил браузер: {str(first)[:200]}")
        if kind == "chrome":
            path = ChromeDriverManager().install()
        else:
            from webdriver_manager.microsoft import EdgeChromiumDriverManager
            path = EdgeChromiumDriverManager().install()
        svc = service_cls(path)
        svc.creation_flags = no_window
        return driver_cls(service=svc, options=opts)


def _finish_driver(drv, kind: str, headless: bool, offscreen: bool = False):
    """Убираем признаки автоматизации и запоминаем настоящий User-Agent браузера"""
    try:
        drv.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
            "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
        })
    except Exception:
        pass
    ua = ""
    try:
        ua = drv.execute_script("return navigator.userAgent") or ""
        if "Headless" in ua:
            # скрытый браузер представляется как «HeadlessChrome» — сайты режут его первым делом
            ua = ua.replace("Headless", "")
            drv.execute_cdp_cmd("Network.setUserAgentOverride", {"userAgent": ua})
    except Exception:
        pass
    drv.pg_user_agent = ua or USER_AGENT
    drv.pg_browser = kind
    drv.pg_headless = headless
    drv.pg_offscreen = bool(offscreen and not headless)
    if drv.pg_offscreen:
        try:
            drv.set_window_position(-32000, -32000)   # если браузер сам вернул окно на экран
        except Exception:
            pass
    return drv


def show_browser_window(drv) -> None:
    """Возвращает окно из-за края экрана — когда нужна помощь человека (проверка «я не робот»)"""
    try:
        drv.set_window_position(60, 40)
        drv.set_window_size(1280, 900)
        drv.pg_offscreen = False
    except Exception:
        pass


def create_driver(headless=True, proxy=None, offscreen=False):
    browsers = find_browsers()
    if not browsers:
        raise BrowserNotFound()
    errors = []
    for kind, binary in browsers:
        try:
            drv = _start_browser(kind, _browser_options(kind, binary, headless, proxy, offscreen))
            return _finish_driver(drv, kind, headless, offscreen)
        except Exception as e:
            logger.warning(f"Не удалось запустить {BROWSER_NAMES[kind]}: {e}")
            errors.append(f"{BROWSER_NAMES[kind]}: {str(e).splitlines()[0][:120]}")
    raise RuntimeError("Браузер не запустился. " + " | ".join(errors))


def create_driver_undetected(headless=True, proxy=None, offscreen=False):
    """Драйвер для сайтов с защитой Cloudflare (openlane.eu). Работает только с Chrome;
    без Chrome или при ошибке — обычный драйвер."""
    has_chrome = any(kind == "chrome" for kind, _ in find_browsers())
    if not UC_AVAILABLE or not has_chrome:
        return create_driver(headless, proxy, offscreen)
    try:
        options = uc.ChromeOptions()
        for arg in ("--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu",
                    "--window-size=1920,1080", "--disable-notifications"):
            options.add_argument(arg)
        if proxy:
            options.add_argument(f"--proxy-server={proxy}")
        if offscreen and not headless:
            for arg in OFFSCREEN_ARGS:
                options.add_argument(arg)
        drv = uc.Chrome(options=options, headless=headless, use_subprocess=True, version_main=None)
        return _finish_driver(drv, "chrome", headless, offscreen)
    except Exception as e:
        logger.warning(f"undetected-chromedriver не запустился: {e} — обычный драйвер")
        return create_driver(headless, proxy, offscreen)


BLOCK_MARKERS = (
    "just a moment", "attention required", "access denied", "zugriff verweigert", "zugriff gesperrt",
    "verify you are human", "are you a human", "are you a robot", "pardon our interruption",
    "checking your browser", "unusual traffic", "request blocked", "captcha", "bot protection",
    "подтвердите, что вы не робот", "sprawdzamy", "nie jesteś robotem",
    "why have i been blocked", "you have been blocked",
)


def page_blocked(driver) -> bool:
    """Сайт показал заглушку «вы робот» вместо объявления.
    Смотрим заголовок и видимый текст; на настоящем объявлении текста много."""
    try:
        title = (driver.title or "").lower()
        body = (driver.execute_script(
            "return document.body ? document.body.innerText.slice(0, 3000) : ''") or "").lower()
    except Exception:
        return False
    if any(m in title for m in BLOCK_MARKERS):
        return True
    if not title.strip() and len(body.strip()) < 40:
        return True  # пустая страница без заголовка — так выглядит проверка Akamai (mobile.de)
    return len(body) < 700 and any(m in body for m in BLOCK_MARKERS)


DIAG_DIR = APP_DATA_DIR / "diag"
DIAG_KEEP = 12


def save_diagnostics(driver, site: str, info: dict) -> None:
    """Сохраняет, что программа увидела на странице: HTML, снимок экрана и найденные адреса фото.
    По этим файлам разработчик воспроизводит проблему с конкретным сайтом. Хранятся последние
    12 объявлений в папке настроек программы; наружу уходят только через кнопку «Отчёт»."""
    try:
        DIAG_DIR.mkdir(parents=True, exist_ok=True)
        old = sorted(d for d in DIAG_DIR.iterdir() if d.is_dir())
        for d in old[:max(0, len(old) - DIAG_KEEP + 1)]:
            shutil.rmtree(d, ignore_errors=True)
        folder = DIAG_DIR / f"{datetime.now():%Y%m%d_%H%M%S_%f}_{site}"
        folder.mkdir(parents=True, exist_ok=True)
        info = dict(info, version=VERSION, edition=EDITION, site=site,
                    browser=getattr(driver, "pg_browser", ""), headless=getattr(driver, "pg_headless", None),
                    user_agent=getattr(driver, "pg_user_agent", ""))
        try:
            info["page_title"] = driver.title
            info["final_url"] = driver.current_url
        except Exception:
            pass
        (folder / "info.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            (folder / "page.html").write_text(driver.page_source[:6_000_000], encoding="utf-8", errors="replace")
        except Exception as e:
            logger.warning(f"diag: html: {e}")
        try:
            driver.save_screenshot(str(folder / "page.png"))
        except Exception as e:
            logger.warning(f"diag: screenshot: {e}")
    except Exception as e:
        logger.warning(f"diag: {e}")


def build_report(journal_text: str, config: "AppConfig") -> Path:
    """Собирает отчёт для разработчика в один zip на рабочем столе."""
    desktop = Path.home() / "Desktop"
    target_dir = desktop if desktop.exists() else Path(config.save_folder)
    target_dir.mkdir(parents=True, exist_ok=True)
    dest = target_dir / f"PhotoGrabber_report_{datetime.now():%Y-%m-%d_%H-%M}.zip"
    settings = config._to_dict()
    settings["proxy"] = "задан" if settings.get("proxy") else "нет"  # сам адрес прокси в отчёт не идёт
    system = {
        "version": VERSION, "edition": EDITION, "installed": INSTALLED,
        "windows": platform.platform(), "browsers": find_browsers(),
        "ai_loaded": clip_model.is_loaded, "settings": settings,
    }
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("system.json", json.dumps(system, ensure_ascii=False, indent=2))
        z.writestr("journal.txt", journal_text)
        if LOG_FILE.exists():
            try:
                z.write(LOG_FILE, "debug.log")
            except Exception:
                pass
        if DIAG_DIR.exists():
            for f in sorted(DIAG_DIR.rglob("*")):
                if f.is_file():
                    z.write(f, f"pages/{f.relative_to(DIAG_DIR)}")
    return dest


def unique_folder(path: str) -> str:
    """Каждое объявление — в свою папку. Если папка с таким именем уже занята
    (то же объявление скачивают повторно или у двух авто одинаковый заголовок) — добавляем номер."""
    p = Path(path)
    if not p.exists() or not any(p.iterdir()):
        return str(p)
    n = 2
    while True:
        cand = p.with_name(f"{p.name} ({n})")
        if not cand.exists() or not any(cand.iterdir()):
            return str(cand)
        n += 1


def close_cookies(driver):
    """Закрывает баннеры cookies"""
    try:
        # Общие селекторы для кнопок согласия
        selectors = [
            "button[id*='accept']",
            "button[id*='cookie']",
            "button[id*='consent']",
            "button[class*='accept']",
            "button[class*='cookie']",
            "button[class*='consent']",
            "[data-testid*='accept']",
            "[data-testid*='cookie']",
            "#onetrust-accept-btn-handler",
            ".onetrust-accept-btn-handler",
        ]
        
        for selector in selectors:
            try:
                btns = driver.find_elements(By.CSS_SELECTOR, selector)
                for btn in btns:
                    if btn.is_displayed():
                        btn.click()
                        time.sleep(0.3)
                        return
            except:
                continue
        
        # Поиск по тексту
        for btn in driver.find_elements(By.TAG_NAME, "button"):
            txt = (btn.text or "").lower()
            if any(t in txt for t in ['accept', 'agree', 'ok', 'принять', 'zgadzam', 'akceptuj', 'rozumiem', 'accepteren', 'akzeptieren', 'accepter', 'aceptar']) and btn.is_displayed():
                btn.click()
                time.sleep(0.3)
                return
    except:
        pass


# ═══════════════════════════════════════════════════════════════
# CAR INFO DATA CLASS
# ═══════════════════════════════════════════════════════════════

@dataclass
class CarInfo:
    """Информация об автомобиле"""
    url: str = ""
    site: str = ""
    title: str = ""
    price: str = ""
    overview: Dict[str, str] = None
    basic_data: Dict[str, str] = None
    history: Dict[str, str] = None
    technical: Dict[str, str] = None
    energy: Dict[str, str] = None
    equipment: Dict[str, List[str]] = None
    color: Dict[str, str] = None
    description: str = ""
    
    def __post_init__(self):
        if self.overview is None:
            self.overview = {}
        if self.basic_data is None:
            self.basic_data = {}
        if self.history is None:
            self.history = {}
        if self.technical is None:
            self.technical = {}
        if self.energy is None:
            self.energy = {}
        if self.equipment is None:
            self.equipment = {}
        if self.color is None:
            self.color = {}
            
            
# ═══════════════════════════════════════════════════════════════
# CAR DATA EXTRACTOR - УНИВЕРСАЛЬНЫЙ ДЛЯ AUTOSCOUT24 И OTOMOTO
# ═══════════════════════════════════════════════════════════════

class CarDataExtractor:
    """Универсальный извлечение данных об автомобиле"""
    
    EXCLUDE_FIELDS = [
        "продавец", "seller", "частное лицо", "private seller", 
        "dealer", "дилер", "sprzedawca", "osoba prywatna"
    ]
    
    def __init__(self, driver, url: str):
        self.driver = driver
        self.url = url
        self.site = detect_site(url)
        self._props: Optional[dict] = None
    
    def _page_props(self) -> dict:
        """Данные объявления, которые сайт сам кладёт в страницу (__NEXT_DATA__).
        Они полные и не зависят от вёрстки, поэтому описание и параметры берём отсюда."""
        if self._props is None:
            self._props = {}
            try:
                raw = self.driver.execute_script(
                    "var e=document.getElementById('__NEXT_DATA__'); return e ? e.textContent : '';")
                if raw:
                    self._props = (json.loads(raw).get("props") or {}).get("pageProps") or {}
            except Exception as e:
                logger.debug(f"page data: {e}")
        return self._props
    
    def extract(self) -> CarInfo:
        """Извлекает всю информацию в зависимости от сайта"""
        info = CarInfo(url=self.url, site=self.site)
        
        try:
            # Закрываем cookies если есть
            close_cookies(self.driver)
            time.sleep(0.5)
            
            # Разворачиваем скрытые секции
            self._expand_all_sections()
            
            if self.site == "autoscout24":
                info = self._extract_autoscout24(info)
            elif self.site == "otomoto":
                info = self._extract_otomoto(info)
            elif self.site == "mobile_de":
                info = self._extract_mobile_de(info)
            elif self.site == "autoplius":
                info = self._extract_autoplius(info)
            elif self.site == "openlane":
                info = self._extract_openlane(info)
            else:
                # Пробуем универсальный способ
                info.title = self._extract_generic_title()
                info.price = self._extract_generic_price()
                
        except Exception as e:
            logger.warning(f"Ошибка извлечения данных: {e}")
        
        return info
    
    def _expand_all_sections(self):
        """Разворачивает все скрытые секции"""
        try:
            buttons = self.driver.find_elements(By.TAG_NAME, "button")
            for btn in buttons:
                try:
                    btn_text = btn.text.lower()
                    aria_expanded = btn.get_attribute("aria-expanded")
                    
                    expand_texts = [
                        "показать больше", "show more", "pokaż więcej",
                        "rozwiń", "więcej", "see more"
                    ]
                    
                    if any(t in btn_text for t in expand_texts) and aria_expanded == "false":
                        self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                        time.sleep(0.3)
                        self.driver.execute_script("arguments[0].click();", btn)
                        time.sleep(0.5)
                except:
                    continue
        except:
            pass
    
    # ═══════════════════════════════════════════════════════════════
    # AUTOSCOUT24 EXTRACTION
    # ═══════════════════════════════════════════════════════════════
    
    def _extract_autoscout24(self, info: CarInfo) -> CarInfo:
        """Извлечение данных с AutoScout24"""
        info.title = self._extract_autoscout_title()
        info.price = self._extract_autoscout_price()
        info.overview = self._extract_autoscout_overview()
        info.basic_data = self._extract_section("basic-details-section", "Основные данные")
        info.history = self._extract_section("listing-history-section", "История автомобиля")
        info.technical = self._extract_section("technical-details-section", "Технические данные")
        info.energy = self._extract_section("environment-details-section", "Энергопотребление")
        info.equipment = self._extract_autoscout_equipment()
        info.color = self._extract_section("color-section", "Цвет и обивка")
        try:
            ld = self._page_props().get("listingDetails") or {}
            info.description = html_to_text(ld.get("description") or "")
            public = ((ld.get("prices") or {}).get("public") or {})
            raw = public.get("priceRaw")
            if isinstance(raw, (int, float)) and raw > 0:
                # цена продажи из данных объявления: на странице рядом бывает ещё и ставка лизинга
                info.price = f"€ {int(raw)}"
            if not info.title:
                veh = ld.get("vehicle") or {}
                info.title = " ".join(x for x in [veh.get("make"), veh.get("model"),
                                                  veh.get("modelVersionInput")] if x).strip()
        except Exception as e:
            logger.debug(f"AutoScout24 page data: {e}")
        return info
    
    def _extract_autoscout_title(self) -> str:
        """Извлекает заголовок AutoScout24"""
        try:
            title_parts = []
            try:
                make_model = self.driver.find_element(
                    By.CSS_SELECTOR, "[class*='StageTitle_boldClassifiedInfo']"
                )
                title_parts.append(make_model.text.strip())
            except:
                pass
            try:
                version = self.driver.find_element(
                    By.CSS_SELECTOR, "[class*='StageTitle_modelVersion']"
                )
                title_parts.append(version.text.strip())
            except:
                pass
            if not title_parts:
                try:
                    h1 = self.driver.find_element(By.TAG_NAME, "h1")
                    title_parts.append(h1.text.strip())
                except:
                    pass
            return " ".join(title_parts).strip()
        except:
            return ""
    
    def _extract_autoscout_price(self) -> str:
        """Цена AutoScout24. Рядом с ценой стоит сноска-цифра (€ 38.888¹) — её отбрасываем,
        иначе она приклеивается к сумме."""
        try:
            raw = self.driver.execute_script("""
                var el = document.querySelector("[class*='PriceInfo_price'], [data-testid='price-section'] [class*='price']");
                if (!el) return '';
                var copy = el.cloneNode(true);
                copy.querySelectorAll('sup, sub, button, a').forEach(function(n) { n.remove(); });
                return copy.textContent || '';
            """) or ""
            return parse_price_text(raw)
        except Exception:
            return ""
    
    def _extract_autoscout_overview(self) -> Dict[str, str]:
        """Извлекает краткую информацию AutoScout24"""
        result = {}
        try:
            containers = self.driver.find_elements(
                By.CSS_SELECTOR, "[class*='VehicleOverview_itemContainer']"
            )
            for container in containers:
                try:
                    title = container.find_element(
                        By.CSS_SELECTOR, "[class*='VehicleOverview_itemTitle']"
                    ).text.strip()
                    value = container.find_element(
                        By.CSS_SELECTOR, "[class*='VehicleOverview_itemText']"
                    ).text.strip().replace('\xa0', ' ')
                    if not self._should_exclude(title, value):
                        result[title] = value
                except:
                    continue
        except:
            pass
        return result
    
    def _extract_section(self, section_id: str, section_name: str) -> Dict[str, str]:
        """Извлекает данные из секции AutoScout24"""
        result = {}
        try:
            section = None
            try:
                section = self.driver.find_element(By.CSS_SELECTOR, f"[data-cy='{section_id}']")
            except:
                try:
                    section = self.driver.find_element(By.ID, section_id)
                except:
                    pass
            if not section:
                return result
            dts = section.find_elements(By.TAG_NAME, "dt")
            dds = section.find_elements(By.TAG_NAME, "dd")
            for dt, dd in zip(dts, dds):
                try:
                    key = dt.text.strip()
                    value = dd.text.strip().replace('\xa0', ' ')
                    if key and value and not self._should_exclude(key, value):
                        result[key] = value
                except:
                    continue
        except:
            pass
        return result
    
    def _extract_autoscout_equipment(self) -> Dict[str, List[str]]:
        """Извлекает комплектацию AutoScout24"""
        result = {}
        try:
            section = None
            try:
                section = self.driver.find_element(By.CSS_SELECTOR, "[data-cy='equipment-section']")
            except:
                try:
                    section = self.driver.find_element(By.ID, "equipment-section")
                except:
                    pass
            if not section:
                return result
            
            self.driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", section)
            time.sleep(0.5)
            
            try:
                expand_btn = section.find_element(By.CSS_SELECTOR, "button[aria-expanded='false']")
                self.driver.execute_script("arguments[0].click();", expand_btn)
                time.sleep(0.7)
            except:
                pass
            
            js_result = self.driver.execute_script("""
                var result = {};
                var section = arguments[0];
                var dts = section.querySelectorAll('dt');
                var dds = section.querySelectorAll('dd');
                for (var i = 0; i < dts.length && i < dds.length; i++) {
                    var category = dts[i].textContent.trim();
                    var items = [];
                    var lis = dds[i].querySelectorAll('li');
                    lis.forEach(function(li) {
                        var text = li.textContent.trim();
                        if (text) items.push(text);
                    });
                    if (category && items.length > 0) {
                        result[category] = items;
                    }
                }
                return result;
            """, section)
            
            if js_result:
                result = js_result
        except Exception as e:
            logger.debug(f"Equipment extraction error: {e}")
        return result
    
    # ═══════════════════════════════════════════════════════════════
    # OTOMOTO EXTRACTION
    # ═══════════════════════════════════════════════════════════════
    
    def _extract_otomoto(self, info: CarInfo) -> CarInfo:
        """Извлечение данных с Otomoto.pl"""
        info.title = self._extract_otomoto_title()
        info.price = self._extract_otomoto_price()
        info.overview = self._extract_otomoto_params()
        
        # Детальная информация (Szczegóły)
        details = self._extract_otomoto_details()
        info.basic_data = details
        
        info.equipment = self._extract_otomoto_equipment()
        info.description = self._extract_otomoto_description()
        try:
            self._apply_otomoto_page_data(info)
        except Exception as e:
            logger.debug(f"Otomoto page data: {e}")
        return info
    
    OTOMOTO_GROUPS = {"basic_information": "basic_data", "financial_information": "basic_data",
                      "condition_history": "history", "technical_specs": "technical", "ev_specs": "technical"}
    OTOMOTO_LABELS = {"Przebieg", "Rodzaj paliwa", "Skrzynia biegów", "Typ nadwozia", "Pojemność skokowa",
                      "Moc", "Rok produkcji", "Pojemność baterii", "Zasięg"}
    OTOMOTO_MAIN = ["year", "mileage", "fuel_type", "gearbox", "body_type", "engine_capacity", "engine_power"]
    
    def _apply_otomoto_page_data(self, info: CarInfo) -> None:
        """Полные данные объявления Otomoto: все группы параметров, комплектация, описание."""
        ad = self._page_props().get("advert") or {}
        if not ad:
            return
        if not info.title and ad.get("title"):
            info.title = str(ad["title"]).strip()
        price = ad.get("price") or {}
        if not info.price and price.get("value"):
            info.price = f"{price['value']} {price.get('currency') or 'PLN'}".strip()
        
        dom = dict(info.basic_data)          # то, что прочитано с экрана: там открыты скрытые в данных поля
        groups: Dict[str, Dict[str, str]] = {"basic_data": {}, "history": {}, "technical": {}}
        main: Dict[str, str] = {}
        for d in ad.get("details") or []:
            label = str(d.get("label") or "").strip()
            value = str(d.get("value") or "").replace("\xa0", " ").strip()
            if not label:
                continue
            if not value or re.match(r"^[0-9A-Za-z+/=.]{28,}$", value) and re.search(r"=\.\d+\.|==$|^0x", value):
                value = dom.get(label, "")   # дата регистрации и VIN в данных зашифрованы
            if not value or self._should_exclude(label, value):
                continue
            groups[self.OTOMOTO_GROUPS.get(d.get("group"), "basic_data")][label] = value
            if d.get("key") in self.OTOMOTO_MAIN:
                main[d["key"]] = f"{label}\x00{value}"
        if sum(len(g) for g in groups.values()) >= len(dom):
            for label, value in dom.items():
                if not any(label in g for g in groups.values()):
                    groups["basic_data"][label] = value
            info.basic_data, info.history, info.technical = groups["basic_data"], groups["history"], groups["technical"]
            if main:
                info.overview = dict(main[k].split("\x00") for k in self.OTOMOTO_MAIN if k in main)
        
        equipment: Dict[str, List[str]] = {}
        for e in ad.get("equipment") or []:
            items = [str(v.get("label") or "").strip() for v in (e.get("values") or []) if isinstance(v, dict)]
            items = [i for i in items if i]
            if items:
                equipment[str(e.get("label") or "Wyposażenie").strip()] = items
        if sum(len(v) for v in equipment.values()) >= sum(len(v) for v in info.equipment.values()):
            info.equipment = equipment or info.equipment
        
        text = html_to_text(ad.get("description") or "")
        if len(text) >= len(info.description or ""):
            info.description = text
    
    def _extract_otomoto_title(self) -> str:
        """Извлекает заголовок Otomoto"""
        try:
            # Способ 1: h1 с классом offer-title
            try:
                title_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "h1.offer-title, h1[class*='offer-title']"
                )
                return title_elem.text.strip()
            except:
                pass
            
            # Способ 2: h3 с классом offer-title
            try:
                title_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "h3.offer-title, h3[class*='offer-title']"
                )
                return title_elem.text.strip()
            except:
                pass
            
            # Способ 3: data-testid
            try:
                title_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='ad-title']"
                )
                return title_elem.text.strip()
            except:
                pass
            
            # Способ 4: через JavaScript
            try:
                title = self.driver.execute_script("""
                    var h1 = document.querySelector('h1');
                    if (h1) return h1.textContent.trim();
                    var h3 = document.querySelector('h3.offer-title');
                    if (h3) return h3.textContent.trim();
                    return '';
                """)
                if title:
                    return title
            except:
                pass
            
            # Способ 5: первый h1
            try:
                h1 = self.driver.find_element(By.TAG_NAME, "h1")
                return h1.text.strip()
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Otomoto title error: {e}")
        return ""
    
    def _extract_otomoto_price(self) -> str:
        """Извлекает цену Otomoto"""
        try:
            # Способ 1: span с ценой
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "span.offer-price__number, [class*='offer-price__number']"
                )
                price = price_elem.text.strip().replace('\xa0', '').replace(' ', '')
                # Добавляем валюту если нет
                if price and not any(c in price for c in ['PLN', 'zł', '€', '$']):
                    price = price + " PLN"
                return price
            except:
                pass
            
            # Способ 2: data-testid
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='ad-price']"
                )
                price = price_elem.text.strip().replace('\xa0', '').replace(' ', '')
                return price
            except:
                pass
            
            # Способ 3: через h3 с ценой
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "h3.offer-price__number"
                )
                price = price_elem.text.strip().replace('\xa0', '').replace(' ', '')
                return price
            except:
                pass
            
            # Способ 4: JavaScript
            try:
                price = self.driver.execute_script("""
                    var elem = document.querySelector('[class*="offer-price__number"]');
                    if (elem) return elem.textContent.trim();
                    elem = document.querySelector('[class*="price"]');
                    if (elem) return elem.textContent.trim();
                    return '';
                """)
                if price:
                    price = price.replace('\xa0', '').replace(' ', '')
                    if not any(c in price for c in ['PLN', 'zł', '€', '$']):
                        price = price + " PLN"
                    return price
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Otomoto price error: {e}")
        return ""
    
    def _extract_otomoto_params(self) -> Dict[str, str]:
        """Извлекает параметры автомобиля Otomoto"""
        result = {}
        
        try:
            # Способ 1: data-testid="main-details-section" с detail
            try:
                main_section = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='main-details-section']"
                )
                details = main_section.find_elements(By.CSS_SELECTOR, "[data-testid='detail']")
                
                for detail in details:
                    try:
                        # Ищем два элемента <p> внутри detail
                        p_elements = detail.find_elements(By.TAG_NAME, "p")
                        
                        if len(p_elements) >= 2:
                            label = p_elements[0].text.strip()
                            value = p_elements[1].text.strip().replace('\xa0', ' ')
                            if value in self.OTOMOTO_LABELS and label not in self.OTOMOTO_LABELS:
                                label, value = value, label      # на сайте сначала значение, потом подпись
                            
                            if label and value and not self._should_exclude(label, value):
                                result[label] = value
                        
                    except Exception as e:
                        logger.debug(f"Detail parse error: {e}")
                        continue
                
                if result:
                    logger.info(f"Otomoto params (main-details): {len(result)}")
                    
            except Exception as e:
                logger.debug(f"Main details section not found: {e}")
            
            # Способ 2: Через JavaScript (резервный)
            if not result:
                try:
                    js_result = self.driver.execute_script("""
                        var result = {};
                        var section = document.querySelector('[data-testid="main-details-section"]');
                        
                        if (section) {
                            var details = section.querySelectorAll('[data-testid="detail"]');
                            
                            details.forEach(function(detail) {
                                var ps = detail.querySelectorAll('p');
                                if (ps.length >= 2) {
                                    var label = ps[0].textContent.trim();
                                    var value = ps[1].textContent.trim();
                                    if (label && value) {
                                        result[label] = value;
                                    }
                                }
                            });
                        }
                        
                        return result;
                    """)
                    
                    if js_result:
                        for k, v in js_result.items():
                            if not self._should_exclude(k, v):
                                result[k] = v.replace('\xa0', ' ')
                        logger.info(f"Otomoto params (JS): {len(result)}")
                        
                except Exception as e:
                    logger.debug(f"JS extraction failed: {e}")
            
            # Способ 3: Дополнительные параметры из других секций (dt/dd)
            try:
                sections = self.driver.find_elements(
                    By.CSS_SELECTOR, "[data-testid*='section'], section, [class*='parameters']"
                )
                
                for section in sections:
                    try:
                        dts = section.find_elements(By.TAG_NAME, "dt")
                        dds = section.find_elements(By.TAG_NAME, "dd")
                        
                        for dt, dd in zip(dts, dds):
                            key = dt.text.strip()
                            value = dd.text.strip().replace('\xa0', ' ')
                            
                            if key and value and key not in result and not self._should_exclude(key, value):
                                result[key] = value
                    except:
                        continue
                        
            except:
                pass
            
        except Exception as e:
            logger.warning(f"Otomoto params error: {e}")
        
        return result
    
    
    def _extract_otomoto_details(self) -> Dict[str, str]:
        """Извлекает детальную информацию Otomoto (секция Szczegóły)"""
        result = {}
        
        try:
            # Раскрываем все свёрнутые секции
            try:
                accordion_buttons = self.driver.find_elements(
                    By.CSS_SELECTOR, "button[aria-expanded='false']"
                )
                for btn in accordion_buttons:
                    try:
                        self.driver.execute_script("arguments[0].click();", btn)
                        time.sleep(0.3)
                    except:
                        pass
            except:
                pass
        
            # Способ 1: Извлекаем из basic_information
            try:
                basic_section = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='basic_information']"
                )
                items = basic_section.find_elements(
                    By.CSS_SELECTOR, "[data-testid]"
                )
                
                for item in items:
                    try:
                        testid = item.get_attribute("data-testid")
                        if testid in ['basic_information']:
                            continue
                        
                        ps = item.find_elements(By.TAG_NAME, "p")
                        if len(ps) >= 2:
                            label = ps[0].text.strip()
                            value = ps[1].text.strip().replace('\xa0', ' ')
                            if label and value and not self._should_exclude(label, value):
                                result[label] = value
                    except:
                        continue
            except:
                pass
            
            # Способ 2: Извлекаем из всех секций с data-testid
            try:
                all_details = self.driver.find_elements(
                    By.CSS_SELECTOR, "[data-testid][class*='ekybgc16']"
                )
                
                for detail in all_details:
                    try:
                        ps = detail.find_elements(By.TAG_NAME, "p")
                        if len(ps) >= 2:
                            label = ps[0].text.strip()
                            value = ps[1].text.strip().replace('\xa0', ' ')
                            if label and value and label not in result and not self._should_exclude(label, value):
                                result[label] = value
                    except:
                        continue
            except:
                pass
            
            # Способ 3: JavaScript извлечение
            if len(result) < 5:
                try:
                    js_result = self.driver.execute_script("""
                        var result = {};
                        
                        // Раскрываем аккордеоны
                        document.querySelectorAll('button[aria-expanded="false"]').forEach(function(btn) {
                            try { btn.click(); } catch(e) {}
                        });
                        
                        // Ждём немного
                        await new Promise(r => setTimeout(r, 300));
                        
                        // Извлекаем все элементы с data-testid
                        var items = document.querySelectorAll('[data-testid]');
                        items.forEach(function(item) {
                            var ps = item.querySelectorAll('p');
                            if (ps.length >= 2) {
                                var label = ps[0].textContent.trim();
                                var value = ps[1].textContent.trim();
                                if (label && value && label !== value) {
                                    result[label] = value;
                                }
                            }
                        });
                        
                        return result;
                    """)
                    
                    if js_result:
                        for k, v in js_result.items():
                            if k not in result and not self._should_exclude(k, v):
                                result[k] = v.replace('\xa0', ' ')
                except:
                    pass
            
            logger.info(f"Otomoto details: {len(result)} параметров")
            
        except Exception as e:
            logger.debug(f"Otomoto details error: {e}")
        
        return result
    
    def _extract_otomoto_equipment(self) -> Dict[str, List[str]]:
        """Извлекает комплектацию Otomoto"""
        result = {}
        try:
            # Разворачиваем список оборудования
            try:
                show_more = self.driver.find_elements(
                    By.CSS_SELECTOR, "button[class*='show-more'], [class*='expand'], button"
                )
                for btn in show_more:
                    if any(t in btn.text.lower() for t in ['pokaż', 'więcej', 'rozwiń', 'wyposażenie']):
                        try:
                            self.driver.execute_script("arguments[0].click();", btn)
                            time.sleep(0.5)
                        except:
                            pass
            except:
                pass
            
            # Способ 1: список оборудования
            try:
                equipment_section = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='advert-features'], [class*='features'], [class*='equipment']"
                )
                
                # Ищем категории
                categories = equipment_section.find_elements(By.CSS_SELECTOR, "[class*='category'], h4, h5")
                
                if categories:
                    for cat in categories:
                        try:
                            cat_name = cat.text.strip()
                            if not cat_name:
                                continue
                            
                            # Ищем элементы после категории
                            items = []
                            next_elem = cat.find_element(By.XPATH, "following-sibling::ul | following-sibling::div")
                            li_items = next_elem.find_elements(By.TAG_NAME, "li")
                            
                            for li in li_items:
                                item_text = li.text.strip()
                                if item_text:
                                    items.append(item_text)
                            
                            if items:
                                result[cat_name] = items
                        except:
                            continue
                else:
                    # Нет категорий - все в один список
                    items = []
                    li_items = equipment_section.find_elements(By.TAG_NAME, "li")
                    for li in li_items:
                        item_text = li.text.strip()
                        if item_text:
                            items.append(item_text)
                    if items:
                        result["Wyposażenie"] = items
            except:
                pass
            
            # Способ 2: через JavaScript
            if not result:
                try:
                    js_result = self.driver.execute_script("""
                        var result = {};
                        var features = document.querySelectorAll('[class*="feature"], [class*="equipment"] li');
                        var items = [];
                        features.forEach(function(f) {
                            var text = f.textContent.trim();
                            if (text && text.length < 100) {
                                items.push(text);
                            }
                        });
                        if (items.length > 0) {
                            result['Wyposażenie'] = items;
                        }
                        return result;
                    """)
                    if js_result:
                        result = js_result
                except:
                    pass
                    
        except Exception as e:
            logger.debug(f"Otomoto equipment error: {e}")
        return result
    
    def _extract_otomoto_description(self) -> str:
        """Извлекает описание Otomoto"""
        try:
            # Способ 1: div с описанием
            try:
                desc_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='ad-description'], [class*='description'], .offer-description__description"
                )
                return desc_elem.text.strip()
            except:
                pass
            
            # Способ 2: JavaScript
            try:
                desc = self.driver.execute_script("""
                    var elem = document.querySelector('[class*="description"]');
                    if (elem) return elem.textContent.trim();
                    return '';
                """)
                if desc:
                    return desc
            except:
                pass
                
        except:
            pass
        return ""
        
        
# ═══════════════════════════════════════════════════════════════
# MOBILE.DE EXTRACTION
# ═══════════════════════════════════════════════════════════════

    MOBILE_JS = r"""
        const txt = e => (e ? e.textContent : '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
        const label = e => {              // подпись без кнопки «i», сноска «2» -> «²»
            if (!e) return '';
            const c = e.cloneNode(true);
            c.querySelectorAll('button, svg').forEach(x => x.remove());
            c.querySelectorAll('sup').forEach(x => { x.textContent = x.textContent.replace(/[0-9]/g, d => '⁰¹²³⁴⁵⁶⁷⁸⁹'[d]); });
            return txt(c);
        };
        const out = {title: '', price: '', key: [], tech: [], features: [], description: ''};
        const t = document.querySelector('[data-testid="vip-ad-title"]');
        if (t) {
            const box = t.closest('[aria-label]');
            const sub = box ? Array.from(box.children).filter(x => !x.contains(t)).map(txt).join(' ') : '';
            out.title = (box && box.getAttribute('aria-label')) || (txt(t) + ' ' + sub).trim();
        }
        out.price = txt(document.querySelector('[data-testid="vip-price-label"]'));
        const seen = new Set();
        document.querySelectorAll('[data-testid^="vip-key-features-list-item-"]').forEach(it => {
            const v = it.querySelector('h4');
            const l = v && v.previousElementSibling ? label(v.previousElementSibling) : '';
            if (l && v && !seen.has(l)) { seen.add(l); out.key.push([l, txt(v)]); }
        });
        const tb = document.querySelector('[data-testid="vip-technical-data-box"]');
        if (tb) tb.querySelectorAll('dt').forEach(dt => {
            const dd = dt.nextElementSibling;
            if (dd && dd.tagName === 'DD' && label(dt)) out.tech.push([label(dt), txt(dd)]);
        });
        const fl = document.querySelector('[data-testid="vip-features-list"]');
        if (fl) fl.querySelectorAll('li').forEach(li => { const v = txt(li); if (v) out.features.push(v); });
        const d = document.querySelector('[data-testid="vip-vehicle-description-text"]');
        out.description = d ? d.innerHTML : '';
        return JSON.stringify(out);
    """

    def _extract_mobile_de(self, info: CarInfo) -> CarInfo:
        """Mobile.de: заголовок и цена, ключевые показатели, «Technische Daten», «Ausstattung»
        и «Fahrzeugbeschreibung laut Anbieter». Блоки берём по служебным меткам страницы (data-testid) —
        они не меняются при смене оформления; читаем и свёрнутые блоки, нажимать «показать всё» не нужно."""
        data = {}
        try:
            data = json.loads(self.driver.execute_script(self.MOBILE_JS) or "{}")
        except Exception as e:
            logger.debug(f"Mobile.de page data: {e}")
        if data.get("title") or data.get("tech"):
            info.title = data.get("title", "")
            info.price = data.get("price", "")
            info.overview = {k: v for k, v in data.get("key", []) if v}
            info.technical = {k: v for k, v in data.get("tech", []) if v and not self._should_exclude(k, v)}
            if data.get("features"):
                info.equipment = {"Ausstattung": data["features"]}
            info.description = html_to_text(data.get("description", ""))
            if not info.price:
                info.price = self._extract_mobile_price()
            return info
        # прежний способ — если сайт отдал страницу в старой вёрстке
        info.title = self._extract_mobile_title()
        info.price = self._extract_mobile_price()
        info.overview = self._extract_mobile_params()
        info.basic_data = self._extract_mobile_details()
        info.equipment = self._extract_mobile_equipment()
        info.description = self._extract_mobile_description()
        return info

    def _extract_mobile_title(self) -> str:
        """Извлекает заголовок Mobile.de"""
        try:
            # Способ 1: h1 с заголовком
            try:
                title_elem = self.driver.find_element(By.CSS_SELECTOR, "h1#ad-title, h1[data-testid='ad-title']")
                return title_elem.text.strip()
            except:
                pass
            
            # Способ 2: div с классом
            try:
                title_elem = self.driver.find_element(By.CSS_SELECTOR, "[class*='headline'], [class*='title']")
                return title_elem.text.strip()
            except:
                pass
            
            # Способ 3: h1
            try:
                h1 = self.driver.find_element(By.TAG_NAME, "h1")
                return h1.text.strip()
            except:
                pass
            
            # Способ 4: JavaScript
            try:
                title = self.driver.execute_script("""
                    var h1 = document.querySelector('h1');
                    if (h1) return h1.textContent.trim();
                    var title = document.querySelector('[class*="headline"], [class*="title"]');
                    if (title) return title.textContent.trim();
                    return '';
                """)
                return title or ""
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Mobile.de title error: {e}")
        return ""

    def _extract_mobile_price(self) -> str:
        """Извлекает цену Mobile.de"""
        try:
            # Способ 1: span с ценой
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='prime-price'], [class*='price-tag'], [class*='PriceInfo']"
                )
                price = price_elem.text.strip().replace('\xa0', ' ')
                return price
            except:
                pass
            
            # Способ 2: JavaScript
            try:
                price = self.driver.execute_script("""
                    var selectors = [
                        '[data-testid="prime-price"]',
                        '[class*="price"]',
                        '[class*="Price"]'
                    ];
                    for (var i = 0; i < selectors.length; i++) {
                        var elem = document.querySelector(selectors[i]);
                        if (elem && /[€\\d]/.test(elem.textContent)) {
                            return elem.textContent.trim();
                        }
                    }
                    return '';
                """)
                if price:
                    return price.replace('\xa0', ' ')
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Mobile.de price error: {e}")
        return ""

    def _extract_mobile_params(self) -> Dict[str, str]:
        """Извлекает основные параметры Mobile.de"""
        result = {}
        
        try:
            # Способ 1: Ключевые данные
            try:
                key_facts = self.driver.find_elements(
                    By.CSS_SELECTOR, "[data-testid='key-facts'] > div, [class*='key-fact'], [class*='VehicleOverview'] > div"
                )
                
                for fact in key_facts:
                    try:
                        text = fact.text.strip()
                        if '\n' in text:
                            lines = text.split('\n')
                            if len(lines) >= 2:
                                label = lines[0].strip()
                                value = lines[1].strip().replace('\xa0', ' ')
                                if label and value and not self._should_exclude(label, value):
                                    result[label] = value
                    except:
                        continue
            except:
                pass
            
            # Способ 2: Таблица характеристик
            try:
                rows = self.driver.find_elements(
                    By.CSS_SELECTOR, "[class*='technical-data'] tr, [class*='specs'] tr, dl > div"
                )
                
                for row in rows:
                    try:
                        cells = row.find_elements(By.TAG_NAME, "td")
                        if len(cells) >= 2:
                            label = cells[0].text.strip()
                            value = cells[1].text.strip().replace('\xa0', ' ')
                            if label and value and not self._should_exclude(label, value):
                                result[label] = value
                    except:
                        continue
            except:
                pass
            
            # Способ 3: JavaScript
            if not result:
                try:
                    js_result = self.driver.execute_script("""
                        var result = {};
                        
                        // Ищем dt/dd пары
                        var dts = document.querySelectorAll('dt');
                        var dds = document.querySelectorAll('dd');
                        for (var i = 0; i < Math.min(dts.length, dds.length); i++) {
                            var label = dts[i].textContent.trim();
                            var value = dds[i].textContent.trim();
                            if (label && value) {
                                result[label] = value;
                            }
                        }
                        
                        // Ищем div пары
                        var divs = document.querySelectorAll('[class*="data-row"], [class*="spec-row"]');
                        divs.forEach(function(div) {
                            var spans = div.querySelectorAll('span');
                            if (spans.length >= 2) {
                                result[spans[0].textContent.trim()] = spans[1].textContent.trim();
                            }
                        });
                        
                        return result;
                    """)
                    
                    if js_result:
                        for k, v in js_result.items():
                            if not self._should_exclude(k, v):
                                result[k] = v.replace('\xa0', ' ')
                except:
                    pass
            
        except Exception as e:
            logger.debug(f"Mobile.de params error: {e}")
        
        return result

    def _extract_mobile_details(self) -> Dict[str, str]:
        """Извлекает детальную информацию Mobile.de"""
        result = {}
        
        try:
            # Раскрываем все секции
            try:
                buttons = self.driver.find_elements(By.CSS_SELECTOR, "button[aria-expanded='false'], [class*='expand']")
                for btn in buttons[:5]:
                    try:
                        self.driver.execute_script("arguments[0].click();", btn)
                        time.sleep(0.2)
                    except:
                        pass
            except:
                pass
            
            # Извлекаем все dt/dd
            try:
                dts = self.driver.find_elements(By.TAG_NAME, "dt")
                dds = self.driver.find_elements(By.TAG_NAME, "dd")
                
                for dt, dd in zip(dts, dds):
                    try:
                        label = dt.text.strip()
                        value = dd.text.strip().replace('\xa0', ' ')
                        if label and value and not self._should_exclude(label, value):
                            result[label] = value
                    except:
                        continue
            except:
                pass
            
        except Exception as e:
            logger.debug(f"Mobile.de details error: {e}")
        
        return result

    def _extract_mobile_equipment(self) -> Dict[str, List[str]]:
        """Извлекает комплектацию Mobile.de"""
        result = {}
        
        try:
            # Раскрываем секцию
            try:
                btns = self.driver.find_elements(By.CSS_SELECTOR, "button")
                for btn in btns:
                    if any(t in btn.text.lower() for t in ['ausstattung', 'equipment', 'features', 'показать']):
                        try:
                            self.driver.execute_script("arguments[0].click();", btn)
                            time.sleep(0.5)
                        except:
                            pass
                        break
            except:
                pass
            
            # Извлекаем список
            try:
                items = self.driver.find_elements(
                    By.CSS_SELECTOR, "[class*='equipment'] li, [class*='feature'] li, [class*='Feature'] li"
                )
                
                equipment_list = []
                for item in items:
                    text = item.text.strip()
                    if text and len(text) < 100:
                        equipment_list.append(text)
                
                if equipment_list:
                    result["Ausstattung"] = equipment_list
            except:
                pass
            
        except Exception as e:
            logger.debug(f"Mobile.de equipment error: {e}")
        
        return result

    def _extract_mobile_description(self) -> str:
        """Извлекает описание Mobile.de"""
        try:
            try:
                desc_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[data-testid='description'], [class*='description'], [class*='Description']"
                )
                return desc_elem.text.strip()
            except:
                pass
        except:
            pass
        return ""
        
        
    # ═══════════════════════════════════════════════════════════════
    # AUTOPLIUS.LT EXTRACTION
    # ═══════════════════════════════════════════════════════════════
    
    AUTOPLIUS_JS = r"""
    const txt = e => (e ? e.textContent : '').replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
    const out = {title: '', price: '', key: [], tech: [], features: [], description: '', photos: []};
    const year = txt(document.querySelector('.title-and-parameters-container .title-year'));
    const name = txt(document.querySelector('.title-and-parameters-container .title-text'));
    out.title = [name, year].filter(Boolean).join(', ');
    const p = document.querySelector('.announcement-price .price');
    if (p) {
        const c = p.cloneNode(true);
        c.querySelectorAll('.cash-usage-limit-container, .price-discount, del, s').forEach(x => x.remove());
        out.price = txt(c);
    }
    document.querySelectorAll('.featured-parameters .featured-paramter-text-container').forEach(b => {
        const l = txt(b.querySelector('.featured-title')), v = txt(b.querySelector('.featured-parameter'));
        if (l && v) out.key.push([l, v]);
    });
    const seen = new Set();
    document.querySelectorAll('.announcement-parameters-content .parameter-row').forEach(r => {
        const l = txt(r.querySelector('.parameter-label')), v = txt(r.querySelector('.parameter-value'));
        if (l && v && !seen.has(l)) { seen.add(l); out.tech.push([l, v]); }
    });
    document.querySelectorAll('.features-container .feature-row').forEach(r => {
        const items = Array.from(r.querySelectorAll('.feature-item')).map(txt).filter(Boolean);
        if (items.length) out.features.push([txt(r.querySelector('.feature-label')) || 'Įranga', items]);
    });
    const d = document.querySelector('.announcement-description');
    out.description = d ? d.innerHTML : '';
    try {
        (window.mediaGalleryItems || []).forEach(m => { if (m && m.type === 'photo' && m.url) out.photos.push(m.url); });
    } catch (e) {}
    return JSON.stringify(out);
"""

    def _extract_autoplius(self, info: CarInfo) -> CarInfo:
        """Autoplius.lt: заголовок и цена, ключевые показатели, «Techninė informacija»,
        «Ypatumai / įranga» по группам и «Aprašymas». Читаем блоки страницы по их именам."""
        try:
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, ".announcement-price, .price, [class*='price']"))
            )
            time.sleep(0.5)
        except TimeoutException:
            logger.warning("Autoplius: Таймаут ожидания загрузки цены")
        data = {}
        try:
            data = json.loads(self.driver.execute_script("return (() => {" + self.AUTOPLIUS_JS + "})()") or "{}")
        except Exception as e:
            logger.debug(f"Autoplius page data: {e}")
        if data.get("title") and (data.get("tech") or data.get("price")):
            info.title = data["title"]
            info.price = data.get("price", "")
            info.overview = {k: v for k, v in data.get("key", []) if v}
            info.technical = {k: v for k, v in data.get("tech", []) if v and not self._should_exclude(k, v)}
            info.equipment = {k: v for k, v in data.get("features", []) if v}
            info.description = html_to_text(data.get("description", ""))
            return info
        # прежний способ — если сайт отдал страницу в другой вёрстке
        info.title = self._extract_autoplius_title()
        info.price = self._extract_autoplius_price()
        info.overview = self._extract_autoplius_params()
        info.description = self._extract_autoplius_description()
        return info
    
    def _extract_autoplius_title(self) -> str:
        """Извлекает заголовок Autoplius"""
        try:
            # Способ 1: h1 с классом page-title
            try:
                title_elem = self.driver.find_element(
                    By.CSS_SELECTOR, ".page-title h1, .page-title"
                )
                title_text = title_elem.text.strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 2: любой h1
            try:
                h1 = self.driver.find_element(By.TAG_NAME, "h1")
                title_text = h1.text.strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 3: title страницы (содержит марку и модель)
            try:
                page_title = self.driver.title
                # Убираем " - Autoplius.lt" и подобное
                title_text = re.sub(r'\s*[-|]\s*(Autoplius|autoplius\.lt).*', '', page_title).strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 4: JavaScript поиск
            try:
                title = self.driver.execute_script(r"""
                    // Пробуем разные варианты
                    var h1 = document.querySelector('.page-title h1');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    h1 = document.querySelector('.page-title');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    h1 = document.querySelector('h1');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    // Пробуем из title страницы
                    var pageTitle = document.title;
                    if (pageTitle) {
                        var cleaned = pageTitle.replace(/\s*[-|]\s*(Autoplius|autoplius\.lt).*/i, '').trim();
                        if (cleaned.length > 5) return cleaned;
                    }
                    
                    return '';
                """)
                if title:
                    return title
            except:
                pass
            
            # Способ 5: Из meta тегов
            try:
                meta_title = self.driver.find_element(
                    By.CSS_SELECTOR, "meta[property='og:title'], meta[name='title']"
                )
                title_text = meta_title.get_attribute("content")
                if title_text:
                    title_text = re.sub(r'\s*[-|]\s*(Autoplius|autoplius\.lt).*', '', title_text).strip()
                    if len(title_text) > 5:
                        return title_text
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Autoplius title error: {e}")
        return ""
    
    def _extract_autoplius_price(self) -> str:
        """Извлекает цену Autoplius"""
        try:
            # Способ 1: div.price с валютой
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "div.price, .announcement-price .price"
                )
                # Получаем текст без вложенных элементов предупреждений
                price_text = self.driver.execute_script("""
                    var elem = arguments[0];
                    var price = '';
                    for (var i = 0; i < elem.childNodes.length; i++) {
                        var node = elem.childNodes[i];
                        if (node.nodeType === Node.TEXT_NODE) {
                            price += node.textContent;
                        } else if (node.classList && node.classList.contains('default-currency')) {
                            price += node.textContent;
                        }
                    }
                    return price.trim();
                """, price_elem)
                
                if price_text:
                    # Очищаем и форматируем
                    price_text = price_text.replace('\xa0', ' ').strip()
                    price_text = re.sub(r'\s+', ' ', price_text)
                    return price_text
            except:
                pass
            
            # Способ 2: JavaScript поиск
            try:
                price = self.driver.execute_script("""
                    var priceDiv = document.querySelector('div.price');
                    if (priceDiv) {
                        var text = '';
                        priceDiv.childNodes.forEach(function(node) {
                            if (node.nodeType === Node.TEXT_NODE) {
                                text += node.textContent;
                            } else if (node.classList && node.classList.contains('default-currency')) {
                                text += ' ' + node.textContent;
                            }
                        });
                        return text.trim();
                    }
                    return '';
                """)
                if price:
                    return price.replace('\xa0', ' ').strip()
            except:
                pass
            
            # Способ 3: Просто текст из .price
            try:
                price_elem = self.driver.find_element(By.CSS_SELECTOR, "div.price")
                price_text = price_elem.text.split('\n')[0].strip()
                return price_text
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Autoplius price error: {e}")
        return ""
    
    def _extract_autoplius_params(self) -> Dict[str, str]:
        """Извлекает параметры автомобиля Autoplius"""
        result = {}
        
        try:
            # Ждем появления параметров
            try:
                WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".parameter-row"))
                )
            except:
                pass
            
            # Способ 1: div.parameter-row с label и value
            try:
                rows = self.driver.find_elements(
                    By.CSS_SELECTOR, "div.parameter-row"
                )
                
                logger.info(f"Autoplius params: найдено {len(rows)} строк параметров")
                
                for row in rows:
                    try:
                        # Пропускаем специальные строки
                        row_class = row.get_attribute("class") or ""
                        if any(skip in row_class for skip in ["contacts", "price", "ask-vin", "inbank", "calculator"]):
                            continue
                        
                        label_elem = row.find_element(By.CSS_SELECTOR, ".parameter-label")
                        value_elem = row.find_element(By.CSS_SELECTOR, ".parameter-value")
                        
                        label = label_elem.text.strip()
                        value = value_elem.text.strip().replace('\xa0', ' ')
                        
                        # Убираем лишние переводы строк и пробелы
                        value = ' '.join(value.split())
                        
                        if label and value and not self._should_exclude(label, value):
                            result[label] = value
                            logger.debug(f"  Параметр: {label} = {value[:50]}")
                    except:
                        continue
                        
                if result:
                    logger.info(f"Autoplius params: извлечено {len(result)} параметров")
            except Exception as e:
                logger.warning(f"Autoplius params (способ 1) error: {e}")
            
            # Способ 2: JavaScript извлечение (fallback)
            if len(result) < 3:
                try:
                    js_result = self.driver.execute_script(r"""
                        var result = {};
                        var rows = document.querySelectorAll('div.parameter-row');
                        
                        rows.forEach(function(row) {
                            var className = row.className || '';
                            if (className.indexOf('contacts') !== -1 || 
                                className.indexOf('price') !== -1 ||
                                className.indexOf('ask-vin') !== -1 ||
                                className.indexOf('inbank') !== -1 ||
                                className.indexOf('calculator') !== -1) {
                                return;
                            }
                            
                            var label = row.querySelector('.parameter-label');
                            var value = row.querySelector('.parameter-value');
                            
                            if (label && value) {
                                var labelText = label.textContent.trim();
                                var valueText = value.textContent.trim().replace(/\s+/g, ' ');
                                
                                if (labelText && valueText && valueText.length < 200) {
                                    result[labelText] = valueText;
                                }
                            }
                        });
                        
                        return result;
                    """)
                    
                    if js_result:
                        for k, v in js_result.items():
                            if not self._should_exclude(k, v):
                                result[k] = v.replace('\xa0', ' ')
                        logger.info(f"Autoplius params (JS): {len(js_result)} параметров")
                except Exception as e:
                    logger.warning(f"Autoplius params (способ 2) error: {e}")
            
            logger.info(f"Autoplius params итого: {len(result)} параметров")
            
        except Exception as e:
            logger.error(f"Autoplius params error: {e}")
        
        return result
    
    def _extract_autoplius_description(self) -> str:
        """Извлекает описание Autoplius"""
        try:
            # Способ 1: Блок announcement-description
            try:
                desc_elem = self.driver.find_element(
                    By.CSS_SELECTOR, ".announcement-description"
                )
                desc_text = desc_elem.text.strip()
                if desc_text:
                    return desc_text
            except:
                pass
            
            # Способ 2: Любой элемент с классом description
            try:
                desc_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[class*='description']"
                )
                desc_text = desc_elem.text.strip()
                if desc_text and len(desc_text) > 50:  # Проверяем что это реально описание
                    return desc_text
            except:
                pass
            
            # Способ 3: JavaScript поиск текстового блока с описанием
            try:
                desc = self.driver.execute_script(r"""
                    // Ищем блок с описанием
                    var descElem = document.querySelector('.announcement-description');
                    if (descElem) return descElem.textContent.trim();
                    
                    // Ищем любой элемент с description в классе
                    var elems = document.querySelectorAll('[class*="description"]');
                    for (var i = 0; i < elems.length; i++) {
                        var text = elems[i].textContent.trim();
                        if (text.length > 50) {
                            return text;
                        }
                    }
                    
                    // Ищем в параграфах внутри announcement
                    var annElem = document.querySelector('[class*="announcement"]');
                    if (annElem) {
                        var paragraphs = annElem.querySelectorAll('p');
                        var texts = [];
                        paragraphs.forEach(function(p) {
                            var txt = p.textContent.trim();
                            if (txt.length > 20) {
                                texts.push(txt);
                            }
                        });
                        if (texts.length > 0) {
                            return texts.join('\n\n');
                        }
                    }
                    
                    return '';
                """)
                if desc:
                    return desc
            except:
                pass
            
            # Способ 4: Поиск всех <p> тегов в нужной области
            try:
                # Ищем контейнер с объявлением
                announcement_area = None
                try:
                    announcement_area = self.driver.find_element(
                        By.CSS_SELECTOR, "[class*='announcement-container'], [class*='announcement-content']"
                    )
                except:
                    pass
                
                if announcement_area:
                    paragraphs = announcement_area.find_elements(By.TAG_NAME, "p")
                    desc_parts = []
                    for p in paragraphs:
                        text = p.text.strip()
                        if text and len(text) > 20:
                            desc_parts.append(text)
                    if desc_parts:
                        return "\n\n".join(desc_parts)
            except:
                pass
                
        except:
            pass
        return ""

    
    # ═══════════════════════════════════════════════════════════════
    # OPENLANE.EU EXTRACTION
    # ═══════════════════════════════════════════════════════════════
    
    def _extract_openlane(self, info: CarInfo) -> CarInfo:
        """Извлечение данных с Openlane.eu"""
        
        # Ждем загрузки страницы
        try:
            WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "h1, .rc-CarTitle, [class*='CarTitle']"))
            )
            time.sleep(1)  # Дополнительная задержка для React
        except TimeoutException:
            logger.warning("Openlane: Таймаут ожидания загрузки")
        
        info.title = self._extract_openlane_title()
        info.price = self._extract_openlane_price()
        info.overview = self._extract_openlane_params()
        info.equipment = self._extract_openlane_equipment()
        info.description = self._extract_openlane_description()
        return info
    
    def _extract_openlane_title(self) -> str:
        """Извлекает заголовок Openlane"""
        try:
            # Способ 1: h1 с классом heading
            try:
                title_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "h1[class*='heading'], .rc-CarTitle h1, [class*='PageTitle'] h1"
                )
                title_text = title_elem.text.strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 2: любой h1
            try:
                h1 = self.driver.find_element(By.TAG_NAME, "h1")
                title_text = h1.text.strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 3: title страницы
            try:
                page_title = self.driver.title
                title_text = re.sub(r'\s*[-|]\s*(Openlane|openlane\.eu).*', '', page_title).strip()
                if title_text and len(title_text) > 5:
                    return title_text
            except:
                pass
            
            # Способ 4: JavaScript
            try:
                title = self.driver.execute_script(r"""
                    var h1 = document.querySelector('h1[class*="heading"]');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    h1 = document.querySelector('.rc-CarTitle h1');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    h1 = document.querySelector('h1');
                    if (h1 && h1.textContent.trim().length > 5) return h1.textContent.trim();
                    
                    return '';
                """)
                if title:
                    return title
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Openlane title error: {e}")
        return ""
    
    def _extract_openlane_price(self) -> str:
        """Извлекает цену Openlane"""
        try:
            # Способ 1: Элементы с ценой (обычно в сайдбаре)
            try:
                price_elem = self.driver.find_element(
                    By.CSS_SELECTOR, "[class*='price'], [class*='Price'], [data-testid*='price']"
                )
                price_text = price_elem.text.strip()
                if price_text and any(c.isdigit() for c in price_text):
                    return price_text.split('\n')[0].strip()
            except:
                pass
            
            # Способ 2: JavaScript поиск
            try:
                price = self.driver.execute_script("""
                    var priceElem = document.querySelector('[class*="price"], [class*="Price"]');
                    if (priceElem) {
                        return priceElem.textContent.trim().split('\\n')[0];
                    }
                    return '';
                """)
                if price and any(c.isdigit() for c in price):
                    return price
            except:
                pass
                
        except Exception as e:
            logger.debug(f"Openlane price error: {e}")
        return ""
    
    def _extract_openlane_params(self) -> Dict[str, str]:
        """Извлекает параметры автомобиля Openlane"""
        result = {}
        
        try:
            # Ждем появления параметров
            try:
                WebDriverWait(self.driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".lines-group .line, .rc-CarProfile"))
                )
            except:
                pass
            
            # Способ 1: div.line с row и col-6
            try:
                rows = self.driver.find_elements(
                    By.CSS_SELECTOR, ".lines-group .line"
                )
                
                logger.info(f"Openlane params: найдено {len(rows)} строк параметров")
                
                for row in rows:
                    try:
                        cols = row.find_elements(By.CSS_SELECTOR, ".col-6")
                        if len(cols) >= 2:
                            label = cols[0].text.strip()
                            value = cols[1].text.strip().replace('\xa0', ' ')
                            
                            # Убираем лишние переводы строк
                            value = ' '.join(value.split())
                            
                            if label and value and not self._should_exclude(label, value):
                                result[label] = value
                                logger.debug(f"  Параметр: {label} = {value[:50]}")
                    except:
                        continue
                        
                if result:
                    logger.info(f"Openlane params: извлечено {len(result)} параметров")
            except Exception as e:
                logger.warning(f"Openlane params (способ 1) error: {e}")
            
            # Способ 2: JavaScript извлечение
            if len(result) < 3:
                try:
                    js_result = self.driver.execute_script(r"""
                        var result = {};
                        var rows = document.querySelectorAll('.lines-group .line');
                        
                        rows.forEach(function(row) {
                            var cols = row.querySelectorAll('.col-6');
                            if (cols.length >= 2) {
                                var label = cols[0].textContent.trim();
                                var value = cols[1].textContent.trim().replace(/\s+/g, ' ');
                                
                                if (label && value && value.length < 200) {
                                    result[label] = value;
                                }
                            }
                        });
                        
                        return result;
                    """)
                    
                    if js_result:
                        for k, v in js_result.items():
                            if not self._should_exclude(k, v):
                                result[k] = v.replace('\xa0', ' ')
                        logger.info(f"Openlane params (JS): {len(js_result)} параметров")
                except Exception as e:
                    logger.warning(f"Openlane params (способ 2) error: {e}")
            
            # Способ 3: Альтернативные селекторы
            if len(result) < 3:
                try:
                    profile_elem = self.driver.find_element(By.CSS_SELECTOR, ".rc-CarProfile")
                    sections = profile_elem.find_elements(By.TAG_NAME, "section")
                    
                    for section in sections:
                        try:
                            lines = section.find_elements(By.CSS_SELECTOR, ".line")
                            for line in lines:
                                cols = line.find_elements(By.CSS_SELECTOR, "div[class*='col']")
                                if len(cols) >= 2:
                                    label = cols[0].text.strip()
                                    value = cols[1].text.strip()
                                    if label and value:
                                        result[label] = value
                        except:
                            continue
                except:
                    pass
            
            logger.info(f"Openlane params итого: {len(result)} параметров")
            
        except Exception as e:
            logger.error(f"Openlane params error: {e}")
        
        return result
    
    def _extract_openlane_equipment(self) -> Dict[str, List[str]]:
        """Извлекает комплектацию Openlane"""
        result = {}
        
        try:
            # Пробуем перейти на вкладку Equipment
            try:
                equipment_tab = self.driver.find_element(
                    By.CSS_SELECTOR, "[class*='tab'][class*='equipment'], li[class*='equipment'], .uitest-tab-equipment"
                )
                if equipment_tab.is_displayed():
                    equipment_tab.click()
                    time.sleep(1)
            except:
                pass
            
            # Способ 1: Ищем чекбоксы или списки оборудования
            try:
                equipment_items = self.driver.find_elements(
                    By.CSS_SELECTOR, ".equipment-item, [class*='equipment'] li, [class*='Equipment'] li"
                )
                
                if equipment_items:
                    items_list = []
                    for item in equipment_items:
                        text = item.text.strip()
                        if text and len(text) > 2:
                            items_list.append(text)
                    
                    if items_list:
                        result["Оборудование"] = items_list
                        logger.info(f"Openlane equipment: {len(items_list)} опций")
            except:
                pass
            
            # Способ 2: JavaScript поиск
            if not result:
                try:
                    js_result = self.driver.execute_script(r"""
                        var items = [];
                        
                        // Ищем элементы с оборудованием
                        document.querySelectorAll('[class*="equipment"] li, [class*="Equipment"] li, .equipment-item').forEach(function(el) {
                            var text = el.textContent.trim();
                            if (text && text.length > 2 && text.length < 200) {
                                items.push(text);
                            }
                        });
                        
                        return items;
                    """)
                    
                    if js_result:
                        result["Оборудование"] = js_result
                except:
                    pass
                    
        except Exception as e:
            logger.debug(f"Openlane equipment error: {e}")
        
        return result
    
    def _extract_openlane_description(self) -> str:
        """Извлекает описание Openlane"""
        try:
            # Способ 1: Блок с описанием
            try:
                desc_elem = self.driver.find_element(
                    By.CSS_SELECTOR, ".description, [class*='description'], [class*='Description']"
                )
                desc_text = desc_elem.text.strip()
                if desc_text and len(desc_text) > 20:
                    return desc_text
            except:
                pass
            
            # Способ 2: Reference номер как часть описания
            try:
                ref_elem = self.driver.find_element(
                    By.CSS_SELECTOR, ".ref, [class*='refnr'], .uitest-refnr"
                )
                ref_text = ref_elem.text.strip()
                if ref_text:
                    return f"Reference: {ref_text}"
            except:
                pass
                
        except:
            pass
        return ""

    
    # ═══════════════════════════════════════════════════════════════
    # GENERIC EXTRACTION
    # ═══════════════════════════════════════════════════════════════
    
    def _extract_generic_title(self) -> str:
        """Универсальное извлечение заголовка"""
        try:
            h1 = self.driver.find_element(By.TAG_NAME, "h1")
            return h1.text.strip()
        except:
            return ""
    
    def _extract_generic_price(self) -> str:
        """Универсальное извлечение цены"""
        try:
            # Ищем элементы с ценой
            price_patterns = [
                r'[\d\s,.]+\s*(PLN|zł|€|EUR|\$|USD)',
                r'(PLN|zł|€|EUR|\$|USD)\s*[\d\s,.]+',
            ]
            
            elements = self.driver.find_elements(By.XPATH, "//*[contains(text(), 'PLN') or contains(text(), '€') or contains(text(), 'zł')]")
            for elem in elements[:5]:
                text = elem.text.strip()
                for pattern in price_patterns:
                    match = re.search(pattern, text, re.I)
                    if match:
                        return match.group(0).strip()
        except:
            pass
        return ""
    
    def _should_exclude(self, key: str, value: str) -> bool:
        """Проверяет исключения"""
        key_lower = key.lower()
        value_lower = value.lower()
        for exclude in self.EXCLUDE_FIELDS:
            if exclude in key_lower or exclude in value_lower:
                return True
        return False
    
    # ═══════════════════════════════════════════════════════════════
    # FORMATTING
    # ═══════════════════════════════════════════════════════════════
    
    def format_text_short(self, info: CarInfo) -> str:
        """Краткий формат"""
        lines = []
        separator = "=" * 60
        
        lines.append(separator)
        lines.append("ИНФОРМАЦИЯ ОБ АВТОМОБИЛЕ")
        lines.append(separator)
        lines.append("")
        lines.append(f"Ссылка: {info.url}")
        lines.append("")
        
        if info.title:
            lines.append(info.title)
            lines.append("")
        
        if info.price:
            lines.append(f"Цена: {info.price}")
            lines.append("")
        
        # Все параметры
        for key, value in info.overview.items():
            lines.append(f"{key}: {value}")
        for key, value in info.basic_data.items():
            lines.append(f"{key}: {value}")
        for key, value in info.history.items():
            lines.append(f"{key}: {value}")
        
        if info.overview or info.basic_data or info.history:
            lines.append("")
        
        for key, value in info.technical.items():
            lines.append(f"{key}: {value}")
        for key, value in info.energy.items():
            lines.append(f"{key}: {value}")
        
        if info.color:
            lines.append("")
            lines.append("-" * 40)
            lines.append("ЦВЕТ И ОБИВКА" if info.site in ("autoscout24", "openlane") else "KOLOR")
            lines.append("-" * 40)
            for key, value in info.color.items():
                lines.append(f"{key}: {value}")
        
        lines.append("")
        lines.append(separator)
        lines.append(f"Дата сохранения: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(separator)
        
        return "\n".join(lines)
    
    def format_text_full(self, info: CarInfo) -> str:
        """Полный формат с комплектацией"""
        lines = []
        separator = "=" * 60
        
        lines.append(separator)
        lines.append("ПОЛНАЯ ИНФОРМАЦИЯ ОБ АВТОМОБИЛЕ")
        lines.append(separator)
        lines.append("")
        lines.append(f"Ссылка: {info.url}")
        lines.append(f"Сайт: {info.site}")
        lines.append("")
        
        if info.title:
            lines.append(f"Автомобиль: {info.title}")
        if info.price:
            lines.append(f"Цена: {info.price}")
        lines.append("")
        
        if info.overview:
            lines.append("-" * 40)
            lines.append("ПАРАМЕТРЫ" if info.site == "otomoto" else "КРАТКАЯ ИНФОРМАЦИЯ")
            lines.append("-" * 40)
            for k, v in info.overview.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.basic_data:
            lines.append("-" * 40)
            lines.append("ОСНОВНЫЕ ДАННЫЕ")
            lines.append("-" * 40)
            for k, v in info.basic_data.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.history:
            lines.append("-" * 40)
            lines.append("ИСТОРИЯ АВТОМОБИЛЯ")
            lines.append("-" * 40)
            for k, v in info.history.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.technical:
            lines.append("-" * 40)
            lines.append("ТЕХНИЧЕСКИЕ ДАННЫЕ")
            lines.append("-" * 40)
            for k, v in info.technical.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.energy:
            lines.append("-" * 40)
            lines.append("ЭНЕРГОПОТРЕБЛЕНИЕ")
            lines.append("-" * 40)
            for k, v in info.energy.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.equipment:
            lines.append("-" * 40)
            lines.append("WYPOSAŻENIE" if info.site == "otomoto" else "КОМПЛЕКТАЦИЯ")
            lines.append("-" * 40)
            for category, items in info.equipment.items():
                lines.append(f"\n{category}:")
                for item in items:
                    lines.append(f"  • {item}")
            lines.append("")
        
        if info.color:
            lines.append("-" * 40)
            lines.append("ЦВЕТ И ОБИВКА" if info.site in ("autoscout24", "openlane") else "KOLOR")
            lines.append("-" * 40)
            for k, v in info.color.items():
                lines.append(f"{k}: {v}")
            lines.append("")
        
        if info.description:
            lines.append("-" * 40)
            lines.append("ОПИСАНИЕ")
            lines.append("-" * 40)
            lines.append(info.description.strip())
            lines.append("")
        
        lines.append(separator)
        lines.append(f"Дата сохранения: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(separator)
        
        return "\n".join(lines)
    
    def save_to_file(self, info: CarInfo, folder: str) -> Tuple[str, str]:
        """Сохраняет в два файла"""
        short_path = ""
        full_path = ""
        
        try:
            Path(folder).mkdir(parents=True, exist_ok=True)
            safe_title = safe_slug(info.title or "auto", maxlen=50)
            
            filename_short = f"info_{safe_title}.txt"
            filepath_short = Path(folder) / filename_short
            counter = 1
            while filepath_short.exists():
                filename_short = f"info_{safe_title}_{counter}.txt"
                filepath_short = Path(folder) / filename_short
                counter += 1
            filepath_short.write_text(self.format_text_short(info), encoding='utf-8')
            short_path = str(filepath_short)
            
            filename_full = f"полная_информация_{safe_title}.txt"
            filepath_full = Path(folder) / filename_full
            counter = 1
            while filepath_full.exists():
                filename_full = f"полная_информация_{safe_title}_{counter}.txt"
                filepath_full = Path(folder) / filename_full
                counter += 1
            filepath_full.write_text(self.format_text_full(info), encoding='utf-8')
            full_path = str(filepath_full)
            
        except Exception as e:
            logger.error(f"Ошибка сохранения: {e}")
        
        return short_path, full_path


# ═══════════════════════════════════════════════════════════════
# PIPELINE
# ═══════════════════════════════════════════════════════════════

REJECTED_DIR = "_отсеяно"
SITE_NAMES = {"autoscout24": "AutoScout24", "otomoto": "Otomoto", "mobile_de": "Mobile.de",
              "autoplius": "Autoplius", "openlane": "Openlane"}


class Pipeline:
    """Скачивает фото объявления и сохраняет только уникальные.

    Фото обрабатываются строго в порядке галереи, поэтому photo_001 — это первое фото
    объявления. Дубликаты ловятся дважды: по содержимому файла (SHA-256) и по картинке
    (перцептивный хеш) — второе отсекает то же фото в другом размере или сжатии.
    Из двух одинаковых остаётся то, у которого больше разрешение."""

    PHASH_MAX_DISTANCE = 5

    def __init__(self, config: AppConfig, callback: Callable = None):
        self.config = config
        self.cb = callback or (lambda *a: None)
        self.session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20, max_retries=2)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        self.stop = Event()
        self.stats = DownloadStats()
        self.max_photos = 0
        self.fallbacks: Dict[str, str] = {}

    def log(self, msg: str):
        self.cb("log", msg)

    def _fetch(self, url: str) -> bytes:
        """Сначала полноразмерный адрес; если сервер его не отдал — адрес, который был на странице"""
        last = None
        for candidate in (url, self.fallbacks.get(url)):
            if not candidate or self.stop.is_set():
                continue
            try:
                r = self.session.get(candidate, timeout=REQUEST_TIMEOUT)
                r.raise_for_status()
                if not r.content:
                    raise ValueError("пустой ответ")
                return r.content
            except Exception as e:
                last = e
        raise last or RuntimeError("остановлено")

    def _save(self, img: Image.Image, content: bytes, fmt: str, untouched: bool, path: Path):
        if fmt == "JPEG" and untouched:
            path.write_bytes(content)  # исходный файл как есть — без потери качества на пересжатии
        else:
            img.save(str(path), "JPEG", quality=92)

    def _process(self, url: str, content: bytes, folder: str, sha_seen: Set[str], kept: List[dict]) -> str:
        h = hashlib.sha256(content).hexdigest()
        if h in sha_seen:
            self.stats.inc_duplicates()
            return "duplicate"
        sha_seen.add(h)

        if not self.config.skip_validation:
            ok, msg = validate_image(content)
            if not ok:
                self.stats.inc_filtered_size()
                return f"size: {msg}"

        raw = Image.open(BytesIO(content))
        fmt = raw.format or ""
        raw.load()
        img = ImageOps.exif_transpose(raw)
        untouched = img is raw or img.size == raw.size and raw.getexif().get(0x0112, 1) in (0, 1)
        if img.mode != "RGB":
            img = img.convert("RGB")
            untouched = untouched and raw.mode == "RGB"
        w, ht = img.size
        area = w * ht

        ph = phash64(img)
        twin = next((k for k in kept if bin(ph ^ k["phash"]).count("1") <= self.PHASH_MAX_DISTANCE), None)
        if twin:
            self.stats.inc_duplicates()
            if area > twin["area"] * 1.15:
                # то же фото, но крупнее — меняем сохранённый файл на лучший
                new_path = Path(folder) / f"photo_{twin['num']:03d}_{twin['category']}_{w}x{ht}.jpg"
                if self.max_photos > 0:
                    img = self._add_watermark(img)
                    untouched = False
                self._save(img, content, fmt, untouched, new_path)
                if twin["path"] != new_path:
                    try:
                        twin["path"].unlink()
                    except OSError:
                        pass
                twin.update(path=new_path, area=area)
                return f"upgraded: {new_path.name}"
            return "duplicate (visual)"

        category = "photo"
        if self.config.use_ai_filter and clip_model.is_loaded:
            is_car, category, conf = clip_model.is_car_photo(img, self.config.ai_filter_type, self.config.ai_threshold)
            if not is_car:
                self.stats.inc_filtered_ai()
                if getattr(self.config, "keep_rejected", False):
                    try:
                        rej = Path(folder) / REJECTED_DIR
                        rej.mkdir(parents=True, exist_ok=True)
                        target = rej / f"otseyano_{self.stats.filtered_ai:03d}_{int(conf * 100)}.jpg"
                        if fmt == "JPEG":
                            target.write_bytes(content)
                        else:
                            img.convert("RGB").save(str(target), "JPEG", quality=92)
                    except Exception as e:
                        logger.debug(f"rejected copy: {e}")
                return f"ai: {conf:.0%}"
            if category == "exterior":
                self.stats.inc_exterior()
            elif category == "interior":
                self.stats.inc_interior()

        if self.max_photos > 0:
            if self.stats.saved >= self.max_photos:
                return "demo_limit"
            img = self._add_watermark(img)
            untouched = False

        num = self.stats.inc_saved()
        path = Path(folder) / f"photo_{num:03d}_{category}_{w}x{ht}.jpg"
        self._save(img, content, fmt, untouched, path)
        kept.append({"phash": ph, "area": area, "path": path, "num": num, "category": category})
        return f"saved: {path.name}"

    def _add_watermark(self, img: Image.Image) -> Image.Image:
        """Полупрозрачный знак DEMO для демо-режима"""
        try:
            from PIL import ImageDraw, ImageFont
            w, h = img.size
            try:
                font = ImageFont.truetype("arial.ttf", min(w, h) // 8)
            except Exception:
                font = ImageFont.load_default()
            overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay)
            box = draw.textbbox((0, 0), "DEMO", font=font)
            x, y = (w - (box[2] - box[0])) // 2, (h - (box[3] - box[1])) // 2
            draw.text((x + 2, y + 2), "DEMO", fill=(0, 0, 0, 90), font=font)
            draw.text((x, y), "DEMO", fill=(255, 255, 255, 130), font=font)
            return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
        except Exception:
            return img

    def run(self, urls: List[str], folder: str, max_photos: int = 0, referer: str = "",
            user_agent: str = "", cookies: Optional[List[dict]] = None,
            fallbacks: Optional[Dict[str, str]] = None) -> int:
        """max_photos: ограничение количества фото (0 = без ограничений)"""
        Path(folder).mkdir(parents=True, exist_ok=True)
        self.stats.reset()
        self.stats.start_time = time.time()
        self.stop.clear()
        self.max_photos = max_photos
        self.fallbacks = fallbacks or {}

        # Качаем так же, как это делает браузер на странице объявления
        self.session.headers.update({
            "User-Agent": user_agent or USER_AGENT,
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
            "Accept-Language": "ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7",
        })
        if referer:
            self.session.headers["Referer"] = referer
        for c in cookies or []:
            try:
                self.session.cookies.set(c["name"], c["value"], domain=c.get("domain"), path=c.get("path", "/"))
            except Exception:
                pass

        unique = list(dict.fromkeys(urls))
        total = len(unique)
        self.stats.total_found = total
        self.log(f"📦 Загрузка: {total} фото, {self.config.download_workers} потоков")

        sha_seen: Set[str] = set()
        kept: List[dict] = []
        pool = ThreadPoolExecutor(max_workers=max(1, self.config.download_workers), thread_name_prefix="DL")
        futures = [pool.submit(self._fetch, u) for u in unique]
        try:
            for i, (url, fut) in enumerate(zip(unique, futures), 1):
                content = None
                while not fut.done() and not self.stop.is_set():
                    time.sleep(0.05)
                if fut.done() and not fut.cancelled():
                    try:
                        content = fut.result()
                    except Exception as e:
                        self.stats.inc_errors()
                        self.log(f"❌ фото {i}: {str(e)[:60]}")
                if self.stop.is_set():
                    break
                if content is not None:
                    try:
                        result = self._process(url, content, folder, sha_seen, kept)
                        if result.startswith("saved: "):
                            self.log(f"💾 {result[7:]}")
                        elif result.startswith("upgraded: "):
                            self.log(f"🔁 заменено на версию крупнее: {result[10:]}")
                        elif result.startswith("ai: "):
                            self.log(f"🚫 фото {i}: не автомобиль (уверенность ИИ {result[4:]})")
                        elif result.startswith("duplicate"):
                            self.log(f"♻️ фото {i}: повтор, пропущено")
                        elif result.startswith("size: "):
                            self.log(f"↘️ фото {i}: слишком маленькое, пропущено")
                        elif result == "demo_limit":
                            self.cb("progress", total, total)
                            break
                    except Exception as e:
                        self.stats.inc_errors()
                        self.log(f"❌ фото {i}: {str(e)[:60]}")
                self.cb("progress", i, total)
                self.cb("stats", self.stats)
        finally:
            for fut in futures:
                fut.cancel()
            pool.shutdown(wait=False, cancel_futures=True)
        self.cb("stats", self.stats)
        return self.stats.saved

    def shutdown(self):
        self.stop.set()


# ═══════════════════════════════════════════════════════════════
# COLLECTOR & DOWNLOADER
# ═══════════════════════════════════════════════════════════════

class Collector:
    def __init__(self, driver, url: str, config: AppConfig, callback: Callable = None):
        self.driver = driver
        self.url = url
        self.config = config
        self.cb = callback or (lambda *a: None)
        self.site = detect_site(url)
        self.fallbacks: Dict[str, str] = {}
    
    def log(self, msg: str):
        self.cb("log", msg)
    
    def scroll(self):
        for i in range(self.config.scrolls):
            try:
                self.driver.execute_script(
                    f"window.scrollTo(0, document.body.scrollHeight * {(i+1)/self.config.scrolls});"
                )
                time.sleep(self.config.pause)
            except:
                pass
    
    def extract(self) -> List[str]:
        found = []
        
        # Специальная обработка для Mobile.de
        if self.site == "mobile_de":
            try:
                # Галерея объявления целиком есть в разметке: по слайду на фото, в порядке показа.
                # Берём только её — без миниатюр, карты, рекламы и картинок из блоков ниже.
                gallery = self.driver.execute_script(r"""
                    var box = document.querySelector('[data-testid="image-gallery"]');
                    if (!box) return [];
                    var out = [];
                    box.querySelectorAll('img').forEach(function(img) {
                        var best = '', bw = 0;
                        (img.getAttribute('srcset') || '').split(',').forEach(function(part) {
                            var p = part.trim().split(/\s+/), w = parseInt(p[1]) || 0;
                            if (p[0] && w >= bw) { bw = w; best = p[0]; }
                        });
                        best = best || img.getAttribute('src') || '';
                        if (best && out.indexOf(best) === -1) out.push(best);
                    });
                    return out;
                """) or []
                if gallery:
                    self.cb("log", f"✅ Mobile.de: галерея объявления, {len(gallery)} фото")
                    return gallery
            except Exception as e:
                logger.debug(f"Mobile.de gallery: {e}")
            try:
                gallery_imgs = self.driver.find_elements(
                    By.CSS_SELECTOR, 
                    "[class*='gallery'] img, [class*='image-gallery'] img, [data-testid*='image'] img, img[src*='images.mobile.de']"
                )
                for img in gallery_imgs:
                    for attr in ("src", "data-src", "data-lazy-src", "srcset"):
                        val = img.get_attribute(attr)
                        if val and "images.mobile.de" in val.lower():
                            if "srcset" in attr:
                                for p in val.split(","):
                                    url = p.strip().split()[0]
                                    if url:
                                        found.append(url)
                            else:
                                found.append(val)
                
                try:
                    scripts = self.driver.find_elements(By.TAG_NAME, "script")
                    for script in scripts:
                        content = script.get_attribute("innerHTML") or ""
                        if "images.mobile.de" in content:
                            urls = re.findall(r'https://[^"\'>\s]+images\.mobile\.de[^"\'>\s]+\.(?:jpg|jpeg|png|webp)', content, re.I)
                            found.extend(urls)
                except:
                    pass
            except Exception as e:
                self.cb("log", f"⚠️ Mobile.de extraction error: {str(e)[:50]}")
        
        # Специальная обработка для Autoplius
        if self.site == "autoplius":
            try:
                # Полная галерея объявления лежит в данных страницы: все фото в полном размере и по порядку
                gallery = self.driver.execute_script(
                    "return (window.mediaGalleryItems || []).filter(function(m) { return m && m.type === 'photo' && m.url; })"
                    ".map(function(m) { return m.url; });") or []
                if gallery:
                    self.cb("log", f"✅ Autoplius: галерея объявления, {len(gallery)} фото")
                    return gallery
            except Exception as e:
                logger.debug(f"Autoplius gallery: {e}")
            try:
                self.cb("log", "🔍 Autoplius: поиск изображений...")
                
                # КРИТИЧЕСКИ ВАЖНО: Ждем загрузки JavaScript переменной mediaGalleryItems
                self.cb("log", "  ⏳ Ожидание загрузки JavaScript...")
                
                # Явное ожидание появления mediaGalleryItems (до 15 секунд)
                try:
                    WebDriverWait(self.driver, 15).until(
                        lambda d: d.execute_script("return typeof mediaGalleryItems !== 'undefined';")
                    )
                    self.cb("log", "  ✅ JavaScript загружен")
                except TimeoutException:
                    self.cb("log", "  ⚠️ Таймаут ожидания JavaScript (15 сек)")
                
                # Дополнительная задержка для полной загрузки
                time.sleep(1)
                
                # Прокручиваем к галерее чтобы активировать lazy loading
                try:
                    gallery_elem = self.driver.find_element(
                        By.CSS_SELECTOR, 
                        ".photo-gallery, .announcement-media, .media-gallery-wrapper, [class*='gallery']"
                    )
                    self.driver.execute_script(
                        "arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", 
                        gallery_elem
                    )
                    time.sleep(1)
                except:
                    # Если галерею не нашли, просто прокручиваем вниз
                    self.driver.execute_script("window.scrollTo(0, 500);")
                    time.sleep(1)
                
                # Способ 1 (ПРИОРИТЕТНЫЙ): Поиск переменной mediaGalleryItems в JavaScript
                try:
                    js_gallery_items = self.driver.execute_script(r"""
                        if (typeof mediaGalleryItems !== 'undefined' && Array.isArray(mediaGalleryItems)) {
                            console.log('mediaGalleryItems found:', mediaGalleryItems.length);
                            return mediaGalleryItems.map(function(item) {
                                return item.url || item.src || null;
                            }).filter(function(url) {
                                return url !== null;
                            });
                        }
                        console.log('mediaGalleryItems not found');
                        return null;
                    """)
                    
                    if js_gallery_items:
                        found.extend(js_gallery_items)
                        self.cb("log", f"  ✅ mediaGalleryItems: {len(js_gallery_items)} фото")
                except Exception as e:
                    self.cb("log", f"  ⚠️ mediaGalleryItems ошибка: {str(e)[:50]}")
                
                # Способ 2: Поиск в скриптах - переменная mediaGalleryItems (fallback)
                if len(found) < 5:  # Если нашли мало, пробуем еще
                    try:
                        scripts = self.driver.find_elements(By.TAG_NAME, "script")
                        for script in scripts:
                            content = script.get_attribute("innerHTML") or ""
                            if "mediaGalleryItems" in content and "var mediaGalleryItems" in content:
                                # Извлекаем массив mediaGalleryItems
                                match = re.search(
                                    r'var\s+mediaGalleryItems\s*=\s*(\[.*?\]);',
                                    content,
                                    re.DOTALL
                                )
                                if match:
                                    try:
                                        # Парсим JSON
                                        json_str = match.group(1)
                                        # Убираем обратные слеши перед слешами
                                        json_str = json_str.replace(r'\/', '/')
                                        items = json.loads(json_str)
                                        for item in items:
                                            if isinstance(item, dict):
                                                url = item.get('url') or item.get('src')
                                                if url:
                                                    found.append(url)
                                        if items:
                                            self.cb("log", f"  ✅ mediaGalleryItems (regex): {len(items)} фото")
                                            break
                                    except Exception as e:
                                        self.cb("log", f"  ⚠️ JSON parse error: {str(e)[:40]}")
                    except Exception as e:
                        self.cb("log", f"  ⚠️ Парсинг скриптов: {str(e)[:40]}")
                
                # Способ 3: Извлечение URL из style="background-image: url(...)"
                if len(found) < 5:
                    try:
                        thumbnails = self.driver.find_elements(
                            By.CSS_SELECTOR, 
                            ".thumbnail[style*='background-image'], [style*='background-image'][data-index]"
                        )
                        for thumb in thumbnails:
                            style = thumb.get_attribute("style")
                            if style and "background-image" in style:
                                # Извлекаем URL из background-image: url('...')
                                match = re.search(r"url\(['\"]?(.*?)['\"]?\)", style)
                                if match:
                                    url = match.group(1)
                                    found.append(url)
                        if thumbnails:
                            self.cb("log", f"  📷 background-image: {len(thumbnails)} превью")
                    except:
                        pass
                
                # Способ 4: Галерея изображений (миниатюры) - ТОЛЬКО если нашли мало
                if len(found) < 5:
                    gallery_selectors = [
                        ".media-gallery-thumbnails img",
                        ".thumbnail img.lazy-img",
                        ".photo-gallery img",
                        ".announcement-media img", 
                        ".media-block img",
                        ".gallery img",
                        "img[src*='autoplius-img']",
                        "img[data-src*='autoplius-img']",
                    ]
                    
                    for selector in gallery_selectors:
                        try:
                            imgs = self.driver.find_elements(By.CSS_SELECTOR, selector)
                            for img in imgs:
                                for attr in ("src", "data-src", "data-lazy", "data-original"):
                                    val = img.get_attribute(attr)
                                    if val and "autoplius" in val.lower() and not val.startswith("data:"):
                                        found.append(val)
                        except:
                            continue
                
                # Способ 5: JavaScript поиск всех изображений - ПОСЛЕДНИЙ fallback
                if len(found) < 5:
                    try:
                        js_urls = self.driver.execute_script(r"""
                            var urls = [];
                            
                            // Все img теги с реальными URL (не data:image)
                            document.querySelectorAll('img').forEach(function(img) {
                                ['src', 'data-src', 'data-lazy', 'data-original', 'data-full'].forEach(function(attr) {
                                    var val = img.getAttribute(attr);
                                    if (val && val.indexOf('autoplius') !== -1 && !val.startsWith('data:')) {
                                        urls.push(val);
                                    }
                                });
                            });
                            
                            // Ссылки на изображения
                            document.querySelectorAll('a[href*=".jpg"], a[href*=".jpeg"]').forEach(function(a) {
                                var href = a.getAttribute('href');
                                if (href && href.indexOf('autoplius') !== -1) {
                                    urls.push(href);
                                }
                            });
                            
                            // background-image из style
                            document.querySelectorAll('[style*="background-image"]').forEach(function(el) {
                                var style = el.getAttribute('style');
                                if (style) {
                                    var match = style.match(/url\(['"']?(.*?)['"']?\)/);
                                    if (match && match[1] && match[1].indexOf('autoplius') !== -1) {
                                        urls.push(match[1]);
                                    }
                                }
                            });
                            
                            return urls;
                        """)
                        
                        if js_urls:
                            found.extend(js_urls)
                            self.cb("log", f"  📷 JS поиск: {len(js_urls)}")
                    except:
                        pass
                
                # Способ 6: Поиск в скриптах (все URL изображений) - совсем последний fallback
                if len(found) < 5:
                    try:
                        scripts = self.driver.find_elements(By.TAG_NAME, "script")
                        for script in scripts:
                            content = script.get_attribute("innerHTML") or ""
                            if "autoplius-img" in content:
                                # Ищем URL изображений
                                urls = re.findall(
                                    r'https?://[^"\'<>\s]+autoplius-img[^"\'<>\s]+\.(?:jpg|jpeg|png|webp)',
                                    content, re.I
                                )
                                found.extend(urls)
                    except:
                        pass
                
                self.cb("log", f"  📷 Autoplius итого: {len(found)} URL")
                
            except Exception as e:
                self.cb("log", f"⚠️ Autoplius extraction error: {str(e)[:50]}")
        
        # Специальная обработка для Openlane.eu
        if self.site == "openlane":
            try:
                self.cb("log", "🔍 Openlane: поиск изображений...")
                
                # Ждем загрузки галереи
                try:
                    WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "[class*='Gallery'] img, [class*='gallery'] img, img[src*='images.openlane.eu']"))
                    )
                    self.cb("log", "  ✅ Галерея загружена")
                except TimeoutException:
                    self.cb("log", "  ⚠️ Таймаут ожидания галереи")
                
                time.sleep(1)  # Дополнительная задержка для React
                
                # Способ 1: Поиск изображений в галерее
                try:
                    gallery_imgs = self.driver.find_elements(
                        By.CSS_SELECTOR, 
                        "[class*='Gallery'] img, [class*='gallery'] img, img[src*='images.openlane.eu']"
                    )
                    for img in gallery_imgs:
                        src = img.get_attribute("src")
                        if src and "images.openlane.eu" in src and not src.startswith("data:"):
                            found.append(src)
                    
                    if gallery_imgs:
                        self.cb("log", f"  ✅ Gallery images: {len(gallery_imgs)}")
                except Exception as e:
                    self.cb("log", f"  ⚠️ Gallery error: {str(e)[:40]}")
                
                # Способ 2: JavaScript поиск всех изображений openlane
                if len(found) < 5:
                    try:
                        js_urls = self.driver.execute_script(r"""
                            var urls = [];
                            
                            // Все img теги с src содержащим images.openlane.eu
                            document.querySelectorAll('img').forEach(function(img) {
                                var src = img.getAttribute('src');
                                if (src && src.indexOf('images.openlane.eu') !== -1 && !src.startsWith('data:')) {
                                    urls.push(src);
                                }
                            });
                            
                            // Ищем в атрибутах data-*
                            document.querySelectorAll('[data-src*="openlane"], [data-image*="openlane"]').forEach(function(el) {
                                ['data-src', 'data-image', 'data-original'].forEach(function(attr) {
                                    var val = el.getAttribute(attr);
                                    if (val && val.indexOf('images.openlane.eu') !== -1) {
                                        urls.push(val);
                                    }
                                });
                            });
                            
                            return urls;
                        """)
                        
                        if js_urls:
                            found.extend(js_urls)
                            self.cb("log", f"  ✅ JS поиск: {len(js_urls)}")
                    except:
                        pass
                
                # Способ 3: Поиск в GalleryFullscreen и GalleryMini классах
                if len(found) < 5:
                    try:
                        specific_imgs = self.driver.find_elements(
                            By.CSS_SELECTOR,
                            "[class*='GalleryFullscreen'] img, [class*='GalleryMini'] img, [class*='Thumbnail'] img"
                        )
                        for img in specific_imgs:
                            src = img.get_attribute("src")
                            if src and "images.openlane.eu" in src:
                                found.append(src)
                        
                        if specific_imgs:
                            self.cb("log", f"  ✅ Fullscreen/Mini gallery: {len(specific_imgs)}")
                    except:
                        pass
                
                # Способ 4: Поиск в скриптах
                if len(found) < 5:
                    try:
                        scripts = self.driver.find_elements(By.TAG_NAME, "script")
                        for script in scripts:
                            content = script.get_attribute("innerHTML") or ""
                            if "images.openlane.eu" in content:
                                # Ищем URL изображений
                                urls = re.findall(
                                    r'https://images\.openlane\.eu/[^\"\'\s<>]+\.(?:jpg|jpeg|png|webp)',
                                    content, re.I
                                )
                                found.extend(urls)
                                if urls:
                                    self.cb("log", f"  ✅ Scripts: {len(urls)}")
                    except:
                        pass
                
                # Способ 5: Атрибут images у галереи (React компонент)
                if len(found) < 5:
                    try:
                        gallery_elem = self.driver.find_element(
                            By.CSS_SELECTOR, "[data-testid='gallery'], [class*='gallery'][images]"
                        )
                        images_attr = gallery_elem.get_attribute("images")
                        if images_attr and "object Object" in images_attr:
                            # Это React объект, пробуем получить через JS
                            js_images = self.driver.execute_script("""
                                var gallery = document.querySelector('[data-testid="gallery"], [class*="gallery"]');
                                if (gallery && gallery.__reactFiber$) {
                                    // Попробуем получить props
                                    try {
                                        var fiber = gallery.__reactFiber$;
                                        if (fiber && fiber.memoizedProps && fiber.memoizedProps.images) {
                                            return fiber.memoizedProps.images.map(function(img) {
                                                return img.src || img.url || '';
                                            }).filter(function(url) { return url; });
                                        }
                                    } catch(e) {}
                                }
                                return [];
                            """)
                            if js_images:
                                found.extend(js_images)
                                self.cb("log", f"  ✅ React props: {len(js_images)}")
                    except:
                        pass
                
                self.cb("log", f"  📷 Openlane итого: {len(found)} URL")
                
            except Exception as e:
                self.cb("log", f"⚠️ Openlane extraction error: {str(e)[:50]}")
        
        # Специальная обработка для AutoScout24 — берём ТОЛЬКО галерею объявления
        if self.site == "autoscout24":
            try:
                self.cb("log", "🔍 AutoScout24: галерея объявления...")
                # Карусель на странице держит в разметке только 2–3 соседних фото, остальные
                # подгружает при листании. Полный список лежит в данных страницы (__NEXT_DATA__).
                json_urls = self.driver.execute_script(r"""
                    var el = document.getElementById('__NEXT_DATA__');
                    if (!el) return [];
                    var data;
                    try { data = JSON.parse(el.textContent); } catch (e) { return []; }
                    function urlsOf(list) {
                        var out = [];
                        (list || []).forEach(function(item) {
                            if (typeof item === 'string') { out.push(item); return; }
                            if (item && typeof item === 'object') {
                                for (var k in item) {
                                    if (typeof item[k] === 'string' && item[k].indexOf('listing-images') !== -1) { out.push(item[k]); break; }
                                }
                            }
                        });
                        return out.filter(function(u) { return u.indexOf('autoscout24') !== -1; });
                    }
                    var details = ((data.props || {}).pageProps || {}).listingDetails || {};
                    var own = urlsOf(details.images);
                    if (own.length) return own;
                    // запасной путь: самый длинный список images, но не из блоков рекомендаций
                    var best = [];
                    (function walk(node, key) {
                        if (Array.isArray(node)) {
                            if (key === 'images') { var u = urlsOf(node); if (u.length > best.length) best = u; }
                            node.forEach(function(n) { walk(n, ''); });
                        } else if (node && typeof node === 'object') {
                            for (var k in node) {
                                if (/recommend|similar|related/i.test(k)) continue;
                                walk(node[k], k);
                            }
                        }
                    })(data, '');
                    return best;
                """) or []
                if json_urls:
                    found.extend(json_urls)
                    self.cb("log", f"  ✅ Данные страницы: {len(json_urls)} фото")
                js_urls = [] if json_urls else self.driver.execute_script(r"""
                    var urls = [];
                    var sel = "[class*='image-gallery'] img, [class*='ImageGallery'] img, " +
                              "[data-testid*='gallery'] img, [class*='Gallery'] img, " +
                              "[class*='stage'] img, picture source";
                    document.querySelectorAll(sel).forEach(function(el) {
                        // пропускаем всё, что внутри блоков рекомендаций/похожих объявлений
                        if (el.closest("[class*='similar'],[class*='Similar'],[class*='recommend'],[class*='Recommend'],[class*='related'],[class*='listing-list'],footer,header,nav")) return;
                        ['src','data-src','data-lazy-src'].forEach(function(a) {
                            var v = el.getAttribute(a);
                            if (v && v.indexOf('autoscout24') !== -1 && v.indexOf('data:') !== 0) urls.push(v);
                        });
                        var ss = el.getAttribute('srcset');
                        if (ss) {
                            // из srcset берём САМЫЙ КРУПНЫЙ вариант (последний)
                            var parts = ss.split(',');
                            var last = parts[parts.length-1].trim().split(' ')[0];
                            if (last && last.indexOf('autoscout24') !== -1) urls.push(last);
                        }
                    });
                    return urls;
                """)
                if js_urls:
                    found.extend(js_urls)
                    self.cb("log", f"  ✅ Галерея: {len(js_urls)} фото")
            except Exception as e:
                self.cb("log", f"⚠️ AutoScout24 extraction error: {str(e)[:50]}")
        
        # Специальная обработка для Otomoto — только галерея объявления
        if self.site == "otomoto":
            try:
                self.cb("log", "🔍 Otomoto: галерея объявления...")
                js_urls = self.driver.execute_script(r"""
                    var urls = [];
                    var sel = "[data-testid='photo-gallery'] img, [data-testid*='gallery'] img, " +
                              "[class*='photo-gallery'] img, [class*='gallery'] img, " +
                              "[class*='swiper'] img, [class*='slider'] img";
                    document.querySelectorAll(sel).forEach(function(img) {
                        if (img.closest("[class*='similar'],[class*='recommend'],[class*='related'],[data-testid*='recommend'],footer,header,nav,aside")) return;
                        ['src','data-src','data-lazy'].forEach(function(a) {
                            var v = img.getAttribute(a);
                            if (v && v.indexOf('olxcdn') !== -1 && v.indexOf('data:') !== 0) urls.push(v);
                        });
                        var ss = img.getAttribute('srcset');
                        if (ss) {
                            var parts = ss.split(',');
                            var last = parts[parts.length-1].trim().split(' ')[0];
                            if (last) urls.push(last);
                        }
                    });
                    return urls;
                """)
                if js_urls:
                    found.extend(js_urls)
                    self.cb("log", f"  ✅ Галерея: {len(js_urls)} фото")
                
                # Fallback: JSON __NEXT_DATA__ / скрипты содержат полный список фото объявления
                if len(found) < 5:
                    for script in self.driver.find_elements(By.TAG_NAME, "script"):
                        content = script.get_attribute("innerHTML") or ""
                        if "apollo.olxcdn.com" in content:
                            urls = re.findall(r'https?://[^\s"\'\\<>]+apollo\.olxcdn\.com[^\s"\'\\<>]+', content)
                            found.extend(u.replace(r'\/', '/') for u in urls)
                            if urls:
                                self.cb("log", f"  ✅ Скрипты: {len(urls)}")
                                break
            except Exception as e:
                self.cb("log", f"⚠️ Otomoto extraction error: {str(e)[:50]}")
        
        # ── ОБЩИЙ СБОР — ТОЛЬКО ЕСЛИ ГАЛЕРЕЯ НЕ ДАЛА РЕЗУЛЬТАТА ──
        # Раньше этот блок выполнялся ВСЕГДА и тянул все <img> страницы и все URL
        # из скриптов: похожие объявления, логотипы дилеров, баннеры. Это и были "лишние фото".
        if len(found) < 5:
            self.cb("log", "⚠️ Галерея дала мало фото — общий сбор (fallback)")
            try:
                for img in self.driver.find_elements(By.TAG_NAME, "img"):
                    for attr in ("src", "data-src", "data-lazy", "srcset", "data-original", "data-lazy-src"):
                        val = img.get_attribute(attr)
                        if val:
                            if "srcset" in attr:
                                # берём самый крупный вариант, а не самый мелкий
                                parts = [p.strip().split()[0] for p in val.split(",") if p.strip()]
                                if parts:
                                    found.append(parts[-1])
                            else:
                                found.append(val)
            except:
                pass
            
            # Поиск в скриптах — тоже только как последний fallback
            if len(found) < 5:
                try:
                    for script in self.driver.find_elements(By.TAG_NAME, "script"):
                        content = script.get_attribute("innerHTML") or ""
                        if len(content) > 100:
                            urls = re.findall(r'https?://[^\s"\']+\.(?:jpg|jpeg|png|webp)', content)
                            found.extend(urls)
                except:
                    pass
        
        return found
    
    def collect(self) -> List[str]:
            self.log("🔍 Сбор изображений...")
            close_cookies(self.driver)
            time.sleep(0.5)
            self.scroll()
            raw = self.extract()
            self.log(f"📊 Найдено: {len(raw)}")
            
            # Фильтрация data:image СРАЗУ
            real_urls = [url for url in raw if not url.startswith("data:")]
            
            # Отладка: показываем первые 5 найденных РЕАЛЬНЫХ URL
            if real_urls:
                self.log(f"🔍 Примеры найденных URL (первые 5):")
                for i, url in enumerate(real_urls[:5]):
                    self.log(f"  {i+1}. {url[:100]}")
            else:
                self.log(f"⚠️ Все {len(raw)} URL - это data:image (base64), реальных URL не найдено!")
            
            # Для известных сайтов оставляем ТОЛЬКО фото с CDN объявлений —
            # отсекает логотипы, баннеры и картинки со сторонних доменов
            cdn_whitelist = SITE_IMAGE_CDN.get(self.site)
            
            result, seen = [], set()
            self.fallbacks = {}
            filtered_count = 0
            for url in real_urls:  # Используем уже отфильтрованный список
                norm = normalize_url(url, self.url)
                if not norm:
                    filtered_count += 1
                    continue
                if is_service_image(norm):
                    filtered_count += 1
                    continue
                if cdn_whitelist and not any(d in norm.lower() for d in cdn_whitelist):
                    filtered_count += 1
                    continue
                if norm in seen:
                    continue
                seen.add(norm)
                result.append(norm)
                # адрес, как он был на странице: пригодится, если полноразмерный не откроется
                original = urljoin(self.url, url.strip())
                if original.startswith("http") and original != norm:
                    self.fallbacks[norm] = original
            
            if filtered_count > 0:
                self.log(f"⚠️ Отфильтровано: {filtered_count} URL")
            
            self.log(f"✅ После фильтрации: {len(result)}")
            
            # Выводим первые 3 URL для отладки
            if result and len(result) > 0:
                self.log(f"🔗 Финальные URL (первые 3):")
                for i, url in enumerate(result[:3]):
                    self.log(f"  {i+1}. {url[:80]}...")
            
            return result


class Downloader:
    def __init__(self, config: AppConfig, callback: Callable = None, demo_mode: bool = False):
        self.config = config
        self.cb = callback or (lambda *a: None)
        self.demo_mode = demo_mode
        self.pipeline = Pipeline(config, callback)
        self.stats = DownloadStats()
    
    def download(self, urls: List[str], folder: str, **context) -> int:
        max_photos = 10 if self.demo_mode else 0
        saved = self.pipeline.run(urls, folder, max_photos, **context)
        self.stats = self.pipeline.stats
        return saved
    
    def stop(self):
        self.pipeline.shutdown()


# ═══════════════════════════════════════════════════════════════
# KEYBOARD - ИСПРАВЛЕНО ДЛЯ ЛЮБОЙ РАСКЛАДКИ
# ═══════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════
# ВСПЛЫВАЮЩИЕ ПОДСКАЗКИ (наведи мышку — получи объяснение)
# ═══════════════════════════════════════════════════════════════

try:
    from CTkToolTip import CTkToolTip as _CTkToolTip
    def add_tip(widget, text: str):
        try:
            _CTkToolTip(widget, message=text, delay=0.35, corner_radius=10,
                        bg_color=PALETTE["card_inner"], text_color=PALETTE["text"],
                        font=("Segoe UI", 12), wraplength=280)
        except Exception:
            pass
except ImportError:
    def add_tip(widget, text: str):
        pass



# ═══════════════════════════════════════════════════════════════
# ЗАСТАВКА (фон fon.webp) — показывается при запуске любой версии
# ═══════════════════════════════════════════════════════════════

UI_FONT = "Segoe UI"
_FONT_FILES = {
    "light":    ("segoeuil.ttf", "Inter-Light.otf", "DejaVuSans.ttf"),
    "regular":  ("segoeui.ttf", "Inter-Regular.otf", "DejaVuSans.ttf"),
    "semibold": ("seguisb.ttf", "Inter-SemiBold.otf", "DejaVuSans-Bold.ttf"),
    "bold":     ("segoeuib.ttf", "Inter-Bold.otf", "DejaVuSans-Bold.ttf"),
    # значки Windows: Fluent на Windows 11, MDL2 на Windows 10
    "icons":    ("SegoeIcons.ttf", "segmdl2.ttf"),
}
_font_cache: Dict[Tuple[str, int], Any] = {}
_icon_cache: Dict[Tuple[str, int, str], Any] = {}

# Кодовые точки значков (одинаковые в Segoe Fluent Icons и Segoe MDL2 Assets)
GLYPH = {
    "add": 0xE710, "import": 0xE8E5, "delete": 0xE74D, "edit": 0xE70F, "folder": 0xE838,
    "refresh": 0xE72C, "play": 0xE768, "stop": 0xE71A, "info": 0xE946, "report": 0xE9D9,
    "close": 0xE711, "download": 0xE896, "update": 0xE74A, "help": 0xE897,
    "settings": 0xE713, "sun": 0xE706, "moon": 0xE708, "globe": 0xE774, "check": 0xE73E,
}


def pil_font(kind: str, size: int):
    """Шрифт для надписей и значков, которые рисуются картинкой. None, если файла шрифта нет."""
    key = (kind, size)
    if key not in _font_cache:
        font = None
        for name in _FONT_FILES[kind]:
            try:
                font = ImageFont.truetype(name, size)
                break
            except Exception:
                continue
        _font_cache[key] = font
    return _font_cache[key]


def icon(name: str, size: int = 16, color: str = "#ECEEF2"):
    """Значок из системного шрифта Windows как картинка для кнопки. Без шрифта — None, кнопка остаётся с текстом."""
    key = (name, size, color)
    if key not in _icon_cache:
        img = None
        font = pil_font("icons", size * 3)
        if font is not None:
            canvas = Image.new("RGBA", (size * 3, size * 3), (0, 0, 0, 0))
            ImageDraw.Draw(canvas).text((size * 1.5, size * 1.5), chr(GLYPH[name]), font=font, fill=color, anchor="mm")
            img = ctk.CTkImage(light_image=canvas, dark_image=canvas, size=(size, size))
        _icon_cache[key] = img
    return _icon_cache[key]


def draw_tracked(draw, xy, text: str, font, fill, tracking: float = 0.0) -> float:
    """Текст с разрядкой между буквами. Возвращает координату x конца строки."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + tracking
    return x - tracking


def load_background_image(size=(640, 360)):
    """Фон заставки и окна активации: fon.webp / fon.png / fon.jpg рядом с программой или внутри сборки"""
    try:
        for ext in (".webp", ".png", ".jpg", ".jpeg", ".bmp"):
            path = find_resource(f"fon{ext}")
            if path.exists():
                img = Image.open(str(path)).convert("RGB")
                tw, th = size
                ratio = max(tw / img.width, th / img.height)
                img = img.resize((int(img.width * ratio) + 1, int(img.height * ratio) + 1), Image.LANCZOS)
                l, t = (img.width - tw) // 2, (img.height - th) // 2
                return img.crop((l, t, l + tw, t + th))
        logger.info("Фон fon.webp не найден")
    except Exception as e:
        logger.warning(f"Ошибка загрузки фона: {e}")
    return None


def load_logo(size: int):
    try:
        path = find_resource("logo.png")
        if path.exists():
            img = Image.open(str(path)).convert("RGBA")
            return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))
    except Exception as e:
        logger.warning(f"logo: {e}")
    return None


def compose_side_hero(w: int = 300, h: int = 176, k: int = 2) -> Image.Image:
    """Шапка боковой панели: название программы поверх студийного кадра.
    Кадр накладывается режимом «экран», поэтому его чёрный фон растворяется в цвете панели."""
    W, H = w * k, h * k
    base = Image.new("RGB", (W, H), DARK["sidebar"])
    try:
        path = find_resource("side_hero.jpg")
        if path.exists():
            car = Image.open(str(path)).convert("RGB")
            cw = int(W * 1.03)
            ch = int(car.height * cw / car.width)
            car = car.resize((cw, ch), Image.LANCZOS)
            layer = Image.new("RGB", (W, H), (0, 0, 0))
            layer.paste(car, (int(W * 0.98 - 0.97 * cw), H - ch + 14 * k))
            base = ImageChops.screen(base, layer)
    except Exception as e:
        logger.warning(f"side hero: {e}")
    fade = np.zeros((H, W), np.uint8)
    n = 34 * k
    fade[-n:, :] = (np.linspace(0, 1, n) ** 1.4 * 255).astype(np.uint8)[:, None]
    base = Image.composite(Image.new("RGB", (W, H), DARK["sidebar"]), base, Image.fromarray(fade, "L"))
    d = ImageDraw.Draw(base)
    title, sub = pil_font("semibold", 17 * k), pil_font("regular", 11 * k)
    if title is not None and sub is not None:
        draw_tracked(d, (22 * k, 24 * k), "PHOTO GRABBER", title, DARK["text"], tracking=2.4 * k)
        x = draw_tracked(d, (22 * k, 51 * k), "PRO", sub, DARK["gold"], tracking=2.2 * k)
    return base


def compose_auth_art(w: int = 360, h: int = 460, k: int = 2) -> Image.Image:
    """Левая половина окна активации: крупный план автомобиля и название"""
    W, H = w * k, h * k
    base = Image.new("RGB", (W, H), DARK["sidebar"])
    try:
        for ext in (".webp", ".png", ".jpg"):
            path = find_resource(f"fon{ext}")
            if path.exists():
                img = Image.open(str(path)).convert("RGB")
                scale = H / img.height
                img = img.resize((int(img.width * scale) + 1, H), Image.LANCZOS)
                x0 = min(max(0, int(img.width * 0.43)), img.width - W)   # автомобиль в правой части кадра
                base = img.crop((x0, 0, x0 + W, H))
                break
    except Exception as e:
        logger.warning(f"auth art: {e}")
    ramp = np.clip(1.0 - np.arange(H, dtype=np.float32) / (H * 0.42), 0.0, 1.0) * 200
    shade = Image.fromarray(np.tile(ramp.astype(np.uint8)[:, None], (1, W)), "L")
    base = Image.composite(Image.new("RGB", (W, H), "#07080A"), base, shade)
    d = ImageDraw.Draw(base)
    title, sub = pil_font("semibold", 19 * k), pil_font("regular", 12 * k)
    if title is not None and sub is not None:
        draw_tracked(d, (34 * k, 40 * k), "PHOTO GRABBER", title, "#FFFFFF", tracking=2.8 * k)
        draw_tracked(d, (34 * k, 72 * k), "PRO", sub, DARK["gold"], tracking=3 * k)
    return base


def compose_splash(w: int = 640, h: int = 360, k: int = 2) -> Image.Image:
    """Заставка: студийный кадр справа, название слева"""
    W, H = w * k, h * k
    bg = load_background_image((W, H))
    base = bg if bg is not None else Image.new("RGB", (W, H), DARK["sidebar"])
    # затемнение слева под текст
    ramp = np.clip(1.0 - np.arange(W, dtype=np.float32) / (W * 0.46), 0.0, 1.0) ** 0.8 * 235
    shade = Image.fromarray(np.tile(ramp.astype(np.uint8), (H, 1)), "L")
    base = Image.composite(Image.new("RGB", (W, H), "#07080A"), base, shade)
    d = ImageDraw.Draw(base)
    title, sub, small = pil_font("semibold", 25 * k), pil_font("regular", 13 * k), pil_font("regular", 11 * k)
    if title is not None:
        x0 = 44 * k
        draw_tracked(d, (x0, 132 * k), "PHOTO GRABBER", title, "#FFFFFF", tracking=3.2 * k)
        draw_tracked(d, (x0, 174 * k), "PRO", sub, DARK["gold"], tracking=3 * k)
        d.line([(x0, 210 * k), (x0 + 44 * k, 210 * k)], fill=DARK["gold"], width=max(1, k))
        d.text((x0, 224 * k), "Фото автомобилей", font=small, fill="#A9AEBB")
        d.text((x0, 240 * k), "из объявлений", font=small, fill="#A9AEBB")
        d.text((x0, H - 40 * k), f"Версия {VERSION}", font=small, fill="#6E7482")
    return base


class SplashScreen(ctk.CTkToplevel):
    """Заставка на пару секунд при запуске"""
    def __init__(self, master=None, duration=2000):
        super().__init__(master)
        W, H = 640, 360
        self.overrideredirect(True)
        try:
            scale = float(self._get_window_scaling())
        except Exception:
            scale = 1.0
        x = int((self.winfo_screenwidth() - W * scale) / 2)
        y = int((self.winfo_screenheight() - H * scale) / 2)
        self.geometry(f"{W}x{H}+{max(x, 0)}+{max(y, 0)}")
        self.configure(fg_color=DARK["sidebar"])
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        art = compose_splash(W, H)
        self._img = ctk.CTkImage(light_image=art, dark_image=art, size=(W, H))
        ctk.CTkLabel(self, text="", image=self._img).place(x=0, y=0)
        self.bar = ctk.CTkProgressBar(self, height=3, corner_radius=0, mode="indeterminate",
                                      progress_color=DARK["gold"], fg_color="#15171C", border_width=0)
        self.bar.place(x=0, rely=1.0, relwidth=1.0, anchor="sw")
        self.bar.start()
        self.after(duration, self._close)

    def _close(self):
        try:
            self.bar.stop()
            self.destroy()
        except Exception:
            pass


def tint_title_bar(window, color: str = None) -> None:
    """Windows 11: заголовок окна в цвет программы. На Windows 10 вызов тихо ничего не делает."""
    if sys.platform != "win32":
        return
    try:
        c = (color or PALETTE["bg"]).lstrip("#")
        colorref = ctypes.c_int(int(c[4:6] + c[2:4] + c[0:2], 16))   # 0x00BBGGRR
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        for attr in (35, 34):   # DWMWA_CAPTION_COLOR, DWMWA_BORDER_COLOR
            ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(colorref), 4)
        t = PALETTE["text"].lstrip("#")
        textref = ctypes.c_int(int(t[4:6] + t[2:4] + t[0:2], 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(textref), 4)   # DWMWA_TEXT_COLOR
    except Exception:
        pass


_MARK_RE = re.compile("^[\\s←-⇿⌀-⏿■-➿⬀-⯿️‍\U0001F000-\U0001FAFF]+")


def strip_marks(text: str) -> str:
    """Убирает значок-эмодзи в начале строки: в интерфейсе состояние показывает цвет, а не эмодзи"""
    indent = len(text) - len(text.lstrip(" "))
    rest = _MARK_RE.sub("", text)
    return " " * indent + rest if rest else text


def mark_kind(text: str) -> str:
    t = text.lstrip()
    for marks, kind in ((("✅", "🏁", "🟢"), "ok"), (("❌",), "err"),
                        (("⚠", "🛑", "🧩", "🛡", "⏱"), "warn"), (("💾", "🔁", "📄", "🧾"), "save"),
                        (("🚫", "♻", "↘"), "dim")):
        if t.startswith(marks):
            return kind
    return "info"


# ═══════════════════════════════════════════════════════════════
# ОБНОВЛЕНИЯ
# ═══════════════════════════════════════════════════════════════

def version_tuple(v: str) -> Tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", v or "")[:3]]
    return tuple(nums + [0] * (3 - len(nums)))


def fetch_update_info() -> Optional[dict]:
    """Читает version.json из репозитория. Возвращает данные о новой версии или None."""
    r = requests.get(VERSION_URL, timeout=8, headers={"User-Agent": USER_AGENT, "Cache-Control": "no-cache"})
    r.raise_for_status()
    data = r.json()
    latest = str(data.get("version", "")).strip()
    if not latest or version_tuple(latest) <= version_tuple(VERSION):
        return None
    url = data.get("setup_free") if EDITION == "free" else data.get("setup")
    return {"version": latest, "notes": str(data.get("notes", "")).strip(),
            "date": str(data.get("date", "")), "url": url or ""}


def download_file(url: str, dest: Path, progress: Callable[[float], None], stop: Event) -> None:
    """Качает файл во временный .part и только потом переименовывает — обрыв не оставит битый установщик"""
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(url, stream=True, timeout=30, headers={"User-Agent": USER_AGENT}) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0))
        done = 0
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(256 * 1024):
                if stop.is_set():
                    raise RuntimeError("Отменено")
                f.write(chunk)
                done += len(chunk)
                if total:
                    progress(done / total)
    if total and done != total:
        raise RuntimeError("Файл скачан не полностью")
    os.replace(tmp, dest)


def run_installer_and_exit(setup_path: Path) -> None:
    """Запускает установщик в тихом режиме и закрывает программу.
    Установщик сам запустит новую версию после установки."""
    flags = 0x00000008 | 0x00000200 if sys.platform == "win32" else 0  # DETACHED_PROCESS | NEW_PROCESS_GROUP
    subprocess.Popen([str(setup_path), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                     creationflags=flags, close_fds=True)
    os._exit(0)


class Dialog(ctk.CTkToplevel):
    """Своё модальное окно в стиле программы, по центру главного окна"""
    def __init__(self, master, title: str, width: int, height: int):
        super().__init__(master)
        self.title(title)
        self.configure(fg_color=PALETTE["bg"])
        self.resizable(False, False)
        try:
            master.update_idletasks()
            x = master.winfo_rootx() + (master.winfo_width() - width) // 2
            y = master.winfo_rooty() + (master.winfo_height() - height) // 2
            self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        except Exception:
            self.geometry(f"{width}x{height}")
        self.transient(master)
        self.after(120, self._grab)
        self.after(250, self._icon)
        self.card = ctk.CTkFrame(self, corner_radius=16, fg_color=PALETTE["card"],
                                 border_width=1, border_color=PALETTE["border"])
        self.card.pack(fill="both", expand=True, padx=14, pady=14)

    def _grab(self):
        try:
            self.lift()
            self.focus_force()
            self.grab_set()
        except Exception:
            pass

    def _icon(self):
        try:
            icon = find_resource(ICON_NAME)
            if icon.exists() and sys.platform == "win32":
                self.iconbitmap(str(icon))
        except Exception:
            pass


class FolderDialog(Dialog):
    """Первый запуск: человек сам выбирает, куда складывать объявления"""
    def __init__(self, master, current: str, on_done: Callable[[str], None]):
        super().__init__(master, "Папка для объявлений", 560, 330)
        self.on_done = on_done
        self.path = current
        F = lambda s, w="normal": ctk.CTkFont(family="Segoe UI", size=s, weight=w)
        ctk.CTkLabel(self.card, text="Куда сохранять объявления?", font=F(19, "bold"),
                     text_color=PALETTE["text"]).pack(anchor="w", padx=22, pady=(20, 4))
        ctk.CTkLabel(self.card, justify="left", font=F(12), text_color=PALETTE["text_dim"],
                     text="В этой папке программа создаёт папку с датой, а в ней —\n"
                          "отдельную папку на каждое объявление: фото и файлы с данными авто.",
                     ).pack(anchor="w", padx=22)
        box = ctk.CTkFrame(self.card, corner_radius=10, fg_color=PALETTE["card_inner"],
                           border_width=1, border_color=PALETTE["border"])
        box.pack(fill="x", padx=22, pady=(16, 6))
        self.path_lbl = ctk.CTkLabel(box, text=self.path, font=ctk.CTkFont(family="Consolas", size=12),
                                     text_color=PALETTE["accent_text"], anchor="w", wraplength=470, justify="left")
        self.path_lbl.pack(fill="x", padx=12, pady=10)
        self.err = ctk.CTkLabel(self.card, text="", font=F(11), text_color=PALETTE["danger"])
        self.err.pack(anchor="w", padx=22)
        row = ctk.CTkFrame(self.card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(6, 20), side="bottom")
        ctk.CTkButton(row, text="Выбрать другую папку…", height=42, corner_radius=10, font=F(13),
                      fg_color="transparent", border_width=1, border_color=PALETTE["border"],
                      hover_color=PALETTE["card_inner"], text_color=PALETTE["text"],
                      command=self._pick).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(row, text="Сохранять сюда", height=42, corner_radius=10, font=F(13, "bold"),
                      fg_color=PALETTE["gold"], hover_color=PALETTE["gold_hover"], text_color="#14161C",
                      command=self._ok).pack(side="right", fill="x", expand=True, padx=(8, 0))
        self.protocol("WM_DELETE_WINDOW", self._ok)

    def _pick(self):
        f = filedialog.askdirectory(parent=self, initialdir=self.path if Path(self.path).exists() else str(Path.home()),
                                    title="Папка для объявлений")
        if f:
            self.path = str(Path(f))
            self.path_lbl.configure(text=self.path)
            self.err.configure(text="")

    def _ok(self):
        problem = check_folder_writable(self.path)
        if problem:
            self.err.configure(text=problem)
            return
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()
        self.on_done(self.path)


def check_folder_writable(path: str) -> str:
    """Пустая строка — в папку можно писать. Иначе — текст, что не так."""
    try:
        p = Path(path)
        p.mkdir(parents=True, exist_ok=True)
        probe = p / ".photograbber_write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return ""
    except Exception as e:
        return f"В эту папку нельзя записать ({type(e).__name__}). Выберите другую."


class NoBrowserDialog(Dialog):
    """Нет ни Chrome, ни Edge — объясняем по-человечески и даём кнопку"""
    def __init__(self, master):
        super().__init__(master, "Нужен браузер", 520, 270)
        F = lambda s, w="normal": ctk.CTkFont(family="Segoe UI", size=s, weight=w)
        ctk.CTkLabel(self.card, text="Не найден браузер", font=F(19, "bold"),
                     text_color=PALETTE["text"]).pack(anchor="w", padx=22, pady=(20, 4))
        ctk.CTkLabel(self.card, justify="left", font=F(12), text_color=PALETTE["text_dim"],
                     text="Программа открывает объявления через Google Chrome или Microsoft Edge,\n"
                          "а на этом компьютере нет ни одного из них.\n\n"
                          "Установите Chrome — это бесплатно и занимает пару минут,\n"
                          "потом снова нажмите «Скачать фото».").pack(anchor="w", padx=22)
        row = ctk.CTkFrame(self.card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(6, 20), side="bottom")
        ctk.CTkButton(row, text="Закрыть", height=42, width=120, corner_radius=10, font=F(13),
                      fg_color="transparent", border_width=1, border_color=PALETTE["border"],
                      hover_color=PALETTE["card_inner"], text_color=PALETTE["text"],
                      command=self._close).pack(side="left")
        ctk.CTkButton(row, text="Скачать Google Chrome", height=42, corner_radius=10, font=F(13, "bold"),
                      fg_color=PALETTE["gold"], hover_color=PALETTE["gold_hover"], text_color="#14161C",
                      command=self._download).pack(side="right", fill="x", expand=True, padx=(12, 0))
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _close(self):
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    def _download(self):
        import webbrowser
        webbrowser.open("https://www.google.com/chrome/")
        self._close()


class UpdateDialog(Dialog):
    """«Есть обновление»: что нового, кнопка обновить, прогресс скачивания"""
    def __init__(self, master, info: dict):
        super().__init__(master, "Обновление", 560, 420)
        self.info = info
        self.app = master
        self.stop = Event()
        self.busy = False
        F = lambda s, w="normal": ctk.CTkFont(family="Segoe UI", size=s, weight=w)
        ctk.CTkLabel(self.card, text=f"Доступна версия {info['version']}", font=F(19, "bold"),
                     text_color=PALETTE["text"]).pack(anchor="w", padx=22, pady=(20, 2))
        ctk.CTkLabel(self.card, text=f"У вас установлена {VERSION}", font=F(12),
                     text_color=PALETTE["text_dim"]).pack(anchor="w", padx=22)
        notes = ctk.CTkTextbox(self.card, height=170, corner_radius=10, font=F(12), wrap="word",
                               fg_color=PALETTE["log_bg"], text_color=PALETTE["log_text"],
                               border_width=1, border_color=PALETTE["border"])
        notes.pack(fill="both", expand=True, padx=22, pady=(14, 8))
        notes.insert("1.0", info.get("notes") or "Исправления и улучшения.")
        notes.configure(state="disabled")
        self.status = ctk.CTkLabel(self.card, text="", font=F(11), text_color=PALETTE["text_dim"], anchor="w")
        self.status.pack(fill="x", padx=22)
        self.bar = ctk.CTkProgressBar(self.card, height=6, corner_radius=3,
                                      progress_color=PALETTE["gold"], fg_color=PALETTE["card_inner"])
        self.bar.set(0)
        row = ctk.CTkFrame(self.card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(8, 20), side="bottom")
        self.later = ctk.CTkButton(row, text="Позже", height=42, width=120, corner_radius=10, font=F(13),
                                   fg_color="transparent", border_width=1, border_color=PALETTE["border"],
                                   hover_color=PALETTE["card_inner"], text_color=PALETTE["text"],
                                   command=self._close)
        self.later.pack(side="left")
        self.go = ctk.CTkButton(row, text="Обновить сейчас" if INSTALLED else "Открыть страницу загрузки",
                                height=42, corner_radius=10, font=F(13, "bold"),
                                fg_color=PALETTE["gold"], hover_color=PALETTE["gold_hover"],
                                text_color="#14161C", command=self._update)
        self.go.pack(side="right", fill="x", expand=True, padx=(12, 0))
        self.protocol("WM_DELETE_WINDOW", self._close)

    def _close(self):
        self.stop.set()
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()

    def _update(self):
        if self.busy:
            return
        if not INSTALLED or not self.info.get("url"):
            import webbrowser
            webbrowser.open(RELEASES_URL)
            self._close()
            return
        if self.app.worker and self.app.worker.is_alive():
            self.status.configure(text="Сначала дождитесь окончания загрузки фото или нажмите «Стоп».",
                                  text_color=PALETTE["danger"])
            return
        self.busy = True
        self.go.configure(state="disabled", text="Скачиваю…")
        self.bar.pack(fill="x", padx=22, pady=(4, 0), before=self.status)
        self.status.configure(text="Скачивание обновления…", text_color=PALETTE["text_dim"])
        self._progress = 0.0
        self._result = None
        dest = Path(os.environ.get("TEMP", str(APP_DATA_DIR))) / f"PhotoGrabber-Setup-{self.info['version']}.exe"

        def work():
            try:
                download_file(self.info["url"], dest, lambda v: setattr(self, "_progress", v), self.stop)
                self._result = ("ok", dest)
            except Exception as e:
                self._result = ("error", str(e))
        Thread(target=work, daemon=True).start()
        self._poll()

    def _poll(self):
        if not self.winfo_exists():
            return
        self.bar.set(self._progress)
        if self._result is None:
            self.status.configure(text=f"Скачивание обновления… {self._progress:.0%}")
            self.after(150, self._poll)
            return
        kind, payload = self._result
        if kind == "ok":
            self.status.configure(text="Устанавливаю, программа перезапустится…")
            self.update_idletasks()
            self.after(400, lambda: run_installer_and_exit(payload))
        else:
            self.busy = False
            self.go.configure(state="normal", text="Повторить")
            self.status.configure(text=f"Не получилось скачать: {payload[:70]}", text_color=PALETTE["danger"])


class Keyboard:
    """Горячие клавиши для любой раскладки через keycode"""
    
    # Физические коды клавиш (одинаковые для любой раскладки)
    # Windows keycodes
    KEY_A = 65
    KEY_C = 67
    KEY_V = 86
    KEY_X = 88
    KEY_Z = 90
    
    @staticmethod
    def setup(widget):
        inner = None
        if hasattr(widget, '_entry'):
            inner = widget._entry
        elif hasattr(widget, '_textbox'):
            inner = widget._textbox
        elif isinstance(widget, (tk.Entry, tk.Text)):
            inner = widget
        if not inner:
            return
        
        def handle_hotkey(event):
            # Проверяем что Ctrl нажат
            # state & 0x4 = Control на Windows/Linux
            # state & 0x8 = Control на некоторых системах
            ctrl_pressed = event.state & 0x4 or event.state & 0x8
            
            if not ctrl_pressed:
                return
            
            keycode = event.keycode
            
            # Ctrl+A - выделить всё
            if keycode == Keyboard.KEY_A:
                if isinstance(inner, tk.Entry):
                    inner.select_range(0, tk.END)
                    inner.icursor(tk.END)
                else:
                    inner.tag_add(tk.SEL, "1.0", tk.END + "-1c")
                    inner.mark_set(tk.INSERT, tk.END)
                return "break"
            
            # Ctrl+C - копировать
            elif keycode == Keyboard.KEY_C:
                try:
                    inner.event_generate("<<Copy>>")
                except:
                    pass
                return "break"
            
            # Ctrl+V - вставить
            elif keycode == Keyboard.KEY_V:
                try:
                    inner.event_generate("<<Paste>>")
                except:
                    pass
                return "break"
            
            # Ctrl+X - вырезать
            elif keycode == Keyboard.KEY_X:
                try:
                    inner.event_generate("<<Cut>>")
                except:
                    pass
                return "break"
            
            # Ctrl+Z - отменить
            elif keycode == Keyboard.KEY_Z:
                try:
                    inner.event_generate("<<Undo>>")
                except:
                    pass
                return "break"
            
            return None
        
        # Привязываем к любому нажатию клавиши
        inner.bind('<KeyPress>', handle_hotkey)
        
        # Также привязываем стандартные английские комбинации (как fallback)
        try:
            inner.bind('<Control-a>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-A>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-c>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-C>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-v>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-V>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-x>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-X>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-z>', lambda e: handle_hotkey(e) or "break")
            inner.bind('<Control-Z>', lambda e: handle_hotkey(e) or "break")
        except:
            pass  # Если не получилось - не страшно, keycode всё равно работает


# ═══════════════════════════════════════════════════════════════
# GUI
# ═══════════════════════════════════════════════════════════════

def F(size: int, weight: str = "normal"):
    return ctk.CTkFont(family=UI_FONT, size=size + 1 if size <= 12 else size, weight=weight)


def ghost_button(master, text, command, icon_name=None, width=110, height=32, accent=False, **kw):
    """Вторичная кнопка: тёмная, со значком"""
    color = PALETTE["accent_text"] if accent else PALETTE["text"]
    opts = dict(text=text, command=command, width=width, height=height, corner_radius=8, font=F(12),
                fg_color=PALETTE["card_inner"], hover_color=PALETTE["hover"], text_color=color,
                border_width=1, border_color=PALETTE["border"],
                image=icon(icon_name, 14, color) if icon_name else None, compound="left")
    opts.update(kw)
    return ctk.CTkButton(master, **opts)


def line_button(master, text, command, icon_name=None, width=110, height=32, **kw):
    """Третичная кнопка: только тонкая рамка"""
    opts = dict(text=text, command=command, width=width, height=height, corner_radius=8, font=F(12),
                fg_color="transparent", border_width=1, border_color=PALETTE["border"],
                hover_color=PALETTE["card_inner"], text_color=PALETTE["text"],
                image=icon(icon_name, 14, PALETTE["text_dim"]) if icon_name else None, compound="left")
    opts.update(kw)
    return ctk.CTkButton(master, **opts)


class Card(ctk.CTkFrame):
    """Карточка рабочей области. step — номер шага («01»), чтобы порядок действий читался с первого взгляда."""
    def __init__(self, master, title="", step="", **kw):
        kw.setdefault("fg_color", PALETTE["card"])
        kw.setdefault("border_width", 1)
        kw.setdefault("border_color", PALETTE["border"])
        super().__init__(master, corner_radius=14, **kw)
        self.head = None
        if title:
            self.head = ctk.CTkFrame(self, fg_color="transparent")
            self.head.pack(fill="x", padx=18, pady=(13, 9))
            step_label(self.head, step, title).pack(side="left")


def step_label(master, step: str, title: str):
    """«01  КУДА СОХРАНЯТЬ»: золотой номер шага и подпись"""
    box = ctk.CTkFrame(master, fg_color="transparent")
    if step:
        ctk.CTkLabel(box, text=step, font=ctk.CTkFont(family="Segoe UI Semibold", size=13),
                     text_color=PALETTE["accent_text"], height=18).pack(side="left", padx=(0, 9))
        tk.Frame(box, bg=PALETTE["border"], width=1, height=14, bd=0,
                 highlightthickness=0).pack(side="left", padx=(0, 10))
    ctk.CTkLabel(box, text=title.upper(), font=F(11, "bold"), height=18,
                 text_color=PALETTE["text_dim"], anchor="w").pack(side="left")
    return box


class StatsWidget(ctk.CTkFrame):
    """Одна полоса с шестью показателями. Акцент только на главном числе — «Сохранено»."""
    def __init__(self, master, compact: bool = False, **kw):
        kw.setdefault("fg_color", PALETTE["card_inner"])
        kw.setdefault("border_width", 0)
        super().__init__(master, corner_radius=10, **kw)
        self.labels = {}
        tiles = [
            ("found",    "Найдено",   "0",    PALETTE["text"]),
            ("saved",    "Сохранено", "0",    PALETTE["accent_text"]),
            ("exterior", "Экстерьер", "0",    PALETTE["text"]),
            ("interior", "Салон",     "0",    PALETTE["text"]),
            ("filtered", "Отсеяно",   "0",    PALETTE["text_dim"]),
            ("time",     "Время",     "0:00", PALETTE["text"]),
        ]
        for i, (key, title, val, color) in enumerate(tiles):
            col = i * 2
            self.grid_columnconfigure(col, weight=1, uniform="stat")
            cell = ctk.CTkFrame(self, fg_color="transparent")
            cell.grid(row=0, column=col, sticky="nsew", pady=6 if compact else 10)
            self.labels[key] = ctk.CTkLabel(cell, text=val, text_color=color, height=26 if compact else 30,
                                            font=ctk.CTkFont(family="Segoe UI Semilight", size=20 if compact else 24))
            self.labels[key].pack()
            ctk.CTkLabel(cell, text=title.upper(), font=F(10, "bold"), height=14,
                         text_color=PALETTE["text_faint"]).pack()
            if i < len(tiles) - 1:
                tk.Frame(self, bg=PALETTE["border"], width=1, height=1, bd=0,
                         highlightthickness=0).grid(row=0, column=col + 1, sticky="ns", pady=12)
    
    def update(self, s: DownloadStats):
        snap = s.snapshot()
        self.labels["found"].configure(text=str(snap["total_found"]))
        self.labels["saved"].configure(text=str(snap["saved"]))
        self.labels["exterior"].configure(text=str(snap["exterior_count"]))
        self.labels["interior"].configure(text=str(snap["interior_count"]))
        self.labels["filtered"].configure(text=str(snap["filtered_size"] + snap["filtered_ai"] + snap["duplicates"]))
        self.labels["time"].configure(text=snap["elapsed"])


class URLList(ctk.CTkScrollableFrame):
    """Список ссылок. У каждой строки номер и метка справа: какой сайт распознан и что с объявлением сейчас."""
    STATE = {  # состояние -> (цвет текста метки, текст по умолчанию)
        "empty":   ("text_faint", ""),
        "valid":   ("text_dim", ""),
        "invalid": ("danger", "сайт не поддерживается"),
        "pending": ("text_dim", "в очереди"),
        "running": ("accent_text", "скачивается…"),
        "success": ("success", "готово"),
        "error":   ("danger", "не получилось"),
    }

    def __init__(self, master, **kw):
        kw.setdefault("fg_color", "transparent")
        kw.setdefault("scrollbar_button_color", PALETTE["border"])
        kw.setdefault("scrollbar_button_hover_color", PALETTE["gold_dim"])
        super().__init__(master, corner_radius=10, **kw)
        try:
            # полоса прокрутки по умолчанию 200 px и не даёт списку стать ниже — снимаем это ограничение
            self._scrollbar.configure(height=0)
        except Exception:
            pass
        self.entries = []
        self.on_change = None
        self.add_row()
    
    def _mark(self, e: dict, state: str, text: Optional[str] = None):
        color, default = self.STATE.get(state, self.STATE["empty"])
        if text is None:
            text = default
            if state == "valid":
                u = e["entry"].get().strip()
                text = SITE_NAMES.get(detect_site(u if u.startswith("http") else "https://" + u), "")
        e["state"] = state
        e["chip"].configure(text=text, text_color=PALETTE[color],
                            fg_color=PALETTE["card_inner"] if text else "transparent")
        e["num"].configure(text_color=PALETTE["accent_text" if state in ("running", "success") else "text_faint"])
    
    def _renumber(self):
        for i, e in enumerate(self.entries):
            e["num"].configure(text=f"{i + 1:02d}")
        if self.on_change:
            self.on_change()
    
    def add_row(self, url=""):
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", pady=3)
        num = ctk.CTkLabel(row, text="01", width=26, height=40, font=ctk.CTkFont(family="Consolas", size=12),
                           text_color=PALETTE["text_faint"])
        num.pack(side="left", padx=(2, 6))
        del_btn = ctk.CTkButton(row, text="" if icon("close") else "✕", image=icon("close", 12, PALETTE["text_dim"]),
                     width=36, height=40, corner_radius=10,
                     fg_color="transparent", hover_color=PALETTE["card_inner"],
                     text_color=PALETTE["text_dim"],
                     command=lambda: self._remove(row))
        del_btn.pack(side="right")
        add_tip(del_btn, "Удалить эту строку")
        chip = ctk.CTkLabel(row, text="", width=150, height=28, corner_radius=8, font=F(11),
                            fg_color="transparent", text_color=PALETTE["text_dim"])
        chip.pack(side="right", padx=(0, 4))
        add_tip(chip, "Здесь видно, какой сайт распознан и что сейчас происходит с объявлением")
        entry = ctk.CTkEntry(row, placeholder_text="Вставьте ссылку на объявление  ·  Ctrl+V",
                             height=40, corner_radius=10, border_width=1, font=F(13),
                             fg_color=PALETTE["card_inner"], border_color=PALETTE["border"],
                             text_color=PALETTE["text"], placeholder_text_color=PALETTE["text_faint"])
        entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        add_tip(entry, "Скопируйте адрес объявления из браузера и вставьте сюда.\nПоддерживаются: AutoScout24, Otomoto, Mobile.de, Autoplius, Openlane")
        item = {"frame": row, "entry": entry, "chip": chip, "num": num, "state": "empty"}
        
        def _validate(e=None, w=entry):
            """Живая проверка: менеджер сразу видит, подходит ли ссылка"""
            u = w.get().strip()
            if not u:
                w.configure(border_color=PALETTE["border"])
                self._mark(item, "empty")
            else:
                full = u if u.startswith("http") else "https://" + u
                ok = detect_site(full) != "unknown"
                w.configure(border_color=PALETTE["border"] if ok else PALETTE["danger"])
                self._mark(item, "valid" if ok else "invalid")
            if self.on_change:
                self.on_change()
        
        entry.bind("<KeyRelease>", _validate)
        entry.bind("<FocusIn>",  lambda e, w=entry: w.configure(border_color=PALETTE["gold_dim"]))
        entry.bind("<FocusOut>", _validate)
        self.entries.append(item)
        if url:
            entry.insert(0, url)
            _validate()
        Keyboard.setup(entry)
        self._renumber()
    
    def _remove(self, row):
        if len(self.entries) <= 1:
            self.entries[0]["entry"].delete(0, "end")
            self._mark(self.entries[0], "empty")
            self._renumber()
            return
        for i, e in enumerate(self.entries):
            if e["frame"] == row:
                row.destroy()
                del self.entries[i]
                break
        self._renumber()
    
    def clear_all(self):
        """Удаляет все ссылки"""
        for e in self.entries[1:]:
            e["frame"].destroy()
        self.entries = self.entries[:1]
        self.entries[0]["entry"].delete(0, "end")
        self._mark(self.entries[0], "empty")
        self._renumber()
    
    def count(self) -> int:
        return sum(1 for e in self.entries if e["entry"].get().strip())
    
    def get_urls(self) -> List[str]:
        return [u for _, u in self.get_urls_indexed()]
    
    def get_urls_indexed(self) -> List[Tuple[int, str]]:
        """(индекс строки, URL) — чтобы статусы вставали на правильные строки,
        даже если между ссылками есть пустые поля"""
        result = []
        for i, e in enumerate(self.entries):
            u = e["entry"].get().strip()
            if u:
                result.append((i, u if u.startswith("http") else "https://" + u))
        return result
    
    def set_status(self, i: int, s: str, text: Optional[str] = None):
        if 0 <= i < len(self.entries):
            self._mark(self.entries[i], s, text)
    
    def import_file(self):
        path = filedialog.askopenfilename(filetypes=[("Text", "*.txt")])
        if path:
            try:
                with open(path, encoding="utf-8") as f:
                    urls = [l.strip() for l in f if l.strip()]
                self.clear_all()
                for i, u in enumerate(urls):
                    if i == 0:
                        self.entries[0]["entry"].insert(0, u)
                        self.entries[0]["entry"].event_generate("<KeyRelease>")
                    else:
                        self.add_row(u)
                return len(urls)
            except Exception:
                pass
        return 0


class SettingsDialog(Dialog):
    """Все настройки программы в одном окне: общие, прокси, загрузка. Меняются сразу, без кнопки «Сохранить»."""
    TABS = [("general", "Общие", "settings"), ("proxy", "Прокси", "globe"), ("download", "Загрузка", "download")]
    ROTATE = ["Всегда первый из списка", "По очереди на каждое объявление"]

    def __init__(self, app, tab: str = "general"):
        super().__init__(app, "Настройки", 780, 590)
        self.app = app
        self.cfg = app.config
        P = PALETTE
        self._results: Queue = Queue()
        self._nav = {}
        self.card.grid_columnconfigure(1, weight=1)
        self.card.grid_rowconfigure(0, weight=1)

        nav = ctk.CTkFrame(self.card, width=190, corner_radius=12, fg_color=P["card_inner"])
        nav.grid(row=0, column=0, sticky="nsw", padx=(12, 0), pady=12)
        nav.pack_propagate(False)
        ctk.CTkLabel(nav, text="НАСТРОЙКИ", font=F(11, "bold"), text_color=P["text_faint"]).pack(
            anchor="w", padx=18, pady=(18, 12))
        for key, title, glyph in self.TABS:
            b = ctk.CTkButton(nav, text=title, anchor="w", height=40, corner_radius=9, font=F(13),
                              image=icon(glyph, 15, P["text_dim"]), compound="left",
                              fg_color="transparent", hover_color=P["hover"], text_color=P["text"],
                              command=lambda k=key: self.show(k))
            b.pack(fill="x", padx=10, pady=2)
            self._nav[key] = b
        ctk.CTkLabel(nav, text="Изменения сохраняются\nсразу", font=F(11), justify="left",
                     text_color=P["text_faint"]).pack(side="bottom", anchor="w", padx=18, pady=16)

        self.body = ctk.CTkFrame(self.card, fg_color="transparent")
        self.body.grid(row=0, column=1, sticky="nsew", padx=(22, 22), pady=(16, 0))
        foot = ctk.CTkFrame(self.card, fg_color="transparent")
        foot.grid(row=1, column=1, sticky="ew", padx=22, pady=(8, 16))
        ctk.CTkButton(foot, text="Готово", width=150, height=40, corner_radius=10, font=F(13, "bold"),
                      fg_color=P["gold"], hover_color=P["gold_hover"], text_color=P["on_gold"],
                      command=self.close).pack(side="right")
        self.pages = {"general": self._page_general(), "proxy": self._page_proxy(), "download": self._page_download()}
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.bind("<Escape>", lambda e: self.close())
        self.show(tab)
        self.after(200, self._poll)

    # ── общие детали ──
    def _page(self, title: str, hint: str):
        P = PALETTE
        page = ctk.CTkFrame(self.body, fg_color="transparent")
        ctk.CTkLabel(page, text=title, font=F(19, "bold"), text_color=P["text"], anchor="w").pack(anchor="w")
        ctk.CTkLabel(page, text=hint, font=F(12), text_color=P["text_dim"], anchor="w", justify="left",
                     wraplength=500).pack(anchor="w", pady=(2, 12))
        return page

    def _row(self, page, title: str, hint: str = ""):
        """Строка настройки: слева название и пояснение, справа — сам переключатель"""
        P = PALETTE
        row = ctk.CTkFrame(page, fg_color="transparent")
        row.pack(fill="x", pady=5)
        text = ctk.CTkFrame(row, fg_color="transparent")
        text.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(text, text=title, font=F(13), text_color=P["text"], anchor="w", height=20).pack(anchor="w")
        if hint:
            ctk.CTkLabel(text, text=hint, font=F(11), text_color=P["text_faint"], anchor="w", height=16,
                         justify="left", wraplength=360).pack(anchor="w")
        return row

    def _switch(self, row, var, command=None):
        P = PALETTE
        sw = ctk.CTkSwitch(row, text="", variable=var, width=46, switch_width=42, switch_height=22,
                           progress_color=P["gold"], fg_color=P["border"],
                           button_color="#FFFFFF" if current_theme() == "dark" else "#2B303B",
                           button_hover_color="#F2F2F2" if current_theme() == "dark" else "#171A21",
                           command=command or self.apply)
        sw.pack(side="right")
        return sw

    def _menu(self, row, values, width, var=None, command=None):
        P = PALETTE
        m = ctk.CTkOptionMenu(row, values=values, width=width, height=32, corner_radius=8, font=F(12),
                              fg_color=P["card_inner"], button_color=P["card_inner"], button_hover_color=P["hover"],
                              text_color=P["text"], dropdown_fg_color=P["card"], dropdown_hover_color=P["hover"],
                              dropdown_text_color=P["text"], dropdown_font=F(12), variable=var,
                              command=command or (lambda _: self.apply()))
        m.pack(side="right")
        return m

    def _line(self, page):
        tk.Frame(page, bg=PALETTE["border"], height=1, bd=0, highlightthickness=0).pack(fill="x", pady=8)

    # ── страницы ──
    def _page_general(self):
        P = PALETTE
        page = self._page("Общие", "Куда сохранять объявления и как программа ведёт себя во время работы.")
        row = self._row(page, "Папка для объявлений")
        ghost_button(row, "Изменить", self.app._browse, "edit", width=110, height=32, accent=True).pack(side="right")
        ctk.CTkLabel(page, textvariable=self.app.folder_var, font=F(12), text_color=P["text_dim"], anchor="w",
                     fg_color=P["card_inner"], corner_radius=8, height=34).pack(fill="x", pady=(0, 2))
        self._line(page)
        self._switch(self._row(page, "Скрытый браузер", "Браузер работает невидимо в фоне. Рекомендуется"),
                     self.app.headless_var, self.app._save)
        self._switch(self._row(page, "Открывать папку в конце", "Когда фото скачаются — папка откроется сама"),
                     self.app.auto_open_var, self.app._save)
        self.sound_var = ctk.BooleanVar(value=self.cfg.sound_notification)
        self._switch(self._row(page, "Звуковой сигнал", "Короткий звук, когда загрузка закончилась"), self.sound_var)
        self.auto_update_var = ctk.BooleanVar(value=self.cfg.auto_update)
        self._switch(self._row(page, "Проверять обновления при запуске",
                               "Если вышла новая версия, программа предложит обновиться"), self.auto_update_var)
        return page

    def _page_proxy(self):
        P = PALETTE
        page = self._page("Прокси", "Нужен, если сайт не открывается с вашего адреса или просит проверку «я не робот». "
                                    "Через прокси открываются страницы объявлений; сами фото скачиваются напрямую.")
        self.proxy_on_var = ctk.BooleanVar(value=self.cfg.proxy_enabled)
        self._switch(self._row(page, "Использовать прокси"), self.proxy_on_var)
        ctk.CTkLabel(page, text="Список прокси — по одному в строке", font=F(12), text_color=P["text_dim"],
                     anchor="w").pack(anchor="w", pady=(6, 4))
        self.proxy_box = ctk.CTkTextbox(page, height=104, corner_radius=10, wrap="none",
                                        font=ctk.CTkFont(family="Consolas", size=12),
                                        fg_color=P["log_bg"], text_color=P["log_text"], border_width=1,
                                        border_color=P["border"], scrollbar_button_color=P["border"],
                                        scrollbar_button_hover_color=P["gold_dim"])
        self.proxy_box.pack(fill="x")
        self.proxy_box.insert("1.0", self.cfg.proxy)
        Keyboard.setup(self.proxy_box)
        self.proxy_box.bind("<KeyRelease>", lambda e: self.apply())
        self.proxy_box.bind("<FocusOut>", lambda e: self.apply())
        ctk.CTkLabel(page, font=F(11), text_color=P["text_faint"], anchor="w", justify="left",
                     text="Подходят записи:  ip:порт   ·   ip:порт:логин:пароль   ·   логин:пароль@ip:порт\n"
                          "Для SOCKS добавьте в начале socks5://").pack(anchor="w", pady=(5, 6))
        self.rotate_var = ctk.StringVar(value=self.ROTATE[1 if self.cfg.proxy_rotate else 0])
        self._menu(self._row(page, "Если прокси несколько"), self.ROTATE, 270, self.rotate_var)
        row = ctk.CTkFrame(page, fg_color="transparent")
        row.pack(fill="x", pady=(8, 6))
        self.check_btn = ghost_button(row, "Проверить прокси", self.check, "check", width=170, height=34, accent=True)
        self.check_btn.pack(side="left")
        self.proxy_note = ctk.CTkLabel(row, text="", font=F(12), text_color=P["text_dim"], anchor="w")
        self.proxy_note.pack(side="left", padx=12)
        self.result_box = ctk.CTkTextbox(page, height=96, corner_radius=10, wrap="none",
                                         font=ctk.CTkFont(family="Consolas", size=12),
                                         fg_color=P["card_inner"], text_color=P["log_text"], border_width=0)
        self.result_box.pack(fill="both", expand=True)
        for tag, color in (("ok", P["success"]), ("err", P["danger"]), ("dim", P["text_faint"])):
            self.result_box.tag_config(tag, foreground=color)
        self._note()
        self._say([("Нажмите «Проверить прокси» — программа попробует выйти в интернет через каждый адрес.", "dim")])
        return page

    def _page_download(self):
        page = self._page("Загрузка", "Скорость скачивания и то, какие картинки попадают в папку объявления.")
        self.workers_var = ctk.StringVar(value=str(self.cfg.download_workers))
        self._menu(self._row(page, "Потоков загрузки", "Сколько фото скачивается одновременно. Стандарт: 8"),
                   ["4", "6", "8", "12", "16"], 90, self.workers_var)
        self.cache_var = ctk.StringVar(value=str(self.cfg.cache_size_mb))
        self._menu(self._row(page, "Кэш, МБ", "Память под временные файлы. Стандарт: 512"),
                   ["256", "512", "1024", "2048"], 90, self.cache_var)
        self._line(page)
        self.skip_var = ctk.BooleanVar(value=self.cfg.skip_validation)
        self._switch(self._row(page, "Сохранять и маленькие картинки",
                               "Выключено — фото меньше 300 px пропускаются. Рекомендуется выключить"), self.skip_var)
        self.keep_var = ctk.BooleanVar(value=self.cfg.keep_rejected)
        self._switch(self._row(page, f"Отсеянные ИИ фото складывать в папку «{REJECTED_DIR}»",
                               "Рекламные слайды и посторонние картинки не удаляются, а лежат отдельно — "
                               "можно проверить, что ИИ не убрал лишнего"), self.keep_var)
        return page

    # ── поведение ──
    def show(self, key: str):
        P = PALETTE
        key = key if key in self.pages else "general"
        for k, page in self.pages.items():
            page.pack_forget()
            self._nav[k].configure(fg_color="transparent", text_color=P["text"])
        self.pages[key].pack(fill="both", expand=True)
        self._nav[key].configure(fg_color=P["card"], text_color=P["accent_text"])

    def apply(self, *_):
        c = self.cfg
        c.sound_notification = self.sound_var.get()
        c.auto_update = self.auto_update_var.get()
        c.proxy_enabled = self.proxy_on_var.get()
        c.proxy = self.proxy_box.get("1.0", "end").strip()
        c.proxy_rotate = self.rotate_var.get() == self.ROTATE[1]
        c.download_workers = int(self.workers_var.get())
        c.cache_size_mb = int(self.cache_var.get())
        c.skip_validation = self.skip_var.get()
        c.keep_rejected = self.keep_var.get()
        c.save()
        self._note()
        self.app.refresh_proxy_status()

    def _note(self):
        good, bad = parse_proxy_list(self.proxy_box.get("1.0", "end"))
        if bad:
            self.proxy_note.configure(text=f"Не разобрать: {bad[0][:34]}", text_color=PALETTE["danger"])
        elif good:
            self.proxy_note.configure(text=f"Адресов в списке: {len(good)}", text_color=PALETTE["text_dim"])
        else:
            self.proxy_note.configure(text="Список пуст", text_color=PALETTE["text_faint"])

    def _say(self, lines, clear: bool = True):
        self.result_box.configure(state="normal")
        if clear:
            self.result_box.delete("1.0", "end")
        for text, tag in lines:
            self.result_box.insert("end", text + "\n", tag)
        self.result_box.configure(state="disabled")

    def check(self):
        self.apply()
        good, bad = parse_proxy_list(self.cfg.proxy)
        if not good:
            self._say([("В списке нет ни одного понятного адреса.", "err")])
            return
        self.check_btn.configure(state="disabled", text="Проверяю…")
        self._say([(f"Проверяю адресов: {len(good)}. Это займёт до 15 секунд.", "dim")])
        self._pending = len(good)

        def work(spec):
            try:
                ok, text = check_proxy(spec)
            except Exception as e:
                ok, text = False, str(e)[:60]
            self._results.put((spec, ok, text))
        for spec in good:
            Thread(target=work, args=(spec,), daemon=True).start()

    def _poll(self):
        try:
            if not self.winfo_exists():
                return
            first = True
            while True:
                try:
                    spec, ok, text = self._results.get_nowait()
                except Empty:
                    break
                if getattr(self, "_pending", 0) and first and self.result_box.get("1.0", "2.0").startswith("Проверяю"):
                    self._say([])
                first = False
                self._say([(f"{'✓' if ok else '✗'}  {spec.host}:{spec.port}   {text}", "ok" if ok else "err")], clear=False)
                self._pending -= 1
                if self._pending <= 0:
                    self.check_btn.configure(state="normal", text="Проверить прокси")
            self.after(200, self._poll)
        except Exception:
            pass

    def close(self):
        try:
            self.apply()
        except Exception:
            pass
        try:
            self.grab_release()
        except Exception:
            pass
        self.destroy()


# ═══════════════════════════════════════════════════════════════
# AUTH WINDOW (FINAL FIX)
# ═══════════════════════════════════════════════════════════════

class AuthWindow(ctk.CTk):
    """Окно авторизации с прозрачным фоном как в оригинале"""
    
    def __init__(self):
        super().__init__()
        
        self.title("Photo Grabber PRO")
        self.resizable(False, False)
        width, height = 780, 460
        try:
            scale = float(self._get_window_scaling())
        except Exception:
            scale = 1.0
        x = int((self.winfo_screenwidth() - width * scale) / 2)
        y = int((self.winfo_screenheight() - height * scale) / 2) - 20
        self.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")
        self.after(120, lambda: tint_title_bar(self, PALETTE["card"]))
        
        self.result = "none"
        
        self._setup_icon()
        self._create_ui()
        
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def get_result(self) -> str:
        return self.result

    def _on_close(self):
        self.result = "none"
        self.destroy()

    def _setup_icon(self):
        icon_path = find_resource(ICON_NAME)
        if icon_path.exists():
            try:
                self.iconbitmap(str(icon_path))
            except:
                pass

    def _create_ui(self):
        P = PALETTE
        self.configure(fg_color=P["card"])
        art = compose_auth_art(360, 460)
        self._art = ctk.CTkImage(light_image=art, dark_image=art, size=(360, 460))
        ctk.CTkLabel(self, text="", image=self._art).place(x=0, y=0)
        
        form = ctk.CTkFrame(self, width=420, height=460, corner_radius=0, fg_color=P["card"])
        form.place(x=360, y=0)
        form.pack_propagate(False)
        pad = 44
        ctk.CTkLabel(form, text="Активация", font=F(24, "bold"), text_color=P["text"]).pack(anchor="w", padx=pad, pady=(58, 6))
        ctk.CTkLabel(form, text="Введите лицензионный ключ, чтобы открыть\nполную версию программы.",
                     font=F(13), justify="left", text_color=P["text_dim"]).pack(anchor="w", padx=pad)
        
        ctk.CTkLabel(form, text="ЛИЦЕНЗИОННЫЙ КЛЮЧ", font=F(10, "bold"),
                     text_color=P["text_faint"]).pack(anchor="w", padx=pad, pady=(30, 6))
        self.key_entry = ctk.CTkEntry(
            form, height=48, corner_radius=10, border_width=1,
            font=ctk.CTkFont(family="Consolas", size=16),
            placeholder_text="XXXX-XXXX-XXXX-XXXX",
            border_color=P["border"], fg_color=P["card_inner"], text_color=P["text"],
            placeholder_text_color=P["text_faint"])
        self.key_entry.pack(fill="x", padx=pad)
        self.key_entry.bind("<FocusIn>",  lambda e: self.key_entry.configure(border_color=P["gold_dim"]))
        self.key_entry.bind("<FocusOut>", lambda e: self.key_entry.configure(border_color=P["border"]))
        self.key_entry.bind("<Return>", lambda e: self._activate())
        Keyboard.setup(self.key_entry)
        
        self.error_label = ctk.CTkLabel(form, text="", font=F(12), height=18, text_color=P["danger"], anchor="w")
        self.error_label.pack(fill="x", padx=pad, pady=(8, 0))
        
        self.activate_btn = ctk.CTkButton(
            form, text="Активировать", font=F(14, "bold"), height=46, corner_radius=10,
            fg_color=P["gold"], hover_color=P["gold_hover"], text_color=P["on_gold"],
            text_color_disabled="#6B5F45", command=self._activate)
        self.activate_btn.pack(fill="x", padx=pad, pady=(10, 10))
        self.demo_btn = ctk.CTkButton(
            form, text="Попробовать демо-режим", font=F(13), height=42, corner_radius=10,
            fg_color="transparent", border_width=1, border_color=P["border"],
            hover_color=P["card_inner"], text_color=P["text"], command=self._start_demo)
        self.demo_btn.pack(fill="x", padx=pad)
        ctk.CTkLabel(form, text=f"Версия {VERSION}", font=F(11),
                     text_color=P["text_faint"]).pack(side="bottom", anchor="w", padx=pad, pady=(0, 22))
        
        self.after(100, lambda: self.key_entry.focus())
    
    def _activate(self):
        key = self.key_entry.get().strip()
        if not key:
            self.error_label.configure(text="Введите ключ", text_color=PALETTE["danger"])
            return
        
        if not keyauthapp.initialized:
            # Фоновая инициализация могла ещё не завершиться — пробуем сейчас
            self.error_label.configure(text="Подключение к серверу…", text_color=PALETTE["accent_text"])
            self.update()
            keyauthapp.init()
            if not keyauthapp.initialized:
                self.error_label.configure(text="Сервис недоступен. Проверьте интернет", text_color=PALETTE["warn"])
                return
        
        self.activate_btn.configure(state="disabled", text="Проверяю…")
        self.update()
        
        success, message = keyauthapp.license(key)
        
        if success:
            self.error_label.configure(text=str(message), text_color=PALETTE["success"])
            self.result = "licensed"
            self.after(1000, self.destroy)
        else:
            self.error_label.configure(text=str(message), text_color=PALETTE["danger"])
            self.activate_btn.configure(state="normal", text="Активировать")

    def _start_demo(self):
        self.result = "demo"
        self.destroy()


# ═══════════════════════════════════════════════════════════════
# APP
# ═══════════════════════════════════════════════════════════════

class App(ctk.CTk):
    def __init__(self, license_mode: str = "licensed", selftest: bool = False):
        super().__init__()
        
        self.license_mode = license_mode  # "licensed" или "demo"
        self.selftest = selftest
        
        # Заголовок с пометкой режима
        if self.license_mode == "demo":
            self.title("Photo Grabber PRO — демо-режим")
        else:
            self.title("Photo Grabber PRO")
        
        # Окно подстраивается под экран: на ноутбуке 1366x768 оно не должно уходить за край
        try:
            scale = float(self._get_window_scaling())
        except Exception:
            scale = 1.0
        avail_w = int((self.winfo_screenwidth() - 40) / scale)
        avail_h = int((self.winfo_screenheight() - 90) / scale)
        win_w, win_h = min(1150, avail_w), min(850, avail_h)
        self._compact = win_h < 830  # на низком экране меню слева прокручивается
        x = max(0, int((self.winfo_screenwidth() - win_w * scale) / 2))
        y = max(0, int((self.winfo_screenheight() - 60 - win_h * scale) / 2))
        self.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.minsize(min(950, win_w), min(640, win_h))
        
        self.config = AppConfig.load()
        apply_theme(self.config.theme)
        self._log_history: List[Tuple[str, str]] = []
        ctk.set_default_color_theme("blue")
        self.queue = Queue()
        self.stop_event = Event()
        self.worker = None
        self.current_downloader = None
        self.stats = DownloadStats()
        
        self.setup_ui()
        
        # Иконка - с задержкой после полной инициализации
        self.after(100, self._setup_icon)
        self.after(120, lambda: tint_title_bar(self))
        
        self.after(150, self.process_queue)
        self.after(500, self._load_ai)
        
        # Приветствие с инструкцией
        self.after(400, self._show_welcome)
        
        if not self.selftest:
            # Первый запуск: спрашиваем, куда сохранять объявления
            if not self.config.folder_confirmed:
                self.after(800, self._ask_folder_first_run)
            # Тихая проверка обновлений через пару секунд после старта
            if self.config.auto_update:
                self.after(2500, lambda: self.check_updates(manual=False))
        
        # Показываем ограничения демо-режима
        if self.license_mode == "demo":
            self.after(600, self._show_demo_limitations)
    
    def _show_welcome(self):
        self.log("Вставьте ссылку на объявление и нажмите «Скачать фото».")
        kinds = [kind for kind, _ in find_browsers()]
        if "chrome" in kinds:
            self.log("🌐 Браузер: Google Chrome")
        elif "edge" in kinds:
            self.log("🌐 Google Chrome не найден — работаю через Microsoft Edge")
        elif not self.selftest:
            self.after(900, self._show_no_browser)
        self.log("💡 Наведите мышку на любую кнопку — появится подсказка")
        self.log("─" * 50)
    
    def _show_demo_limitations(self):
        """Показать информацию об ограничениях демо-режима"""
        self.log("=" * 50)
        self.log("⚠️ ДЕМО-РЕЖИМ - Ограничения:")
        self.log("  • Максимум 2 URL за сессию")
        self.log("  • Максимум 10 фото с каждого объявления")
        self.log("  • AI-фильтрация отключена")
        self.log("  • Водяной знак на фото")
        self.log("=" * 50)
        self.log("💡 Для снятия ограничений приобретите лицензию")
        self.log("")
    
    def _setup_icon(self):
        """Установка иконки для заголовка и панели задач"""
        icon_path = find_resource(ICON_NAME)
        
        if not icon_path.exists():
            logger.warning(f"Иконка не найдена: {icon_path}")
            return
        
        icon_str = str(icon_path)
        logger.info(f"Загрузка иконки: {icon_str}")
        
        try:
            # Windows
            if sys.platform == "win32":
                # Способ 1: iconbitmap
                try:
                    self.iconbitmap(default=icon_str)
                except Exception as e:
                    logger.debug(f"iconbitmap error: {e}")
                
                # Способ 2: WinAPI для панели задач
                try:
                    self.update_idletasks()
                    self.update()
                    
                    # Получаем HWND
                    hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                    if not hwnd:
                        hwnd = self.winfo_id()
                    
                    # Загружаем иконки
                    WM_SETICON = 0x0080
                    IMAGE_ICON = 1
                    LR_LOADFROMFILE = 0x0010
                    
                    hicon_big = ctypes.windll.user32.LoadImageW(
                        None, icon_str, IMAGE_ICON, 48, 48, LR_LOADFROMFILE
                    )
                    hicon_small = ctypes.windll.user32.LoadImageW(
                        None, icon_str, IMAGE_ICON, 16, 16, LR_LOADFROMFILE
                    )
                    
                    if hicon_big:
                        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 1, hicon_big)
                        logger.debug("Big icon set")
                    if hicon_small:
                        ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, 0, hicon_small)
                        logger.debug("Small icon set")
                        
                except Exception as e:
                    logger.debug(f"WinAPI icon error: {e}")
            
            # Через PIL (работает везде)
            try:
                from PIL import Image, ImageTk
                
                img = Image.open(icon_str)
                self._icon_images = []
                
                for size in [16, 32, 48, 64, 128, 256]:
                    try:
                        resized = img.resize((size, size), Image.LANCZOS)
                        photo = ImageTk.PhotoImage(resized)
                        self._icon_images.append(photo)
                    except:
                        continue
                
                if self._icon_images:
                    self.iconphoto(True, *self._icon_images)
                    logger.info("✓ Иконка установлена через iconphoto")
                    
            except Exception as e:
                logger.debug(f"PIL icon error: {e}")
            
            logger.info(f"✓ Иконка загружена: {icon_path.name}")
            
        except Exception as e:
            logger.error(f"Ошибка установки иконки: {e}")
    
    def _load_ai(self):
        self.log("Загружаю ИИ-модель…")
        if not MODELS_DIR.exists():
            self.log("❌ Папка models не найдена!")
            self.ai_status.configure(text="● нет модели", text_color=DARK["danger"])
            return
        ok, missing = clip_model.check_files()
        if not ok:
            self.log(f"❌ Нет файлов: {', '.join(missing)}")
            self.ai_status.configure(text="● нет модели", text_color=DARK["danger"])
            return
        self.ai_status.configure(text="загружается", text_color=DARK["text_faint"])
        def load():
            success = clip_model.load()
            self.queue.put(("ai_loaded", success))
        Thread(target=load, daemon=True).start()
    
    AI_LABELS = {"any": "Все фото", "exterior": "Только кузов", "interior": "Только салон"}

    def setup_ui(self):
        P = DARK   # боковая панель тёмная в обеих темах
        INNER = P["card_inner"]
        self.configure(fg_color=PALETTE["bg"])
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.folder_var = ctk.StringVar(value=str(Path(self.config.save_folder).absolute()))
        
        # ══════════ БОКОВАЯ ПАНЕЛЬ ══════════
        side_box = ctk.CTkFrame(self, width=300, corner_radius=0, fg_color=P["sidebar"])
        side_box.grid(row=0, column=0, sticky="nsew")
        side_box.grid_propagate(False)
        side_box.pack_propagate(False)
        
        # Низ панели: версия и обновления — всегда на одном месте, не прокручиваются
        foot = ctk.CTkFrame(side_box, corner_radius=0, fg_color="transparent")
        foot.pack(side="bottom", fill="x")
        tk.Frame(foot, bg=P["border"], height=1, bd=0, highlightthickness=0).pack(fill="x", padx=22)
        frow = ctk.CTkFrame(foot, fg_color="transparent")
        frow.pack(fill="x", padx=22, pady=(10, 12))
        ctk.CTkLabel(frow, text=f"Версия {VERSION}", font=F(11), text_color=P["text_faint"]).pack(side="left")
        babout = ctk.CTkButton(frow, text="" if icon("info") else "i", image=icon("info", 14, P["text_dim"]),
                               width=30, height=28, corner_radius=8, fg_color="transparent", hover_color=INNER,
                               text_color=P["text_dim"], command=self._show_about)
        babout.pack(side="right")
        add_tip(babout, "О программе")
        self.upd_btn = ctk.CTkButton(frow, text="Обновления", width=112, height=28, corner_radius=8, font=F(11),
                                     image=icon("refresh", 12, P["text_dim"]), compound="left",
                                     fg_color="transparent", hover_color=INNER, text_color=P["text_dim"],
                                     border_width=1, border_color=P["border"],
                                     command=lambda: self.check_updates(manual=True))
        self.upd_btn.pack(side="right", padx=(0, 4))
        add_tip(self.upd_btn, "Проверить, не вышла ли новая версия программы")
        
        if self._compact:
            side = ctk.CTkScrollableFrame(side_box, corner_radius=0, fg_color="transparent",
                                          scrollbar_button_color=P["border"],
                                          scrollbar_button_hover_color=P["gold_dim"])
        else:
            side = ctk.CTkFrame(side_box, corner_radius=0, fg_color="transparent")
        side.pack(fill="both", expand=True)
        # тонкая граница между панелью и рабочей областью
        tk.Frame(self, bg=DARK["border"], width=1, bd=0, highlightthickness=0).grid(row=0, column=0, sticky="nse")
        
        hero_w = 284 if self._compact else 300
        art = compose_side_hero(hero_w, 176)
        self._hero_img = ctk.CTkImage(light_image=art, dark_image=art, size=(hero_w, 176))
        ctk.CTkLabel(side, text="", image=self._hero_img).pack(anchor="w")
        ctk.CTkLabel(side, text="AutoScout24  ·  Otomoto  ·  Mobile.de\nAutoplius  ·  Openlane",
                     font=F(11), justify="left", text_color=P["text_faint"]).pack(anchor="w", padx=22, pady=(2, 4))
        
        def section(title: str):
            row = ctk.CTkFrame(side, fg_color="transparent")
            row.pack(fill="x", padx=22, pady=(18, 8))
            ctk.CTkLabel(row, text=title, font=F(10, "bold"), text_color=P["gold"], height=14).pack(side="left")
            tk.Frame(row, bg=P["border"], height=1, width=10, bd=0,
                     highlightthickness=0).pack(side="left", fill="x", expand=True, padx=(10, 0))
            return row
        
        def check(text, var, tip, pady=5):
            c = ctk.CTkCheckBox(side, text=text, variable=var, font=F(12), text_color=P["text"],
                                checkbox_width=18, checkbox_height=18, corner_radius=5, border_width=2,
                                fg_color=P["gold"], hover_color=P["gold_hover"], checkmark_color=P["on_gold"],
                                border_color=P["text_faint"], command=self._save)
            c.pack(anchor="w", padx=22, pady=pady)
            add_tip(c, tip)
            return c
        
        def menu(parent, values, width, command):
            return ctk.CTkOptionMenu(parent, values=values, width=width, height=30, corner_radius=8, font=F(12),
                                     fg_color=INNER, button_color=INNER, button_hover_color=P["hover"],
                                     text_color=P["text"], dropdown_fg_color=P["card"],
                                     dropdown_hover_color=P["hover"], dropdown_text_color=P["text"],
                                     dropdown_font=F(12), command=command)
        
        def field(text, tip=None):
            row = ctk.CTkFrame(side, fg_color="transparent")
            row.pack(fill="x", padx=22, pady=4)
            lbl = ctk.CTkLabel(row, text=text, font=F(12), text_color=P["text_dim"])
            lbl.pack(side="left")
            if tip:
                add_tip(lbl, tip)
            return row
        
        # ── ИИ-фильтр ──
        ai_row = section("ИИ-ФИЛЬТР")
        self.ai_status = ctk.CTkLabel(ai_row, text="загружается", font=F(11), text_color=P["text_faint"], height=14)
        self.ai_status.pack(side="right", padx=(10, 0))
        self.use_ai_var = ctk.BooleanVar(value=self.config.use_ai_filter)
        check("Только фото автомобиля", self.use_ai_var,
              "ИИ отсеивает рекламные слайды, документы и посторонние картинки")
        
        self.ai_type_var = ctk.StringVar(value=self.config.ai_filter_type)
        row = field("Сохранять", "Все фото автомобиля, только кузов или только салон")
        
        def pick_type(label):
            self.ai_type_var.set(next((k for k, v in self.AI_LABELS.items() if v == label), "any"))
            self._save()
        m = menu(row, list(self.AI_LABELS.values()), 150, pick_type)
        m.set(self.AI_LABELS.get(self.config.ai_filter_type, "Все фото"))
        m.pack(side="right")
        
        row = field("Строгость", "Выше — строже отбор. Стандарт: 70%")
        self.threshold_lbl = ctk.CTkLabel(row, text=f"{self.config.ai_threshold:.0%}",
                                          font=F(12, "bold"), text_color=P["gold"])
        self.threshold_lbl.pack(side="right")
        self.threshold = ctk.CTkSlider(side, from_=0.3, to=0.9, number_of_steps=12, height=14,
                                       progress_color=P["gold"], button_color=P["gold"],
                                       button_hover_color=P["gold_hover"], fg_color=INNER,
                                       command=self._on_threshold)
        self.threshold.set(self.config.ai_threshold)
        self.threshold.pack(fill="x", padx=20, pady=(0, 2))
        
        # ── Работа ──
        section("РАБОТА")
        self.headless_var = ctk.BooleanVar(value=self.config.headless)
        check("Скрытый браузер", self.headless_var, "Включено — браузер работает невидимо в фоне (рекомендуется)")
        self.auto_open_var = ctk.BooleanVar(value=self.config.auto_open_folder)
        check("Открывать папку в конце", self.auto_open_var, "Когда фото скачаются — папка откроется сама")
        
        # ── Прокси: состояние на виду, сам список — в настройках ──
        section("ПРОКСИ")
        prow = ctk.CTkFrame(side, fg_color=INNER, corner_radius=10)
        prow.pack(fill="x", padx=22, pady=(0, 6))
        self.proxy_dot = ctk.CTkFrame(prow, width=8, height=8, corner_radius=4, fg_color=P["text_faint"])
        self.proxy_dot.pack(side="left", padx=(12, 8), pady=14)
        self.proxy_lbl = ctk.CTkLabel(prow, text="", font=F(12), text_color=P["text"], anchor="w")
        self.proxy_lbl.pack(side="left", fill="x", expand=True)
        bpx = ctk.CTkButton(prow, text="" if icon("edit") else "…", image=icon("edit", 13, P["gold"]),
                            width=32, height=26, corner_radius=7, font=F(11),
                            fg_color="transparent", hover_color=P["hover"], text_color=P["gold"],
                            border_width=1, border_color=P["border"],
                            command=lambda: self.open_settings("proxy"))
        bpx.pack(side="right", padx=8)
        add_tip(bpx, "Вписать адреса прокси, проверить их и выбрать порядок")
        self.refresh_proxy_status()
        
        more = ctk.CTkButton(side, text="Все настройки", height=34, corner_radius=9, font=F(12), anchor="w",
                             image=icon("settings", 14, P["text_dim"]), compound="left",
                             fg_color="transparent", hover_color=INNER, text_color=P["text_dim"],
                             command=lambda: self.open_settings("general"))
        more.pack(fill="x", padx=14, pady=(8, 10))
        add_tip(more, "Папка, прокси, скорость загрузки, звук, обновления")
        
        # ══════════ РАБОЧАЯ ОБЛАСТЬ ══════════
        P = PALETTE   # рабочая область — в цветах выбранной темы
        INNER = P["card_inner"]
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=0, column=1, sticky="nsew", padx=22, pady=(14, 18))
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(3, weight=1)
        
        # ── Верхняя строка: что это за экран и то, что нужно редко — тема, настройки, инструкция ──
        top = ctk.CTkFrame(main, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        tbox = ctk.CTkFrame(top, fg_color="transparent")
        tbox.pack(side="left")
        ctk.CTkLabel(tbox, text="Загрузка фото", font=ctk.CTkFont(family="Segoe UI Semibold", size=20),
                     text_color=P["text"], height=26, anchor="w").pack(anchor="w")
        self.top_hint = ctk.CTkLabel(tbox, text="", font=F(11), text_color=P["text_faint"], height=16, anchor="w")
        self.top_hint.pack(anchor="w")
        
        bguide = line_button(top, "Инструкция", self.open_guide, "help", width=124, height=36, corner_radius=10)
        bguide.pack(side="right")
        add_tip(bguide, "Как пользоваться программой, с картинками. Клавиша F1")
        self.bind("<F1>", lambda e: self.open_guide())
        bset = ghost_button(top, "Настройки", lambda: self.open_settings("general"), "settings",
                            width=124, height=36, corner_radius=10)
        bset.pack(side="right", padx=8)
        add_tip(bset, "Прокси, папка, скорость загрузки и другое")
        
        # переключатель темы: два значка в одной «таблетке»
        pill = ctk.CTkFrame(top, corner_radius=10, fg_color=INNER, border_width=1, border_color=P["border"])
        pill.pack(side="right")
        now = current_theme()
        for name, glyph, tip in (("light", "sun", "Светлая тема"), ("dark", "moon", "Тёмная тема")):
            on = name == now
            b = ctk.CTkButton(pill, text="" if icon(glyph) else ("☀" if name == "light" else "☾"),
                              image=icon(glyph, 15, P["accent_text"] if on else P["text_faint"]),
                              width=38, height=28, corner_radius=8,
                              fg_color=P["card"] if on else "transparent", hover_color=P["hover"],
                              border_width=1 if on else 0, border_color=P["border"],
                              text_color=P["text"], command=lambda n=name: self.set_theme(n))
            b.pack(side="left", padx=(4, 0) if name == "light" else (2, 4), pady=4)
            add_tip(b, tip)
        
        # ── 01 Куда сохраняем — всегда на виду, меняется в один клик ──
        fbar = ctk.CTkFrame(main, corner_radius=14, fg_color=P["card"], border_width=1, border_color=P["border"])
        fbar.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        step_label(fbar, "01", "Куда сохранять").pack(side="left", padx=(18, 14), pady=13)
        bo = ghost_button(fbar, "Открыть", self._open_folder, "folder", width=100, height=30)
        bo.pack(side="right", padx=(4, 12))
        add_tip(bo, "Открыть эту папку в Проводнике")
        bch = ghost_button(fbar, "Изменить", self._browse, "edit", width=104, height=30, accent=True)
        bch.pack(side="right", padx=4)
        add_tip(bch, "Выбрать другую папку для объявлений")
        self.folder_lbl = ctk.CTkLabel(fbar, textvariable=self.folder_var, anchor="w", font=F(13),
                                       text_color=P["text"])
        self.folder_lbl.pack(side="left", fill="x", expand=True, padx=(0, 8))
        add_tip(self.folder_lbl, "Внутри создаётся папка с датой, а в ней — папка на каждое объявление")
        
        # ── 02 Ссылки ──
        url_card = Card(main, title="Ссылки на объявления", step="02")
        url_card.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        bc = line_button(url_card.head, "Очистить", lambda: self.url_list.clear_all(), "delete", width=104, height=28)
        bc.pack(side="right")
        add_tip(bc, "Убрать все ссылки")
        bi = ghost_button(url_card.head, "Из файла", self._import, "import", width=104, height=28)
        bi.pack(side="right", padx=8)
        add_tip(bi, "Загрузить список ссылок из .txt, по одной на строку")
        ba = ghost_button(url_card.head, "Добавить", lambda: self.url_list.add_row(), "add",
                          width=104, height=28, accent=True)
        ba.pack(side="right")
        add_tip(ba, "Добавить строку для ещё одной ссылки")
        
        self.url_list = URLList(url_card, height=46 if self._compact else 168)
        self.url_list.pack(fill="x", padx=12, pady=(0, 12))
        self.url_list.on_change = self._on_urls_changed
        
        # ── 03 Ход работы: цифры, состояние и журнал в одной карточке ──
        log_card = Card(main, title="Ход работы", step="03")
        log_card.grid(row=3, column=0, sticky="nsew")
        rb = line_button(log_card.head, "Отчёт для разработчика", self._make_report, "report", width=196, height=28)
        rb.pack(side="right")
        add_tip(rb, "Если сайт не открылся или фото скачались не так: кнопка сохранит на рабочий стол файл "
                    "с журналом и снимками последних страниц. Его нужно отправить разработчику")
        bclr = line_button(log_card.head, "Очистить", self.clear_log, "delete", width=104, height=28)
        bclr.pack(side="right", padx=8)
        add_tip(bclr, "Очистить журнал")
        
        self.stats_widget = StatsWidget(log_card, compact=self._compact)
        self.stats_widget.pack(fill="x", padx=14, pady=(0, 10))
        
        status_row = ctk.CTkFrame(log_card, fg_color="transparent")
        status_row.pack(fill="x", padx=18, pady=(0, 8))
        self.status_dot = ctk.CTkFrame(status_row, width=8, height=8, corner_radius=4, fg_color=P["success"])
        self.status_dot.pack(side="left", padx=(1, 10))
        self.status_label = ctk.CTkLabel(status_row, text="Готов к работе", font=F(13), height=20,
                                         text_color=P["text"], anchor="w")
        self.status_label.pack(side="left", fill="x", expand=True)
        
        self.progress = ctk.CTkProgressBar(log_card, height=4, corner_radius=2,
                                           progress_color=P["gold"], fg_color=INNER, border_width=0)
        self.progress.pack(fill="x", padx=18, pady=(0, 10))
        self.progress.configure(progress_color=INNER)
        self.progress.set(0)
        
        self.log_box = ctk.CTkTextbox(log_card, corner_radius=10, wrap="word",
                                      font=ctk.CTkFont(family="Consolas", size=12),
                                      fg_color=P["log_bg"], text_color=P["log_text"],
                                      border_width=1, border_color=P["border"],
                                      scrollbar_button_color=P["border"],
                                      scrollbar_button_hover_color=P["gold_dim"])
        self.log_box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        for tag, color in (("ts", P["text_faint"]), ("info", P["log_text"]), ("ok", P["success"]),
                           ("err", P["danger"]), ("warn", P["warn"]), ("save", P["accent_text"]), ("dim", P["text_dim"])):
            self.log_box.tag_config(tag, foreground=color)
        Keyboard.setup(self.log_box)
        
        # ── Главное действие ──
        ctrl = ctk.CTkFrame(main, fg_color="transparent")
        ctrl.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        
        self.start_btn = ctk.CTkButton(ctrl, text="Скачать фото", font=F(15, "bold"),
                                       image=icon("download", 16, P["on_gold"]), compound="left",
                                       height=48, width=230, corner_radius=12,
                                       fg_color=P["gold"], hover_color=P["gold_hover"],
                                       text_color=P["on_gold"], text_color_disabled="#6B5F45",
                                       command=self.start)
        self.start_btn.pack(side="left", padx=(0, 10))
        add_tip(self.start_btn, "Начать скачивание фото по всем ссылкам")
        
        self.stop_btn = ctk.CTkButton(ctrl, text="Стоп", height=48, width=112, corner_radius=12, font=F(13, "bold"),
                                      image=icon("stop", 12, P["danger"]), compound="left",
                                      fg_color="transparent", border_width=1, border_color=P["border"],
                                      hover_color=P["danger_hover"], text_color=P["danger"],
                                      text_color_disabled=P["text_faint"], command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(0, 10))
        add_tip(self.stop_btn, "Прервать — уже скачанные фото останутся")
        
        bfo = ghost_button(ctrl, "Папка с фото", self._open_folder, "folder", width=150, height=48,
                           corner_radius=12, accent=True)
        bfo.pack(side="right")
        add_tip(bfo, "Открыть папку с фото")
        self._on_urls_changed()
    
    def _on_urls_changed(self):
        """Подпись под заголовком и текст главной кнопки следуют за числом ссылок"""
        try:
            n = self.url_list.count()
            words = "ссылка" if n % 10 == 1 and n % 100 != 11 else \
                    "ссылки" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "ссылок"
            self.top_hint.configure(text="Вставьте ссылку на объявление и нажмите «Скачать фото»" if not n
                                    else f"В списке {n} {words} — можно скачивать")
            self.start_btn.configure(text="Скачать фото" if n < 2 else f"Скачать фото  ·  {n}")
        except Exception:
            pass
    
    def refresh_proxy_status(self):
        """Строка «Прокси» в боковой панели"""
        try:
            n = len(self.config.active_proxies())
            if not n:
                text, color = "выключен", DARK["text_faint"]
            else:
                word = "адрес" if n == 1 else "адреса" if n in (2, 3, 4) else "адресов"
                text = f"{n} {word}" + (" · по очереди" if self.config.proxy_rotate and n > 1 else "")
                color = DARK["success"]
            self.proxy_lbl.configure(text=text)
            self.proxy_dot.configure(fg_color=color)
        except Exception:
            pass
    
    def open_settings(self, tab: str = "general"):
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Настройки", "Настройки можно открыть, когда загрузка закончится.", parent=self)
            return None
        dlg = getattr(self, "_settings", None)
        try:
            if dlg is not None and dlg.winfo_exists():
                dlg.show(tab)
                dlg.lift()
                return dlg
        except Exception:
            pass
        self._settings = SettingsDialog(self, tab)
        return self._settings
    
    def open_guide(self):
        """Инструкция с картинками открывается в браузере"""
        path = find_resource("guide/index.html")
        if not path.exists():
            messagebox.showwarning("Инструкция", "Файл инструкции не найден. Переустановите программу.", parent=self)
            return
        import webbrowser
        webbrowser.open(path.resolve().as_uri())
    
    def set_progress(self, value: float):
        """Пустая полоса не должна показывать золотой огрызок слева"""
        self.progress.configure(progress_color=PALETTE["gold"] if value > 0.004 else PALETTE["card_inner"])
        self.progress.set(value)
    
    def set_status(self, text: str):
        try:
            kind = mark_kind(text)
            color = {"ok": "success", "err": "danger", "warn": "warn"}.get(kind, "gold")
            self.status_dot.configure(fg_color=PALETTE[color])
            self.status_label.configure(text=strip_marks(text).strip())
        except Exception:
            pass
    
    def log(self, msg: str):
        if set(msg.strip()) <= {"─", "=", "-"} and msg.strip():
            return  # строки-разделители больше не нужны
        ts = time.strftime("%H:%M:%S")
        self._log_history.append((ts, msg))
        del self._log_history[:-1500]
        self._write_log(ts, msg)
    
    def _write_log(self, ts: str, msg: str):
        self.log_box.insert("end", ts + "   ", "ts")
        self.log_box.insert("end", strip_marks(msg) + "\n", mark_kind(msg))
        self.log_box.see("end")
    
    def clear_log(self):
        self._log_history.clear()
        self.log_box.delete("1.0", "end")
    
    def set_theme(self, name: str):
        """Смена темы: окно пересобирается в новых цветах, ссылки и журнал сохраняются"""
        name = "light" if name == "light" else "dark"
        if name == current_theme():
            return
        if self.worker and self.worker.is_alive():
            messagebox.showinfo("Тема", "Тему можно сменить, когда загрузка закончится.", parent=self)
            return
        self.after(20, lambda: self._rebuild(name))
    
    def _rebuild(self, theme: str):
        urls = [e["entry"].get().strip() for e in self.url_list.entries]
        self._save()
        self.config.theme = theme
        self.config.save()
        apply_theme(theme)
        for child in self.winfo_children():
            child.destroy()
        self._settings = None
        self.setup_ui()
        for u in [u for u in urls if u]:
            first = self.url_list.entries[0]["entry"]
            if not first.get():
                first.insert(0, u)
                first.event_generate("<KeyRelease>")
            else:
                self.url_list.add_row(u)
        for ts, msg in self._log_history:
            self._write_log(ts, msg)
        if clip_model.is_loaded:
            self.ai_status.configure(text="● готов", text_color=DARK["success"])
        info = getattr(self, "_update_info", None)
        if info:
            self._mark_update(info)
        self.after(60, lambda: tint_title_bar(self))
    
    def _browse(self):
        cur = self.folder_var.get()
        f = filedialog.askdirectory(parent=self, title="Папка для объявлений",
                                    initialdir=cur if Path(cur).exists() else str(Path.home()))
        if not f:
            return
        f = str(Path(f))
        problem = check_folder_writable(f)
        if problem:
            messagebox.showwarning("Папка недоступна", problem, parent=self)
            return
        self._set_folder(f)
    
    def _set_folder(self, path: str):
        self.folder_var.set(path)
        self.config.folder_confirmed = True
        self._save()
        self.log(f"📁 Объявления сохраняются в: {path}")
    
    def _make_report(self):
        try:
            path = build_report(self.log_box.get("1.0", "end"), self.config)
        except Exception as e:
            messagebox.showwarning("Отчёт", f"Не получилось собрать отчёт: {e}", parent=self)
            return
        self.log(f"🧾 Отчёт сохранён: {path}")
        try:
            if sys.platform == "win32":
                subprocess.Popen(["explorer", "/select,", str(path)])
            else:
                open_folder(str(path.parent))
        except Exception:
            pass
        messagebox.showinfo("Отчёт", f"Файл отчёта лежит здесь:\n{path}\n\nОтправьте его разработчику.", parent=self)
    
    def _show_no_browser(self):
        self.set_status("⚠️ Не найден браузер — установите Google Chrome")
        self.log("⚠️ На компьютере нет ни Google Chrome, ни Microsoft Edge")
        NoBrowserDialog(self)
    
    def _ask_folder_first_run(self):
        FolderDialog(self, self.folder_var.get(), self._set_folder)
    
    def check_updates(self, manual: bool = True):
        """manual=True — нажали кнопку: сообщаем и когда обновлений нет, и когда нет связи"""
        if getattr(self, "_upd_busy", False):
            return
        self._upd_busy = True
        if manual:
            self.upd_btn.configure(text="Проверяю…")
        
        def work():
            try:
                self.queue.put(("update", fetch_update_info(), None, manual))
            except Exception as e:
                logger.warning(f"Проверка обновлений: {e}")
                self.queue.put(("update", None, str(e), manual))
        Thread(target=work, daemon=True).start()
    
    def _mark_update(self, info):
        """Кнопка внизу панели превращается в «Обновить до …»"""
        self.upd_btn.configure(text=f"Обновить до {info['version']}", text_color=DARK["gold"], width=150,
                               border_color=DARK["gold_dim"], image=icon("download", 12, DARK["gold"]))
    
    def _on_update_info(self, info, error, manual: bool):
        self._upd_busy = False
        self.upd_btn.configure(text="Обновления")
        if info:
            self._mark_update(info)
            self._update_info = info
            if manual or info["version"] != self.config.skipped_version:
                self.config.skipped_version = info["version"]  # сам больше не всплывает, кнопка остаётся
                self.config.save()
                UpdateDialog(self, info)
        elif manual:
            if error:
                messagebox.showwarning("Обновления", "Не удалось проверить обновления.\nПроверьте интернет и попробуйте ещё раз.", parent=self)
            else:
                messagebox.showinfo("Обновления", f"У вас последняя версия — {VERSION}.", parent=self)
    
    def _import(self):
        n = self.url_list.import_file()
        if n:
            self.log(f"📄 Импортировано: {n}")
    
    def _open_folder(self):
        f = Path(self.folder_var.get())
        f.mkdir(parents=True, exist_ok=True)
        open_folder(str(f))
    
    def _show_about(self):
        """Окно «О программе»"""
        P = PALETTE
        dlg = Dialog(self, "О программе", 520, 500)
        dlg._logo = load_logo(64)
        ctk.CTkLabel(dlg.card, text="" if dlg._logo else "PG", image=dlg._logo, font=F(22, "bold"),
                     text_color=P["gold"]).pack(pady=(26, 10))
        ctk.CTkLabel(dlg.card, text="Photo Grabber PRO", font=F(20, "bold"), text_color=P["text"]).pack()
        ctk.CTkLabel(dlg.card, text=f"Версия {VERSION}", font=F(12), text_color=P["accent_text"]).pack(pady=(2, 14))
        ctk.CTkLabel(dlg.card, justify="center", font=F(13), text_color=P["text_dim"],
                     text="Скачивает фотографии и данные автомобиля из объявлений.\n"
                          "ИИ оставляет только фото автомобиля и убирает повторы.").pack()
        ctk.CTkLabel(dlg.card, text="ПОДДЕРЖИВАЕМЫЕ САЙТЫ", font=F(10, "bold"),
                     text_color=P["text_faint"]).pack(pady=(20, 4))
        ctk.CTkLabel(dlg.card, text="AutoScout24  ·  Otomoto  ·  Mobile.de  ·  Autoplius  ·  Openlane",
                     font=F(12), text_color=P["text"]).pack()
        ctk.CTkLabel(dlg.card, text="НАСТРОЙКИ И ЖУРНАЛ", font=F(10, "bold"),
                     text_color=P["text_faint"]).pack(pady=(16, 4))
        ctk.CTkLabel(dlg.card, text=str(APP_DATA_DIR), font=F(11), text_color=P["text_dim"]).pack()

        def close():
            try:
                dlg.grab_release()
            except Exception:
                pass
            dlg.destroy()

        def updates():
            close()
            self.check_updates(manual=True)
        row = ctk.CTkFrame(dlg.card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=(6, 20), side="bottom")
        line_button(row, "Проверить обновления", updates, "refresh", width=190, height=42,
                    corner_radius=10).pack(side="left")
        ctk.CTkButton(row, text="Закрыть", height=42, corner_radius=10, font=F(13, "bold"),
                      fg_color=P["gold"], hover_color=P["gold_hover"], text_color=P["on_gold"],
                      command=close).pack(side="right", fill="x", expand=True, padx=(12, 0))
        dlg.protocol("WM_DELETE_WINDOW", close)
        return dlg

    def _on_threshold(self, v):
        self.threshold_lbl.configure(text=f"{v:.0%}")
        self.config.ai_threshold = v
        self.config.save()  # ФИКС: раньше значение слайдера терялось при перезапуске
    
    def _save(self):
        self.config.save_folder = self.folder_var.get()
        self.config.headless = self.headless_var.get()
        self.config.auto_open_folder = self.auto_open_var.get()
        self.config.use_ai_filter = self.use_ai_var.get()
        self.config.ai_filter_type = self.ai_type_var.get()
        self.config.save()
    
    def process_queue(self):
        try:
            while True:
                item = self.queue.get_nowait()
                if item[0] == "log":
                    self.log(item[1])
                elif item[0] == "status":
                    self.set_status(item[1])
                elif item[0] == "update":
                    self._on_update_info(item[1], item[2], item[3])
                elif item[0] == "progress":
                    self.set_progress(min(item[1] / max(item[2], 1), 1.0))
                elif item[0] == "stats":
                    self.stats = item[1]
                    self.stats_widget.update(self.stats)
                elif item[0] == "refocus":
                    # браузер за краем экрана забрал фокус ввода — возвращаем его программе
                    try:
                        self.lift()
                        self.focus_force()
                    except Exception:
                        pass
                elif item[0] == "url_status":
                    self.url_list.set_status(item[1], item[2], *item[3:4])
                elif item[0] == "finished":
                    self._on_finished()
                elif item[0] == "no_browser":
                    self._show_no_browser()
                elif item[0] == "ai_loaded":
                    if item[1]:
                        self.ai_status.configure(text="● готов", text_color=DARK["success"])
                        self.log("✅ ИИ-модель загружена")
                    else:
                        self.ai_status.configure(text="● ошибка", text_color=DARK["danger"])
                        self.log(f"❌ {clip_model.load_error}")
        except Empty:
            pass
        self.after(100, self.process_queue)
    
    def start(self):
        if self.worker and self.worker.is_alive():
            return
        indexed_urls = self.url_list.get_urls_indexed()
        if not indexed_urls:
            messagebox.showwarning("Внимание", "Добавьте URL")
            return
        
        problem = check_folder_writable(self.folder_var.get())
        if problem:
            messagebox.showwarning("Папка недоступна", problem + "\n\nНажмите «Изменить…» вверху окна.", parent=self)
            return
        
        # Ограничения демо-режима
        if self.license_mode == "demo":
            if len(indexed_urls) > 2:
                messagebox.showwarning(
                    "Демо-режим", 
                    f"В демо-режиме можно обработать только 2 URL.\n"
                    f"Вы указали: {len(indexed_urls)}\n\n"
                    f"Будут обработаны только первые 2 ссылки."
                )
                indexed_urls = indexed_urls[:2]
            
            # Отключаем AI в демо
            self.config.use_ai_filter = False
        
        if self.config.use_ai_filter and not clip_model.is_loaded:
            if not messagebox.askyesno("AI не загружен", "Продолжить без AI?"):
                return
        self._save()
        self.stop_event.clear()
        self.set_progress(0)
        self.stats = DownloadStats()
        self.start_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal")
        for row_idx, _ in indexed_urls:
            self.url_list.set_status(row_idx, "pending")
        self.set_status("🚀 Начинаю работу...")
        self.log(f"🚀 Запуск: {len(indexed_urls)} URL")
        self.worker = Thread(target=self._run, args=(indexed_urls,), daemon=True)
        self.worker.start()
    
    def _open_listing(self, driver, url: str, site: str, proxy: Optional[str]):
        """Открывает объявление. Если сайт принял скрытый браузер за робота — повторяет в обычном
        окне и при необходимости ждёт, пока человек пройдёт проверку. Возвращает рабочий драйвер."""
        put = self.queue.put
        make = create_driver_undetected if site == "openlane" else create_driver

        def load(drv):
            drv.set_page_load_timeout(60)
            drv.get(url)
            try:
                WebDriverWait(drv, 20).until(lambda d: d.execute_script("return document.readyState") == "complete")
            except Exception:
                pass
            time.sleep(self.config.pause)

        load(driver)
        if not page_blocked(driver):
            return driver

        if getattr(driver, "pg_headless", False):
            put(("log", "🛡️ Сайт не пустил скрытый браузер — открываю окно за краем экрана, вам оно не помешает"))
            try:
                driver.quit()
            except Exception:
                pass
            driver = make(False, proxy, True)
            self._session_headless = False  # остальные ссылки пойдут так же
            self._session_offscreen = True
            put(("refocus",))
            load(driver)
            if not page_blocked(driver):
                return driver

        if getattr(driver, "pg_offscreen", False):
            show_browser_window(driver)   # дальше нужен человек — показываем окно

        put(("status", "🧩 Сайт просит проверку «я не робот» — пройдите её в окне браузера, жду 90 секунд"))
        put(("log", "🧩 Пройдите проверку в открывшемся окне браузера"))
        deadline = time.time() + 90
        while time.time() < deadline and not self.stop_event.is_set():
            time.sleep(2)
            if not page_blocked(driver):
                time.sleep(self.config.pause)
                return driver
        self._blocked_driver = driver
        raise RuntimeError("Сайт закрыл доступ. Попробуйте позже или через прокси")

    def _run(self, indexed_urls: List[Tuple[int, str]]):
        self.last_folder = None
        self.total_saved_session = 0
        self._session_headless = self.config.headless
        self._session_offscreen = False
        proxies = self.config.active_proxies()
        rotate = self.config.proxy_rotate and len(proxies) > 1
        proxy = None
        driver = None
        driver_kind = None
        driver_proxy = None
        total = len(indexed_urls)
        site_names = SITE_NAMES

        def quit_driver():
            nonlocal driver, driver_kind
            if driver:
                try:
                    driver.quit()
                except Exception:
                    pass
            driver, driver_kind = None, None

        try:
            for n, (idx, url) in enumerate(indexed_urls):
                if self.stop_event.is_set():
                    break
                site = detect_site(url)
                self.queue.put(("url_status", idx, "running"))
                self.queue.put(("status", f"🌐 Объявление {n+1} из {total} — открываю страницу..."))
                self.queue.put(("log", f"🔗 [{n+1}/{total}] {site_names.get(site, 'Сайт')}: {url[:60]}"))
                self._blocked_driver = None
                try:
                    # Один браузер на все ссылки: не тратим время на запуск для каждого объявления
                    want = "uc" if site == "openlane" else "std"
                    spec = (proxies[n % len(proxies)] if rotate else proxies[0]) if proxies else None
                    proxy = ProxyBridge.address_for(spec) if spec else None
                    if driver is None or driver_kind != want or driver_proxy != proxy:
                        quit_driver()
                        make = create_driver_undetected if want == "uc" else create_driver
                        driver = make(self._session_headless, proxy, self._session_offscreen)
                        driver_kind = want
                        if getattr(driver, "pg_offscreen", False):
                            self.queue.put(("refocus",))
                        driver_proxy = proxy
                        if spec:
                            self.queue.put(("log", f"🌍 Прокси: {spec.host}:{spec.port}"))
                        self.queue.put(("log", f"🌐 Браузер: {BROWSER_NAMES.get(getattr(driver, 'pg_browser', ''), 'Chrome')}"))

                    try:
                        driver = self._open_listing(driver, url, site, proxy)
                    except TimeoutException:
                        self.queue.put(("log", "⏱ Страница не открылась за 60 секунд"))
                        self.queue.put(("url_status", idx, "error"))
                        quit_driver()
                        continue

                    self.queue.put(("status", f"📝 Объявление {n+1} из {total} — читаю данные об авто..."))
                    extractor = CarDataExtractor(driver, url)
                    car_info = extractor.extract()

                    if car_info.title:
                        folder = get_folder_name_from_title(car_info.title, self.config.save_folder)
                        self.queue.put(("log", f"🚗 {car_info.title}"))
                    else:
                        # заголовок берём из уже открытой страницы, без лишнего запроса к сайту
                        page_title = (driver.title or "").strip() or urlparse(url).netloc
                        folder = get_folder_name_from_title(page_title, self.config.save_folder)
                    folder = unique_folder(folder)
                    if car_info.price:
                        self.queue.put(("log", f"💰 {car_info.price}"))

                    try:
                        short_file, full_file = extractor.save_to_file(car_info, folder)
                        for f in (short_file, full_file):
                            if f:
                                self.queue.put(("log", f"📄 {Path(f).name}"))
                    except Exception as e:
                        self.queue.put(("log", f"⚠️ Данные об авто не сохранились: {str(e)[:40]}"))

                    self.queue.put(("status", f"🔍 Объявление {n+1} из {total} — ищу фотографии..."))
                    collector = Collector(driver, url, self.config, lambda t, m: self.queue.put((t, m)))
                    found = collector.collect()
                    diag = {"url": url, "title": car_info.title, "price": car_info.price,
                            "urls_found": len(found), "urls": found[:120], "fallbacks": len(collector.fallbacks)}
                    save_diagnostics(driver, site, diag)
                    if not found:
                        self.queue.put(("log", "⚠️ Фотографии на странице не найдены"))
                        self.queue.put(("url_status", idx, "error"))
                        continue
                    if self.stop_event.is_set():
                        break

                    try:
                        cookies = driver.get_cookies()
                    except Exception:
                        cookies = []
                    parsed = urlparse(url)
                    downloader = Downloader(self.config, lambda t, *a: self.queue.put((t, *a)),
                                            demo_mode=(self.license_mode == "demo"))
                    self.current_downloader = downloader  # чтобы «Стоп» останавливал и загрузку
                    self.queue.put(("status", f"📥 Объявление {n+1} из {total} — скачиваю фото..."))
                    saved = downloader.download(
                        found, folder,
                        referer=f"{parsed.scheme}://{parsed.netloc}/",
                        user_agent=getattr(driver, "pg_user_agent", ""),
                        cookies=cookies, fallbacks=collector.fallbacks)
                    self.current_downloader = None
                    self.queue.put(("stats", downloader.stats))

                    if saved:
                        snap = downloader.stats.snapshot()
                        dropped = snap["duplicates"] + snap["filtered_size"] + snap["filtered_ai"]
                        self.queue.put(("log", f"✅ Сохранено {saved} фото, отсеяно {dropped} → {Path(folder).name}"))
                        self.queue.put(("url_status", idx, "success", f"{saved} фото"))
                        self.last_folder = folder
                        self.total_saved_session += saved
                    else:
                        self.queue.put(("log", "⚠️ Подходящих фото нет"))
                        self.queue.put(("url_status", idx, "error"))

                except BrowserNotFound:
                    self.queue.put(("url_status", idx, "error"))
                    self.queue.put(("no_browser", None))
                    break
                except Exception as e:
                    self.queue.put(("log", f"❌ {str(e).splitlines()[0][:90] if str(e) else type(e).__name__}"))
                    self.queue.put(("url_status", idx, "error"))
                    logger.exception(f"Error processing {url}")
                    if self._blocked_driver is not None:
                        driver = self._blocked_driver
                    if driver is not None:
                        save_diagnostics(driver, site, {"url": url, "error": str(e)[:300]})
                    quit_driver()  # после сбоя следующую ссылку открываем в свежем браузере
        finally:
            self.current_downloader = None
            quit_driver()
            self.queue.put(("finished", None))

    def _on_finished(self):
        self.start_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        self.set_progress(1.0)
        total = getattr(self, "total_saved_session", 0)
        if total:
            self.set_status(f"✅ Готово! Скачано {total} фото — папка с ними открыта")
        else:
            self.set_status("⚠️ Не удалось скачать фото — метка справа от ссылки показывает, где ошибка")
        self.log("🏁 Готово!")
        snap = self.stats.snapshot()
        self.log(f"📊 🚗 {snap['exterior_count']} экстерьер, 🪑 {snap['interior_count']} салон")
        # Автооткрытие папки с результатом — менеджеру не нужно её искать
        if total and self.config.auto_open_folder:
            folder = getattr(self, "last_folder", None)
            if folder and Path(folder).exists():
                # если качали несколько объявлений — открываем общую папку дня
                target = Path(folder).parent if len([e for e in self.url_list.entries if e["entry"].get().strip()]) > 1 else Path(folder)
                open_folder(str(target))
        if self.config.sound_notification and sys.platform == "win32":
            try:
                import winsound
                winsound.MessageBeep()
            except:
                pass
    
    def stop(self):
        self.stop_event.set()
        # Останавливаем и текущую загрузку фото, а не только переход к следующему URL
        dl = getattr(self, "current_downloader", None)
        if dl:
            try:
                dl.stop()
            except Exception:
                pass
        self.set_status("🛑 Останавливаю... уже скачанные фото сохранены")
        self.log("🛑 Остановка...")
        self.stop_btn.configure(state="disabled")


# ═══════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════

def run_selftest() -> int:
    """Проверка сборки на конвейере: модель AI грузится, главное окно строится.
    Результат пишется в файл — у оконной программы нет консоли."""
    out = Path(os.environ.get("TEMP", ".")) / "photograbber_selftest.txt"
    shot = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--shot=")), "")
    try:
        ok, missing = clip_model.check_files()
        if not ok:
            raise RuntimeError(f"нет файлов модели: {missing}")
        if not clip_model.load():
            raise RuntimeError(f"модель не загрузилась: {clip_model.load_error}")
        is_car, cat, conf = clip_model.is_car_photo(Image.new("RGB", (640, 480), (120, 130, 140)), "any", 0.7)
        arg = lambda name: next((a.split("=", 1)[1] for a in sys.argv if a.startswith(name + "=")), "")
        if arg("--theme"):
            cfg = AppConfig.load()
            cfg.theme = arg("--theme")
            cfg.save()
        apply_theme(AppConfig.load().theme)
        from PIL import ImageGrab

        def grab(win, path):
            try:
                x, y = win.winfo_rootx(), win.winfo_rooty()
                ImageGrab.grab(bbox=(x, y, x + win.winfo_width(), y + win.winfo_height())).save(path)
            except Exception as e:
                logger.warning(f"selftest: снимок окна не сделан: {e}")

        if arg("--shot-splash"):
            root = ctk.CTk()
            root.withdraw()
            sp = SplashScreen(root, duration=60000)
            for _ in range(8):
                root.update()
                time.sleep(0.1)
            grab(sp, arg("--shot-splash"))
            root.destroy()
        if arg("--shot-auth"):
            aw = AuthWindow()
            for _ in range(10):
                aw.update()
                time.sleep(0.1)
            grab(aw, arg("--shot-auth"))
            aw.destroy()

        app = App(license_mode="licensed", selftest=True)
        for _ in range(12):
            app.update()
            time.sleep(0.1)
        if "--toggle-theme" in sys.argv:
            # смена темы на живом окне: проверяем, что пересборка проходит без ошибок
            app.log("Проверка смены темы")
            app.url_list.entries[0]["entry"].insert(0, "https://www.mobile.de/fahrzeuge/details.html?id=1")
            target = "dark" if current_theme() == "light" else "light"
            app.set_theme(target)
            for _ in range(15):
                app.update()
                time.sleep(0.1)
            if current_theme() != target or len(app._log_history) < 1 or not app.url_list.entries[0]["entry"].get():
                raise RuntimeError("смена темы не сработала")
            app.url_list.clear_all()
        if "--demo" in sys.argv:
            # заполненное состояние — так окно выглядит в работе
            app.url_list.entries[0]["entry"].insert(0, "https://www.autoscout24.de/angebote/bmw-318-d-m-sport-diesel-schwarz")
            app.url_list.entries[0]["entry"].event_generate("<KeyRelease>")
            app.url_list.add_row("https://www.otomoto.pl/osobowe/oferta/kia-stinger-2-0-t-gdi-gt-line")
            app.url_list.set_status(0, "success", "29 фото")
            app.url_list.set_status(1, "running")
            for key, val in (("found", "38"), ("saved", "29"), ("exterior", "10"), ("interior", "19"),
                             ("filtered", "3"), ("time", "0:27")):
                app.stats_widget.labels[key].configure(text=val)
            app.set_progress(0.62)
            app.set_status("📥 Объявление 2 из 2 — скачиваю фото...")
            app.start_btn.configure(state="disabled")
            app.stop_btn.configure(state="normal")
            for line in ("🔗 [1/2] AutoScout24: https://www.autoscout24.de/angebote/bmw-318-d-m-sport",
                         "🚗 BMW 318 d M Sport, 1.Hand, Navi, LED", "💰 € 20990",
                         "  ✅ Данные страницы: 29 фото", "📦 Загрузка: 29 фото, 8 потоков",
                         "💾 photo_001_exterior_1600x1200.jpg", "💾 photo_002_exterior_1600x1200.jpg",
                         "♻️ фото 7: повтор, пропущено", "🚫 фото 21: не автомобиль (уверенность ИИ 2%)",
                         "✅ Сохранено 29 фото, отсеяно 3 → BMW_318_d_M_Sport",
                         "⚠️ Сайт не пустил скрытый браузер — открываю обычное окно",
                         "❌ Страница не открылась за 60 секунд"):
                app.log(line)
            for _ in range(6):
                app.update()
                time.sleep(0.1)
        if arg("--shot-folder"):
            dlg = FolderDialog(app, str(Path.home() / "Pictures" / "PhotoGrabber"), lambda path: None)
            for _ in range(8):
                app.update()
                time.sleep(0.1)
            grab(dlg, arg("--shot-folder"))
            dlg.destroy()
            app.update()
        if arg("--shot-update"):
            dlg = UpdateDialog(app, {"version": "4.3.0", "url": "", "date": "",
                                     "notes": "Что нового в 4.3.0\n\n- Пример: здесь программа показывает, что изменилось в новой версии."})
            for _ in range(8):
                app.update()
                time.sleep(0.1)
            grab(dlg, arg("--shot-update"))
            dlg.destroy()
            app.update()
        if arg("--shot-settings"):
            # окно настроек: открываем каждую страницу, вписываем прокси, проверяем разбор и сохранение
            saved_cfg = (app.config.proxy, app.config.proxy_enabled, app.config.proxy_rotate)
            dlg = app.open_settings("general")
            for _ in range(6):
                app.update()
                time.sleep(0.1)
            grab(dlg, arg("--shot-settings").replace(".png", "_general.png"))
            dlg.show("download")
            for _ in range(5):
                app.update()
                time.sleep(0.1)
            grab(dlg, arg("--shot-settings").replace(".png", "_download.png"))
            dlg.show("proxy")
            dlg.proxy_box.delete("1.0", "end")
            dlg.proxy_box.insert("1.0", "185.12.44.10:8080\n45.130.22.7:3128:manager:pass123\nsocks5://91.200.14.3:1080")
            dlg.proxy_on_var.set(True)
            dlg.rotate_var.set(dlg.ROTATE[1])
            dlg.apply()
            if len(app.config.active_proxies()) != 3 or not app.config.proxy_rotate:
                raise RuntimeError("настройки прокси не сохранились")
            dlg._say([("✓  185.12.44.10:8080   работает · IP 185.12.44.10 · 0.8 с", "ok"),
                      ("✓  45.130.22.7:3128   работает · IP 45.130.22.7 · 1.1 с", "ok"),
                      ("✗  91.200.14.3:1080   не отвечает за 12 с", "err")])
            for _ in range(6):
                app.update()
                time.sleep(0.1)
            grab(dlg, arg("--shot-settings"))
            if "--keep-proxy" not in sys.argv:
                app.config.proxy, app.config.proxy_enabled, app.config.proxy_rotate = saved_cfg
                app.config.save()
                app.refresh_proxy_status()
            dlg.destroy()
            app._settings = None
            for _ in range(4):
                app.update()
                time.sleep(0.1)
        if arg("--shot-about"):
            about = app._show_about()
            for _ in range(8):
                app.update()
                time.sleep(0.1)
            grab(about, arg("--shot-about"))
            about.destroy()
            app.update()
        if shot:
            try:
                from PIL import ImageGrab
                x, y = app.winfo_rootx(), app.winfo_rooty()
                ImageGrab.grab(bbox=(x, y, x + app.winfo_width(), y + app.winfo_height())).save(shot)
            except Exception as e:
                logger.warning(f"selftest: снимок окна не сделан: {e}")
        app.destroy()
        guide = int(find_resource("guide/index.html").exists())
        if is_frozen() and not guide:
            raise RuntimeError("в сборке нет инструкции guide/index.html")
        out.write_text(f"OK {VERSION} {EDITION} ai=1 installed={int(INSTALLED)} guide={guide}", encoding="utf-8")
        return 0
    except Exception as e:
        out.write_text(f"FAIL {VERSION} {EDITION}: {e}\n{traceback.format_exc()}", encoding="utf-8")
        return 1


def main():
    global LICENSE_MODE
    
    if "--selftest" in sys.argv:
        sys.exit(run_selftest())
    
    # Проверка на повторный запуск (Windows). После тихого обновления установщик запускает
    # программу сам, а старая копия могла ещё не закрыться — ждём до 5 секунд.
    if sys.platform == "win32":
        already = False
        try:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            for _ in range(20):
                handle = k32.CreateMutexW(None, False, "PhotoGrabberPRO_Mutex")
                already = ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS
                if not already:
                    break
                k32.CloseHandle(handle)
                time.sleep(0.25)
        except Exception:
            already = False
        if already:
            messagebox.showwarning("Photo Grabber PRO", "Программа уже запущена.")
            sys.exit(0)
    
    # Тема из настроек
    apply_theme(AppConfig.load().theme)
    
    # Заставка с фоном fon.webp — только если файл фона есть
    try:
        if load_background_image((8, 8)) is None:
            raise FileNotFoundError("фон не найден — без заставки")
        _root = ctk.CTk()
        _root.withdraw()
        _sp = SplashScreen(_root, duration=2000)
        _root.after(2100, _root.quit)
        _root.mainloop()
        try:
            _root.destroy()
        except Exception:
            pass
    except Exception as e:
        logger.info(f"Заставка не показана: {e}")
    
    if AUTH_ENABLED:
        logger.info("Запуск окна авторизации...")
        auth_window = AuthWindow()
        auth_window.mainloop()
        
        LICENSE_MODE = auth_window.get_result()
        logger.info(f"Результат авторизации: {LICENSE_MODE}")
        
        if LICENSE_MODE == "none":
            logger.info("Пользователь закрыл окно авторизации")
            sys.exit(0)
    else:
        # Версия без авторизации: сразу полный режим (для своих менеджеров)
        LICENSE_MODE = "licensed"
        logger.info("Авторизация отключена — запуск в полном режиме")
    
    # Запускаем основное приложение
    logger.info(f"Запуск приложения в режиме: {LICENSE_MODE}")
    app = App(license_mode=LICENSE_MODE)
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        logger.error(f"Fatal: {e}")
        traceback.print_exc()
        messagebox.showerror("Ошибка", str(e))