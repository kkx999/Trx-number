import offline
import multiprocessing as mp
import time
import os
import sys
from pathlib import Path
from queue import Empty

RESULTS = offline.ROOT / 'Results'

def cpu_search(prefix, suffix, repeat, vault, limit):
    from cpu_worker import cpu_worker, _matches
    from tron_vanity_gpu import fmt_time, estimate_probability
    expected = 1 / estimate_probability(prefix, suffix, repeat)
    print(f'按规则粗估，每次命中平均需要 {expected:,.0f} 次，实际时间随机。',flush=True)
    ctx = mp.get_context('spawn')
    q, stats = ctx.Queue(256), ctx.Queue(4096)
    stop, pause = ctx.Event(), ctx.Event()
    workers = [ctx.Process(target=cpu_worker, daemon=True,
               args=(prefix, suffix, repeat, q, stats, stop, pause))
               for _ in range(max(1, min(32, mp.cpu_count()-1)))]
    start = last = time.monotonic()
    total = dropped = 0
    print('CPU 搜索中，按 Ctrl+C 停止。', vault.path)
    try:
        for p in workers:
            p.start()
        while not limit or vault.count < limit:
            try:
                key, addr = q.get(timeout=.15)
                if not _matches(addr, prefix, suffix, repeat):
                    raise RuntimeError('CPU 命中规则校验失败')
                vault.save(bytes.fromhex(key), addr)
                print(f'\n{addr}  已加密保存')
            except Empty:
                pass
            now = time.monotonic()
            if now-last >= 1:
                if not all(p.is_alive() for p in workers):
                    raise RuntimeError('CPU 工作进程意外退出')
                try:
                    while True:
                        count, lost = stats.get_nowait()
                        total += count
                        dropped += lost
                except Empty:
                    pass
                last = now
                mean = fmt_time(expected*(now-start)/total) if total else '测速中'
                print(f'\r{now-start:.0f} 秒   {total:,} 次   {total/(now-start):,.0f} 次/秒   平均每次命中约 {mean}   已保存 {vault.count}   丢弃 {dropped}', end='', flush=True)
    finally:
        stop.set()
        for p in workers:
            if p.pid:
                p.join(.3)
                if p.is_alive():
                    p.kill()
        print(f'\n已保存 {vault.count} 项')

