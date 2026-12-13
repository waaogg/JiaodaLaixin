"""Read one notice screenshot in memory. No network, credentials or temporary files."""
from __future__ import annotations

import os
from pathlib import Path
import re
import struct
import subprocess
from threading import BoundedSemaphore

_BUSY = BoundedSemaphore(1)
_LIMIT = 6 * 1024 * 1024


def _recognize(data):
    """Use Windows' Simplified Chinese OCR language pack via built-in Windows PowerShell."""
    if os.name != 'nt':
        return _recognize_portable(data)
    # Do not inherit model keys or other application credentials into the helper.
    env = {k:v for k,v in os.environ.items() if k.upper() in {
        'SYSTEMROOT','WINDIR','USERPROFILE','LOCALAPPDATA','APPDATA','PATH','TEMP','TMP','PROGRAMFILES'
    }}
    exe = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0/powershell.exe'
    script = Path(__file__).with_name('local_ocr.ps1')
    try:
        result = subprocess.run([str(exe), '-NoProfile', '-NonInteractive', '-File', str(script)],
                                input=data, capture_output=True, timeout=20, env=env,
                                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('本机识别不可用或超时，请裁剪后再试，也可粘贴文字。') from None
    if result.returncode == 3:
        raise ValueError('请安装 Windows 简体中文 OCR 语言包，或直接粘贴文字。')
    if result.returncode == 4:
        raise ValueError('图片尺寸过大，请裁剪通知正文后再试。')
    if result.returncode:
        raise ValueError('本机 OCR 未能识别此图，检查图片格式和 Windows 脚本设置，或直接粘贴文字。')
    return result.stdout.decode('utf-8','replace')


def _image_size(data):
    if data.startswith(b'\x89PNG\r\n\x1a\n') and len(data) >= 24 and data[12:16] == b'IHDR':
        return struct.unpack('>II', data[16:24])
    i = 2
    while i + 8 < len(data) and data[i] == 255:
        while i < len(data) and data[i] == 255:
            i += 1
        if i + 7 >= len(data):
            break
        marker = data[i]
        if marker in (0xc0, 0xc1, 0xc2):
            height, width = struct.unpack('>HH', data[i+4:i+8])
            return width, height
        if marker in (0xd9, 0xda):
            break
        length = int.from_bytes(data[i+1:i+3], 'big')
        if length < 2:
            break
        i += 1 + length
    raise ValueError('未能解析截图尺寸，请重新导出图片。')


def _recognize_portable(data):
    runtime = os.getenv('CAMPUS_OCR_RUNTIME')
    width, height = _image_size(data)
    if not width or not height or max(width,height)>8192 or width*height>8_000_000:
        raise ValueError('图片尺寸过大，请裁剪通知正文后再试。')
    if runtime:
        root = Path(runtime)
        command = [str(root/'node_modules/node-linux-x64/bin/node'), '--max-old-space-size=128',
                   str(root/'recognize.cjs')]
    else:
        command = ['tesseract', 'stdin', 'stdout', '-l', 'chi_sim+eng', '--psm', '6']
    try:
        result = subprocess.run(command, input=data, capture_output=True, timeout=35,
                                env={'PATH':'/usr/bin:/bin','LANG':'C.UTF-8','OMP_THREAD_LIMIT':'2'})
    except FileNotFoundError:
        raise ValueError('服务未安装本地 OCR，可直接粘贴通知文字。') from None
    except (OSError, subprocess.TimeoutExpired):
        raise ValueError('本机识别不可用或超时，请裁剪后再试。') from None
    if result.returncode:
        raise ValueError('本机 OCR 未能识别此图，请更换清晰截图或粘贴文字。')
    return result.stdout.decode('utf8', 'replace')


def extract(data: bytes) -> str:
    """Read a PNG or JPEG, never trusting the filename or the browser's MIME type."""
    if not isinstance(data, bytes) or not data.startswith((b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff')):
        raise ValueError('请选择 PNG 或 JPEG 格式的通知截图。')
    if len(data) > _LIMIT:
        raise ValueError('截图不能超过 6 MB，请裁剪后再试。')
    if not _BUSY.acquire(timeout=1):
        raise ValueError('另一张截图正在识别，请稍后再试。')
    try:
        raw = _recognize(data)
    finally:
        _BUSY.release()
    # Windows separates every Chinese glyph into a word. Keep Latin word boundaries.
    lines = []
    for line in raw.splitlines():
        line = re.sub(r'(?<=[\u3400-\u9fff，。：、（《“])\s+|\s+(?=[\u3400-\u9fff，。：、）》”])', '', line.strip())
        line = re.sub(r'(?<=\d)\s+(?=\d(?:\s*\d){0,2}[年月日时分：:])', '', line)
        line = re.sub(r'(?<=\d)[:：]\s*(\d)\s*(\d)(?!\d)', r':\1\2', line)
        if line:
            lines.append(line)
    if not lines:
        raise ValueError('未找到可识别文字，请换用清晰截图或粘贴文字。')
    return '\n'.join(lines)[:12000]
