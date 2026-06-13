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
            b'\x00\x00\x00\x20ftyp': ['mp4'],
            b'RIFF....AVI': ['avi'],
            b'RKMD': ['mkv'],
            b'\x1a\x45\xdf\xa3': ['mkv'],
            b'FLV': ['flv'],
            b'GIF87a': ['gif'],
            b'GIF89a': ['gif'],
        }
        
        self.image_signatures = {
            b'\xff\xd8\xff': ['jpg', 'jpeg'],
            b'\x89PNG\r\n\x1a\n': ['png'],
            b'BM': ['bmp'],
            b'II\x2a\x00': ['tif', 'tiff'],
            b'MM\x00\x2a': ['tif', 'tiff'],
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
        
        ext = media_file.extension.lower()
        if ext in ['.jpg', '.jpeg']:
            return not self._validate_jpeg(media_file.file_path)
        elif ext == '.png':
            return not self._validate_png(media_file.file_path)
        elif ext == '.gif':
            return not self._validate_gif(media_file.file_path)
        elif ext in ['.mp4', '.mov']:
            return not self._validate_mp4(media_file.file_path)
        elif ext == '.avi':
            return not self._validate_avi(media_file.file_path)
        elif ext == '.mkv':
            return not self._validate_mkv(media_file.file_path)
        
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

    def _validate_jpeg(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                data = f.read()
            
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
        except Exception:
            return False

    def _validate_png(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                data = f.read(24)
            
            if len(data) < 24:
                return False
            
            if data[:8] != b'\x89PNG\r\n\x1a\n':
                return False
            
            ihdr = struct.unpack('>IIBBBBB', data[16:24])
            width, height = ihdr[0], ihdr[1]
            
            if width == 0 or height == 0:
                return False
            
            return True
        except Exception:
            return False

    def _validate_gif(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                data = f.read(13)
            
            if len(data) < 13:
                return False
            
            if data[:6] not in [b'GIF87a', b'GIF89a']:
                return False
            
            width = struct.unpack('<H', data[6:8])[0]
            height = struct.unpack('<H', data[8:10])[0]
            
            if width == 0 or height == 0:
                return False
            
            return True
        except Exception:
            return False

    def _validate_mp4(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                data = f.read(1024 * 1024)
            
            if len(data) < 8:
                return False
            
            if data[:4] != b'ftyp':
                idx = data.find(b'ftyp')
                if idx == -1:
                    return False
            
            moov_idx = data.find(b'moov')
            if moov_idx == -1:
                return False
            
            moov_size = struct.unpack('>I', data[moov_idx:moov_idx+4])[0]
            if moov_idx + moov_size > len(data):
                return False
            
            trak_idx = data.find(b'trak', moov_idx)
            if trak_idx == -1:
                return False
            
            return True
        except Exception:
            return False

    def _validate_avi(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                header = f.read(56)
            
            if len(header) < 56:
                return False
            
            if header[:4] != b'RIFF' or header[8:12] != b'AVI ':
                return False
            
            return True
        except Exception:
            return False

    def _validate_mkv(self, file_path: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                header = f.read(16)
            
            if len(header) < 16:
                return False
            
            if header[:4] != b'\x1a\x45\xdf\xa3':
                return False
            
            return True
        except Exception:
            return False

    def get_corruption_reason(self, media_file: MediaFile) -> Optional[str]:
        if not os.path.exists(media_file.file_path):
            return "文件不存在"
        
        if media_file.file_size == 0:
            return "文件为空"
        
        if not self._has_valid_signature(media_file):
            return "文件签名无效（格式不匹配）"
        
        ext = media_file.extension.lower()
        
        if ext in ['.jpg', '.jpeg']:
            if not self._validate_jpeg(media_file.file_path):
                return "JPEG文件损坏或不完整"
        elif ext == '.png':
            if not self._validate_png(media_file.file_path):
                return "PNG文件损坏或不完整"
        elif ext == '.gif':
            if not self._validate_gif(media_file.file_path):
                return "GIF文件损坏或不完整"
        elif ext in ['.mp4', '.mov']:
            if not self._validate_mp4(media_file.file_path):
                return "MP4/MOV文件损坏或元数据缺失"
        elif ext == '.avi':
            if not self._validate_avi(media_file.file_path):
                return "AVI文件损坏或格式错误"
        elif ext == '.mkv':
            if not self._validate_mkv(media_file.file_path):
                return "MKV文件损坏或格式错误"
        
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