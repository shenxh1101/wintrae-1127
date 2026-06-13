import os
from typing import List, Dict, Optional
import imghdr
import struct

from .models import MediaFile


class ExceptionModule:
    def __init__(self):
        self.video_signatures = {
            b'\x00\x00\x00\x18ftyp': ['mp4'],
            b'\x00\x00\x00\x0cftyp': ['mp4'],
            b'RIFF....AVI': ['avi'],
            b'RKMD': ['mkv'],
            b'FLV': ['flv'],
            b'GIF87a': ['gif'],
            b'GIF89a': ['gif'],
        }
        
        self.image_signatures = {
            b'\xff\xd8\xff': ['jpg', 'jpeg'],
            b'\x89PNG\r\n\x1a\n': ['png'],
            b'BM': ['bmp'],
            b'II\x2a\x00': ['tif'],
            b'MM\x00\x2a': ['tif'],
        }

    def detect_corrupted_files(self, files: List[MediaFile]) -> List[MediaFile]:
        corrupted = []
        for media_file in files:
            if self._is_corrupted(media_file):
                media_file.is_corrupted = True
                corrupted.append(media_file)
        return corrupted

    def _is_corrupted(self, media_file: MediaFile) -> bool:
        if not os.path.exists(media_file.file_path):
            return True
        
        if media_file.file_size == 0:
            return True
        
        if not self._has_valid_signature(media_file):
            return True
        
        if media_file.extension.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
            return self._check_image_integrity(media_file)
        
        return False

    def _has_valid_signature(self, media_file: MediaFile) -> bool:
        try:
            with open(media_file.file_path, 'rb') as f:
                header = f.read(32)
            
            all_signatures = {**self.video_signatures, **self.image_signatures}
            
            ext = media_file.extension.lower()[1:]
            
            for signature, exts in all_signatures.items():
                if header.startswith(signature) and ext in exts:
                    return True
            
            return True
        except Exception:
            return False

    def _check_image_integrity(self, media_file: MediaFile) -> bool:
        try:
            with open(media_file.file_path, 'rb') as f:
                data = f.read()
            
            if media_file.extension.lower() in ['.jpg', '.jpeg']:
                return self._validate_jpeg(data)
            elif media_file.extension.lower() == '.png':
                return self._validate_png(data)
            elif media_file.extension.lower() == '.gif':
                return self._validate_gif(data)
            
            return True
        except Exception:
            return False

    def _validate_jpeg(self, data: bytes) -> bool:
        if len(data) < 2:
            return False
        
        if data[:2] != b'\xff\xd8':
            return False
        
        i = 2
        while i < len(data):
            if data[i] != 0xff:
                return False
            
            marker = data[i + 1]
            i += 2
            
            if marker == 0xd9:
                return True
            
            if marker >= 0xd0 and marker <= 0xd7:
                continue
            
            if i + 2 > len(data):
                return False
            
            length = struct.unpack('>H', data[i:i + 2])[0]
            i += length
        
        return False

    def _validate_png(self, data: bytes) -> bool:
        if len(data) < 24:
            return False
        
        if data[:8] != b'\x89PNG\r\n\x1a\n':
            return False
        
        ihdr = struct.unpack('>IIBBBBB', data[16:24])
        width, height = ihdr[0], ihdr[1]
        
        if width == 0 or height == 0:
            return False
        
        return True

    def _validate_gif(self, data: bytes) -> bool:
        if len(data) < 13:
            return False
        
        if data[:6] not in [b'GIF87a', b'GIF89a']:
            return False
        
        width = struct.unpack('<H', data[6:8])[0]
        height = struct.unpack('<H', data[8:10])[0]
        
        if width == 0 or height == 0:
            return False
        
        return True

    def get_corruption_reason(self, media_file: MediaFile) -> Optional[str]:
        if not os.path.exists(media_file.file_path):
            return "文件不存在"
        
        if media_file.file_size == 0:
            return "文件为空"
        
        if not self._has_valid_signature(media_file):
            return "文件签名无效"
        
        if media_file.extension.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
            if not self._check_image_integrity(media_file):
                return "图片文件损坏"
        
        return None

    def filter_healthy_files(self, files: List[MediaFile]) -> List[MediaFile]:
        return [f for f in files if not f.is_corrupted]

    def get_statistics(self, files: List[MediaFile]) -> Dict[str, int]:
        total = len(files)
        corrupted = sum(1 for f in files if f.is_corrupted)
        duplicates = sum(1 for f in files if f.is_duplicate)
        healthy = total - corrupted - duplicates
        
        return {
            'total': total,
            'healthy': healthy,
            'corrupted': corrupted,
            'duplicates': duplicates
        }