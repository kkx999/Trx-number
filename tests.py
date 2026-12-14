from pathlib import Path
import offline
import sys
import socket
import tempfile
import unittest
from unittest.mock import patch
from vault import Vault, read_records
from cpu_worker import _matches, _priv_to_address
import tron_vanity_gpu as engine
import app

class Checks(unittest.TestCase):
    def test_vector(self):
        self.assertEqual(engine.cpu_priv_to_address(1),'TMVQGm1qAQYVdetCeGRRkTWYYrLXuHK2HC')
        self.assertEqual(engine.MATCH_DTYPE.itemsize,56)
        self.assertEqual(engine.PATTERN_DTYPE.itemsize,92)
        self.assertFalse(engine.validate_pattern('TX','888'))
        self.assertFalse(engine.validate_pattern('','88',cpu_only=True))
        self.assertTrue(engine.validate_pattern('','8',cpu_only=True))
        self.assertTrue(engine.validate_pattern('','88'))
        self.assertAlmostEqual(1/engine.estimate_probability('', '88',0),3364)
        for p,s in [('T1abc',''),('','88I8'),('','888')]:
            self.assertTrue(engine.validate_pattern(p,s))
        self.assertTrue(_matches('TX88888','TX','888',5))
        self.assertFalse(_matches('TX88889','','',5))

    def test_vault(self):
        password='test only 123456'
        with tempfile.TemporaryDirectory() as d:
            v=Vault(d,password)
            key=(1).to_bytes(32,'big')
            addr=_priv_to_address(key)
            with self.assertRaises(ValueError): v.save(key,'wrong')
            v.save(key,addr)
            data=v.path.read_bytes()
            self.assertNotIn(key,data)
            self.assertNotIn(key.hex().encode(),data)
            self.assertEqual(list(read_records(v.path,password)),[(addr,key)])
            with self.assertRaises(ValueError): list(read_records(v.path,'wrong'))
            v.path.write_bytes(data[:-1]+bytes([data[-1]^1]))
            with self.assertRaises(ValueError): list(read_records(v.path,password))

    def test_classic(self):
        import classic
        from unittest.mock import MagicMock
        with tempfile.TemporaryDirectory() as directory, patch.object(offline,'ROOT',Path(directory)), patch.object(engine,'cp',MagicMock()), patch('sys.stdin.isatty',return_value=True), patch('builtins.input',side_effect=['2','5']), patch('getpass.getpass',return_value='test only 123456'), patch.object(engine,'run_search') as search:
            classic.main()
            self.assertEqual(search.call_args.args[:3], ('','',5))
            self.assertEqual(search.call_args.kwargs, {'threshold':50,'limit':0})

    def test_prebuilt(self):
        from unittest.mock import MagicMock
        with patch.object(engine, 'cp', MagicMock()) as cp:
            for m in (8,16):
                path = offline.ROOT / f'sm_75_m{m}.cubin'
                if sys.platform != 'win32' and not path.exists():
                    self.skipTest('compile_cuda.py required')
                self.assertIn(b'vanity_kernel',path.read_bytes())
                engine.load_kernel('sm_75',m)
                self.assertIn('path',cp.RawModule.call_args.kwargs)

    def test_selection(self):
        from vault import VaultReader
        with tempfile.TemporaryDirectory() as d:
            v = Vault(d, 'test only 123456')
            keys = [n.to_bytes(32, 'big') for n in (1, 2, 3)]
            addresses = [_priv_to_address(k) for k in keys]
            for k, a in zip(keys, addresses):
                v.save(k, a)
            reader = VaultReader(v.path, 'test only 123456')
            self.assertEqual(reader.addresses, addresses)
            for i in (2, 0, 1):
                self.assertEqual(reader.reveal(i), keys[i])
            with self.assertRaises(ValueError):
                reader.reveal(-1)
            v.path.write_bytes(v.path.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                reader.reveal(2)
            reader.close()
            with self.assertRaises(ValueError):
                reader.reveal(0)

    @unittest.skipUnless(sys.platform=='win32','Windows GUI')
    def test_filter_selection(self):
        import tkinter
        import results_ui
        from unittest.mock import MagicMock
        root = tkinter.Tk()
        root.withdraw()
        try:
            reader = MagicMock()
            reader.addresses = [_priv_to_address(i.to_bytes(32,'big')) for i in (1,2,3)]
            reader.reveal.return_value = (3).to_bytes(32,'big')
            dialog = results_ui.AddressList(root,reader)
            dialog.query.set(reader.addresses[2][-8:])
            self.assertEqual(dialog.rows.get_children(), ('2',))
            dialog.rows.selection_set('2')
            dialog.select()
            with patch('results_ui.messagebox.askyesno',return_value=True), patch('results_ui.show_key') as show:
                dialog.button.invoke()
                reader.reveal.assert_called_once_with(2)
                show.assert_called_once_with(dialog,reader.addresses[2],reader.reveal.return_value)
            dialog.query.set('')
            self.assertFalse(dialog.rows.selection())
            dialog.destroy()
        finally:
            root.destroy()

    def test_guard(self):
        with self.assertRaises(PermissionError): socket.getaddrinfo('localhost',80)

    def test_process(self):
        with tempfile.TemporaryDirectory() as d, patch('multiprocessing.cpu_count',return_value=2):
            v=Vault(d,'test only 123456')
            with patch('builtins.print'):
                app.cpu_search('','88',0,v,1)
            addr, _ = next(read_records(v.path,'test only 123456'))
            self.assertTrue(addr.endswith('88'))
            self.assertEqual(v.count,1)

    @unittest.skipUnless(sys.platform=='win32','Windows package')
    def test_portable(self):
        import tkinter
        import cupy
        import verify_kernel
        import ctypes
        for dll in ('nvrtc64_120_0.dll','cudart64_12.dll'):
            ctypes.WinDLL(dll)
        window=tkinter.Tk()
        window.withdraw()
        with patch.object(tkinter.Tk,'mainloop',lambda self:self.destroy()):
            app.main()
        window.destroy()

if __name__=='__main__':
    unittest.main(verbosity=2)
