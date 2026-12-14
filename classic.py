"""Original two-mode console workflow, with local encrypted storage."""
import offline
import getpass
import multiprocessing as mp
import sys
import warnings


def main():
    import tron_vanity_gpu as engine
    from vault import Vault
    print("TRON 靓号地址生成器 (CUDA + CPU 全速版)")
    if engine.cp is None:
        raise RuntimeError(engine.cuda_error)
    if not engine.cp.cuda.runtime.getDeviceCount():
        raise RuntimeError("未检测到 CUDA 设备，请用 Trx-number.exe 选择仅 CPU。")
    print("  模式 1: 自定义模式 — 指定前缀和/或后缀")
    print("  模式 2: 靓号模式   — 指定尾部重复字符位数")
    while True:
        mode = input("请选择模式 [1/2]: ").strip()
        if mode in ("1", "2"):
            break
        print("无效输入。")
    if mode == '1':
        prefix, suffix = engine.prompt_mode_1()
        repeat = 0
    else:
        prefix = suffix = ''
        repeat = engine.prompt_mode_2()
    if not sys.stdin.isatty():
        raise RuntimeError('请从本机控制台启动。')
    warnings.simplefilter("error", getpass.GetPassWarning)
    while True:
        password = getpass.getpass("新建本地加密文件，设置至少 12 位密码（输入不显示）: ")
        if len(password) >= 12 and getpass.getpass("确认密码: ") == password:
            break
        print("密码过短或不一致，请重新输入。")
    store = Vault(offline.ROOT / 'Results', password)
    del password
    print('本机加密保存，用 Trx-number.exe 查看。每 50 个命中暂停，30 秒后自动继续。')
    engine.run_search(prefix, suffix, repeat, store, threshold=50, limit=0)


if __name__ == '__main__':
    mp.freeze_support()
    try:
        main()
    except KeyboardInterrupt:
        print('已中止。')
    except Exception as exc:
        print(type(exc).__name__, str(exc)[:500])
        sys.exit(1)
