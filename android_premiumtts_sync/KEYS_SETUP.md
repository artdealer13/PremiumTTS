# Настройка ключей Yandex Cloud API

## Где лежат ключи

- Файл: **`local.properties`** в **корне проекта** (рядом с `build.gradle.kts`, не внутри `app/`).
- Файл в `.gitignore` — в репозиторий не попадёт.

Если файла нет — скопируйте `local.properties.example` и переименуйте копию в `local.properties`.

---

## Какие свойства нужны

В `local.properties` должны быть **ровно** такие строки (имена свойств не менять):

```properties
# ID из JSON сервисного аккаунта (поле "id")
yandex.service.account.id=ajexxxxxxxxxxxxxxxxx

# Полный Service Account ID из JSON (поле "service_account_id")
yandex.service.account.service.account.id=ajexxxxxxxxxxxxxxxxx

# Приватный ключ — в одну строку, переносы строк как \n
yandex.service.account.private.key=-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANB...(остальное)\n-----END PRIVATE KEY-----

# ID каталога в Yandex Cloud (в консоли: каталог → ID)
yandex.folder.id=b1gxxxxxxxxxxxxxxxxx
```

---

## Частые проблемы

### 1. «Ключ вроде добавил, но приложение не видит»

**BuildConfig генерируется при сборке.** После любого изменения `local.properties` нужно заново собрать проект:

- Android Studio: **Build → Rebuild Project**
- Или в терминале: `./gradlew clean assembleDebug`

Без пересборки старые (или пустые) значения останутся в приложении.

---

### 2. Приватный ключ в несколько строк

В `local.properties` значение обычно **одна строка**. Переносы внутри ключа нужно записать как `\n` (два символа: обратный слэш и n).

**Нельзя** (в Properties читается только первая строка):

```properties
yandex.service.account.private.key=-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBg...
-----END PRIVATE KEY-----
```

**Нужно** (одна строка, переносы как `\n`):

```properties
yandex.service.account.private.key=-----BEGIN PRIVATE KEY-----\nMIIEvQIBADANBg...\n-----END PRIVATE KEY-----
```

Как получить такую строку из JSON или файла ключа:

- Откройте JSON с ключом от Yandex (поле `private_key`).
- Скопируйте значение целиком (включая `-----BEGIN PRIVATE KEY-----` и `-----END PRIVATE KEY-----`).
- В текстовом редакторе замените каждый **реальный** перенос строки на два символа: `\n`.
- Вставьте результат в `local.properties` как одну строку после `yandex.service.account.private.key=`.

---

### 3. Ошибки в именах свойств

Имена должны совпадать **буква в букву**:

| В local.properties | Куда попадает |
|--------------------|----------------|
| `yandex.service.account.id` | Service Account id (короткий) |
| `yandex.service.account.service.account.id` | Service Account ID полный (для JWT issuer) |
| `yandex.service.account.private.key` | Приватный ключ |
| `yandex.folder.id` | Folder ID |

Опечатка в имени = значение не подхватится, в приложении останется заглушка.

---

### 4. Как проверить, что ключи подхватились

- В коде при старте можно временно залогировать (без вывода самого ключа):
  - `ConfigReader.isConfigured()` — должен быть `true`, если все четыре значения не заглушки.
- В unit-тестах: `ConfigReaderTest` при запуске с реальными ключами в `local.properties` (и после Rebuild) проверяет, что методы не падают и что `isConfigured()` согласован с содержимым.

---

### 5. Где взять значения в Yandex Cloud

1. [Консоль Yandex Cloud](https://console.cloud.yandex.ru/) → нужный каталог.
2. **Folder ID**: страница каталога → «ID каталога».
3. Сервисный аккаунт: «Сервисные аккаунты» → создать или выбрать → вкладка «Ключи» → «Создать ключ» → скачать JSON.
4. В JSON:
   - `id` → `yandex.service.account.id`
   - `service_account_id` → `yandex.service.account.service.account.id`
   - `private_key` → преобразовать в одну строку с `\n` и вставить в `yandex.service.account.private.key`

После правок `local.properties` всегда делайте **Rebuild Project**.

---

### 6. Один ключ на несколько устройств

Ключи Yandex Cloud не привязаны к устройству. Один и тот же `local.properties` можно использовать на разных компьютерах (iMac, ноутбук и т.д.). Просто скопируйте файл — не коммитьте его в Git.
