# Документация по новым утилитам

## Модуль `app/utils.py`

Модуль содержит общие утилиты для работы с приложением.

### ValidationUtils

#### `is_valid_email(email: str) -> bool`
Проверка корректности email адреса.

```python
from app.utils import ValidationUtils

ValidationUtils.is_valid_email("user@example.com")  # True
ValidationUtils.is_valid_email("invalid-email")     # False
```

#### `sanitize_filename(filename: str, max_length: int = 255) -> str`
Очистка имени файла от недопустимых символов.

```python
from app.utils import ValidationUtils

# Удаляет недопустимые символы
filename = ValidationUtils.sanitize_filename("file<>name?.txt")
# Result: "file__name_.txt"

# Ограничивает длину
long_name = "a" * 300 + ".txt"
safe_name = ValidationUtils.sanitize_filename(long_name, max_length=100)
```

#### `validate_text_length(text: str, min_length: int = 1, max_length: int = 100000) -> Tuple[bool, Optional[str]]`
Валидация длины текста.

```python
from app.utils import ValidationUtils

is_valid, error = ValidationUtils.validate_text_length("Hello", min_length=3)
if is_valid:
    print("Text is valid")
else:
    print(f"Error: {error}")
```

### FormatUtils

#### `format_file_size(size_bytes: int) -> str`
Форматирование размера файла в читаемый вид.

```python
from app.utils import FormatUtils

FormatUtils.format_file_size(1024)           # "1.0 KB"
FormatUtils.format_file_size(1048576)        # "1.0 MB"
FormatUtils.format_file_size(1073741824)     # "1.0 GB"
```

#### `format_duration(seconds: float) -> str`
Форматирование продолжительности.

```python
from app.utils import FormatUtils

FormatUtils.format_duration(45.5)    # "45.5s"
FormatUtils.format_duration(150)     # "2m 30s"
FormatUtils.format_duration(3665)    # "1h 1m"
```

#### `truncate_text(text: str, max_length: int = 100, suffix: str = "...") -> str`
Обрезка текста с добавлением суффикса.

```python
from app.utils import FormatUtils

long_text = "This is a very long text that needs to be truncated"
short = FormatUtils.truncate_text(long_text, max_length=20)
# Result: "This is a very l..."
```

### PathUtils

#### `ensure_directory(path: Path) -> Path`
Создание директории если она не существует.

```python
from pathlib import Path
from app.utils import PathUtils

data_dir = PathUtils.ensure_directory(Path("data/uploads"))
# Создаст data/uploads если не существует
```

#### `safe_delete_file(path: Path) -> bool`
Безопасное удаление файла.

```python
from pathlib import Path
from app.utils import PathUtils

deleted = PathUtils.safe_delete_file(Path("temp/old_file.txt"))
if deleted:
    print("File deleted")
else:
    print("File doesn't exist or couldn't be deleted")
```

#### `get_unique_filename(directory: Path, base_name: str, extension: str) -> Path`
Генерация уникального имени файла.

```python
from pathlib import Path
from app.utils import PathUtils

# Если file.txt существует, вернет file_1.txt, file_2.txt и т.д.
unique_path = PathUtils.get_unique_filename(
    Path("output"),
    "file",
    ".txt"
)
```

## Примеры интеграции

### Использование в synthesis pipeline

```python
from pathlib import Path
from app.utils import ValidationUtils, PathUtils, FormatUtils

# Валидация входного текста
is_valid, error = ValidationUtils.validate_text_length(
    user_text, 
    min_length=1, 
    max_length=10000
)
if not is_valid:
    raise ValidationError(error)

# Создание безопасного имени файла
safe_filename = ValidationUtils.sanitize_filename(user_filename)

# Получение уникального пути
output_path = PathUtils.get_unique_filename(
    audio_dir,
    safe_filename,
    ".mp3"
)

# Логирование размера файла
file_size = output_path.stat().st_size
logger.info(f"Generated audio: {FormatUtils.format_file_size(file_size)}")
```

### Использование в API endpoints

```python
from fastapi import HTTPException
from app.utils import ValidationUtils, FormatUtils

@app.post("/synthesize")
async def synthesize(text: str, filename: str):
    # Валидация текста
    is_valid, error = ValidationUtils.validate_text_length(text, max_length=50000)
    if not is_valid:
        raise HTTPException(status_code=400, detail=error)
    
    # Безопасное имя файла
    safe_filename = ValidationUtils.sanitize_filename(filename)
    
    # ... synthesis logic ...
    
    # Форматирование для логов
    duration = 45.5
    logger.info(f"Synthesized {safe_filename} in {FormatUtils.format_duration(duration)}")
```

## Преимущества использования утилит

1. **Безопасность**: Валидация и санитизация данных
2. **Консистентность**: Единый способ форматирования
3. **DRY**: Избегание дублирования кода
4. **Тестируемость**: Легко тестировать и мокировать
5. **Читаемость**: Явные и понятные имена функций
