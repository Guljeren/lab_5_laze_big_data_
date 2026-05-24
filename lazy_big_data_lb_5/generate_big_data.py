import csv
import random
from pathlib import Path


def generate_huge_csv(target_size_gb: float = 1.0):
    data_dir = Path("data")
    data_dir.mkdir(exist_ok=True)
    file_path = data_dir / "big_transactions.csv"
    
    categories = ["Food", "Transport", "Software", "Hardware", "Marketing", "Entertainment"]
    
    print(f"Генерация тестового файла {file_path.name} размером ~{target_size_gb} ГБ...")
    
    # Записываем чанками, чтобы сам генератор датасета не тратил память
    with open(file_path, mode="w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "amount", "category", "date"])
        
        bytes_written = 0
        row_counter = 0
        
        # Целевой размер в байтах
        target_bytes = target_size_gb * 1024 * 1024 * 1024
        
        while bytes_written < target_bytes:
            row_counter += 1
            t_id = f"TX-{row_counter:010d}"
            amount = round(random.uniform(5.0, 5000.0), 2)
            category = random.choice(categories)
            date = f"2026-05-{random.randint(1, 31):02d}"
            
            row = [t_id, str(amount), category, date]
            writer.writerow(row)
            
            # Примерный подсчет записанных байт для контроля цикла
            bytes_written += len(",".join(row)) + 2 
            
            if row_counter % 1000000 == 0:
                print(f"Записано {row_counter} строк...")

    print(f" Успешно создан огромный файл! Всего строк: {row_counter}")


if __name__ == "__main__":
    generate_huge_csv(1.0)
