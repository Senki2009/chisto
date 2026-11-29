import os
import threading
import queue
import shutil
import datetime
import subprocess
import ctypes
import tkinter as tk
from tkinter import ttk, messagebox
from core import Scanner, roots_for_drive, explain, fmt
from startup import read_startup

BG = '#101f2d'
PANEL = '#192d3e'
INK = '#eff6fa'
MUTED = '#adc2d0'
BORDER = '#315064'
ACCENT = '#27cdb1'
ACCENT_HOVER = '#1eae97'
SOFT = '#284658'
SIDEBAR = '#0b1925'
FONT = 'Segoe UI'

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('Чисто — анализ места')
        self.geometry('1140x740')
        self.minsize(880, 700)
        self.configure(bg=BG)
        self.option_add('*TCombobox*Listbox.background', PANEL)
        self.option_add('*TCombobox*Listbox.foreground', INK)
        self.option_add('*TCombobox*Listbox.selectBackground', SOFT)
        self.scanner = None
        self.events = queue.Queue()
        self.rows = {}
        self.startup_rows = {}
        self.scanned_drive = None
        self.nav_buttons = {}
        self.pages = {}
        self.setup_styles()
        self.build_shell()
        self.build_overview()
        self.build_results()
        self.build_startup()
        self.build_help()
        self.build_info()
        self.show_page('overview')
        self.refresh_disk()
        self.after(100, self.poll)

    def setup_styles(self):
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('.', font=(FONT, 10), background=BG, foreground=INK)
        style.configure('TCombobox', padding=7, fieldbackground=PANEL, background=PANEL, bordercolor=BORDER, arrowsize=14)
        style.map('TCombobox', fieldbackground=[('readonly', PANEL)], selectbackground=[('readonly', PANEL)], selectforeground=[('readonly', INK)])
        style.configure('Treeview', font=(FONT, 10), rowheight=36, background=PANEL, fieldbackground=PANEL, foreground=INK, borderwidth=0)
        style.configure('Treeview.Heading', font=(FONT, 9, 'bold'), background='#20384a', foreground=MUTED, relief='flat', padding=(10, 9))
        style.map('Treeview', background=[('selected', '#285068')], foreground=[('selected', INK)])
        style.map('Treeview.Heading', background=[('active', '#2b4a5d')])
        style.configure('Disk.Horizontal.TProgressbar', troughcolor='#304b5e', background=ACCENT, bordercolor='#304b5e', lightcolor=ACCENT, darkcolor=ACCENT, thickness=12)
        style.configure('Vertical.TScrollbar', background='#456276', troughcolor=PANEL, bordercolor=PANEL, arrowcolor=MUTED)

    def label(self, parent, text='', size=10, color=INK, bold=False, bg=None, **kwargs):
        kwargs.setdefault('justify', 'left')
        return tk.Label(parent, text=text, font=(FONT, size, 'bold' if bold else 'normal'), fg=color, bg=bg or parent.cget('bg'), anchor='w', **kwargs)

    def button(self, parent, text, command, primary=False, **kwargs):
        bg = ACCENT if primary else PANEL
        fg = '#082b29' if primary else INK
        return tk.Button(parent, text=text, command=command, font=(FONT, 10, 'bold'), bg=bg, fg=fg,
                         activebackground=ACCENT_HOVER if primary else SOFT, activeforeground='#082b29' if primary else INK,
                         disabledforeground='#738d9b', relief='flat', borderwidth=0, highlightthickness=1,
                         highlightbackground=ACCENT if primary else BORDER, highlightcolor=ACCENT,
                         cursor='hand2', padx=17, pady=10, **kwargs)

    def build_shell(self):
        sidebar = tk.Frame(self, bg=SIDEBAR, width=218)
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        brand = tk.Frame(sidebar, bg=SIDEBAR)
        brand.pack(fill='x', padx=24, pady=(32, 35))
        self.label(brand, 'Чисто', 23, bold=True).pack(anchor='w')
        self.label(brand, 'Место под контролем', 9, color=MUTED).pack(anchor='w', pady=(2, 0))
        for key, title in [('overview', 'Обзор'), ('results', 'Результаты'), ('startup', 'Автозагрузка'), ('help', 'Помощник'), ('info', 'История и настройки')]:
            b = tk.Button(sidebar, text=title, command=lambda k=key: self.show_page(k), anchor='w',
                          font=(FONT, 10, 'bold'), relief='flat', bd=0, padx=16, pady=12,
                          bg=SIDEBAR, fg=MUTED, activebackground=SOFT, activeforeground=INK,
                          highlightthickness=1, highlightbackground=SIDEBAR, highlightcolor=ACCENT, cursor='hand2')
            b.pack(fill='x', padx=12, pady=2)
            self.nav_buttons[key] = b
        bottom = tk.Frame(sidebar, bg=SIDEBAR)
        bottom.pack(side='bottom', fill='x', padx=24, pady=25)
        self.label(bottom, 'Локальный анализ', 10, bold=True).pack(anchor='w')
        self.label(bottom, 'Данные остаются на этом ПК', 9, color=MUTED, wraplength=170).pack(anchor='w', pady=(4, 0))
        self.main = tk.Frame(self, bg=BG)
        self.main.pack(side='left', fill='both', expand=True)
        for key in ('overview', 'results', 'startup', 'help', 'info'):
            self.pages[key] = tk.Frame(self.main, bg=BG)

    def show_page(self, key):
        for page in self.pages.values():
            page.pack_forget()
        self.pages[key].pack(fill='both', expand=True, padx=38, pady=32)
        for name, button in self.nav_buttons.items():
            button.configure(bg=PANEL if name == key else SIDEBAR, fg=INK if name == key else MUTED,
                             highlightbackground=PANEL if name == key else SIDEBAR)

    def page_heading(self, parent, title, subtitle):
        self.label(parent, title, 24, bold=True).pack(anchor='w')
        self.label(parent, subtitle, 10, color=MUTED, wraplength=700).pack(anchor='w', pady=(5, 24))

    def surface(self, parent, padding=22):
        outer = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        inner = tk.Frame(outer, bg=PANEL, padx=padding, pady=padding)
        inner.pack(fill='both', expand=True)
        return outer, inner

    def build_overview(self):
        page = self.pages['overview']
        heading = tk.Frame(page, bg=BG); heading.pack(fill='x', pady=(0, 16))
        left = tk.Frame(heading, bg=BG); left.pack(side='left', fill='x', expand=True)
        self.label(left, 'Обзор компьютера', 23, bold=True).pack(anchor='w')
        self.label(left, 'Место на диске и результаты последнего анализа', 10, color=MUTED).pack(anchor='w', pady=(3, 0))
        self.start = self.button(heading, 'Начать анализ', self.start_scan, primary=True); self.start.pack(side='right')

        metrics = tk.Frame(page, bg=BG); metrics.pack(fill='x', pady=(0, 12))
        metrics.grid_columnconfigure((0, 1, 2), weight=1, uniform='metrics')
        disk_outer, disk = self.surface(metrics, 14); disk_outer.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        self.label(disk, 'Свободно на диске', 10, color=MUTED).pack(anchor='w')
        self.metric_free = self.label(disk, '—', 19, bold=True); self.metric_free.pack(anchor='w', pady=(4, 0))
        self.metric_disk = self.label(disk, 'Выберите диск', 9, color=MUTED); self.metric_disk.pack(anchor='w')
        memory_outer, memory = self.surface(metrics, 14); memory_outer.grid(row=0, column=1, sticky='nsew', padx=6)
        self.label(memory, 'Оперативная память', 10, color=MUTED).pack(anchor='w')
        self.memory_value = self.label(memory, '—', 19, bold=True); self.memory_value.pack(anchor='w', pady=(4, 0))
        self.memory_note = self.label(memory, 'Данные недоступны', 9, color=MUTED); self.memory_note.pack(anchor='w')
        auto_outer, auto = self.surface(metrics, 14); auto_outer.grid(row=0, column=2, sticky='nsew', padx=(6, 0))
        self.label(auto, 'Автозагрузка', 10, color=MUTED).pack(anchor='w')
        self.startup_metric = self.label(auto, 'Просмотр', 19, bold=True); self.startup_metric.pack(anchor='w', pady=(4, 0))
        self.label(auto, 'Записи Windows', 9, color=MUTED).pack(anchor='w')

        outer, card = self.surface(page, 18); outer.pack(fill='x', pady=(0, 12))
        top = tk.Frame(card, bg=PANEL); top.pack(fill='x')
        self.label(top, 'Хранилище', 14, bold=True).pack(side='left')
        self.drive = ttk.Combobox(top, state='readonly', width=9)
        drives = [f'{chr(x)}:\\' for x in range(65, 91) if os.path.exists(f'{chr(x)}:\\')]
        self.drive['values'] = drives
        self.drive.set(os.path.splitdrive(os.path.expanduser('~'))[0] + '\\' if drives else '')
        self.drive.pack(side='right'); self.drive.bind('<<ComboboxSelected>>', lambda e: self.refresh_disk())
        self.space = self.label(card, '', 17, bold=True); self.space.pack(anchor='w', pady=(14, 0))
        self.diskbar = ttk.Progressbar(card, style='Disk.Horizontal.TProgressbar', maximum=100)
        self.diskbar.pack(fill='x', pady=(10, 8))
        footer = tk.Frame(card, bg=PANEL); footer.pack(fill='x')
        self.used = self.label(footer, '', 10, color=MUTED); self.used.pack(side='left')
        self.capacity = self.label(footer, '', 10, color=MUTED); self.capacity.pack(side='right')

        summary = tk.Frame(page, bg=BG); summary.pack(fill='both', expand=True)
        summary.grid_columnconfigure((0, 1), weight=1, uniform='summary'); summary.grid_rowconfigure(0, weight=1)
        left_outer, left = self.surface(summary, 18); left_outer.grid(row=0, column=0, sticky='nsew', padx=(0, 6))
        self.label(left, 'Последний анализ', 13, bold=True).pack(anchor='w')
        self.summary_text = self.label(left, 'Анализ ещё не запускался', 10, color=MUTED, wraplength=320, justify='left')
        self.summary_text.pack(anchor='w', pady=(10, 0))
        right_outer, right = self.surface(summary, 18); right_outer.grid(row=0, column=1, sticky='nsew', padx=(6, 0))
        self.label(right, 'Автозагрузка', 13, bold=True).pack(anchor='w')
        self.label(right, 'Записи Windows доступны для просмотра.\nНастройки не изменяются.', 10, color=MUTED, wraplength=320).pack(anchor='w', pady=(8, 12))
        self.button(right, 'Открыть список', lambda: self.show_page('startup')).pack(anchor='w')
        actions = tk.Frame(page, bg=BG); actions.pack(fill='x', pady=(10, 0))
        self.status = self.label(actions, 'Выберите диск и запустите анализ.', 9, color=MUTED, wraplength=580)
        self.status.pack(side='left', fill='x', expand=True)
        self.stop = self.button(actions, 'Отменить', self.cancel_scan, state='disabled'); self.stop.pack(side='right')
        self.refresh_memory()

    def refresh_memory(self):
        class MemoryStatus(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong),
                        ('total_physical', ctypes.c_ulonglong), ('available_physical', ctypes.c_ulonglong),
                        ('total_page', ctypes.c_ulonglong), ('available_page', ctypes.c_ulonglong),
                        ('total_virtual', ctypes.c_ulonglong), ('available_virtual', ctypes.c_ulonglong),
                        ('available_extended', ctypes.c_ulonglong)]
        try:
            status = MemoryStatus(); status.length = ctypes.sizeof(status)
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                raise OSError('GlobalMemoryStatusEx failed')
            self.memory_value.config(text=f'{status.load}% занято')
            self.memory_note.config(text=f'{fmt(status.total_physical - status.available_physical)} из {fmt(status.total_physical)}')
        except (OSError, AttributeError):
            self.memory_value.config(text='—'); self.memory_note.config(text='Данные недоступны')

    def refresh_disk(self):
        try:
            d = shutil.disk_usage(self.drive.get())
            self.space.config(text=f'{fmt(d.free)} свободно')
            self.metric_free.config(text=fmt(d.free)); self.metric_disk.config(text=f'Диск {self.drive.get()}')
            self.refresh_memory()
            self.capacity.config(text=f'Всего {fmt(d.total)}')
            self.used.config(text=f'Занято {fmt(d.used)}  ·  {d.used / d.total:.0%} от общего объёма')
            self.diskbar['value'] = 100 * d.used / d.total
        except OSError as e:
            self.metric_free.config(text='—'); self.metric_disk.config(text='Диск недоступен')
            self.space.config(text='Диск недоступен'); self.capacity.config(text=''); self.used.config(text=str(e)); self.diskbar['value'] = 0

    def start_scan(self):
        if self.scanner and self.scanner.ended is None: return
        roots = roots_for_drive(self.drive.get())
        if not roots:
            messagebox.showinfo('Нет папок', 'На выбранном диске нет известных папок текущего пользователя для анализа.')
            return
        self.scanner = Scanner(); self.scanned_drive = self.drive.get(); self.rows = {}; self.tree.delete(*self.tree.get_children())
        self.details.config(text='Идёт анализ. Результаты появятся после его завершения.')
        self.start.config(state='disabled'); self.stop.config(state='normal'); self.drive.config(state='disabled')
        self.status.config(text='Подготавливаем анализ…')
        def work():
            try:
                self.scanner.scan(roots, lambda p: self.events.put(('progress', p)))
                self.events.put(('done', None))
            except Exception as e:
                self.events.put(('failed', str(e)))
        threading.Thread(target=work, daemon=True).start()

    def cancel_scan(self):
        if self.scanner:
            self.scanner.cancel.set(); self.status.config(text='Останавливаем анализ…')

    def poll(self):
        last = None
        while True:
            try: typ, value = self.events.get_nowait()
            except queue.Empty: break
            if typ == 'progress': last = value
            elif typ == 'done': self.finish_scan()
            elif typ == 'startup_done': self.finish_startup(value)
            elif typ == 'startup_failed':
                self.startup_refresh.config(state='normal'); self.startup_status.config(text='Не удалось прочитать автозагрузку: ' + value)
            elif typ == 'failed':
                self.start.config(state='normal'); self.stop.config(state='disabled'); self.drive.config(state='readonly')
                self.status.config(text='Ошибка анализа: ' + value)
        if last and self.scanner and self.scanner.ended is None:
            self.status.config(text='Проверяется: ' + last)
        self.after(100, self.poll)

    def finish_scan(self):
        self.start.config(state='normal'); self.stop.config(state='disabled'); self.drive.config(state='readonly')
        s = self.scanner
        when = datetime.datetime.fromtimestamp(s.ended).strftime('%d.%m.%Y %H:%M')
        state = 'Анализ отменён' if s.cancel.is_set() else 'Анализ завершён'
        self.status.config(text=f'{state} · {when} · проверено файлов: {s.scanned} · недоступных областей: {len(s.errors)}')
        self.result_meta.config(text=f'{state}  ·  {when}  ·  недоступных областей: {len(s.errors)}')
        totals = {}
        for finding in s.findings:
            totals[finding.category] = totals.get(finding.category, 0) + finding.size
        top = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:2]
        lines = [f'{state} · {self.scanned_drive} · {when}', f'Файлов в результатах: {len(s.findings)}']
        lines += [f'{name}: {fmt(size)}' for name, size in top]
        if top: lines[1] += ' · логический размер'
        if s.errors: lines.append(f'Недоступных областей: {len(s.errors)}')
        self.summary_text.config(text='\n'.join(lines))
        self.populate(); self.show_page('results')

    def build_results(self):
        page = self.pages['results']
        self.page_heading(page, 'Результаты', 'Просматривайте найденные файлы и решайте, что заслуживает внимания.')
        top = tk.Frame(page, bg=BG); top.pack(fill='x', pady=(0, 12))
        self.result_meta = self.label(top, 'Запустите анализ, чтобы увидеть результаты.', 10, color=MUTED)
        self.result_meta.pack(side='left', fill='x', expand=True)
        self.filter = ttk.Combobox(top, state='readonly', width=28, values=['Все категории', 'Временные файлы', 'Кэш приложений', 'Загрузки и установщики', 'Крупные пользовательские файлы'])
        self.filter.set('Все категории'); self.filter.pack(side='right'); self.filter.bind('<<ComboboxSelected>>', lambda e: self.populate())
        frame = tk.Frame(page, bg=PANEL, highlightbackground=BORDER, highlightthickness=1); frame.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(frame, columns=('size', 'category', 'path'), show='headings', selectmode='browse')
        for col, title, width in [('size', 'Размер', 105), ('category', 'Категория', 205), ('path', 'Расположение', 400)]:
            self.tree.heading(col, text=title, command=lambda c=col: self.sort(c)); self.tree.column(col, width=width, minwidth=80, stretch=(col == 'path'))
        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set); self.tree.pack(side='left', fill='both', expand=True); scroll.pack(side='right', fill='y')
        self.tree.bind('<<TreeviewSelect>>', self.select)
        self.details = self.label(page, 'После анализа выберите файл, чтобы увидеть подробности.', 10, color=MUTED, wraplength=750, justify='left')
        self.details.pack(anchor='w', pady=(14, 10))
        self.label(page, 'Показан логический размер. Занятое место может отличаться.', 9, color=MUTED).pack(anchor='w', pady=(0, 12))
        actions = tk.Frame(page, bg=BG); actions.pack(fill='x')
        self.button(actions, 'Открыть расположение', self.open_file).pack(side='left', padx=(0, 8))
        self.button(actions, 'Недоступные области', self.show_errors).pack(side='left', padx=(0, 8))
        self.button(actions, 'Об очистке', lambda: messagebox.showinfo('Очистка недоступна', 'В этой версии удаление отключено: безопасное выполнение плана ещё не реализовано. Файлы не изменялись.')).pack(side='left')

    def populate(self):
        self.tree.delete(*self.tree.get_children()); self.rows = {}
        if not self.scanner: return
        for f in sorted(self.scanner.findings, key=lambda f: f.size, reverse=True):
            if self.filter.get() != 'Все категории' and f.category != self.filter.get(): continue
            item = self.tree.insert('', 'end', values=(fmt(f.size), f.category, f.path)); self.rows[item] = f
        self.details.config(text=f'Показано файлов: {len(self.rows)}. Выберите строку для подробностей. Анализ может быть неполным.')

    def sort(self, col):
        ids = list(self.tree.get_children()); ids.sort(key=lambda i: self.rows[i].size if col == 'size' else getattr(self.rows[i], col).lower(), reverse=(col == 'size'))
        for n, i in enumerate(ids): self.tree.move(i, '', n)

    def select(self, event=None):
        selected = self.tree.selection()
        if selected:
            f = self.rows[selected[0]]
            self.details.config(text=f'{f.path}\nИзменён: {datetime.datetime.fromtimestamp(f.mtime):%d.%m.%Y %H:%M}  ·  {f.reason}\nПоследствия: {f.consequence}')

    def open_file(self):
        selected = self.tree.selection()
        if selected:
            p = self.rows[selected[0]].path
            if os.path.exists(p): subprocess.Popen(['explorer.exe', '/select,', p])
            else: messagebox.showinfo('Файл исчез', 'Файл больше не найден. Запустите анализ повторно.')
        else: messagebox.showinfo('Выберите файл', 'Выберите файл в списке результатов.')

    def show_errors(self):
        if not self.scanner:
            messagebox.showinfo('Недоступные области', 'Сначала запустите анализ.')
            return
        win = tk.Toplevel(self); win.title('Недоступные области'); win.geometry('800x400')
        text = tk.Text(win, wrap='word', padx=20, pady=20, font=(FONT, 10), bg=PANEL, fg=INK, relief='flat'); text.pack(fill='both', expand=True)
        text.insert('1.0', '\n'.join(f'{p}: {e}' for p, e in self.scanner.errors) or 'Ошибок доступа при анализе не зарегистрировано.'); text.config(state='disabled')

    def build_startup(self):
        page = self.pages['startup']
        self.page_heading(page, 'Автозагрузка', 'Записи из распространённых мест автозапуска Windows. Только просмотр.')
        top = tk.Frame(page, bg=BG); top.pack(fill='x', pady=(0, 12))
        self.startup_status = self.label(top, 'Нажмите «Обновить список», чтобы прочитать записи.', 10, color=MUTED)
        self.startup_status.pack(side='left', fill='x', expand=True)
        self.startup_refresh = self.button(top, 'Обновить список', self.refresh_startup); self.startup_refresh.pack(side='right')
        frame = tk.Frame(page, bg=PANEL, highlightbackground=BORDER, highlightthickness=1); frame.pack(fill='both', expand=True)
        self.startup_tree = ttk.Treeview(frame, columns=('name', 'source', 'command'), show='headings', selectmode='browse')
        for col, title, width in [('name', 'Название', 180), ('source', 'Источник', 185), ('command', 'Команда или путь', 400)]:
            self.startup_tree.heading(col, text=title); self.startup_tree.column(col, width=width, minwidth=90, stretch=(col == 'command'))
        scroll = ttk.Scrollbar(frame, orient='vertical', command=self.startup_tree.yview)
        self.startup_tree.configure(yscrollcommand=scroll.set); self.startup_tree.pack(side='left', fill='both', expand=True); scroll.pack(side='right', fill='y')
        self.startup_tree.bind('<<TreeviewSelect>>', self.select_startup)
        self.startup_details = self.label(page, 'Выберите запись, чтобы увидеть полный путь и источник.', 10, color=MUTED, wraplength=720, justify='left')
        self.startup_details.pack(anchor='w', pady=(14, 10))
        self.label(page, 'Состояние включения не определяется. Планировщик заданий, службы и другие источники здесь не показаны.', 9, color=MUTED, wraplength=720).pack(anchor='w')

    def refresh_startup(self):
        self.startup_refresh.config(state='disabled'); self.startup_status.config(text='Читаем записи автозагрузки…')
        def work():
            try: self.events.put(('startup_done', read_startup()))
            except Exception as exc: self.events.put(('startup_failed', str(exc)))
        threading.Thread(target=work, daemon=True).start()

    def finish_startup(self, inventory):
        self.startup_refresh.config(state='normal'); self.startup_rows = {}
        self.startup_tree.delete(*self.startup_tree.get_children())
        for entry in inventory.entries:
            row = self.startup_tree.insert('', 'end', values=(entry.name, entry.source, entry.command))
            self.startup_rows[row] = entry
        self.startup_status.config(text=f'Записей: {len(inventory.entries)}  ·  ошибок чтения: {len(inventory.errors)}')
        self.startup_metric.config(text=f'{len(inventory.entries)} записей' if not inventory.errors else 'Неполный список')
        if inventory.errors:
            self.startup_details.config(text='Не удалось прочитать некоторые источники:\n' + '\n'.join(inventory.errors))
        else:
            self.startup_details.config(text='Выберите запись, чтобы увидеть полный путь и источник.' if inventory.entries else 'В проверенных источниках записей нет.')

    def select_startup(self, event=None):
        selected = self.startup_tree.selection()
        if selected:
            entry = self.startup_rows[selected[0]]
            self.startup_details.config(text=f'{entry.name}\n{entry.command}\nИсточник: {entry.location}')

    def build_help(self):
        page = self.pages['help']
        self.page_heading(page, 'Помощник', 'Простые ответы на вопросы о месте на диске. Всё работает локально.')
        outer, card = self.surface(page); outer.pack(fill='x')
        self.label(card, 'Ответ', 11, bold=True).pack(anchor='w')
        self.answer = self.label(card, 'Выберите вопрос ниже.', 11, color=MUTED, wraplength=680, justify='left')
        self.answer.pack(anchor='w', pady=(12, 5))
        self.label(page, 'Частые вопросы', 14, bold=True).pack(anchor='w', pady=(28, 12))
        for q in ['Почему диск заполнен?', 'Что можно удалить?', 'Почему файл пропущен?', 'Почему освободилось меньше ожидаемого?']:
            self.button(page, q, lambda x=q: self.answer.config(text=explain(x, self.scanner)), anchor='w').pack(fill='x', pady=3)

    def build_info(self):
        page = self.pages['info']
        self.page_heading(page, 'История и настройки', 'Информация о текущей версии приложения.')
        outer, card = self.surface(page); outer.pack(fill='x')
        self.label(card, 'История операций', 14, bold=True).pack(anchor='w')
        self.label(card, 'Операций пока нет. Очистка в этой версии отключена.', 10, color=MUTED).pack(anchor='w', pady=(8, 24))
        self.label(card, 'Параметры анализа', 14, bold=True).pack(anchor='w')
        self.label(card, 'Крупные файлы: от 100 МиБ\nОбласть анализа: известные папки текущего пользователя\nРасписание и сетевые функции отсутствуют', 10, color=MUTED, justify='left').pack(anchor='w', pady=(8, 0))

if __name__ == '__main__':
    App().mainloop()
