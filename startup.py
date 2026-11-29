"""Read-only inventory of common Windows startup locations."""
from dataclasses import dataclass
import os
import winreg

RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'

@dataclass(frozen=True)
class StartupEntry:
    name: str
    command: str
    source: str
    location: str

@dataclass
class StartupInventory:
    entries: list
    errors: list


def read_startup():
    entries, errors = [], []
    views = [(winreg.HKEY_CURRENT_USER, 'Текущий пользователь', 0),
             (winreg.HKEY_LOCAL_MACHINE, 'Все пользователи · 64 бит', winreg.KEY_WOW64_64KEY),
             (winreg.HKEY_LOCAL_MACHINE, 'Все пользователи · 32 бит', winreg.KEY_WOW64_32KEY)]
    for hive, source, view in views:
        location = ('HKCU' if hive == winreg.HKEY_CURRENT_USER else 'HKLM') + (' (32 бит)' if view == winreg.KEY_WOW64_32KEY else '') + '\\' + RUN_KEY
        try:
            with winreg.OpenKey(hive, RUN_KEY, 0, winreg.KEY_READ | view) as key:
                index = 0
                while True:
                    try:
                        name, value, kind = winreg.EnumValue(key, index)
                    except OSError as exc:
                        if getattr(exc, 'winerror', None) == 259:
                            break
                        errors.append(f'{location}: {exc}'); break
                    index += 1
                    if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ):
                        entries.append(StartupEntry(name or '(без имени)', str(value), source, location))
        except FileNotFoundError:
            pass
        except OSError as exc:
            errors.append(f'{location}: {exc}')
    for base, source in [(os.environ.get('APPDATA'), 'Папка пользователя'), (os.environ.get('PROGRAMDATA'), 'Общая папка')]:
        if not base:
            errors.append(f'{source}: расположение недоступно'); continue
        directory = os.path.join(base, 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Startup')
        try:
            with os.scandir(directory) as files:
                for item in files:
                    if item.name.lower() != 'desktop.ini':
                        entries.append(StartupEntry(item.name, item.path, source, directory))
        except FileNotFoundError:
            pass
        except OSError as exc:
            errors.append(f'{directory}: {exc}')
    return StartupInventory(sorted(entries, key=lambda e: (e.name.casefold(), e.source)), errors)
