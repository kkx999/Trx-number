import tkinter as tk
from tkinter import messagebox, ttk


def show_key(parent, address, secret):
    dlg = tk.Toplevel(parent)
    dlg.title('私钥 · 2 分钟后关闭')
    dlg.transient(parent)
    ttk.Label(dlg, text=address, padding=12).pack()
    ttk.Label(dlg, text=secret.hex(), font=('Consolas', 11), padding=12).pack()
    ttk.Button(dlg, text='隐藏', command=dlg.destroy).pack(pady=8)
    dlg.bind('<Escape>', lambda _: dlg.destroy())
    dlg.grab_set()
    dlg.after(120000, dlg.destroy)
    parent.wait_window(dlg)
    if parent.winfo_exists():
        parent.grab_set()


class AddressList(tk.Toplevel):
    def __init__(self, root, reader):
        super().__init__(root)
        self.reader = reader
        self.title('已生成的地址  /  ' + reader.path.name)
        self.transient(root)
        self.minsize(520, 320)
        frame = ttk.Frame(self, padding=18)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        bar = ttk.Frame(frame)
        bar.grid(row=0, column=0, columnspan=2, sticky='ew', pady=(0, 12))
        ttk.Label(bar, text='搜索地址（区分大小写）').pack(side='left')
        self.query = tk.StringVar(self)
        entry = ttk.Entry(bar, textvariable=self.query)
        entry.pack(side='left', fill='x', expand=True, padx=8)
        ttk.Button(bar, text='清空', command=lambda: self.query.set('')).pack(side='right')
        self.rows = ttk.Treeview(frame, columns=('num','address'), show='headings',
                                 selectmode='browse', height=12)
        self.rows.heading('num', text='序号')
        self.rows.heading('address', text='钱包地址')
        self.rows.column('num', width=65, anchor='center', stretch=False)
        self.rows.column('address', width=430, anchor='w')
        self.rows.grid(row=1, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(frame, command=self.rows.yview)
        scroll.grid(row=1, column=1, sticky='ns')
        self.rows.configure(yscrollcommand=scroll.set)
        foot = ttk.Frame(frame)
        foot.grid(row=2, column=0, columnspan=2, sticky='ew', pady=(14,0))
        self.info = ttk.Label(foot)
        self.info.pack(side='left')
        ttk.Button(foot, text='关闭并锁定', command=self.destroy).pack(side='right')
        self.button = ttk.Button(foot, text='查看私钥', command=self.reveal, state='disabled')
        self.button.pack(side='right', padx=8)
        self.query.trace_add('write', self.refresh)
        self.rows.bind('<<TreeviewSelect>>', self.select)
        self.bind('<Escape>', lambda _: self.destroy())
        self.refresh()
        self.grab_set()
        entry.focus_set()

    def select(self, event=None):
        self.button.configure(state='normal' if self.rows.selection() else 'disabled')

    def refresh(self, *_):
        query = self.query.get().strip()
        self.rows.delete(*self.rows.get_children())
        for i, address in enumerate(self.reader.addresses):
            if query in address:
                self.rows.insert('', 'end', iid=str(i), values=(i+1, address))
        self.info.configure(text=f'显示 {len(self.rows.get_children())} / {len(self.reader.addresses)} 个地址')
        self.select()

    def reveal(self):
        selection = self.rows.selection()
        if not selection:
            return
        index = int(selection[0])
        address = self.reader.addresses[index]
        if not messagebox.askyesno('确认查看', f'{address}\n\n显示此地址的私钥 2 分钟？请确保无人旁观、没有录屏。',
                                   parent=self, default='no'):
            return
        try:
            show_key(self, address, self.reader.reveal(index))
        except (OSError, ValueError):
            messagebox.showerror('无法查看', '文件已变化或校验失败，请重新打开。', parent=self)
