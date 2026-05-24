import csv
import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator, Dict, Any, Type
from app.core.exceptions import DataFormatError


class BaseReader(ABC):
    """Абстрактный базовый класс для всех ленивых читателей файлов."""

    @abstractmethod
    def read(self, file_path: Path) -> Iterator[Dict[str, Any]]:
        """Метод-генератор, возвращающий строки по одной."""
        pass


class CSVReader(BaseReader):
    """Класс для ленивого построчного чтения данных из CSV файлов."""

    def read(self, file_path: Path) -> Iterator[Dict[str, Any]]:
        try:
            with open(file_path, mode='r', encoding='utf-8') as f:
                # DictReader ленив сам по себе, убираем list()!
                yield from csv.DictReader(f)
        except Exception as e:
            raise DataFormatError(f"Ошибка в структуре CSV: {e}")


class JSONReader(BaseReader):
    """Класс для чтения данных из JSON файлов."""

    def read(self, file_path: Path) -> Iterator[Dict[str, Any]]:
        try:
            with open(file_path, mode='r', encoding='utf-8') as f:
                # Для малых файлов json.load допустим. 
                # Для больших файлов в production используют ijson (потоковый JSON).
                data = json.load(f)
                if isinstance(data, list):
                    yield from data
                else:
                    yield data
        except Exception as e:
            raise DataFormatError(f"Ошибка в структуре JSON: {e}")


# --- REGISTRY PATTERN ---
READER_REGISTRY: Dict[str, Type[BaseReader]] = {
    '.csv': CSVReader,
    '.json': JSONReader
}


def get_reader(file_path: Path) -> BaseReader:
    """Фабричная функция для получения нужного ленивого ридера."""
    extension = file_path.suffix.lower()
    reader_class = READER_REGISTRY.get(extension)

    if not reader_class:
        raise DataFormatError(f"Формат {extension} не поддерживается")

    return reader_class()
