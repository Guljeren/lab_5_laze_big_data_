import logging
import zlib
from typing import Iterator, Dict, Any, Generator
from app.core.models import Transaction
from app.core.exceptions import ValidationError


class DataProcessor:
    """Класс для ленивой проверки данных и их трансформации."""

    def __init__(self):
        # Хранилище сумм по категориям - занимает O(1) памяти
        self.aggregated_data: Dict[str, float] = {}
        
        # Оптимизация памяти для Big Data: вместо хранения миллионов строк,
        # используем битовый массив (аналог Фильтра Блума) фиксированного размера 8 МБ.
        # Это гарантирует потребление памяти < 50 МБ при любых миллиардах строк.
        self.bit_array_size = 64 * 1024 * 1024  # 64 миллиона бит
        self.seen_ids_filter = bytearray(self.bit_array_size // 8)

    def _is_duplicate_and_add(self, transaction_id: str) -> bool:
        """Проверка уникальности ID с фиксированным потреблением RAM."""
        # Вычисляем два независимых хэша для минимизации коллизий
        hash1 = zlib.crc32(transaction_id.encode()) % self.bit_array_size
        hash2 = hash(transaction_id) % self.bit_array_size
        
        idx1, bit1 = hash1 // 8, hash1 % 8
        idx2, bit2 = hash2 // 8, hash2 % 8
        
        # Проверяем, были ли уже взведены эти биты
        if (self.seen_ids_filter[idx1] & (1 << bit1)) and (self.seen_ids_filter[idx2] & (1 << bit2)):
            return True
            
        # Записываем ID в фильтр
        self.seen_ids_filter[idx1] |= (1 << bit1)
        self.seen_ids_filter[idx2] |= (1 << bit2)
        return False

    def process_pipeline(self, raw_rows: Iterator[Dict[str, Any]]) -> Generator[Transaction, None, None]:
        """
        Генератор парсинга и фильтрации (Пайплайн).
        Принимает ленивый итератор строк, отбрасывает «битые», логирует их 
        и возвращает валидные Transaction по одной через yield.
        """
        for row in raw_rows:
            try:
                # 1. Проверка обязательных полей
                required_fields = ['id', 'amount', 'category', 'date']
                for field in required_fields:
                    if field not in row or not row[field]:
                        raise ValidationError(f"Отсутствует обязательное поле: {field}")

                # 2. Преобразование amount в число
                try:
                    amount = float(row['amount'])
                except (ValueError, TypeError):
                    raise ValidationError(f"Сумма '{row['amount']}' не является числом")

                # 3. Бизнес-правило: сумма > 0
                if amount <= 0:
                    raise ValidationError(f"Недопустимая сумма: {amount} (должна быть > 0)")

                # 4. Проверка уникальности id
                transaction_id = str(row['id'])
                if self._is_duplicate_and_add(transaction_id):
                    raise ValidationError(f"Обнаружен дубликат id: {transaction_id}")

                # Все проверки пройдены — отдаем наружу одну транзакцию
                yield Transaction(
                    id=transaction_id,
                    amount=amount,
                    category=str(row['category']),
                    date=str(row['date'])
                )
            except ValidationError as e:
                # В пайплайне логируем ошибку строки и идем дальше, не роняя весь процесс
                logging.warning(f"Пропущена некорректная строка: {e}")
                continue

    def aggregate(self, transaction: Transaction) -> None:
        """Добавляет сумму транзакции в общую копилку по категориям (O(1) памяти)."""
        cat = transaction.category
        self.aggregated_data[cat] = self.aggregated_data.get(cat, 0.0) + transaction.amount
