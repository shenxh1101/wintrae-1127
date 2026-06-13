import os
from datetime import datetime
from typing import List, Optional
import exifread

from .models import MediaFile, ArchiveRule, ScanTask
from .utils import (
    generate_task_id,
    get_file_creation_time,
    get_file_modified_time,
    calculate_file_hash
)
from .video_metadata import VideoMetadataReader


class ScanModule:
    def __init__(self):
        self.supported_extensions = [".mp4", ".mov", ".avi", ".mkv", ".flv", ".wmv", ".jpg", ".jpeg", ".png", ".gif"]
        self.video_reader = VideoMetadataReader()

    def scan_directory(self, directory: str, extensions: Optional[List[str]] = None) -> List[MediaFile]:
        files = []
        if not os.path.isdir(directory):
            return files

        ext_list = extensions or self.supported_extensions

        for root, dirs, filenames in os.walk(directory):
            for filename in filenames:
                _, ext = os.path.splitext(filename)
                if ext.lower() in ext_list:
                    file_path = os.path.join(root, filename)
                    media_file = self._create_media_file(file_path, filename)
                    if media_file:
                        files.append(media_file)

        return files

    def _create_media_file(self, file_path: str, filename: str) -> Optional[MediaFile]:
        try:
            file_size = os.path.getsize(file_path)
            created_time = get_file_creation_time(file_path)
            modified_time = get_file_modified_time(file_path)
            extension = os.path.splitext(filename)[1].lower()

            media_file = MediaFile(
                file_path=file_path,
                file_name=filename,
                file_size=file_size,
                extension=extension,
                created_time=created_time,
                modified_time=modified_time
            )

            self._extract_metadata(media_file)
            
            if extension in ['.mp4', '.mov', '.avi', '.mkv']:
                self._extract_video_metadata(media_file)
            
            self._determine_orientation(media_file)

            return media_file
        except Exception:
            return None

    def _extract_metadata(self, media_file: MediaFile) -> None:
        try:
            with open(media_file.file_path, 'rb') as f:
                tags = exifread.process_file(f)

                if 'EXIF DateTimeOriginal' in tags:
                    dt_str = str(tags['EXIF DateTimeOriginal'])
                    try:
                        media_file.created_time = datetime.strptime(dt_str, '%Y:%m:%d %H:%M:%S')
                    except ValueError:
                        pass

                if 'Image Model' in tags:
                    media_file.camera_model = str(tags['Image Model'])
                    media_file.device = self._parse_device_from_model(media_file.camera_model)

                if 'EXIF ExifImageWidth' in tags and 'EXIF ExifImageLength' in tags:
                    media_file.width = int(str(tags['EXIF ExifImageWidth']))
                    media_file.height = int(str(tags['EXIF ExifImageLength']))

                elif 'Image ImageWidth' in tags and 'Image ImageLength' in tags:
                    media_file.width = int(str(tags['Image ImageWidth']))
                    media_file.height = int(str(tags['Image ImageLength']))

                if 'EXIF Orientation' in tags:
                    orientation = int(str(tags['EXIF Orientation']))
                    if orientation in [5, 6, 7, 8]:
                        if media_file.width and media_file.height:
                            media_file.width, media_file.height = media_file.height, media_file.width

        except Exception:
            pass

    def _extract_video_metadata(self, media_file: MediaFile) -> None:
        try:
            width, height, duration = self.video_reader.get_metadata(media_file.file_path, media_file.extension)
            
            if width:
                media_file.width = width
            if height:
                media_file.height = height
            if duration:
                media_file.duration = duration
        except Exception:
            pass

    def _determine_orientation(self, media_file: MediaFile) -> None:
        if media_file.width and media_file.height:
            if media_file.width > media_file.height:
                media_file.orientation = "landscape"
            elif media_file.height > media_file.width:
                media_file.orientation = "portrait"
            else:
                media_file.orientation = "square"
        else:
            media_file.orientation = "unknown"

    def _parse_device_from_model(self, model: str) -> str:
        model = model.lower()
        if 'iphone' in model:
            return "iPhone"
        elif 'xiaomi' in model or 'mi' in model:
            return "Xiaomi"
        elif 'huawei' in model:
            return "Huawei"
        elif 'samsung' in model:
            return "Samsung"
        elif 'canon' in model:
            return "Canon"
        elif 'sony' in model:
            return "Sony"
        elif 'nikon' in model:
            return "Nikon"
        elif 'gopro' in model:
            return "GoPro"
        return model[:20] if len(model) > 20 else model

    def create_scan_task(self, source_path: str, project_name: str, rules: ArchiveRule) -> ScanTask:
        task_id = generate_task_id()
        files = self.scan_directory(source_path, rules.supported_extensions)
        
        return ScanTask(
            id=task_id,
            source_path=source_path,
            project_name=project_name,
            rules=rules,
            files=files,
            status="scanned"
        )

    def calculate_hashes(self, files: List[MediaFile]) -> None:
        for media_file in files:
            if not media_file.is_corrupted:
                media_file.hash_value = calculate_file_hash(media_file.file_path)