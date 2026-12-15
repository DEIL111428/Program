# Лабораторная работа 1. Реализация удаленного импорта Python-модулей по HTTP

## Формулировка задания

По [инструкции к работе](https://gist.github.com/nzhukov/919cd2864a4828f65625fb3f5cea7cec) настроить импорт Python-модуля по HTTP, добавить собственный модуль Hello World и проверить обработку недоступности сервера.

## Описание лабораторной работы
Реализован механизм удаленного импорта Python-модулей по HTTP-протоколу через расширение стандартной системы импорта Python.

С использованием библиотеки `requests` реализованы перехватчики путей (`path_hooks`), поисковик модулей (`URLFinder`) и загрузчик (`URLLoader`), позволяющие импортировать модули непосредственно с HTTP-сервера при добавлении URL в `sys.path`.

---

## Структура проекта

```text
ЛР 1/
├── rootserver/                 # Корневой каталог удаленного HTTP-сервера
│   ├── myremotemodule.py       # Удаленный модуль с метаданными об авторстве (myfoo)
│   └── helloworld.py           # Удаленный модуль "Hello World" (hello)
├── url_hook.py                 # Функция-хук url_hook для sys.path_hooks (с обработкой ошибочных хостов)
├── url_finder.py               # Поисковик модулей URLFinder (наследник PathEntryFinder)
├── url_loader.py               # Загрузчик модулей URLLoader (выполнение кода с сервера через requests)
├── activation_script.py        # Скрипт активации хука и демонстрации удаленного импорта
├── requirements.txt            # Зависимость requests
├── screenshots/                # Снимки каталога и журнала сервера
└── README.md                   # Отчет по лабораторной работе
```

---

## Описание компонентов и реализации

### 1. Удаленные модули (`rootserver/`)

#### `rootserver/myremotemodule.py`
```python
# -*- coding: utf-8 -*-

def myfoo():
    author = "Иванов Федор"
    print(f"[{author}] Удаленный модуль 'myremotemodule' успешно импортирован!")

```

#### `rootserver/helloworld.py`
```python
# -*- coding: utf-8 -*-

def hello():
    print("Hello, World! Удаленный импорт модуля 'helloworld' успешно завершен.")

if __name__ == "__main__":
    hello()

```

---

### 2. Загрузчик удаленного модуля (`url_loader.py`)
Использует библиотеку `requests` для скачивания исходного кода модуля с удаленного сервера по URL-адресу из `module.__spec__.origin`, компилирует и исполняет его в контексте словаря модуля `module.__dict__`.

```python
import requests

class URLLoader:
    def create_module(self, target):
        return None

    def exec_module(self, module):
        url = module.__spec__.origin
        try:
            response = requests.get(url, timeout=10)
            if response.status_code != 200:
                raise ImportError(f"Could not load module from {url}, HTTP status {response.status_code}")
            response.encoding = 'utf-8'
            source = response.text
        except requests.RequestException as e:
            raise ImportError(f"Failed to fetch module source from {url}: {e}")

        code = compile(source, url, mode="exec")
        exec(code, module.__dict__)

```

---

### 3. Поисковик спецификации модуля (`url_finder.py`)
Наследуется от `importlib.abc.PathEntryFinder`. Проверяет наличие модуля в списке доступных модулей `self.available`, формирует URL для скачивания и создает спецификацию модуля с помощью `importlib.util.spec_from_loader`.

```python
from importlib.abc import PathEntryFinder
from importlib.util import spec_from_loader
from url_loader import URLLoader

class URLFinder(PathEntryFinder):
    def __init__(self, url, available):
        self.url = url.rstrip("/")
        self.available = available

    def find_spec(self, name, target=None):
        if name in self.available:
            origin = f"{self.url}/{name}.py"
            loader = URLLoader()
            return spec_from_loader(name, loader, origin=origin)
        else:
            return None
```

---

### 4. Перехватчик путей и обработка недоступности хоста  (`url_hook.py`)
Функция `url_hook` перехватывает элементы `sys.path`, начинающиеся с `http://` или `https://`.

> [!TIP]
> **Выполнение задания со звездочкой (\*)**:
> Добавлена обработка исключения `requests.RequestException`. Если сервер недоступен, выключен или не отвечает по таймауту, функция выбрасывает `ImportError`, благодаря чему транслятор Python корректно обрабатывает отсутствие модуля.

```python
import re
import sys
import requests
from url_finder import URLFinder

def url_hook(some_str):
    if not isinstance(some_str, str) or not some_str.startswith(("http://", "https://")):
        raise ImportError(f"URL scheme not supported: {some_str}")

    try:
        response = requests.get(some_str, timeout=5)
        if response.status_code != 200:
            raise ImportError(f"Server returned status {response.status_code} for URL: {some_str}")
        response.encoding = 'utf-8'
        data = response.text
    except requests.RequestException as e:
        # Обработка исключения для недостижимого хоста
        raise ImportError(f"Host unreachable at {some_str}: {e}") from e

    filenames = re.findall(r"[a-zA-Z_][a-zA-Z0-9_]*\.py", data)
    modnames = {name[:-3] for name in filenames}

    return URLFinder(some_str, modnames)

# Регистрация хука в sys.path_hooks как при прямом запуске, так и при импорте
if url_hook not in sys.path_hooks:
    sys.path_hooks.append(url_hook)

```



---

## Инструкция по запуску и тестированию

Работу проверил в Windows на Python 3.14. Оба терминала PowerShell нужно открыть в папке `ЛР 1`.

### 1. Установка зависимостей и запуск HTTP-сервера

В первом терминале установил [зависимости](requirements.txt) и запустил сервер на порту 8001.

```powershell
python -m pip install -r requirements.txt
python -m http.server 8001 --bind 127.0.0.1 --directory rootserver
```

По адресу [http://127.0.0.1:8001/](http://127.0.0.1:8001/) доступны два файла. Сервер отдаёт только содержимое каталога `rootserver`.

![Список модулей helloworld.py и myremotemodule.py на HTTP-сервере](screenshots/directory.jpg)

### 2. Запуск скрипта импорта

Во втором терминале запустил [activation_script.py](activation_script.py).

```powershell
python activation_script.py
```

Сначала скрипт пытается импортировать `myremotemodule` до добавления адреса сервера. Python не находит модуль, поскольку каталог `rootserver` отсутствует в путях поиска. Затем скрипт добавляет URL в `sys.path` и выполняет импорт обоих модулей.

```python
sys.path.append("http://127.0.0.1:8001")
import myremotemodule
import helloworld

myremotemodule.myfoo()
helloworld.hello()
```

### 3. Результаты работы скрипта

```text
url_hook в sys.path_hooks: True
До добавления URL: No module named 'myremotemodule'
Добавлен путь: http://127.0.0.1:8001
Загружен: http://127.0.0.1:8001/myremotemodule.py
Загружен: http://127.0.0.1:8001/helloworld.py
[Иванов Федор] Удаленный модуль 'myremotemodule' успешно импортирован!
Hello, World! Удаленный импорт модуля 'helloworld' успешно завершен.
Недоступный хост: ConnectionError -> ImportError
```

Скрипт сверяет `__spec__.origin` каждого модуля с ожидаемым адресом. В журнале HTTP-сервера видно, что сначала Python получил список файлов, а затем запросил исходный код обоих модулей. Все три запроса завершились с кодом 200.

![Журнал запросов к каталогу и двум файлам Python](screenshots/requests.jpg)

Для ручной проверки можно открыть новый процесс Python в интерактивном режиме.

```powershell
python -i activation_script.py
```

После выполнения скрипта ввести команды в приглашении `>>>`.

```python
import helloworld
print(helloworld.__spec__.origin)
helloworld.hello()
exit()
```

Для остановки HTTP-сервера нажать Ctrl+C в первом терминале.

### 4. Проверка недоступности хоста (*)

Отсутствующий файл и недоступный сервер могут привести к одной и той же ошибке `ModuleNotFoundError` при импорте. Поэтому в `check_unavailable_host()` проверил сам перехватчик `url_hook`. Скрипт занимает свободный локальный порт, не принимая на нём соединения, и обращается к этому адресу. Проверка проходит только при `ImportError`, причиной которого была `requests.ConnectionError`.

### 5. Проверка на другом сервере

Дополнительно запустил локальный HTTP-сервер на Node.js. В корне он возвращал имена файлов по одному на строку, а по пути к каждому модулю отдавал его исходный код. В новом процессе передал адрес сервера в `run_tests`. При проверке серверу был назначен временный порт 12216.

```text
Загружен: http://127.0.0.1:12216/myremotemodule.py
Загружен: http://127.0.0.1:12216/helloworld.py
```

Оба вызова функций прошли успешно. Проверки проводились локально. Для работы с другим источником нужно, чтобы в ответе по базовому URL были перечислены имена файлов `.py`. Загрузчик выполняет полученный код, поэтому использовать следует только доверенные источники.

## Вывод

После добавления адреса сервера в `sys.path` удалось загрузить `myremotemodule.py` и собственный модуль `helloworld.py` обычной командой `import`. Источник загрузки подтвердили адреса в `__spec__.origin` и журнал HTTP-запросов. При отказе соединения перехватчик сохранил причину ошибки в `ImportError`.

## Информация о студенте

Иванов Федор Владиславович, 3 курс, ИВТ-1.2