def main():
    import tkinter as tk
    from tkinter import ttk, messagebox, filedialog, simpledialog
    from vault import Vault, read_records
    import tron_vanity_gpu as engine
    root = tk.Tk()
    root.title('Trx-number  /  离线靓号')
    root.configure(bg='#101e32')
    root.resizable(False, False)
    font = ('Microsoft YaHei UI', 10)
    root.option_add('*Font', font)
    style = ttk.Style()
    style.configure('TButton', padding=7, font=font)
    style.configure('TLabel', font=font)
    tk.Label(root, text='Trx-number    /    TRON', bg='#101e32', fg='#72e5c6',
             font=('Segoe UI', 19, 'bold')).pack(anchor='w',padx=26,pady=(20,2))
    tk.Label(root,text='仅生成新地址   ·   本机加密保存   ·   测试版请勿存入资产',bg='#101e32',fg='white').pack(anchor='w',padx=26,pady=(0,18))
    panel = ttk.Frame(root,padding=24)
    panel.pack(fill='both')
    def field(row, name, default='', password=False, choices=None):
        ttk.Label(panel,text=name).grid(row=row,column=0,sticky='w',pady=6,padx=(0,16))
        var=tk.StringVar(value=default)
        if choices:
            entry=ttk.Combobox(panel,textvariable=var,values=choices,state='readonly',width=29)
        else:
            entry=ttk.Entry(panel,textvariable=var,width=31,show='*' if password else '')
        entry.grid(row=row,column=1,sticky='ew')
        return var
    mode=field(0,'计算设备','仅 CPU',choices=['GPU + CPU','仅 CPU'])
    pre=field(1,'前缀（以 T 开头）')
    suf=field(2,'后缀（CPU 试跑用 88）','88')
    rep=field(3,'重复尾号（单独使用）','',choices=['']+list(map(str,range(3,35))))
    def switch_mode(*args):
        if mode.get()=='GPU + CPU' and suf.get()=='88' and not pre.get():
            suf.set('8888')
    mode.trace_add('write',switch_mode)
    rep.trace_add('write',lambda *_: (pre.set(''),suf.set('')) if rep.get() else None)
    limit=field(4,'目标数量（0 为不限）','1')
    threshold=field(5,'GPU 每轮暂停阈值','50')
    pwd=field(6,'新密码（至少 12 位）','',True)
    again=field(7,'确认密码','',True)
    ttk.Label(panel,text='请使用独立强密码。密码丢失无法恢复，结果保存在 Results。',foreground='#47596e').grid(row=8,columnspan=2,pady=10)
    def view():
        path=filedialog.askopenfilename(initialdir=str(RESULTS if RESULTS.exists() else offline.ROOT),filetypes=[('加密结果','*.trx')])
        if not path: return
        password=simpledialog.askstring('打开结果','请输入该文件的密码',show='*')
        if not password: return
        records=read_records(path,password)
        try:
            for addr, secret in records:
                if messagebox.askyesno('查看地址',addr+'\n\n是否临时显示私钥？请确保无人旁观、没有录屏。'):
                    dlg=tk.Toplevel(root)
                    dlg.title('私钥 · 2 分钟后关闭')
                    ttk.Label(dlg,text=addr,padding=12).pack()
                    ttk.Label(dlg,text=secret.hex(),font=('Consolas',11),padding=12).pack()
                    ttk.Button(dlg,text='隐藏',command=dlg.destroy).pack(pady=8)
                    dlg.after(120000,dlg.destroy)
                    root.wait_window(dlg)
                if not messagebox.askyesno('查看结果','继续查看下一条？'): return
            messagebox.showinfo('查看结果','已到文件末尾')
        except (ValueError,OSError):
            messagebox.showerror('打开失败','密码错误、文件损坏或无法读取。')
        finally:
            records.close()
    def probe():
        if engine.cp is None:
            raise RuntimeError('CUDA 组件加载失败：'+engine.cuda_error)
        runtime=engine.cp.cuda.runtime
        if not runtime.getDeviceCount():
            raise RuntimeError('未发现可用的 NVIDIA CUDA 设备')
        props=runtime.getDeviceProperties(0)
        name=props['name']
        if isinstance(name,bytes):
            name=name.decode(errors='replace')
        info=f"{name} / 计算能力 {props['major']}.{props['minor']} / 驱动 API {runtime.driverGetVersion()}"
        print(info,flush=True)
        if props['major']<7:
            raise RuntimeError(info+'，此内核需要计算能力 7.0 以上')
        return info
    def start():
        try:
            p,s,r=pre.get().strip(),suf.get().strip(),int(rep.get() or 0)
            if r and (p or s): raise ValueError('重复尾号请单独使用')
            gpu=mode.get()=='GPU + CPU'
            if gpu and r and r<5:
                raise ValueError('GPU 重复尾号至少 5 位，短条件请使用仅 CPU')
            if not r:
                errors=engine.validate_pattern(p,s,cpu_only=not gpu)
                if errors: raise ValueError('\n'.join(errors))
            n,t=int(limit.get()),int(threshold.get())
            if n<0 or t<1: raise ValueError('目标数量须为非负整数，暂停阈值须为正整数')
            if pwd.get()!=again.get(): raise ValueError('两次密码不一致')
            if gpu:
                probe()
            elif not n and (0<r<5 or (not r and max(0,len(p)-1)+len(s)<4)):
                raise ValueError('短条件命中频繁，请设置非零目标数量')
            vault=Vault(RESULTS,pwd.get())
        except (ValueError,OSError) as e:
            messagebox.showerror('请检查设置',str(e))
            return
        except Exception as e:
            messagebox.showerror('无法初始化',f'{type(e).__name__}: {str(e)[:450]}\n可切换到仅 CPU 模式。')
            return
        pwd.set('')
        again.set('')
        root.withdraw()
        try:
            if gpu: engine.run_search(p,s,r,vault,t,n)
            else: cpu_search(p,s,r,vault,n)
        except (KeyboardInterrupt,SystemExit,Exception) as e:
            print('任务中止',type(e).__name__)
            if not isinstance(e,KeyboardInterrupt):
                messagebox.showerror('任务中止','请检查控制台、驱动及磁盘剩余空间。'+type(e).__name__)
        finally:
            root.deiconify()
            messagebox.showinfo('任务结束',f'已加密保存 {vault.count} 项\n{vault.path}')
    ttk.Button(panel,text='打开加密结果',command=view).grid(row=9,column=0,sticky='ew',padx=(0,10))
    ttk.Button(panel,text='开始生成  ›  在控制台查看进度',command=start).grid(row=9,column=1,sticky='ew')
    def verify():
        try:
            info=probe()
            import verify_kernel
            ok=verify_kernel.main()==0
        except Exception as e:
            messagebox.showerror('CUDA 自检失败',f'{type(e).__name__}: {str(e)[:450]}')
            return
        messagebox.showinfo('CUDA 自检',info+'\n'+('自检通过' if ok else '自检失败，查看控制台详情或使用仅 CPU 模式'))
    ttk.Button(panel,text='验证 GPU 内核（M=8 / 16）',command=verify).grid(row=10,columnspan=2,sticky='ew',pady=(10,0))
    root.mainloop()

if __name__=='__main__':
    mp.freeze_support()
    main()
