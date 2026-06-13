import os
import struct
from typing import Optional, Tuple


class VideoMetadataReader:
    def __init__(self):
        pass

    def read_mp4_metadata(self, file_path: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        try:
            with open(file_path, 'rb') as f:
                data = f.read(1024 * 1024)
            
            width, height = self._parse_mp4_dimensions(data)
            duration = self._parse_mp4_duration(data)
            
            return width, height, duration
        except Exception:
            return None, None, None

    def _parse_mp4_dimensions(self, data: bytes) -> Tuple[Optional[int], Optional[int]]:
        try:
            idx = 0
            while idx < len(data) - 8:
                if data[idx:idx+4] == b'ftyp':
                    idx += 8 + struct.unpack('>I', data[idx:idx+4])[0]
                elif data[idx:idx+4] == b'moov':
                    moov_size = struct.unpack('>I', data[idx:idx+4])[0]
                    moov_data = data[idx:idx+moov_size]
                    trak_idx = moov_data.find(b'trak')
                    while trak_idx != -1:
                        trak_size = struct.unpack('>I', moov_data[trak_idx:trak_idx+4])[0]
                        trak_data = moov_data[trak_idx:trak_idx+trak_size]
                        
                        mdia_idx = trak_data.find(b'mdia')
                        if mdia_idx != -1:
                            mdia_data = trak_data[mdia_idx:]
                            minf_idx = mdia_data.find(b'minf')
                            if minf_idx != -1:
                                minf_data = mdia_data[minf_idx:]
                                stbl_idx = minf_data.find(b'stbl')
                                if stbl_idx != -1:
                                    stbl_data = minf_data[stbl_idx:]
                                    stsd_idx = stbl_data.find(b'stsd')
                                    if stsd_idx != -1:
                                        stsd_data = stbl_data[stsd_idx:]
                                        avc1_idx = stsd_data.find(b'avc1')
                                        mp4v_idx = stsd_data.find(b'mp4v')
                                        if avc1_idx != -1:
                                            return self._parse_avc1_dimensions(stsd_data[avc1_idx:])
                                        elif mp4v_idx != -1:
                                            return self._parse_mp4v_dimensions(stsd_data[mp4v_idx:])
                        
                        trak_idx = moov_data.find(b'trak', trak_idx + 8)
                idx += 8
        except Exception:
            pass
        
        return None, None

    def _parse_avc1_dimensions(self, data: bytes) -> Tuple[Optional[int], Optional[int]]:
        try:
            if len(data) > 32:
                width = struct.unpack('>I', data[20:24])[0]
                height = struct.unpack('>I', data[24:28])[0]
                return width, height
        except Exception:
            pass
        return None, None

    def _parse_mp4v_dimensions(self, data: bytes) -> Tuple[Optional[int], Optional[int]]:
        try:
            if len(data) > 32:
                width = struct.unpack('>I', data[20:24])[0]
                height = struct.unpack('>I', data[24:28])[0]
                return width, height
        except Exception:
            pass
        return None, None

    def _parse_mp4_duration(self, data: bytes) -> Optional[float]:
        try:
            idx = data.find(b'mvhd')
            if idx != -1 and idx + 36 < len(data):
                version = data[idx + 8]
                if version == 0:
                    timescale = struct.unpack('>I', data[idx + 12:idx + 16])[0]
                    duration = struct.unpack('>I', data[idx + 16:idx + 20])[0]
                else:
                    timescale = struct.unpack('>I', data[idx + 12:idx + 16])[0]
                    duration = struct.unpack('>Q', data[idx + 16:idx + 24])[0]
                
                if timescale > 0:
                    return duration / timescale
        except Exception:
            pass
        return None

    def read_mov_metadata(self, file_path: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        return self.read_mp4_metadata(file_path)

    def read_avi_metadata(self, file_path: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        try:
            with open(file_path, 'rb') as f:
                header = f.read(56)
            
            if header[:4] != b'RIFF' or header[8:12] != b'AVI ':
                return None, None, None
            
            idx = 20
            width = height = duration = None
            
            while idx + 8 < len(header):
                chunk_id = header[idx:idx+4]
                chunk_size = struct.unpack('<I', header[idx+4:idx+8])[0]
                
                if chunk_id == b'hdrl':
                    idx += 8
                    while idx + 8 < len(header):
                        sub_chunk_id = header[idx:idx+4]
                        sub_chunk_size = struct.unpack('<I', header[idx+4:idx+8])[0]
                        
                        if sub_chunk_id == b'avih':
                            if idx + 36 < len(header):
                                width = struct.unpack('<I', header[idx+16:idx+20])[0]
                                height = struct.unpack('<I', header[idx+20:idx+24])[0]
                                total_frames = struct.unpack('<I', header[idx+24:idx+28])[0]
                                fps = struct.unpack('<I', header[idx+32:idx+36])[0]
                                if fps > 0:
                                    duration = total_frames / (fps / 1000.0)
                            break
                        
                        idx += 8 + sub_chunk_size
                    break
                
                idx += 8 + chunk_size
            
            return width, height, duration
        except Exception:
            return None, None, None

    def read_mkv_metadata(self, file_path: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        try:
            with open(file_path, 'rb') as f:
                data = f.read(1024 * 1024)
            
            if data[:4] != b'\x1a\x45\xdf\xa3':
                return None, None, None
            
            width = height = duration = None
            idx = 4
            
            while idx + 4 < len(data):
                size = self._parse_ebml_size(data, idx)
                if size == 0:
                    break
                
                element_id = data[idx:idx+4].hex()
                idx += 4
                
                if element_id in ['18538067', '15496815']:
                    data_size = size - 4
                    if idx + data_size <= len(data):
                        track_data = data[idx:idx+data_size]
                        t_idx = 0
                        while t_idx + 4 < len(track_data):
                            t_size = self._parse_ebml_size(track_data, t_idx)
                            if t_size == 0:
                                break
                            t_id = track_data[t_idx:t_idx+4].hex()
                            t_idx += 4
                            t_data_size = t_size - 4
                            
                            if t_id == 'b0':
                                width = int.from_bytes(track_data[t_idx:t_idx+t_data_size], 'big')
                            elif t_id == 'ba':
                                height = int.from_bytes(track_data[t_idx:t_idx+t_data_size], 'big')
                            
                            t_idx += t_data_size
                
                elif element_id == '4489':
                    data_size = size - 4
                    if idx + data_size <= len(data):
                        duration = int.from_bytes(data[idx:idx+data_size], 'big') / 1000000000.0
                
                idx += size - 4
            
            return width, height, duration
        except Exception:
            return None, None, None

    def _parse_ebml_size(self, data: bytes, idx: int) -> int:
        try:
            first_byte = data[idx]
            if first_byte == 0:
                return 0
            
            length_bits = (first_byte >> 5) & 0x07
            if length_bits == 0:
                return 1
            
            mask = (1 << length_bits) - 1
            size = (first_byte & mask)
            for i in range(1, length_bits):
                size = (size << 8) | data[idx + i]
            
            return size + length_bits
        except Exception:
            return 0

    def get_metadata(self, file_path: str, extension: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
        extension = extension.lower()
        
        if extension in ['.mp4', '.mov']:
            return self.read_mp4_metadata(file_path)
        elif extension == '.avi':
            return self.read_avi_metadata(file_path)
        elif extension == '.mkv':
            return self.read_mkv_metadata(file_path)
        
        return None, None, None