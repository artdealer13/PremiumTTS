# Git Setup Instructions

## ✅ Репозиторий инициализирован

Репозиторий готов к работе. Для отправки на GitLab:

### 1. Добавить remote (если есть GitLab URL):

```bash
git remote add origin https://gitlab.com/your-username/PremiumTTS.git
# или
git remote add origin git@gitlab.com:your-username/PremiumTTS.git
```

### 2. Отправить код:

```bash
git push -u origin main
# или если ветка называется master:
git push -u origin master
```

### 3. Проверить текущую ветку:

```bash
git branch
```

### 4. Если нужно переименовать ветку в main:

```bash
git branch -M main
```

## 🔒 Важно: .gitignore настроен

Следующие файлы **НЕ** будут коммититься:
- `service_account_key.json` (секреты!)
- `venv/` (виртуальное окружение)
- `audio_files/*.mp3`, `*.ogg`, `*.wav` (сгенерированные файлы)
- `logs/*.log` (логи)
- `__pycache__/` (кэш Python)

## 📝 Полезные команды:

```bash
# Проверить статус
git status

# Добавить изменения
git add .

# Коммит
git commit -m "Описание изменений"

# Отправить на GitLab
git push

# Посмотреть историю
git log --oneline
```

## ⚠️ Если нужно обновить .gitignore:

Отредактируйте `.gitignore` и выполните:
```bash
git add .gitignore
git commit -m "Update .gitignore"
```
