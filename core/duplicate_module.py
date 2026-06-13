import os
from typing import List, Dict, Tuple
from collections import defaultdict

from .models import MediaFile
from .utils import calculate_file_hash


class DuplicateModule:
    def __init__(self):
        pass

    def find_duplicates(self, files: List[MediaFile], threshold_percent: int = 95) -> List[Tuple[MediaFile, MediaFile]]:
        duplicates = []
        
        hash_groups = self._group_by_hash(files)
        
        for hash_value, file_list in hash_groups.items():
            if len(file_list) > 1:
                for i in range(len(file_list)):
                    for j in range(i + 1, len(file_list)):
                        duplicates.append((file_list[i], file_list[j]))
        
        if threshold_percent < 100:
            similarity_duplicates = self._find_similar_files(files, threshold_percent)
            duplicates.extend(similarity_duplicates)
        
        return duplicates

    def _group_by_hash(self, files: List[MediaFile]) -> Dict[str, List[MediaFile]]:
        hash_groups = defaultdict(list)
        
        for media_file in files:
            if media_file.is_corrupted:
                continue
            
            if not media_file.hash_value:
                media_file.hash_value = calculate_file_hash(media_file.file_path)
            
            if media_file.hash_value:
                hash_groups[media_file.hash_value].append(media_file)
        
        return hash_groups

    def _find_similar_files(self, files: List[MediaFile], threshold_percent: int) -> List[Tuple[MediaFile, MediaFile]]:
        similar = []
        valid_files = [f for f in files if not f.is_corrupted and f.file_size > 0]
        
        for i in range(len(valid_files)):
            for j in range(i + 1, len(valid_files)):
                file1, file2 = valid_files[i], valid_files[j]
                
                if self._is_similar(file1, file2, threshold_percent):
                    similar.append((file1, file2))
        
        return similar

    def _is_similar(self, file1: MediaFile, file2: MediaFile, threshold_percent: int) -> bool:
        size_diff = abs(file1.file_size - file2.file_size)
        max_size = max(file1.file_size, file2.file_size)
        
        if max_size == 0:
            return False
        
        similarity_percent = ((max_size - size_diff) / max_size) * 100
        
        return similarity_percent >= threshold_percent

    def mark_duplicates(self, files: List[MediaFile], threshold_percent: int = 95) -> int:
        duplicates = self.find_duplicates(files, threshold_percent)
        marked_files = set()
        
        for file1, file2 in duplicates:
            if file1 not in marked_files:
                file1.is_duplicate = True
                file1.duplicate_of = file2.file_path
                marked_files.add(file1)
        
        return len(marked_files)

    def remove_duplicates_from_list(self, files: List[MediaFile]) -> List[MediaFile]:
        return [f for f in files if not f.is_duplicate]

    def get_duplicate_groups(self, files: List[MediaFile]) -> List[List[MediaFile]]:
        hash_groups = self._group_by_hash(files)
        return [group for group in hash_groups.values() if len(group) > 1]