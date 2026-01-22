# Быстрая отправка на GitLab

## 🚀 Автоматический способ

Просто запустите:
```bash
./push_to_gitlab.sh
```

Скрипт:
- ✅ Проверит что все закоммичено
- ✅ Спросит URL GitLab репозитория
- ✅ Настроит remote
- ✅ Отправит код

## 📝 Ручной способ (если скрипт не работает)

### 1. Создайте проект на GitLab:
- Зайдите на https://gitlab.com
- New project → Create blank project
- Имя: `PremiumTTS`
- НЕ добавляйте README (у нас уже есть код)

### 2. Скопируйте URL проекта (например):
```
https://gitlab.com/your-username/PremiumTTS.git
```

### 3. Выполните команды:
```bash
cd /Users/kate/PYTHON+POSTGRESQL/TTS/PremiumTTS

# Добавить remote
git remote add origin https://gitlab.com/your-username/PremiumTTS.git

# Отправить
git push -u origin main
```

## ✅ Готово!

После этого код будет на GitLab.
