import logging
import json
import os
import tracemalloc
from pathlib import Path
from app.io.readers import get_reader
from app.services.processor import DataProcessor
from app.core.exceptions import BaseAppError

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("app.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)


def run_integration():
    # Запуск мониторинга оперативной памяти
    tracemalloc.start()

    processor = DataProcessor()
    data_dir = Path("data")

    stats = {"files_processed": 0, "success": 0, "errors": 0}
    error_log = []

    if not data_dir.exists():
        logging.error("Папка 'data' не найдена!")
        return

    files = list(data_dir.glob("*.*"))
    logging.info(f"Найдено файлов для обработки: {len(files)}")

    for file_path in files:
        stats["files_processed"] += 1
        try:
            logging.info(f"Открытие потока для файла: {file_path.name}")

            reader = get_reader(file_path)
            
            # Конвейер ленивых вычислений:
            # 1. Получаем генератор сырых данных
            raw_data_stream = reader.read(file_path)
            
            # 2. Передаем в генератор парсинга и фильтрации
            valid_transactions_stream = processor.process_pipeline(raw_data_stream)

            # 3. Финальная ленивая агрегация "на лету"
            for transaction in valid_transactions_stream:
                processor.aggregate(transaction)

            stats["success"] += 1
            logging.info(f"Файл {file_path.name} успешно обработан.")

        except BaseAppError as e:
            stats["errors"] += 1
            err_msg = f"{file_path.name}: {e}"
            logging.error(f"Ошибка формата файла: {err_msg}")
            error_log.append(err_msg)

        except Exception as e:
            stats["errors"] += 1
            err_msg = f"{file_path.name}: {e}"
            logging.critical(f"Критический сбой работы конвейера: {err_msg}")
            error_log.append(err_msg)

    # Сохранение результатов
    result_path = Path("result.json")
    temp_path = Path("result.json.tmp")

    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(processor.aggregated_data, f, indent=4, ensure_ascii=False)  

        if temp_path.exists():
            os.replace(temp_path, result_path)
            logging.info("Итоговый отчет успешно сохранен в result.json")
    except Exception as e:
        logging.error(f"Не удалось сохранить итоговый отчет: {e}")

    # Получаем метрики памяти
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    # Переводим в Мегабайты
    peak_mb = peak / (1024 * 1024)

    # Финальный вывод в консоль
    print("\n" + "=" * 30)
    print("ОТЧЕТ О РАБОТЕ СИСТЕМЫ (LAZY EVALUATION)")
    print(f"Всего файлов найдено: {stats['files_processed']}")
    print(f"Успешно обработано: {stats['success']}")
    print(f"Ошибок: {stats['errors']}")
    print(f"Пиковое потребление памяти: {peak_mb:.2f} MB")

    if error_log:
        print("\nСписок критических ошибок файлов:")
        for item in error_log:
            print(f"  - {item}")
    print("=" * 30)


if __name__ == "__main__":
    run_integration()
