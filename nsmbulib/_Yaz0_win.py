import os
import subprocess
import sys
import tempfile
import threading
import time

from . import _common

try:
    from . import yaz0_pyd
    HAS_PYD = True
except ImportError:
    try:
        import yaz0_pyd
        HAS_PYD = True
    except ImportError:
        HAS_PYD = False

STARTUP_FLAGS = 0x08000000 if sys.platform == 'win32' else 0


def _keep_ui_alive():
    try:
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance()
        if app:
            app.processEvents()
    except Exception:
        pass


def _run_pyd_async(func, *args):
    result = [None]
    error = [None]

    def worker():
        try:
            result[0] = func(*args)
        except Exception as e:
            error[0] = e

    t = threading.Thread(target=worker)
    t.start()
    while t.is_alive():
        _keep_ui_alive()
        time.sleep(0.001)

    if error[0] is not None:
        raise error[0]
    return result[0]


def _find_libyaz0():
    if getattr(sys, 'frozen', False):
        exe_dir = os.path.dirname(sys.executable)
        lib_path = os.path.join(exe_dir, 'lib', 'nsmbulib', 'libyaz0.exe')
        if os.path.isfile(lib_path):
            return lib_path
        root_path = os.path.join(exe_dir, 'libyaz0.exe')
        if os.path.isfile(root_path):
            return root_path
    local_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'libyaz0.exe')
    if os.path.isfile(local_path):
        return local_path
    return None


def decompress(data):
    if data.startswith(b'Yaz0\0\0\0\0') and len(data) >= 16:
        return b''

    if HAS_PYD:
        try:
            return _run_pyd_async(yaz0_pyd.decompress, data)
        except Exception:
            pass

    lib_exe = _find_libyaz0()
    if lib_exe:
        temp_dir = tempfile.gettempdir()
        szs_path = os.path.join(temp_dir, 'satoru_dec.szs')
        unp_path = os.path.join(temp_dir, 'satoru_dec.unp')
        try:
            with open(szs_path, 'wb') as f:
                f.write(data)
            proc = subprocess.Popen(
                [lib_exe, '-o', unp_path, szs_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=STARTUP_FLAGS
            )
            while proc.poll() is None:
                _keep_ui_alive()
                time.sleep(0.001)
            if os.path.isfile(unp_path):
                with open(unp_path, 'rb') as f:
                    unp = f.read()
                if os.path.exists(szs_path): os.remove(szs_path)
                if os.path.exists(unp_path): os.remove(unp_path)
                return unp
        except Exception:
            if os.path.exists(szs_path): os.remove(szs_path)
            if os.path.exists(unp_path): os.remove(unp_path)

    with _common.cwdAsPathTo(__file__):
        with open(_common.TEMP_FILE_NAME + '.szs', 'wb') as f:
            f.write(data)

        proc = subprocess.Popen(
            ['YAZ0UNP.EXE', _common.TEMP_FILE_NAME + '.szs'],
            stdout=subprocess.DEVNULL,
            creationflags=STARTUP_FLAGS
        )
        while proc.poll() is None:
            _keep_ui_alive()
            time.sleep(0.001)

        os.remove(_common.TEMP_FILE_NAME + '.szs')

        with open('UNPACK/0.UNP', 'rb') as f:
            unp = f.read()

        import shutil
        shutil.rmtree('UNPACK')

    return unp


def compress(data, compressionLevel):
    if compressionLevel > 1:
        compressionLevel = 1

    if HAS_PYD:
        try:
            if not data:
                return b'Yaz0\0\0\0\0\0\0\0\0\0\0\0\0'
            return _run_pyd_async(yaz0_pyd.compress, data, compressionLevel)
        except Exception:
            pass

    lib_exe = _find_libyaz0()
    if lib_exe:
        temp_dir = tempfile.gettempdir()
        bin_path = os.path.join(temp_dir, 'satoru_comp.bin')
        szs_path = os.path.join(temp_dir, 'satoru_comp.szs')
        try:
            if not data:
                return b'Yaz0\0\0\0\0\0\0\0\0\0\0\0\0'
            with open(bin_path, 'wb') as f:
                f.write(data)
            proc = subprocess.Popen(
                [lib_exe, '-c', '-level', str(compressionLevel), '-o', szs_path, bin_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.DEVNULL,
                creationflags=STARTUP_FLAGS
            )
            while proc.poll() is None:
                _keep_ui_alive()
                time.sleep(0.001)
            if os.path.isfile(szs_path):
                with open(szs_path, 'rb') as f:
                    packed = f.read()
                if os.path.exists(bin_path): os.remove(bin_path)
                if os.path.exists(szs_path): os.remove(szs_path)
                return packed
        except Exception:
            if os.path.exists(bin_path): os.remove(bin_path)
            if os.path.exists(szs_path): os.remove(szs_path)

    if compressionLevel == 0:
        return _compressFake(data)
    else:
        return _compressYAZ0COMP(data)


def _compressFake(data):
    with _common.cwdAsPathTo(__file__):
        with open(_common.TEMP_FILE_NAME + '.bin', 'wb') as f:
            f.write(data)

        proc = subprocess.Popen([
            'fake_yaz0.exe',
            _common.TEMP_FILE_NAME + '.bin',
            _common.TEMP_FILE_NAME + '.szs',
        ], creationflags=STARTUP_FLAGS)
        while proc.poll() is None:
            _keep_ui_alive()
            time.sleep(0.001)

        os.remove(_common.TEMP_FILE_NAME + '.bin')

        with open(_common.TEMP_FILE_NAME + '.szs', 'rb') as f:
            packed = f.read()

        os.remove(_common.TEMP_FILE_NAME + '.szs')

    return packed


def _compressYAZ0COMP(data):
    if not data:
        return b'Yaz0\0\0\0\0\0\0\0\0\0\0\0\0'

    with _common.cwdAsPathTo(__file__):
        with open('unp', 'wb') as f:
            f.write(data)

        proc = subprocess.Popen('YAZ0COMP.EXE', stdout=subprocess.DEVNULL, creationflags=STARTUP_FLAGS)
        while proc.poll() is None:
            _keep_ui_alive()
            time.sleep(0.001)

        os.remove('unp')

        with open('!out', 'rb') as f:
            packed = f.read()

        os.remove('!out')

    return packed
