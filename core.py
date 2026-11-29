from __future__ import annotations
import os, time, threading, shutil, ctypes, datetime
from dataclasses import dataclass
from pathlib import Path

VERSION = 1
LARGE = 100 * 1024 * 1024
REPARSE = 0x400
@dataclass(frozen=True)
class Finding:
    path: str
    category: str
    size: int
    mtime: float
    reason: str
    consequence: str
    identity: tuple

class Scanner:
    def __init__(self):
        self.cancel = threading.Event()
        self.findings = []
        self.errors = []
        self.scanned = 0
        self.started = time.time()
        self.ended = None
        self.seen = set()
    def scan(self, roots, progress=lambda path: None):
        for root, category in roots:
            if self.cancel.is_set(): break
            if not os.path.isdir(root): continue
            for directory, dirs, files in os.walk(root, topdown=True, followlinks=False, onerror=self._error):
                if self.cancel.is_set(): break
                progress(directory)
                safe = []
                for name in dirs:
                    p = os.path.join(directory, name)
                    try:
                        st = os.lstat(p)
                        if not (getattr(st, 'st_file_attributes', 0) & REPARSE) and not os.path.islink(p): safe.append(name)
                    except OSError as e: self._error(e)
                dirs[:] = safe
                for name in files:
                    if self.cancel.is_set(): break
                    p = os.path.join(directory, name)
                    try:
                        st = os.lstat(p)
                        if not os.path.isfile(p) or os.path.islink(p) or getattr(st, 'st_file_attributes', 0) & REPARSE: continue
                        self.scanned += 1
                        key = (st.st_dev, st.st_ino)
                        if key in self.seen: continue
                        self.seen.add(key)
                        result = classify(p, st, category)
                        if result: self.findings.append(result)
                    except OSError as e: self._error(e)
        self.ended = time.time()
        return self.findings
    def _error(self, e):
        self.errors.append((getattr(e, 'filename', None) or '', str(e)))

def classify(path, st, area):
    lower = path.lower()
    if area == 'temp':
        category, reason, consequence = 'Временные файлы', 'Файл находится во временной папке текущего пользователя.', 'Может использоваться установщиком или другим приложением; очистку следует отложить при сомнениях.'
    elif area == 'cache':
        category, reason, consequence = 'Кэш приложений', 'Файл находится в известной папке кэша браузера.', 'Кэш может быть загружен повторно.'
    elif area == 'downloads' and lower.endswith(('.exe','.msi','.msix','.zip','.7z','.iso')):
        category, reason, consequence = 'Загрузки и установщики', 'Архив или установщик в папке загрузок.', 'Файл может понадобиться снова. Проверьте содержимое.'
    elif st.st_size >= LARGE:
        category, reason, consequence = 'Крупные пользовательские файлы', 'Размер файла не меньше 100 МиБ.', 'Это могут быть документы, сохранения игр или моды.'
    else: return None
    return Finding(path, category, st.st_size, st.st_mtime, reason, consequence, (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns))

def roots_for_drive(drive):
    home = Path.home(); local = os.environ.get('LOCALAPPDATA',''); temp = os.environ.get('TEMP','')
    choices = [(temp, 'temp'), (os.path.join(local,'Google','Chrome','User Data','Default','Cache','Cache_Data'),'cache'), (os.path.join(local,'Microsoft','Edge','User Data','Default','Cache','Cache_Data'),'cache'), (str(home/'Downloads'),'downloads'), (str(home/'Documents'),'user'), (str(home/'Desktop'),'user'), (str(home/'Videos'),'user'), (str(home/'Pictures'),'user'), (str(home/'Music'),'user')]
    return [(p,c) for p,c in choices if p and os.path.splitdrive(os.path.abspath(p))[0].lower() == drive.rstrip('\\').lower()]

def explain(question, scanner, free_change=None):
    if not scanner or scanner.ended is None: return 'Сначала запустите анализ. Ответы будут основаны на его результатах.'
    findings = scanner.findings
    if question == 'Почему диск заполнен?':
        return f'Найдено {len(findings)} файлов в доступных пользовательских папках. Анализ не охватывает весь диск, поэтому эти файлы не объясняют всё занятое место. Не удалось проверить областей: {len(scanner.errors)}.'
    if question == 'Что можно удалить?': return 'Проверьте временные файлы, кэш и установщики по отдельности. Кэш может скачаться заново; временные файлы могут использоваться установщиком. В этой версии удаление отключено.'
    if question == 'Почему файл пропущен?': return 'Файл мог быть недоступен, исчезнуть, оказаться ссылкой или не соответствовать правилам. Список ошибок доступен на вкладке результатов.'
    return 'Фактическое свободное место зависит от других процессов. Перемещение в корзину обычно не освобождает его сразу. В этой версии очистка не выполнялась.'

def fmt(size):
    n=float(size)
    for unit in ('Б','КиБ','МиБ','ГиБ','ТиБ'):
        if n < 1024 or unit == 'ТиБ': return f'{n:.1f} {unit}' if unit != 'Б' else f'{int(n)} Б'
        n /= 1024
